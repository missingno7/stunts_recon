"""Measure the 10 Hz checkpoint and tape extents in the locked DOS routines."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

from .harness import CORE_SIZE, ROOT, layout

RATE = 10
INTERVAL = 30 * RATE
CAPACITY = 12000
DOS_SLOTS = 20
GUARD = 16
RING_BYTES = (CAPACITY // INTERVAL) * CORE_SIZE
FRAME = 0x140
CHECKPOINT_SEED = 0x3EE
SEED = bytes((1, 2, 3, 4, 5, 6))


def word(data, offset):
    return struct.unpack_from("<H", data, offset)[0]


def probe(assets):
    sys.path.insert(0, str(ROOT / "build/python"))
    from tools.porting.diffharness.emulator import RealModeRunner
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.oracle import DGROUP_PARAGRAPH, OracleImage

    oracle = OracleImage.load(assets)
    runner = RealModeRunner(oracle)
    ds = runner.load_segment + DGROUP_PARAGRAPH
    symbols = json.loads((ROOT / "layout/data-symbols.json").read_text())["symbols"]

    def offset(name):
        return symbols["_" + name]["load_address"] - DGROUP_PARAGRAPH * 16

    def data(name, value):
        return MemoryWrite(ds, offset(name), value)

    def words(*values):
        return struct.pack("<" + "H" * len(values), *values)

    # A live zero-input commit with the input latch clear bypasses physics and
    # audio. Zero bytes at interval boundaries keep these calls on that path.
    # Distinct surrounding nonzero markers show the tape movement at rollover.
    tape = bytes((i % 251 + 1) if i % INTERVAL else 0 for i in range(CAPACITY))
    guard = b"\x97" * GUARD
    tape = guard + tape + guard
    ring = bytearray(b"\xc3" * (RING_BYTES + 2 * GUARD))
    checkpoint_segment, tape_segment = 0x6000, 0x8000
    core = bytearray(CORE_SIZE)
    mode_offset = next(f.offset for f in layout("GAMESTATE")[0] if f.name == "game_inputmode")
    if mode_offset != 0x3F5:
        raise ValueError("unexpected historical input mode offset")

    def call(routine, frame, ring, tape, *, popup, timer, elapsed=0, recorded=CAPACITY, args=()):
        struct.pack_into("<H", core, FRAME, frame)
        header = bytes(22) + bytes((RATE, 0)) + words(recorded)
        settings = [
            data("cvxs_a", words(GUARD, checkpoint_segment)),
            data("g_tdreplay16buf", words(GUARD, tape_segment)),
            data("state", core), data("gm_playmode", words(0)),
            data("rate_frame", words(RATE)), data("g_cvxintvl", words(INTERVAL)),
            data("globalgamesettings", header), data("tmr2", words(timer)),
            data("elaptm1", words(elapsed)), data("popupact", words(popup)),
            data("randomseeds", SEED), data("sigframe", b"\0"),
            MemoryWrite(checkpoint_segment, 0, ring), MemoryWrite(tape_segment, 0, tape),
        ]
        registers = [
            MemoryRegion("ring", checkpoint_segment, 0, len(ring)),
            MemoryRegion("tape", tape_segment, 0, len(tape)),
            *(MemoryRegion(name, ds, offset(name), width) for name, width in (
                ("state", CORE_SIZE), ("tmr2", 2), ("elaptm1", 2),
                ("globalgamesettings", 26), ("g_rplbfask", 1), ("randomseeds", len(SEED)))),
        ]
        return runner.call(RoutineCase(routine, routine, args=args, call="far",
                                      memory=settings, compare=registers)).memory

    writes = []
    for slot in range(CAPACITY // INTERVAL):
        before = bytes(ring)
        result = call("movesim", INTERVAL * slot, before, tape, timer=0, popup=0)
        ring = result["ring"]
        start = GUARD + slot * CORE_SIZE
        end = start + CORE_SIZE
        expected = bytearray(core)
        expected[CHECKPOINT_SEED:CHECKPOINT_SEED + len(SEED)] = SEED
        if (ring[:start] != before[:start] or ring[end:] != before[end:]
                or ring[start:end] != expected or result["tape"] != tape
                or word(result["state"], FRAME) != INTERVAL * slot + 1):
            raise ValueError(f"checkpoint span, frame, or guard changed at slot {slot}")
        if slot >= DOS_SLOTS:
            writes.append([slot, INTERVAL * slot, start - GUARD, end - GUARD])

    seek = call("gotosim", 6601, ring, tape, popup=0, timer=6601, args=(6000,))
    if word(seek["tmr2"], 0) != 5700 or word(seek["state"], FRAME) != 5700:
        raise ValueError("the DOS slot-20 seek exception changed")

    prompt = call("moveeverything", CAPACITY, ring, tape, popup=0, timer=CAPACITY, args=(1,))
    if (prompt["g_rplbfask"] != b"\1" or prompt["tape"] != tape or prompt["ring"] != ring
            or word(prompt["tmr2"], 0) != CAPACITY or word(prompt["elaptm1"], 0) != 0):
        raise ValueError("first rollover did not wait for the buffer-full response")
    compact = call("moveeverything", CAPACITY, ring, tape, popup=1, timer=CAPACITY, args=(1,))
    new_frame = CAPACITY - INTERVAL
    expected_ring = bytearray(ring)
    for slot in range(1, CAPACITY // INTERVAL):
        begin = GUARD + CORE_SIZE * slot
        struct.pack_into("<H", expected_ring, begin + FRAME, INTERVAL * (slot - 1))
        expected_ring[begin - CORE_SIZE:begin] = expected_ring[begin:begin + CORE_SIZE]
    start = GUARD + new_frame
    end = GUARD + CAPACITY
    expected_tape = guard + tape[GUARD + INTERVAL:end] + b"\0" + tape[start + 1:]
    if compact["ring"] != expected_ring or compact["tape"] != expected_tape:
        raise ValueError("compaction changed an unexpected byte or guard")
    frame = word(compact["state"], FRAME)
    demand = word(compact["tmr2"], 0)
    elapsed = word(compact["elaptm1"], 0)
    recorded = word(compact["globalgamesettings"], 24)
    if (frame, demand, elapsed, recorded) != (11700, 11701, 300, 11701):
        raise ValueError("unexpected compaction counters")
    committed = call("movesim", frame, compact["ring"], compact["tape"],
                     popup=1, timer=demand, elapsed=elapsed, recorded=recorded)
    last_slot = GUARD + RING_BYTES - CORE_SIZE
    expected_ring = bytearray(compact["ring"])
    expected_snapshot = bytearray(core)
    expected_snapshot[CHECKPOINT_SEED:CHECKPOINT_SEED + len(SEED)] = SEED
    expected_ring[last_slot:last_slot + CORE_SIZE] = expected_snapshot
    next_frame = word(committed["state"], FRAME)
    if (committed["ring"] != expected_ring or committed["tape"] != expected_tape
            or next_frame != demand or word(committed["elaptm1"], 0) != elapsed
            or committed["randomseeds"] != SEED):
        raise ValueError("unexpected first post-compaction commit")
    return {
        "evidence": "VERIFIED_MACHINE",
        "scope": "locked routines with a synthetic tape, seeded frame boundaries and no IRQs",
        "rate_hz": RATE,
        "interval_frames": INTERVAL,
        "checkpoint_size": CORE_SIZE,
        "dos_slots_allocated": DOS_SLOTS,
        "synthetic_tape_sha256": hashlib.sha256(tape[GUARD:-GUARD]).hexdigest(),
        "writes_beyond_dos_allocation": writes,
        "write_columns": ["slot", "old_frame", "ring_offset_start", "ring_offset_end_exclusive"],
        "backward_seek_at_6000": {"slot": 19, "restored_frame": 5700},
        "prompt_leaves_tape_and_ring_intact": True,
        "compaction": {
            "shifted_tape_bytes": new_frame, "next_written_offset": new_frame,
            "remaining_stale_tape_bytes": CAPACITY - new_frame - 1,
            "shifted_checkpoints": CAPACITY // INTERVAL - 1,
            "last_source_frame_word_offset": RING_BYTES - CORE_SIZE + FRAME,
            "buffer_frame": frame, "demand": demand, "elapsed_offset": elapsed,
            "recorded": recorded, "true_frame": frame + elapsed,
            "first_commit": {"input": 0, "slot": 39, "buffer_frame": next_frame,
                             "true_frame": next_frame + elapsed,
                             "kevin": committed["randomseeds"].hex()},
        },
        "outer_guards_unchanged": True,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    result = json.dumps(probe(args.assets), indent=2) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8", newline="\n")
    else:
        print(result, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
