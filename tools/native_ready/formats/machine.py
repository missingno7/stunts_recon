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

