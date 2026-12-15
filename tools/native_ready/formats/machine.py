"""Optional locked-machine comparison for compression and Shape2D transforms."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

from .archive import decode_archive, encode_archive
from .compression import decode_rle, decode_vle
from .graphics import decode_shape2d, decode_shape3d, unflip_archive
from .binary import unpack

ROOT = Path(__file__).resolve().parents[3]
SOURCE = 0x5000
DESTINATION = 0x8000
WORKSPACE = 0xA000


def oracle_runner(assets: Path):
    sys.path.insert(0, str(ROOT / "build" / "python"))
    from tools.porting.diffharness.emulator import RealModeRunner
    from tools.porting.diffharness.oracle import OracleImage

    return RealModeRunner(OracleImage.load(assets), instruction_budget=12_000_000)


def compare_pass(runner, data: bytes, decoded: bytes) -> None:
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase

    is_rle = data[0] == 1
    routine = "file_decomp_rle" if is_rle else "file_decomp_vle"
    args = [0, SOURCE, 0, DESTINATION]
    if is_rle:
        args.append(0x7000)
    if len(data) >= 0x20000 or len(decoded) > 0x30000:
        raise ValueError("fixture exceeds isolated machine buffers")
    result = runner.call(RoutineCase(
        routine, routine, args=args,
        memory=[MemoryWrite(SOURCE, 0, data + bytes(32))],
        compare=[MemoryRegion("decoded", DESTINATION, 0, len(decoded))],
    ))
    count = result.registers["ax"] | (result.registers["dx"] << 16)
    if count != len(decoded) or result.memory["decoded"] != decoded:
        raise AssertionError(f"{routine} disagrees with portable output")


def compare_unflip(runner, data: bytes, kind: str) -> bytes:
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase

    archive = decode_archive(data)
    chunks, stopped = unflip_archive(archive, kind)
    transformed = replace(archive, entries=tuple(
        replace(e, data=chunks[e.relative_offset]) for e in archive.entries
    ))
    expected = encode_archive(transformed)
    routine = "file_unflip_shape2d" + ("_pes" if kind == "PES" else "")
    if len(data) >= 0x20000:
        raise ValueError("fixture exceeds isolated machine input")
    result = runner.call(RoutineCase(
        routine, routine, args=[0, SOURCE, 0, WORKSPACE],
        memory=[MemoryWrite(SOURCE, 0, data)],
        compare=[MemoryRegion("archive", SOURCE, 0, len(data))],
    ))
    if result.memory["archive"] != expected:
        raise AssertionError(f"{routine} disagrees with portable bytes")
    if kind == "PVS" and result.registers["ax"] != int(stopped is not None):
        raise AssertionError("PVS early-stop return differs")
    return expected


def compare_expansion(runner, data: bytes) -> None:
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase

    input_archive = decode_archive(data)
    sprites = decode_shape2d(input_archive, "ESH").sprites
    size = input_archive.data_offset + sum(16 + len(sprite.pixels) for sprite in sprites)
    if len(sprites) != len(input_archive.entries):
        raise ValueError("expansion comparison requires an archive without palette metadata")
    if len(data) >= 0x20000 or size > 0x30000:
        raise ValueError("fixture exceeds isolated machine input or output")
    routine = "file_load_shape2d_expand"
    fill = bytes([0xA5]) * size
    result = runner.call(RoutineCase(
        routine, routine, args=[0, SOURCE, 0, DESTINATION],
        memory=[MemoryWrite(SOURCE, 0, data), MemoryWrite(DESTINATION, 0, fill)],
        compare=[MemoryRegion("archive", DESTINATION, 0, size)],
    ))
    output = decode_archive(result.memory["archive"])
    expected = tuple((sprite.name, sprite.width.to_bytes(2, "little") + entry.data[2:12]
                      + fill[:4] + sprite.pixels)
                     for entry, sprite in zip(input_archive.entries, sprites))
    if tuple((entry.name, entry.data) for entry in output.entries) != expected:
        raise AssertionError("original expansion differs in directory, headers, or pixels")


def compare_palette_apply(runner, data: bytes, mapping: bytes, expected: bytes) -> None:
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.oracle import dgroup_segment

    ds = dgroup_segment(runner.load_segment)
    routine = "file_load_shape2d_palmap_apply"
    result = runner.call(RoutineCase(
        "palette remap", routine, args=[0, SOURCE, 0xE000],
        memory=[MemoryWrite(SOURCE, 0, data), MemoryWrite(ds, 0xE000, mapping)],
        compare=[MemoryRegion("mapped", SOURCE, 0, len(data))],
    ))
    if result.memory["mapped"] != expected:
        raise AssertionError("locked palette apply differs from portable mapped pixels")


def compare_stateful_palette_pair(runner, mapped_archive: bytes,
                                  fallback_archive: bytes) -> dict[str, object]:
    """Apply an archive without !MGA after an earlier archive installed a map."""
    from dataclasses import replace

    from .archive import decode_archive, encode_archive
    from .graphics import decode_shape2d_header
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.oracle import RoutineAddress, dgroup_segment

    mapped = decode_archive(mapped_archive)
    palette_entry = mapped.find(b"!MGA")
    if palette_entry is None or len(palette_entry.data) < 32:
        raise ValueError("first archive must contain a 16-byte header and a 16-byte !MGA map")
    mapping = palette_entry.data[16:32]
    if any(value > 255 for value in mapping):
        raise ValueError("palette map entries must be bytes")
    fallback = decode_archive(fallback_archive)
    if fallback.find(b"!MGA") is not None:
        raise ValueError("fallback archive must omit !MGA to exercise retained state")
    if not fallback.entries:
        raise ValueError("fallback archive must contain a sprite")
    ds = dgroup_segment(runner.load_segment)
    map_offset = mapped.data_offset + palette_entry.relative_offset + 16
    # This verified original ASM entry has no accepted recipe mapping, so the
    # generic SymbolMap cannot supply its code frame. Give the harness an
    # equivalent paragraph-aligned frame whose linear start is the locked
    # 0x2ACB0 entry itself.
    original_resolve = runner.symbols.resolve
    init_address = RoutineAddress("file_load_shape2d_palmap_init", 0x2ACB0,
                                   0x2ACD8, 0x2ACB0, "load_2acb0")
    runner.symbols.resolve = lambda key: (init_address if key == "file_load_shape2d_palmap_init"
                                          else original_resolve(key))
    try:
        initialized = runner.call(RoutineCase(
            "first archive installs palette map", "file_load_shape2d_palmap_init",
            args=[map_offset, SOURCE], memory=[MemoryWrite(SOURCE, 0, mapped_archive)],
            compare=[MemoryRegion("palette", ds, 0x5472, 16)]))
    finally:
        runner.symbols.resolve = original_resolve
    if initialized.memory["palette"] != mapping:
        raise AssertionError("original palette initializer did not copy the first archive map")

    transformed = []
    for entry in fallback.entries:
        shape = bytearray(entry.data)
        header = decode_shape2d_header(shape)
        pixel_count = header.width * header.height
        if 16 + pixel_count > len(shape):
            raise ValueError(f"short fallback sprite {entry.name!r}")
        for index in range(pixel_count):
            color = shape[16 + index]
            if color >= 16:
                raise ValueError("synthetic fallback sprite uses a non-nibble color")
            shape[16 + index] = mapping[color]
        transformed.append(replace(entry, data=bytes(shape)))
    expected = encode_archive(replace(fallback, entries=tuple(transformed)))
    applied = runner.call(RoutineCase(
        "second archive without !MGA retains previous map", "file_load_shape2d_palmap_apply",
        args=[0, SOURCE, 0x5472],
        memory=[MemoryWrite(SOURCE, 0, fallback_archive), MemoryWrite(ds, 0x5472, mapping)],
        compare=[MemoryRegion("archive", SOURCE, 0, len(expected))]))
    if applied.memory["archive"] != expected:
        raise AssertionError("original palette application did not retain the prior archive map")
    return {"map": list(mapping), "fallback_first_pixel": transformed[0].data[16],
            "archive_pair_bytes": [len(mapped_archive), len(fallback_archive)],
            "fallback_absent_map_retained": True}


def compare_mixed_water_grip(simd: bytes, assets: Path) -> dict[str, int]:
    """Read the decoded sixth grip factor through original dohandling."""
    import struct

    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.oracle import dgroup_segment

    if len(simd) != 0x308:
        raise ValueError("mixed-water SIMD fixture must be exactly 776 bytes")
    runner = oracle_runner(assets)
    ds = dgroup_segment(runner.load_segment)
    car = bytearray(208)
    # Three road-contact wheels and one water-contact wheel (surface class 5).
    car[193:198] = bytes((8, 1, 1, 1, 5))
    grip = struct.unpack_from("<h", simd, 0xA4)[0]
    factors = struct.unpack_from("<6h", simd, 0xB4)
    expected = ((factors[1] + factors[1] + factors[1] + factors[5]) * (grip * 2)) >> 10
    result = runner.call(RoutineCase(
        "mixed road/water dohandling grip", "dohandling", args=[0xC000, 0xC100, 1],
        memory=[MemoryWrite(ds, 0xC000, bytes(car)), MemoryWrite(ds, 0xC100, simd)],
        compare=[MemoryRegion("grip", ds, 0xC000 + 70, 2)]))
    actual = int.from_bytes(result.memory["grip"], "little", signed=True)
    if actual != expected:
        raise AssertionError(f"dohandling grip {actual} != signed six-factor prediction {expected}")
    return {"water_factor": factors[5], "expected_grip": expected, "original_grip": actual}


def compare_mesh(runner, data: bytes) -> None:
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.oracle import dgroup_segment

    mesh = decode_shape3d(data)
    ds = dgroup_segment(runner.load_segment)
    result = runner.call(RoutineCase(
        "mesh header", "makeobjdef", args=[0, SOURCE, 0xE000],
        memory=[MemoryWrite(SOURCE, 0, data)],
        compare=[MemoryRegion("runtime", ds, 0xE000, 22)],
    ))
    nv, vertices, vseg, np, paints, prim, pseg, cull1, cseg1, cull2, cseg2 = unpack(
        "11H", result.memory["runtime"]
    )
    front = 4 + 6 * len(mesh.vertices)
    back = front + 4 * len(mesh.primitives)
    primitives = back + 4 * len(mesh.primitives)
    expected = (len(mesh.vertices), 4, len(mesh.primitives), mesh.paint_count,
                primitives, front, back)
    if (nv, vertices, np, paints, prim, cull1, cull2) != expected or (
        vseg, pseg, cseg1, cseg2
    ) != (SOURCE,) * 4:
        raise AssertionError("makeobjdef disagrees with portable shape section offsets")


def compare_audio_directory(runner, data: bytes, *, advisory: bool = False) -> int:
    from tools.porting.diffharness.model import MemoryWrite, RoutineCase
    from tools.porting.diffharness.oracle import dgroup_segment

    archive = decode_archive(data, exact_size=not advisory)
    ds = dgroup_segment(runner.load_segment)
    for entry in archive.entries:
        result = runner.call(RoutineCase(
            "audio lookup", "audioresource_find", args=[0, SOURCE, 0xE000],
            memory=[MemoryWrite(SOURCE, 0, data),
                    MemoryWrite(ds, 0xE000, entry.name.swapcase() + bytes(1))],
        ))
        actual = result.registers["ax"] + 16 * (result.registers["dx"] - SOURCE)
        if actual != archive.data_offset + entry.relative_offset:
            raise AssertionError(f"audioresource_find disagrees for {entry.name!r}")
    return len(archive.entries)


def compare_mt32_patches(driver: bytes, bank: bytes) -> int:
    """Execute the raw driver's patch entry, capturing sends before hardware I/O."""
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_16
    from unicorn.x86_const import (
        UC_X86_REG_BX, UC_X86_REG_CS, UC_X86_REG_CX, UC_X86_REG_IP,
        UC_X86_REG_SP, UC_X86_REG_SS,
    )

    from .audio import decode_driver, decode_mt32_plb

    if decode_driver(driver, channel_mode=True).channel_targets[-1] != 0x32F:
        raise ValueError("fixture requires the audited MT15 patch entry")
    machine = Uc(UC_ARCH_X86, UC_MODE_16)
    machine.mem_map(0, 0x100000)
    driver_base = 0x10000
    stack_base = 0x20000
    bank_base = 0x40000
    stop = 0x30000
    machine.mem_write(driver_base, driver)
    machine.mem_write(bank_base, bank)
    machine.mem_write(stack_base + 0x100,
                      bytes.fromhex("00 00 00 30 00 00 00 40"))
    machine.reg_write(UC_X86_REG_CS, driver_base >> 4)
    machine.reg_write(UC_X86_REG_SS, stack_base >> 4)
    machine.reg_write(UC_X86_REG_SP, 0x100)
    sends = []
    halted = False

    def observe(uc, address, _size, _user):
        nonlocal halted
        if address == stop:
            halted = True
            uc.emu_stop()
        elif address == driver_base + 0x2B2:
            offset = uc.reg_read(UC_X86_REG_BX)
            count = uc.reg_read(UC_X86_REG_CX)
            sends.append(bytes(uc.mem_read(driver_base + offset, count)))
            sp = uc.reg_read(UC_X86_REG_SP)
            return_ip = int.from_bytes(uc.mem_read(stack_base + sp, 2), "little")
            uc.reg_write(UC_X86_REG_SP, sp + 2)
            uc.reg_write(UC_X86_REG_IP, return_ip)

    machine.hook_add(UC_HOOK_CODE, observe)
    machine.emu_start(driver_base + 0x42, 0, count=100_000)
    expected = []
    timbre_index = 0
    for index, patch in enumerate(decode_mt32_plb(bank).patches):
        expected.append(bytes((5, index // 16, 8 * (index % 16))) + patch.definition)
        if patch.timbre is not None:
            expected.append(bytes((8, 2 * timbre_index, 0)) + patch.timbre)
            timbre_index += 1
    if not halted or sends != expected:
        raise AssertionError("MT15 patch entry did not produce the predicted sends")
    return len(sends)


def compare_all(assets: Path) -> dict[str, int]:
    runner = oracle_runner(assets)
    totals = {"rle_passes": 0, "vle_passes": 0, "pvs_unflip": 0, "pes_unflip": 0, "esh_expand": 0,
              "mesh_headers": 0, "audio_lookups": 0}
    files = sorted(path for path in assets.iterdir() if path.suffix.upper() in
                   {".PVS", ".PES", ".PRE", ".P3S", ".XVS"})
    for path in files:
        current = path.read_bytes()
        first = current[0]
        passes = (first & 127) if first & 128 else 1
        if first & 128:
            current = current[4:]
        try:
            for _ in range(passes):
                rle = current[0] == 1
                decoded, _ = (decode_rle if rle else decode_vle)(current)
                compare_pass(runner, current, decoded)
                totals["rle_passes" if rle else "vle_passes"] += 1
                current = decoded
            kind = path.suffix[1:].upper()
            if kind == "P3S":
                for entry in decode_archive(current).entries:
                    compare_mesh(runner, entry.data)
                    totals["mesh_headers"] += 1
            if kind in {"PVS", "PES"}:
                transformed = compare_unflip(runner, current, kind)
                totals[kind.lower() + "_unflip"] += 1
                if kind == "PES":
                    compare_expansion(runner, transformed)
                    totals["esh_expand"] += 1
        except (ValueError, AssertionError, RuntimeError) as exc:
            raise RuntimeError(f"{path.name}: {exc}") from exc
    from .audio import decode_audio_bank

    for path in sorted(assets.iterdir()):
        kind = path.suffix[1:].upper()
        if kind in {"VCE", "KMS", "SFX"}:
            data = path.read_bytes()
            totals["audio_lookups"] += compare_audio_directory(runner, data, advisory=kind == "VCE")
            bank = decode_audio_bank(data, kind)
            for song in bank.songs:
                child = encode_archive(song.directory)
                totals["audio_lookups"] += compare_audio_directory(runner, child)
    driver, patches = (assets / "MT15.DRV"), (assets / "MT32.PLB")
    if driver.is_file() and patches.is_file():
        totals["mt32_patch_sends"] = compare_mt32_patches(driver.read_bytes(), patches.read_bytes())
    return totals


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    args = parser.parse_args()
    print(compare_all(args.assets))


if __name__ == "__main__":
    main()

