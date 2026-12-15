"""Bounded replay corpus batches with one retry for DOSBox safety exits."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import shutil
import subprocess

from tools.native_ready.coverage import sweep
from tools.porting import replay_corpus as replay


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def original_timed_out(location: Path) -> bool:
    """Recognize host timeout and DOSBox-X's internal acceptance-script exit."""
    original = location / "original"
    receipt = original / "receipt.json"
    safety_log = original / "acceptance.log"
    host_timeout = receipt.exists() and load(receipt).get("returncode") == -1
    internal_exit = safety_log.exists() and any(
        line.rstrip().endswith(" exit")
        for line in safety_log.read_text(encoding="utf-8", errors="replace").splitlines()
    )
    return bool(host_timeout or internal_exit)


def retry_timeout(timeout: float) -> float:
    """Double a bounded timeout once, never exceeding the runner's 900s cap."""
    if not 0 < timeout <= 900:
        raise ValueError("timeout must be in (0, 900]")
    return min(900.0, max(360.0, timeout * 2))


def run_batch(paths: list[Path], out: Path, dosbox: Path, port: Path,
              timeout: float, jobs: int = 1) -> list[dict]:
    sweep.validate_choices(paths)
    out.mkdir(parents=True, exist_ok=False)

    def run(path: Path) -> dict:
        case = out / path.stem
        first = case / "first"
        try:
            summary = sweep.run_one(path, first, dosbox, port, timeout)
            timed_out = original_timed_out(first)
        except Exception as exc:
            summary = {"error": f"{type(exc).__name__}: {exc}"}
            timed_out = isinstance(exc, subprocess.TimeoutExpired) or original_timed_out(first)
        attempts = [dict(directory="first", timeout=timeout, timed_out=timed_out,
                         summary=summary)]
        if timed_out:
            again_timeout = retry_timeout(timeout)
            second = case / "retry"
            try:
                retried = sweep.run_one(path, second, dosbox, port, again_timeout)
                again_timed_out = original_timed_out(second)
            except Exception as exc:
                retried = {"error": f"{type(exc).__name__}: {exc}"}
                again_timed_out = isinstance(exc, subprocess.TimeoutExpired) or original_timed_out(second)
            attempts.append(dict(directory="retry", timeout=again_timeout,
                                 timed_out=again_timed_out, summary=retried))
        record = dict(name=path.name, attempts=attempts)
        dump(case / "attempt.json", record)
        return record

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(run, paths))
    dump(out / "summary.json", results)
    return results


def recover_native(source: Path, out: Path, port: Path, timeout: float) -> dict:
    """Reuse a complete sealed original capture and rerun only the native side."""
    reference = source / "original" / "reference.json.gz"
    if not reference.is_file():
        raise FileNotFoundError(f"missing sealed original reference: {reference}")
    with gzip.open(reference, "rt", encoding="utf-8") as stream:
        seal = json.load(stream)
    if not seal.get("complete"):
        raise ValueError("cannot recover against an incomplete original capture")
    source_replay = Path(seal["replay"]["name"])
    candidates = [replay.ROOT / "build/replays/zak" / source_replay,
                  replay.ROOT / "assets" / source_replay]
    replay_path = next((path.resolve() for path in candidates if path.is_file()), None)
    if replay_path is None or replay.sha(replay_path) != seal["replay"]["sha256"]:
        raise ValueError("matching local replay is unavailable")
    out.mkdir(parents=True, exist_ok=False)
    shutil.copytree(source / "original", out / "original")
    shutil.copyfile(source / "input.json", out / "input.json")
    result = sweep.run_one(replay_path, out, Path("unused-dosbox"), port, timeout)
    dump(out / "recovery.json", dict(source=str(source), summary=result))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    batch = sub.add_parser("run")
    batch.add_argument("replays", nargs="+", type=Path)
    batch.add_argument("--out", required=True, type=Path)
    batch.add_argument("--dosbox", required=True, type=Path)
    batch.add_argument("--port-exe", required=True, type=Path)
    batch.add_argument("--timeout", type=float, default=180)
    batch.add_argument("--jobs", type=int, choices=range(1, 4), default=1)
    recover = sub.add_parser("recover")
    recover.add_argument("source", type=Path)
    recover.add_argument("--out", required=True, type=Path)
    recover.add_argument("--port-exe", required=True, type=Path)
    recover.add_argument("--timeout", type=float, default=360)
    args = parser.parse_args()
    if not 0 < args.timeout <= 900:
        parser.error("--timeout must be in (0, 900]")
    if args.action == "run":
        results = run_batch([path.resolve() for path in args.replays], args.out.resolve(),
                            args.dosbox.resolve(), args.port_exe.resolve(), args.timeout, args.jobs)
        return int(any(attempt["summary"].get("error") or
                       not attempt["summary"].get("state_agrees", True) or
                       not attempt["summary"].get("sound_agrees", True)
                       for row in results for attempt in row["attempts"]))
    result = recover_native(args.source.resolve(), args.out.resolve(), args.port_exe.resolve(), args.timeout)
    return int(not result.get("state_agrees") or not result.get("sound_agrees"))


if __name__ == "__main__":
    raise SystemExit(main())
