"""Pack measured summaries without copying traces, fixture bytes or assets."""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from .metrics import UNITS, metrics
from .runner import ROOT, SCRATCH
from .schema import SCHEMA, expand_packed, validate

SUMMARY_SCHEMA = "stunts-vehicle-lab-v1"


def normalized_summary(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {key: normalized_summary(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalized_summary(item) for item in value]
    return value


def load_measurements(path, case, track):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        metadata = json.loads(next(stream))
        samples = list(map(json.loads, stream))
    if metadata["case"] != case or [s["step"] for s in samples] != list(range(1, case["steps"] + 1)):
        raise ValueError(f"{path}: stale or incomplete trajectory")
    return metrics(case, samples, track), metadata["provenance"]


def pack_runs(paths):
    tracks, experiments, results, engines = {}, [], [], {}
    for folder in paths:
        suite = json.loads((folder / "definitions.json").read_text(encoding="utf-8"))
        validate(suite)
        lookup = {case["id"]: case for case in suite["experiments"]}
        report = json.loads((folder / "results.json").read_text(encoding="utf-8"))
        for raw in report["results"]:
            name = raw["id"]
            case = lookup[name]
            track = suite["tracks"][case["track"]]
            if case["track"] in tracks and track != tracks[case["track"]]:
                raise ValueError(f"inconsistent track definition: {case['track']}")
            tracks[case["track"]] = track
            experiments.append(case)
            result = dict(id=name)
            folder_case = folder / name
            if "error" in raw:
                result["status"] = "run_failed"
                result["error"] = raw["error"].replace(str(ROOT), "<repo>")
            else:
                native, host = load_measurements(folder_case / "native-trajectory.jsonl.gz", case, track)
                result["status"] = "measured"
                result["native"] = native
                result["track_sha256"] = host["track_sha256"]
                engines.setdefault(host["executable_sha256"], dict(engine="sdl3",
                                   script_sha256=host["script_sha256"],
                                   seed_fixture_sha256=host["seed_fixture_sha256"]))
                result["engine_sha256"] = host["executable_sha256"]
                if "differential" in raw:
                    original, binary = load_measurements(
                        folder_case / "original-trajectory.jsonl.gz", case, track)
                    result["original"] = original
                    result["differential"] = raw["differential"].copy()
                    result["differential"]["equal_observed_metrics"] = [
                        key for key, value in original.items()
                        if value is not None and value != [] and value == native.get(key)]
                    result["original_receipt"] = {key: binary[key] for key in (
                        "oracle_lock_sha256", "executable_sha256", "dosbox_sha256", "script_sha256",
                        "replay_sha256", "capture_sha256",
                    )}
                if "original_error" in raw:
                    result["original_error"] = raw["original_error"].replace(str(ROOT), "<repo>")
            results.append(normalized_summary(result))

    validate(dict(schema=SCHEMA, tracks=tracks, experiments=experiments))
    programs = []
    program_ids = {}
    packed_cases = []
    for case in experiments:
        if "timeline_source" in case:
            packed_cases.append(case)
            continue
        timeline = case["timeline"]
        key = json.dumps(timeline, sort_keys=True)
        if key not in program_ids:
            program_ids[key] = len(programs)
            programs.append(timeline)
        packed_cases.append({**{k: v for k, v in case.items() if k != "timeline"},
                             "timeline_program": program_ids[key]})
    definitions = dict(schema=SCHEMA, tracks=tracks, programs=programs, experiments=packed_cases)
    validate(expand_packed(definitions))
    # Common file identity is represented once in the published file.
    engine_ids = list(engines)
    track_ids = sorted({result["track_sha256"] for result in results if "track_sha256" in result})
    for result in results:
        if result["status"] == "measured":
            result["engine"] = engine_ids.index(result.pop("engine_sha256"))
            result["track_image"] = track_ids.index(result.pop("track_sha256"))
    return dict(schema=SUMMARY_SCHEMA, definitions=definitions, units=UNITS,
                engines=[dict(executable_sha256=key, **engines[key]) for key in engine_ids],
                track_images=track_ids, results=results)


def write_summary(path, doc):
    """One result or definition per line, with no huge pretty-printed arrays."""
    def short(value):
        return json.dumps(value, separators=(",", ":"), allow_nan=False)

    def array(rows, indent):
        return "[\n" + ",\n".join(" " * indent + short(row) for row in rows) + "\n" + " " * (indent - 2) + "]"

    definitions = doc["definitions"]
    lines = ["{", f'  "schema": {short(doc["schema"])},', '  "definitions": {',
             f'    "schema": {short(definitions["schema"])},',
             f'    "tracks": {short(definitions["tracks"])},',
             f'    "programs": {array(definitions["programs"], 6)},',
             f'    "experiments": {array(definitions["experiments"], 6)}',
             "  },"]
    for key in ("units", "engines", "track_images"):
        lines.append(f'  "{key}": {short(doc[key])},')
    lines.extend([f'  "results": {array(doc["results"], 4)}', "}"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, action="append", required=True, help="completed run directory")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    published = ROOT / "docs/native-ready/data/physics-experiments.json"
    if output != published and not output.is_relative_to(SCRATCH):
        parser.error("--out must be the owned data deliverable or under the worker scratch directory")
    write_summary(output, pack_runs(args.run))


if __name__ == "__main__":
    main()
