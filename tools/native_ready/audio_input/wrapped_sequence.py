"""Original and host tests of the allocation-relative FAR sound track window."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

if __package__:
    from .live_input import HERE, ROOT, compile_probe, function, words
else:
    from live_input import HERE, ROOT, compile_probe, function, words

SIZE = 384
BASES = (0x40, 0x7FF0)
EXPECTED = {
    "linear": [[1, 1], [34, 148, 1, 0, 0], [148, 130, 0, 1, 23],
               [130, 130, 0, 0, 23], [130, -1, 0, 0xFFFFFFFF, 23]],
    "wrapped": [[0, 1]],
}


def fixture():
    """Synthetic ROOT makes a started E6 cross the bound and calls SUB1."""
    song = bytearray(SIZE)
    struct.pack_into("<IH", song, 0, SIZE, 3)
    song[6:18] = b"ROOTSUB1HDR1"
    struct.pack_into("<III", song, 18, 0, 144 - 30, 208 - 30)
    for start, span in ((30, 114), (144, 64), (208, 176)):
        struct.pack_into("<I", song, start, span)
    song[34:37] = bytes([0, 0xE7, 86])
    # Base 0x40 + ROOT 30 doubles to 188. Event starts at absolute 187,
    # crosses 188 and returns to a parent D9 whose delta is 2.
    song[123:132] = b"\0\xe6\x7fSUB1\2\xd9"
    song[148:153] = b"\1\xea\x17\0\xd9"
    song[215:221] = b"\1ROOT\0"
    return bytes(song)


def machine(assets):
    sys.path[:0] = [str(ROOT), str(ROOT / "build/python")]
    from tools.porting.diffharness import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.emulator import REGS, RealModeRunner, linear
    from tools.porting.diffharness.oracle import OracleImage, dgroup_segment

    ds, segment, chunk = dgroup_segment(), 0x6000, 0x81FC + 16 * 0x4C
    marker_offset = 0x9596 + 16
    observed = []

    def poll(cpu):
        assert cpu.reg_read(REGS["cs"]) == 0x6100
        assert cpu.reg_read(REGS["ip"]) == 0x32
        cursor, = struct.unpack("<H", cpu.mem_read(linear(ds, chunk), 2))
        observed.append(cursor)

    runner = RealModeRunner(OracleImage.load(assets), interrupt_handlers={0xF1: poll})
    report = {}
    for key, base in zip(EXPECTED, BASES):
        source = runner.call(RoutineCase("map song tracks", "audio_map_song_tracks",
            [base, segment], memory=[MemoryWrite(segment, base, fixture())],
            compare=[MemoryRegion("song", segment, base, SIZE)])).memory["song"]
        e6, hdr = source[126:130], source[216:220]
        report[key] = [[
            1 if e6 == words(base + 144, segment) else 0 if e6 == b"SUB1" else -1,
            1 if hdr == words(base + 30, segment) else 0 if hdr == b"ROOT" else -1,
        ]]
        if key == "wrapped":
            continue
        chunk_state = words(base + 34, segment) + bytes(0x4C - 4)
        marker = b"\0"
        for _ in range(4):
            observed.clear()
            state = runner.call(RoutineCase("advance one eligible effects tick", "audiodriver_timer",
                memory=[MemoryWrite(segment, base, source), MemoryWrite(ds, chunk, chunk_state),
                        MemoryWrite(ds, marker_offset, marker), MemoryWrite(ds, 0x4EC4, b"\0"),
                        MemoryWrite(ds, 0xA262, b"\0"),
                        MemoryWrite(ds, 0x4E9A, words(0, 0x6100)),
                        MemoryWrite(ds, 0x4EC1, b"\0"),
                        MemoryWrite(ds, 0x4ECA, b"\0"), MemoryWrite(ds, 0x503A, b"\0"),
                        # Synthetic driver vector +30 signals the poll and returns FAR.
                        MemoryWrite(0x6100, 0x30, b"\xcd\xf1\xcb")],
                compare=[MemoryRegion("chunk", ds, chunk, 0x4C),
                         MemoryRegion("marker", ds, marker_offset, 1)])).memory
            chunk_state, marker = state["chunk"], state["marker"]
            off, seg = struct.unpack_from("<HH", chunk_state)
            if seg:
                assert seg == segment
            delay, = struct.unpack_from("<I", chunk_state, 0x18)
            assert len(observed) == 1
            report[key].append([observed[0] - base, off - base if seg else -1,
                                chunk_state[4], delay, marker[0]])
    return report


def native(build, work):
    overlay = build / "host-build/overlay/lib"
    ply = (overlay / "audioply.c").read_text(encoding="latin-1")
    res = (overlay / "audiores.c").read_text(encoding="latin-1")
    chk = (overlay / "audiochk.c").read_text(encoding="latin-1")
    constants = []
    for path in (ROOT / "include/audio.h", ROOT / "include/resource.h"):
        constants.extend(re.findall(r"(?m)^#define (?:AUDIO_|RESOURCE_)\w+ .+", path.read_text()))
    chunks = []
    for name, pack in (("AudioChunk", 1), ("AudioEvent", 2), ("AudioVoice", 1), ("AudioSample", 1)):
        declaration = re.search(r"(?ms)^struct " + name + r" \{.*?^\};", ply).group()
        chunks.append(f"#pragma pack(push, {pack})\n{declaration}\n#pragma pack(pop)")
    windows = [function(chk, name) for name in
               ("audioresource_compare_chunknames", "audioresource_get_chunk_index")]
    windows += [function(res, name) for name in
                ("audioresource_copy_4_bytes", "audioresource_get_dword", "audioresource_get_word")]
    windows += ['#include "classic_song_tracks.inc"']
    windows += [function(ply, name) for name in (
        "read_audio_event", "process_audio_chunk_event", "clear_audio_voice",
        "reset_audio_event_state", "update_audio_voice_state", "process_music_audio_chunks",
        "process_effect_audio_chunks", "audiodriver_timer")]
    harness = (HERE / "wrapped_sequence_probe.inc").read_text()
    source = harness.replace("/* GENERATED TYPES AND CONSTANTS */", "\n".join(constants + chunks))
    source = source.replace("/* GENERATED WINDOWS */", "\n".join(windows))
    executable, env = compile_probe(build, work, source, "wrapped-sequence")
    path = work / "song.synthetic"
    path.write_bytes(fixture())
    report = {}
    for key, base in zip(EXPECTED, BASES):
        result = subprocess.run([str(executable), str(path), str(base)], cwd=work, env=env,
                                text=True, capture_output=True, timeout=10)
        if result.returncode:
            raise RuntimeError(result.stderr or f"wrapped fixture exited {result.returncode}")
        report[key] = [list(map(int, row.split())) for row in result.stdout.splitlines()]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    report = dict(original=machine(args.assets), port=native(args.build.resolve(), args.work.resolve()),
                  expected=EXPECTED)
    print(json.dumps(report, indent=2))
    return int(not report["original"] == report["port"] == EXPECTED)


if __name__ == "__main__":
    raise SystemExit(main())



