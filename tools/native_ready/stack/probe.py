"""Trace last writers of the two DOS wheelAngle arrays and compare complete state streams."""
import argparse
from bisect import bisect_right
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
from unittest.mock import patch

from tools.porting import replay_corpus as replay


ROOT = replay.ROOT
TAPES = {"53": "ZCT053_28ALANCHUYTRIX", "74": "ZCT074_03KRYSTOFF", "77": "ZCT077_01CTG"}
# Arm watches late enough to stay under the DOSBox-X limit of 999,999 accesses.
# Keys beginning with the tape number give the emulated ms, step limit and read frames.
WINDOWS = {
    "53a": (4560, 3020, (2992,)),
    "53b": (153600, 14995, (2992,)),
    "74long": (3660, 1050, (538, 696, 909, 917, 923)),
    "74b": (31100, 2400, (538,)),
    "74mid": (40000, 2570, (701, 719)),
    "74c": (51550, 2813, (924, 933)),
    "74irq": (51300, 2781, (924, 933)),
    "74shift": (51300, 2781, (924, 933)),
    "74fast": (51000, 2810, (924, 933, 938)),
    "74alt": (None, 3686, ()),
    "77a": (4080, 1101, (1053, 1054)),
    "77b": (55700, 2202, (1053, 1054)),
}
CYCLES = {"74shift": 30001, "74fast": 31000, "74alt": 31000}
LOAD = 0x8240
STACK = LOAD + 0x2b770
PLAYER, OPPONENT = 0xca46, 0xca5a
READS = (0x58a3, 0x59cf, 0x5b7d)


def play(exe, tape, out, steps):
    """Bounded state-only port run using the corpus input and presentation profile."""
    out.mkdir(parents=True, exist_ok=False)
    shutil.copytree(exe.parent / "runtime/assets", out / "assets", ignore=shutil.ignore_patterns("diagnostics"))
    shutil.copyfile(tape, out / "assets/CORPUS.RPL")
    replay.replay_script(out / "input-script.json")
    (out / "config.json").write_text(json.dumps(dict(manual_word_check=True, renderer="faithful",
        frame_rate=20, detail_level=0, drawing_path="dirty_rects")))
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    env["PATH"] = os.pathsep.join(("C:/msys64/mingw32/bin", "C:/tools/sdl3-3.4.16-i686/bin", env["PATH"]))
    cmd = [exe.resolve(), "--assets=assets", "--config=config.json", "--diagnostics-dir=diagnostics",
           "--trace=trace.jsonl", "--input-script=input-script.json", "--seed=1",
           f"--test-startup-seed={ROOT / 'tests/fixtures/sdl3/startup-seed.json'}",
           "--clock=manual", "--run-ticks=400000", f"--stop-after-sim-steps={steps}",
           "--audio=ad15", "--audio-output=none"]
    with (out / "run.log").open("w") as log:
        subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=450, check=True)


def observe(dosbox, folder, name, tape):
    """Add temporary watches to the observer's private acceptance script, keeping its timeout."""
    from tools.porting import boundary_bindings
    from tools.porting.original_tick_oracle import capture

    start, steps, _ = WINDOWS[name]
    script = folder.parent / ("input" + name[:2] + ".json")
    replay.replay_script(script)
    write_text = Path.write_text
    configuration = boundary_bindings.configuration

    def watched(path, data, *args, **kwargs):
        if start is not None and path == folder / "safety.txt":
            address = PLAYER if name.startswith("53") else OPPONENT
            length = 8
            if name in ("74long", "77a"):
                address, length = PLAYER, 0x1c
            data = (f"{start} watch {STACK + 0x8e64:x} 2 game.log w\n"
                    f"{start} watch {STACK + address:x} {length:x} stack.log rw\n" + data)
            if name in ("74irq", "74shift"):
                data = f"{start} watch {STACK + 0xca4e:x} 28 near.log w\n" + data
        return write_text(path, data, *args, **kwargs)

    def phases_only(*args):
        lines, phases = configuration(*args)
        return ([line for line in lines if line.split()[0] not in ("BC", "BF", "BR", "BG")],
                [event for event in phases if "phase" in event])

    with patch.object(Path, "write_text", watched), patch.object(boundary_bindings, "configuration", phases_only):
        capture(argparse.Namespace(output=folder, script=script, dosbox=dosbox, ticks=90000, audio="ad15",
            cycles=CYCLES.get(name, 30000), timeout=550, frames=0, steps=steps, boundaries=True,
            graphics=False, replay=tape, no_rasters=True, simulation_boundaries=True))


