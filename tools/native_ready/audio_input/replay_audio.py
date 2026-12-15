"""Compare classic replay state with silent AD15, silent PC15 and disabled audio."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from tools.porting.replay_corpus import metadata, replay_script, rows


ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "build/workers/nr-audioinput"
BUILD = ROOT / "build/sdl3"


def run(driver, build, directory, replay_data, steps, timeout):
    directory.mkdir()
    assets = directory / "assets"
    shutil.copytree(build / "runtime/assets", assets, ignore=shutil.ignore_patterns("diagnostics"))
    (assets / "CORPUS.RPL").write_bytes(replay_data)
    if driver == "none":
        # The disabled backend still sets the bank prefix to NO. Preserve
        # the same asset contents as AD15 so the frontend can load its resources.
        for bank in ("SKIDMS.VCE", "ENG1.VCE"):
            shutil.copyfile(assets / ("AD" + bank), assets / ("NO" + bank))
    script = directory / "input.json"
    replay_script(script)
    config = directory / "config.json"
    config.write_text(json.dumps({"manual_word_check": True, "renderer": "faithful",
                                  "frame_rate": 20, "detail_level": 0,
                                  "drawing_path": "dirty_rects"}), encoding="utf-8")
    trace = directory / "trace.jsonl"
    sounds = directory / "sound.jsonl"
    startup = ROOT / "tests/fixtures/sdl3/startup-seed.json"
    args = [str(build / "stunts.exe"), f"--assets={assets}", f"--input-script={script}",
            f"--config={config}", f"--diagnostics-dir={directory / 'diagnostics'}",
            f"--trace={trace}", f"--sound-requests={sounds}", f"--test-startup-seed={startup}",
            "--seed=1", "--clock=manual", f"--run-ticks={max(10000, 12 * steps + 10000)}",
            f"--stop-after-sim-steps={steps}", "--simulation-boundaries",
            f"--audio={driver}", "--audio-output=none"]
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    with (directory / "run.log").open("w", encoding="utf-8") as log:
        subprocess.run(args, cwd=directory, env=env, stdout=log,
                       stderr=subprocess.STDOUT, timeout=timeout, check=True)
    states = []
    sink = None
    for row in rows(trace):
        if row.get("event_type") == "state_snapshot":
            states.append(bytes.fromhex(row["bytes_hex"]))
        elif row.get("event_type") == "audio_sink":
            sink = row
    events = Counter()
    driver_entries = Counter()
    for row in rows(sounds):
        if row["kind"] != "header":
            events[row["kind"]] += 1
        if row["kind"] == "driver":
            driver_entries[row["entry"]] += 1
    if len(states) != steps or any(len(state) != 0x460 for state in states):
        raise ValueError(f"{driver}: expected {steps} complete GAMESTATE records, got {len(states)}")
    if sink is None or sink["consumed_frames"] != 0:
        raise ValueError(f"{driver}: expected zero consumed device frames")
    if driver == "none" and driver_entries.keys() - {0x06, 0x18}:
        raise ValueError(f"disabled driver received substantive requests: {driver_entries}")
    if driver != "none" and not driver_entries[0x09]:
        raise ValueError(f"{driver}: the test did not reach note playback")
    return states, {"steps": len(states), "state_sha256": hashlib.sha256(b"".join(states)).hexdigest(),
                    "sound_rows": dict(events), "driver_note_starts": driver_entries[0x09],
                    "consumed_device_frames": sink["consumed_frames"]}


def first_difference(left, right):
    for index, (a, b) in enumerate(zip(left, right)):
        if a != b:
            offset = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
            return {"step_ordinal": index, "byte_offset": offset,
                    "baseline": a[offset], "actual": b[offset]}
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, default=BUILD)
    parser.add_argument("--replay", type=Path, default=ROOT / "assets/DEFAULT.RPL")
    parser.add_argument("--out", type=Path, required=True, help="new directory for native traces")
    parser.add_argument("--prefix", type=int, help="write a complete replay ending at this source frame")
    parser.add_argument("--timeout", type=float, default=240, help="per-run wall timeout in seconds")
    args = parser.parse_args()
    info = metadata(args.replay)
    frame_count = info["frames"] if args.prefix is None else args.prefix
    if not 1 <= frame_count <= info["frames"] or args.timeout <= 0:
        parser.error("prefix must be within the replay extent and timeout must be positive")
    source = args.replay.read_bytes()
    replay_data = source[:24] + frame_count.to_bytes(2, "little") + source[26:1828 + frame_count]
    steps = 2 * frame_count  # fast-forward on load, then playback from the start
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    baseline = None
    report = {"source_replay": info, "tested_frames": frame_count, "output": "none",
              "tested_replay_sha256": hashlib.sha256(replay_data).hexdigest(), "comparisons": {}}
    for driver in ("ad15", "pc15", "none"):
        states, summary = run(driver, args.build.resolve(), output / driver, replay_data, steps, args.timeout)
        if baseline is None:
            baseline = states
        summary["first_difference"] = first_difference(baseline, states)
        report["comparisons"][driver] = summary
    result = json.dumps(report, indent=2)
    (output / "comparison.json").write_text(result + "\n", encoding="utf-8")
    print(result)
    return int(any(row["first_difference"] for row in report["comparisons"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
