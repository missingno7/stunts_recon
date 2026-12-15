"""Run the locked sequencer on the shipped PC15 CRAS track with traced vectors."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import sys

if __package__:
    from .live_input import ROOT, words
else:
    from live_input import ROOT, words


def machine(assets):
    sys.path[:0] = [str(ROOT), str(ROOT / "build/python")]
    from tools.porting.audio_bank import parse_archive, parse_header_chunk
    from tools.porting.diffharness import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.emulator import REGS, RealModeRunner, linear
    from tools.porting.diffharness.oracle import OracleImage, dgroup_segment

    effects, bank = ((assets / name).read_bytes() for name in ("GEENG.SFX", "PCENG1.VCE"))
    effect = next(c for c in parse_archive(effects).chunks if c.name == "CRAS")
    header, track = parse_archive(effects, effect.start, effect.end).chunks
    selected, = parse_header_chunk(effects, header)["instrument_names"]
    sample = next(c for c in parse_archive(bank).chunks if c.name == selected)
    ds, segment, driver_segment = dgroup_segment(), 0x6000, 0x6200
    base, sample_base, pointer_table = 0x100, 0x300, 0x400
    chunk = 0x81FC + 19 * 0x4C
    voices = 0xA2B6  # _snd_voices_tbl at load 0x35a26 minus DGROUP 0x2b770
    cursor = bytearray(0x4C)
    cursor[:4] = words(base, segment)
    cursor[0x16] = 1  # maximum voices in the isolated chunk
    cursor[0x22:0x25] = bytes([127, 19, 100])
    cursor[0x2E:0x32] = words(pointer_table, segment)
    voice_state = bytes(16 * 0x2E)
    voice_entries = {0x09: 7, 0x0C: 2, 0x0F: 2, 0x1E: 1, 0x21: 5, 0x27: 5, 0x30: 1}
    vectors = bytearray(b"\xcc" * 0x33)
    for entry in voice_entries:
        vectors[entry:entry + 3] = b"\xcd\xf1\xcb"

    def snapshot(raw):
        offset, seg = struct.unpack_from("<HH", raw)
        assert not seg or seg == segment
        return [track.start + 4 + offset - base if seg else None,
                struct.unpack_from("<I", raw, 0x18)[0], raw[0x15]]

    requests = []

    def driver(cpu):
        assert cpu.reg_read(REGS["cs"]) == driver_segment
        entry = cpu.reg_read(REGS["ip"]) - 2
        stack = linear(cpu.reg_read(REGS["ss"]), cpu.reg_read(REGS["sp"]) + 4)
        arguments = struct.unpack("<" + "H" * voice_entries[entry],
                                  cpu.mem_read(stack, voice_entries[entry] * 2))
        requests.append({"tick": tick, "sequence": len(requests), "entry": entry,
                         "channel": arguments[0] if entry != 0x30 else None,
                         "note_velocity": list(arguments[3:5]) if entry == 9 else None,
                         "cursor": snapshot(cpu.mem_read(linear(ds, chunk), 0x4C))})

    runner = RealModeRunner(OracleImage.load(assets), interrupt_handlers={0xF1: driver})
    boundary = []
    counts = Counter()
    for tick in range(131):
        requests.clear()
        before = snapshot(cursor)
        result = runner.call(RoutineCase("PC15 crash effect", "audiodriver_timer",
            memory=[MemoryWrite(ds, chunk, cursor), MemoryWrite(ds, voices, voice_state),
                    MemoryWrite(ds, 0x4E9A, words(0, driver_segment)), MemoryWrite(ds, 0xA262, b"\7"),
                    MemoryWrite(ds, 0x4EC1, b"\0"), MemoryWrite(ds, 0x4EC4, b"\0"),
                    MemoryWrite(ds, 0x4ECA, b"\0"), MemoryWrite(ds, 0x503A, b"\0"),
                    MemoryWrite(segment, base, effects[track.start + 4:track.end]),
                    MemoryWrite(segment, sample_base, bank[sample.start:sample.end]),
                    MemoryWrite(segment, pointer_table, words(sample_base, segment)),
                    MemoryWrite(driver_segment, 0, vectors)],
            compare=[MemoryRegion("chunk", ds, chunk, 0x4C),
                     MemoryRegion("voices", ds, voices, len(voice_state))])).memory
        cursor, voice_state = result["chunk"], result["voices"]
        if tick in (0, 1, 129, 130):
            boundary.append({"tick": tick, "before": before, "after": snapshot(cursor),
                             "requests": requests.copy()})
        counts.update(row["entry"] for row in requests)
    return dict(boundary=boundary, counts=dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    args = parser.parse_args()
    print(json.dumps(machine(args.assets), indent=2))


if __name__ == "__main__":
    main()

