"""Run replay-fed, bounded whole-game experiments and keep their evidence."""

from __future__ import annotations

import argparse
import fnmatch
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from pathlib import Path

from tools.porting.replay_corpus import replay_script, rows

from .fixtures import import_replay, replay_bytes, sha256, track_bytes
from .metrics import UNITS, metrics
from .schema import read_suite
from .suite import local_cars, make_suite
from .trajectory import field_layout, snapshots, trajectory, write_trajectory

ROOT = Path(__file__).resolve().parents[3]
SCRATCH = ROOT / "build/workers/nr-experiments"
DEFAULT_PORT = SCRATCH / "sdl3/stunts.exe"
DEFAULT_ASSETS = ROOT / "assets"
SEED = ROOT / "tests/fixtures/sdl3/startup-seed.json"


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def compress_trace(path):
    with path.open("rb") as source, gzip.open(path.with_suffix(".jsonl.gz"), "wb") as target:
        shutil.copyfileobj(source, target)
    path.unlink()


def verify_original_capture(observer, joined, script, replay):
    receipt = json.loads((joined / "receipt.json").read_text())
    lock = json.loads((ROOT / "layout/oracle.lock.json").read_text(encoding="utf-8"))
    identities = {
        "dosbox_sha256": sha256(observer),
        "replay_sha256": sha256(replay),
        "script_sha256": sha256(script),
        "oracle_lock_sha256": sha256(ROOT / "layout/oracle.lock.json"),
        "executable_sha256": lock["unpacked"]["sha256"],
        "capture_sha256": sha256(joined / "original.jsonl"),
    }
    if receipt["returncode"] or any(receipt[key] != value for key, value in identities.items()):
        raise RuntimeError(f"unsealed or unsuccessful original execution: {joined}")
    last = None
    for last in rows(joined / "original.jsonl"):
        pass
    if not last or last.get("kind") != "end" or last.get("terminal") != "frame-limit":
        raise RuntimeError(f"original did not reach its step limit: {joined}")
    return receipt


def run_original(observer, out, script, replay, count, timeout):
    from tools.porting.original_tick_oracle import capture

    capture(argparse.Namespace(
        output=out, script=script, dosbox=observer, ticks=10000, audio="ad15",
        cycles=30000, timeout=timeout, frames=0, steps=count, boundaries=True,
        graphics=False, replay=replay, no_rasters=True, simulation_boundaries=True))
    return verify_original_capture(observer, out, script, replay)


def run_native(exe, assets, out, script, replay, case, timeout):
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    trace = out / "trace.jsonl"
    config = out / "config.json"
    dump(config, dict(manual_word_check=True, renderer="faithful", frame_rate=20,
                      detail_level=0, drawing_path="dirty_rects"))
    with tempfile.TemporaryDirectory(prefix="assets-", dir=out) as isolated:
        isolated = Path(isolated)
        for source in assets.iterdir():
            if source.is_file() and source.suffix.upper() in {
                ".DRV", ".VCE", ".PVS", ".PES", ".P3S", ".PRE", ".RES",
                ".FNT", ".KMS", ".TRK", ".SFX", ".HIG", ".PLB"
            }:
                shutil.copyfile(source, isolated / source.name)
        shutil.copyfile(replay, isolated / "CORPUS.RPL")
        command = [
            str(exe), f"--assets={isolated}", f"--config={config}",
            f"--diagnostics-dir={out / 'diagnostics'}", f"--trace={trace}",
            f"--input-script={script}", f"--test-startup-seed={SEED}",
            "--seed=1", "--clock=manual", "--run-ticks=10000",
            f"--stop-after-sim-steps={case['steps']}", "--audio=ad15",
            "--audio-output=none", "--hidden",
        ]
        with (out / "run.log").open("w") as log:
            completed = subprocess.run(command, cwd=out, env=env, stdout=log,
                                       stderr=subprocess.STDOUT, timeout=timeout)
    if completed.returncode:
        raise RuntimeError(f"native port exited {completed.returncode}: {out / 'run.log'}")
    terminal = None
    for row in rows(trace):
        if row.get("event_type") == "host_stop":
            terminal = row.get("reason")
    if terminal != "requested simulation-step capture boundary reached":
        raise RuntimeError(f"native missed simulation-step stop ({terminal}): {out}")
    return trace


def compare_states(native, original):
    first_step = None
    differing_steps = 0
    count = 0
    for count, (left, right) in enumerate(zip_longest(native, original), 1):
        if left is None or right is None:
            raise ValueError("state comparison requires equal complete windows")
        if left != right:
            differing_steps += 1
            if first_step is None:
                first_step = count
    return dict(compared_steps=count, differing_steps=differing_steps,
                first_difference_step=first_step)