def accesses(path):
    with path.open() as stream:
        for line in stream:
            if not line.endswith("\n") or line.startswith("truncated"):
                raise ValueError(f"incomplete watch {path}")
            time, at, addr, size, mode, value = line.split()
            cs, ip = (int(field, 16) for field in at.split(":"))
            yield float(time), cs * 16 + ip - LOAD, int(addr, 16) - STACK, int(size), mode, int(value, 16)


def writers(folder, name):
    """Track bytes in trace order, including unaligned or wider intervening stores."""
    targets = WINDOWS[name][2]
    base = PLAYER if name.startswith("53") else OPPONENT
    frames = [(t, v) for t, pc, _, _, mode, v in accesses(folder / "game.log")
              if pc == 0x7079 and mode == "w"]
    seen = {}
    found = set()
    correction = None
    for t, pc, addr, size, mode, value in accesses(folder / "stack.log"):
        if mode == "w":
            for i, byte in enumerate(value.to_bytes(size, "little")):
                seen[addr + i] = t, pc, byte
        elif pc in READS and base <= addr < base + 8:
            frame = frames[bisect_right(frames, (t, 65536)) - 1][1] if frames and t >= frames[0][0] else None
            if frame not in targets:
                continue
            words = []
            for slot in range(base, base + 8, 2):
                lo, hi = seen[slot], seen[slot + 1]
                if lo[:2] != hi[:2] or lo[0] < frames[0][0]:
                    raise ValueError(f"split or unframed write to {slot:x}")
                written = frames[bisect_right(frames, (lo[0], 65536)) - 1][1]
                words.append((lo[2] + 256 * hi[2], lo[1], written))
            if size != 2 or addr % 2 or value != words[(addr - base) // 2][0]:
                raise ValueError(f"unexplained read at {t}")
            if frame == 924 and pc == 0x58a3 and addr == OPPONENT + 4:
                correction = words[2]
            found.add(frame)
            print(f"{name} {frame} {pc:05x} [{addr:04x}]={value:04x}",
                  " ".join(f"{word:04x}@{writer:05x}/{when}" for word, writer, when in words))
    if found != set(targets):
        raise ValueError(f"{name} missing frames {set(targets) - found}")
    if 924 in targets:
        expected = (0x42ec, 0x1601b, 923) if name == "74fast" else (0x7f6b, 0x2032b, 923)
        if correction != expected:
            raise ValueError(f"{name} changed producer at playback 924: {correction}")


def reference(path, tape):
    with gzip.open(path / "reference.json.gz") as stream:
        index = json.load(stream)
    provenance = index["provenance"]
    if (not index["complete"] or provenance["cycles"] != 30000
            or index["replay"]["sha256"] != replay.sha(tape)
            or provenance["oracle_lock_sha256"] != replay.sha(ROOT / "layout/oracle.lock.json")
            or provenance["script_sha256"] != replay.sha(path / "input-script.json")
            or not replay.full_replay_order(index["states"], replay.metadata(tape)["frames"])):
        raise ValueError(f"bad reference {path}")
    with gzip.open(path / "states.bin.gz") as stream:
        states = [stream.read(1120) for _ in index["states"]]
        for data, (_, frame, digest) in zip(states, index["states"]):
            if (len(data) != 1120 or struct.unpack_from("<H", data, 320)[0] != frame
                    or hashlib.sha256(data).hexdigest() != digest):
                raise ValueError(f"bad state {path} frame {frame}")
        if stream.read(1):
            raise ValueError(f"trailing reference data {path}")
    return provenance, states


def original(folder, name, provenance):
    receipt = json.loads((folder / "receipt.json").read_text())
    stream = folder / "original.jsonl"
    if (receipt["returncode"] or receipt["cycles"] != CYCLES.get(name, 30000)
            or receipt["capture_sha256"] != replay.sha(stream)
            or any(receipt[k] != provenance[k] for k in ("replay_sha256", "executable_sha256",
                    "script_sha256", "oracle_lock_sha256", "audio"))):
        raise ValueError(f"invalid capture {folder}")
    states = [bytes.fromhex(row["bytes_hex"]) for row in replay.rows(stream) if row["kind"] == "state"]
    if len(states) != WINDOWS[name][1] or any(len(s) != 1120 for s in states):
        raise ValueError(f"incomplete capture {folder}")
    return states


def compare(label, actual, expected):
    if len(actual) != len(expected):
        raise ValueError(f"unequal extents {label}")
    first = next((i for i, pair in enumerate(zip(actual, expected)) if pair[0] != pair[1]), None)
    print(label, "states", len(actual), "equal", sum(a == b for a, b in zip(actual, expected)),
          "first difference", None if first is None else first + 1)
    return first is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", type=Path, required=True, help="packed corpus sweep directory")
    parser.add_argument("--watches", type=Path, help="directory containing watch53a, watch53b, ...")
    parser.add_argument("--dosbox", type=Path, help="capture missing watch directories sequentially")
    parser.add_argument("--native", type=Path, help="directory containing 53, 74, 77 native trace folders")
    parser.add_argument("--exe", type=Path, help="run the port in fresh native trace folders")
    args = parser.parse_args()
    if not (args.watches or args.native) or (args.exe and not args.native) or (args.dosbox and not args.watches):
        parser.error("specify --watches for DOS captures and/or --native for port traces")
    equal = True
    for case, stem in TAPES.items():
        tape = ROOT / "build/replays/zak" / (stem + ".RPL")
        provenance, expected = reference(args.references / stem / "original", tape)
        n = len(expected) // 2
        alternate = None
        if args.watches:
            args.watches.mkdir(parents=True, exist_ok=True)
            fast_prefix = None
            for name, (_, steps, targets) in WINDOWS.items():
                if not name.startswith(case):
                    continue
                folder = args.watches.resolve() / ("watch" + name)
                if args.dosbox and not folder.exists():
                    observe(args.dosbox.resolve(), folder, name, tape)
                captured = original(folder, name, provenance)
                if CYCLES.get(name) == 31000:
                    if captured[:n + 923] != expected[:n + 923] or captured[n + 923] == expected[n + 923]:
                        raise ValueError(f"did not reproduce CPU rate control {name}")
                    if name == "74fast":
                        fast_prefix = captured
                    else:
                        alternate = captured
                elif captured != expected[:steps]:
                    raise ValueError(f"original changed inside {name}")
                if targets:
                    writers(folder, name)
            if alternate is not None and fast_prefix != alternate[:len(fast_prefix)]:
                raise ValueError("31k watched and full captures disagree")
        if args.native:
            folder = args.native / case
            if args.exe:
                play(args.exe, tape, folder, len(expected))
            rows = list(replay.snapshots(folder / "trace.jsonl"))
            if (not replay.full_replay_order(rows, n)
                    or replay.sha(folder / "assets/CORPUS.RPL") != replay.sha(tape)
                    or replay.sha(folder / "input-script.json") != provenance["script_sha256"]):
                raise ValueError(f"wrong replay, script or frame order {folder}")
            data = [s for _, _, s in rows]
            equal &= compare(stem + " epoch 1", data[:n], expected[:n])
            equal &= compare(stem + " epoch 2", data[n:], expected[n:])
            if alternate is not None:
                equal &= compare(stem + " 31000 cycles, both epochs", data, alternate)
    return 0 if equal else 1


if __name__ == "__main__":
    raise SystemExit(main())
