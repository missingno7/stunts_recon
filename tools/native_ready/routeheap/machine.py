"""Independent locked-routine checks for the route boundaries."""
import struct
from unittest.mock import patch

if __package__:
    from .capture import ROOT, region
else:
    from capture import ROOT, region
from tools.native_ready.track.machine import DS, MAP, Machine, MemoryRegion, MemoryWrite, RoutineCase, words
from tools.porting.diffharness import emulator
from unicorn import UC_HOOK_MEM_READ


def guard(machine, count):
    """Call the whole compiler including the real cache lookup, with a circular route."""
    if not 898 <= count <= 900:
        raise ValueError(count)
    # Reuse the stock OPP1 cache arrangement from track.machine.opponent_spill_probe.
    from tools.porting.format_reference import decompress
    archive = decompress((ROOT / "assets/OPP1.PRE").read_bytes())[0]
    def initial(name):
        return struct.unpack_from("<H", machine.oracle.load_image,
                                  machine.symbols["_" + name]["load_address"])[0]
    low, high = initial("resptr1"), initial("resendptr1")
    memory = [
        MemoryWrite(DS, low + 14, words(0x5400)), MemoryWrite(DS, high + 14, words(0x5800)),
        machine.write("resendptr1", words(high - 18)),
        MemoryWrite(DS, high - 18, b"opp1.res".ljust(12, b"\0") +
                    words((len(archive) + 15) // 16, 0x5700, 1)),
        MemoryWrite(0x5700, 0, archive), machine.write("textrespfxchr", b"e"),
        MemoryWrite(DS, machine.address("globalgamesettings") + 6, b"\x01"),
    ]
    td3 = 3604
    for name, pos, data in (
        ("g_td01_track_filecpy", 0, words(*range(1, count), 0)),
        ("trackdata_penalty_related", 1802, words(-1) * count),
        ("td3", td3, words(0xa55a) * 965),
        ("road_trk", 0x527e, bytes([1]) * count),
    ):
        memory.extend([machine.write(name, words(pos, MAP)), MemoryWrite(MAP, pos, data)])
    memory.append(MemoryWrite(MAP, td3 - 2, words(0xa55a)))
    machine.runner.instruction_budget = 10_000_000
    result = machine.runner.call(RoutineCase(
        "guarded lap", "opponentcompile", memory=memory,
        compare=[MemoryRegion("guard", MAP, td3 - 2, 1932)]))
    expected = words(0xa55a, *range(count), 0, 0, 1) + words(0xa55a) * (962 - count)
    if result.memory["guard"] != expected:
        raise AssertionError("unexpected route sequence, trailing sentinels or guard change")
    return dict(nodes=count, last_word=count + 2, aero_writes=[0, 1][900-count:],
                instructions=result.instructions)


def search(machine, init, call, force_zero=False):
    """Read-watch the exact FAR wrap and both mark addresses in the locked routine."""
    wrapped = int.from_bytes(region(call, "wrap"), "little")
    if wrapped not in (247, 6428):
        raise ValueError("unmeasured stack index")
    mark = 0xc5ea + wrapped
    memory = [
        machine.write("g_trackpiecescounter", region(init, "g_trackpiecescounter")),
        MemoryWrite(DS, 0x8e76, region(call, "car")), MemoryWrite(DS, 0x901a, region(call, "cell")),
        MemoryWrite(DS, mark, region(call, f"mark{wrapped}")),
        MemoryWrite(MAP, 0xfffe, words(0 if force_zero else wrapped)),
    ]
    for name, key, at, prefix in (
        ("g_td01_track_filecpy", "primary", 0, 0),
        ("trackdata_penalty_related", "alt", 1802, 0),
        ("road_trk", "road", 0x527e, 1),
        ("g_column_of_trkdata21_pth", "cols", 0x64b9, 1),
        ("tdfrompathrow22", "rows", 0x683e, 1),
    ):
        memory.extend([machine.write(name, words(at, MAP)), MemoryWrite(MAP, at-prefix, region(init, key))])
    outputs = [MemoryRegion("cell", DS, 0x901a, 8)]
    for key, offset in zip(("anchor", "distance"), call["args"]):
        memory.append(MemoryWrite(DS, offset, region(call, key)))
        outputs.append(MemoryRegion(key, DS, offset, 2))
    hits = {}
    original = emulator.Uc

    def watched(*args):
        uc = original(*args)
        def record(uc, access, address, size, value, label):
            hits.setdefault(label, []).append(int.from_bytes(uc.mem_read(address, size), "little"))
        for label, address in (("wrap", MAP*16+65534), ("minus", DS*16+0xc5e9),
                               ("out", DS*16+mark)):
            uc.hook_add(UC_HOOK_MEM_READ, record, label, address, address)
        return uc

    with patch.object(emulator, "Uc", watched):
        result = machine.runner.call(RoutineCase(
            "ZCT069 input 154", "findcar", args=call["args"], registers={"sp": 0xcb8e},
            memory=memory, compare=outputs))
    if not force_zero:
        if result.registers["ax"] != call["result"] or any(
                data != region(call, key, "after") for key, data in result.memory.items()):
            raise AssertionError(("machine re-entry differs from DOS", result, hits))
        if not hits.get("wrap") or not hits.get("out"):
            raise AssertionError("wrapped access was not reached")
    return dict(reads=hits, distance=struct.unpack("<h", result.memory["distance"])[0])


if __name__ == "__main__":
    machine = Machine(ROOT / "assets")
    for count in range(898, 901):
        print(guard(machine, count))
    print(machine.auxiliary_probe())