def run_case(case, track, *, exe, assets, out, timeout=90, observer=None):
    out = out.resolve()
    if observer and assets.resolve() != DEFAULT_ASSETS.resolve():
        raise ValueError("the sealed original observer and the port must use repository assets")
    out.mkdir(parents=True)
    layout = field_layout(ROOT)
    required_cars = [case["car"]] + ([case["opponent"]["car"]] if case.get("opponent") else [])
    installed = local_cars(assets)
    if set(required_cars) - set(installed):
        raise FileNotFoundError(f"missing car resources: {set(required_cars) - set(installed)}")
    data = track_bytes(track, assets)
    (out / "track.TRK").write_bytes(data)
    replay = out / "input.RPL"
    if "timeline_source" in case:
        payload, effective_case = import_replay(case, track, assets)
    else:
        payload, effective_case = replay_bytes(case, data), case
    replay.write_bytes(payload)
    script = out / "input.json"
    replay_script(script)
    dump(out / "experiment.json", case)
    trace = run_native(exe, assets, out, script, replay, case, timeout)
    native_states = list(snapshots(trace, expected_hz=case["step_hz"]))
    native = trajectory(effective_case, native_states, layout)
    native_hashes = dict(executable_sha256=sha256(exe), replay_sha256=sha256(replay),
                         track_sha256=sha256(out / "track.TRK"), script_sha256=sha256(script),
                         seed_fixture_sha256=sha256(SEED), trace_sha256=sha256(trace))
    write_trajectory(out / "native-trajectory.jsonl.gz", case, "sdl3", native, native_hashes)
    result = dict(id=case["id"], native=metrics(case, native, track), provenance=native_hashes)
    compress_trace(trace)
    if observer:
        original_out = out / "original"
        try:
            receipt = run_original(observer, original_out, script, replay, case["steps"], timeout)
            original_states = list(snapshots(original_out / "original.jsonl", original=True))
            original = trajectory(effective_case, original_states, layout)
            write_trajectory(out / "original-trajectory.jsonl.gz", case, "dosbox-x",
                             original, receipt)
            original_metrics = metrics(case, original, track)
            compared = compare_states(native_states, original_states)
            compared["authority"] = "locked-original-dosbox-x"
            compared["equal_observed_metrics"] = [
                name for name, value in original_metrics.items()
                if value is not None and value != [] and value == result["native"].get(name)]
            result.update(original=original_metrics, differential=compared)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            result["original_error"] = str(exc)
    dump(out / "result.json", result)
    return result


def selection(patterns, name):
    return not patterns or any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns)


def run_suite(suite, cases, *, exe, assets, out, timeout, jobs, observer, dos_cases):
    out.mkdir(parents=True)
    dump(out / "definitions.json", suite)

    def perform(case):
        name = case["id"]
        try:
            result = run_case(case, suite["tracks"][case["track"]], exe=exe, assets=assets,
                              out=out / name, timeout=timeout,
                              observer=observer if name in dos_cases else None)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            result = dict(id=name, error=str(exc))
        status = result.get("error", result.get("original_error", "ok"))
        print(f"{name}: {status}", flush=True)
        return result

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(perform, cases))
    document = dict(schema="stunts-vehicle-results-v1", metrics=UNITS, results=results)
    dump(out / "results.json", document)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new directory under worker scratch")
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS)
    parser.add_argument("--exe", type=Path, default=DEFAULT_PORT)
    parser.add_argument("--definitions", type=Path, help="run existing expanded definitions")
    parser.add_argument("--case", action="append", default=[], help="case ID glob, repeatable")
    parser.add_argument("--dosbox", type=Path, help="sealed observer executable")
    parser.add_argument("--original", action="append", default=[], help="case ID glob to confirm")
    parser.add_argument("--timeout", type=float, default=90, help="seconds per engine and case")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--list", action="store_true", help="print selected IDs without running")
    args = parser.parse_args()
    assets, exe, out = args.assets.resolve(), args.exe.resolve(), args.out.resolve()
    if not out.is_relative_to(SCRATCH) or out == SCRATCH:
        parser.error("--out must be a new directory under build/workers/nr-experiments")
    if not 0 < args.timeout <= 900 or args.jobs < 1:
        parser.error("timeout must be in (0, 900] and jobs must be positive")
    cars = local_cars(assets)
    suite = read_suite(args.definitions) if args.definitions else make_suite(cars)
    cases = [case for case in suite["experiments"] if selection(args.case, case["id"])]
    if not cases:
        parser.error("no experiment selected")
    if args.list:
        print("\n".join(case["id"] for case in cases))
        return 0
    if out.exists():
        parser.error(f"output directory exists: {out}")
    if not exe.is_file():
        parser.error(f"port executable unavailable: {exe}")
    dos_cases = {case["id"] for case in cases
                 if args.original and selection(args.original, case["id"])}
    observer = args.dosbox.resolve() if args.dosbox else None
    if args.original and (not observer or not observer.is_file() or not dos_cases):
        parser.error("--original requires an existing --dosbox and a matching case ID")
    report = run_suite(suite, cases, exe=exe, assets=assets, out=out, timeout=args.timeout,
                       jobs=args.jobs, observer=observer, dos_cases=dos_cases)
    return int(any("error" in result or "original_error" in result for result in report))


if __name__ == "__main__":
    sys.exit(main())
