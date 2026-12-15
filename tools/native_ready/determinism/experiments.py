"""Reproduce the native-ready checkpoint omission experiments."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .harness import PREFIX, ROOT, compare, read_rows, run, value_at


def run_cases(executable, output, replay, assets):
    output.mkdir(parents=True, exist_ok=False)
    tape = replay.read_bytes()[PREFIX:]
    crash_input = output / "crash-inputs.json"
    crash_input.write_text(json.dumps(list(tape[:300]) + [1] * 350), encoding="ascii")
    throttle_input = output / "throttle-inputs.json"
    throttle_input.write_text(json.dumps([1] * 650), encoding="ascii")
    staging_input = output / "stage-inputs.json"
    staging_input.write_text(json.dumps([0] * 85), encoding="ascii")

    cases = {
        "crash": dict(steps=620, save_at=580, inputs=crash_input),
        "penalty": dict(steps=630, save_at=590, inputs=throttle_input),
        "stage-waiting": dict(steps=85, save_at=48, mode="stage", inputs=staging_input),
        "stage-moving": dict(steps=85, save_at=51, mode="stage", inputs=staging_input),
        "elapsed": dict(steps=10636, save_at=10620, elapsed=600),
    }
    out = {}
    for case, settings in cases.items():
        folder = output / case
        folder.mkdir()
        reference = folder / "reference"
        run(executable, replay, reference, assets=assets, **settings)
        trace = reference / "steps.jsonl"
        settings = dict(settings)
        cut = settings.pop("save_at")
        settings.pop("elapsed", None)  # Simulate fresh initialization after compaction.
        fields = ("playerstate.car_crashBmpFlag", "game_penalty", "game_total_finish",
                  "playerstate.car_posWorld1.lx", "playerstate.car_posWorld1.ly",
                  "playerstate.car_posWorld1.lz")
        rows = list(read_rows(trace))
        summary = {
            "cut_after_step": cut,
            "at_cut": {name: value_at(rows[cut - 1], name, "state") for name in fields},
            "kevin_live": rows[cut - 1]["kevin"],
            "kevin_in_core": bytes.fromhex(rows[cut - 1]["core"])[0x3ee:0x3f4].hex(),
            "race_at_cut": rows[cut - 1]["race"],
            "after_cut": {name: value_at(rows[-1], name, "state") for name in fields},
        }
        restores = ("core", "checkpoint", "rng", "race")
        if case.startswith("stage"):
            restores += ("phase", "angle")
        for restore in restores:
            candidate = folder / restore
            run(executable, replay, candidate, assets=assets, load=reference / "snapshot.bin",
                restore=restore, **settings)
            summary[restore] = {
                profile: compare(trace, candidate / "steps.jsonl", profile=profile, start=cut + 1)
                for profile in ("gameplay", "continuation", "state", "raw")
            }
        out[case] = summary
    (output / "closure.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path, default=ROOT / "build/sdl3/stunts.exe")
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    args = parser.parse_args()
    run_cases(args.exe, args.output, args.assets / "DEFAULT.RPL", args.assets)
