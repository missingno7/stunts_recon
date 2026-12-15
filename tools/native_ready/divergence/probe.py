"""Re-execute the two replay failures from independent DOSBox-X call captures."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
from unittest.mock import patch

from tools.porting import boundary_bindings as bindings
from tools.porting import replay_corpus as replay
from tools.porting.diffharness import MemoryRegion, MemoryWrite, RoutineCase
from tools.porting.diffharness.oracle import DGROUP_PARAGRAPH, OracleImage, dgroup_segment
from tools.porting.original_tick_oracle import capture


CASES = {"shock": ("ZCT049_22CHULK.RPL", 898), "wrap": ("ZCT076_01CTG.RPL", 1230)}
# The stock AD15 launch allocates trakdata at 4577:0000 with the game loaded
# at 0824. Validate that arena position and all five far pointers before use.
ARENA = 0x3d530
TABLES = {
    "next": (0x75b2, 0), "pen": (0x8178, 0x70a), "col": (0x9ecc, 0x64b9),
    "row": (0xa26a, 0x683e), "road": (0x9264, 0x527e),
}
DS = DGROUP_PARAGRAPH << 4
GLOBALS = {"count": 0xa660, "cell": 0x901a}


def contracts(case):
    # Each region is (name, argument index or -1, byte count, load offset).
    if case == "shock":
        return {
            "calcrpm": (5, 16, []),
            "dohandling": (3, 0, [("residue", -1, 8, DS + 0xcb70)]),
            "doshock": (3, 16, [("car", 0, 208, 0)]),
        }
    regions = [("node", 0, 2, 0), ("penalty", 1, 2, 0),
               ("count", -1, 2, DS + GLOBALS["count"]), ("cell", -1, 8, DS + GLOBALS["cell"]),
               ("wrap", -1, 2, ARENA + 0xfffe), ("negpen", -1, 2, ARENA + 0x708)]
    for name, (pointer, offset) in TABLES.items():
        regions.append((f"ptr{pointer:x}", -1, 4, DS + pointer))
        # Include the predecessor byte of each byte table.
        word = name in ("next", "pen")
        regions.append((name, -1, 230 if word else 116, ARENA + offset - int(not word)))
    return {"findcar": (2, 8, regions), "gettlistpoint": (4, 8, [("route", 1, 19, 0)])}


def record(case, folder, tape, dosbox):
    configure = bindings.configuration

    def scoped(output, script, frames, graphics):
        lines, phases = configure(output, script, frames, graphics)
        lines = [line for line in lines if line.split()[0] not in ("BC", "BF", "BR", "BG")]
        specs = contracts(case)
        for name, (argc, bits, regions) in specs.items():
            cs, ip = bindings.resolve(name).far_at(0x1010)
            lines.append(f"BC {name} {(cs << 16) | ip:x} {argc} {bits} 0")
            for label, arg, size, offset in regions:
                lines.append(f"BR {name} {label} {arg} {size} 1 {offset:x}")
        return lines, [entry for entry in phases if "phase" in entry] + [{"probe": specs}]

    folder.parent.mkdir(parents=True, exist_ok=True)
    script = folder.with_suffix(".json")
    replay.replay_script(script)
    with patch.object(bindings, "configuration", scoped):
        capture(argparse.Namespace(
            output=folder, script=script, dosbox=dosbox, replay=tape, audio="ad15",
            cycles=30000, timeout=450, ticks=80000, frames=0, steps=2 * replay.metadata(tape)["frames"],
            boundaries=True, simulation_boundaries=True, graphics=False, no_rasters=True))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shock(runner, calls, state):
    ds = dgroup_segment(runner.load_segment)
    rpm, handling, *wheels = calls
    require((rpm["name"], handling["name"]) == ("calcrpm", "dohandling"), "unexpected call order")
    residue = handling["regions"][0]
    seed = struct.unpack("<4H", bytes.fromhex(residue["after"]))
    require(len(wheels) == 4 and list(seed[:3]) == rpm["args"][:3], "unexpected engine stack")
    heights = []
    for index, call in enumerate(wheels):
        addr, height, wheel = call["args"]
        car = call["regions"][0]
        require(call["name"] == "doshock" and wheel == index, "unexpected wheel order")
        result = runner.call(RoutineCase(
            "wall retry", "doshock", args=call["args"],
            memory=[MemoryWrite(ds, addr, bytes.fromhex(car["before"]))],
            compare=[MemoryRegion("car", ds, addr, 208)]))
        require(result.registers["ax"] == call["result"] and
                result.memory["car"].hex() == car["after"], "shock differs from DOSBox-X")
        heights.append(height)
    require(heights == [0, *seed[1:]], "height inputs differ from prior stack slots")
    return dict(seed=seed, heights=heights, angle_ax=wheels[1]["result"],
                suspension=struct.unpack_from("<4h", state, 422))


def route(runner, calls, state):
    call = calls[0]
    require(call["name"] == "findcar", "missing search")
    regions = {item["name"]: item for item in call["regions"]}
    ds = dgroup_segment(runner.load_segment)
    arena = runner.load_segment + (ARENA >> 4)
    node, penalty = call["args"]
    # movecar commits this position before findcar. The remainder of
    # moveplayer does not change it. Reload only the words findcar reads.
    memory = [MemoryWrite(ds, 0x8e76, state[338:350])]
    for name, addr in dict(GLOBALS, node=node, penalty=penalty).items():
        memory.append(MemoryWrite(ds, addr, bytes.fromhex(regions[name]["before"])))
    for name, (pointer, off) in TABLES.items():
        raw = bytes.fromhex(regions[f"ptr{pointer:x}"]["before"])
        require(struct.unpack("<HH", raw) == (off, arena), f"unexpected {name} far pointer")
        memory.append(MemoryWrite(ds, pointer, raw))
        start = off - int(name not in ("next", "pen"))
        memory.append(MemoryWrite(arena, start, bytes.fromhex(regions[name]["before"])))
    for name, offset in (("negpen", 0x708), ("wrap", 0xfffe)):
        memory.append(MemoryWrite(arena, offset, bytes.fromhex(regions[name]["before"])))
    require(int.from_bytes(bytes.fromhex(regions["count"]["before"]), "little") == 109,
            "unexpected route extent")

    def search(extra):
        return runner.call(RoutineCase(
            "route search", "findcar", args=call["args"], memory=memory + extra,
            compare=[MemoryRegion("node", ds, node, 2), MemoryRegion("penalty", ds, penalty, 2),
                     MemoryRegion("cell", ds, GLOBALS["cell"], 8)]))

    result = search([])
    require(result.registers["ax"] == call["result"] and all(
        regions[k]["after"] == v.hex() for k, v in result.memory.items()), "search differs from DOSBox-X")
    # Negative control redirects the wrapped read back to the original node.
    control = search([MemoryWrite(arena, 0xfffe, bytes.fromhex(regions["node"]["before"]))])
    require(control.memory["penalty"] == struct.pack("<h", -2), "negative control did not terminate")
    return dict(node=struct.unpack("<h", result.memory["node"])[0],
                penalty=struct.unpack("<h", result.memory["penalty"])[0],
                sides=[r["args"][2] for r in calls[1:]], wrapped=regions["wrap"]["before"])


def verify(case, folder, tape):
    from tools.porting.diffharness.emulator import RealModeRunner

    receipt = json.loads((folder / "receipt.json").read_text())
    lock = replay.ROOT / "layout/oracle.lock.json"
    require(receipt["returncode"] == 0 and receipt["replay_sha256"] == replay.sha(tape)
            and receipt["oracle_lock_sha256"] == replay.sha(lock)
            and receipt["executable_sha256"] == json.loads(lock.read_text())["unpacked"]["sha256"],
            "wrong replay, executable or incomplete capture")
    for filename, key in (("original.jsonl", "capture_sha256"), ("boundaries.jsonl", "boundary_capture_sha256")):
        require(replay.sha(folder / filename) == receipt[key], f"unsealed {filename}")
    frame = CASES[case][1]
    states = []
    load = None
    for row in replay.rows(folder / "original.jsonl"):
        if row["kind"] == "attached":
            load = row["load_segment"]
        if row["kind"] == "state":
            raw = bytes.fromhex(row["bytes_hex"])
            if struct.unpack_from("<H", raw, 320)[0] == frame + 1:
                states.append(raw)
    require(load is not None and len(states) == 2, "expected two original observations")
    runner = RealModeRunner(OracleImage.load(replay.ROOT / "assets"), load_segment=load)
    for epoch, state in enumerate(states, 1):
        calls = replay.boundary_at(folder / "boundaries.jsonl", epoch, frame)
        checked = (shock if case == "shock" else route)(runner, calls, state)
        print(json.dumps(dict(case=case, epoch=epoch, frame=frame + 1, **checked)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory containing shock/ and wrap/")
    parser.add_argument("--dosbox", type=Path, help="capture missing cases with a sealed observer")
    args = parser.parse_args()
    for case, (name, _) in CASES.items():
        folder = args.out.resolve() / case
        tape = replay.ROOT / "build/replays/zak" / name
        if not folder.exists() and args.dosbox:
            record(case, folder, tape, args.dosbox.resolve())
        verify(case, folder, tape)


if __name__ == "__main__":
    main()
