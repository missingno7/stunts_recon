"""Expand the reviewed experiment matrix into semantic step timelines."""

from __future__ import annotations

import json
from pathlib import Path

from .schema import ASSET_ID, SCHEMA, make_case, validate

PLAN = Path(__file__).with_name("plan.json")


def local_cars(assets):
    return sorted({path.stem[3:].upper() for path in assets.iterdir()
                   if path.is_file() and path.suffix.upper() == ".RES"
                   and path.stem.upper().startswith("CAR")
                   and ASSET_ID.fullmatch(path.stem[3:].upper())})


def track(surface="pavement", *, features=()):
    return dict(kind="rectangular_test_track", rectangle=[7, 1, 22, 28],
                start_cell=[7, 27], approach_surface=surface,
                features=[[7, row, element] for row, element in features])


def timeline(phases, transmission, shift_ms):
    if transmission != "manual":
        return phases
    elapsed = 0
    result = []
    for label, duration, controls in phases:
        end = elapsed + duration
        if "throttle" in controls:
            for ms in shift_ms:
                if elapsed <= ms and ms + 100 <= end:
                    if ms > elapsed:
                        result.append([label, ms - elapsed, controls])
                    result.append([label, 100, controls + ["shift_up"]])
                    elapsed = ms + 100
        if end > elapsed:
            result.append([label, end - elapsed, controls])
        elapsed = end
    return result


def make_suite(cars):
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    tracks = {name: track(name) for name in ("pavement", "dirt", "ice")}
    tracks["original_default"] = dict(kind="asset", filename="DEFAULT.TRK")
    for row in plan["ramp_rows"]:
        tracks[f"ramp-{row}"] = track(features=[
            [row, "ramp"], [row - 1, "gap"], [row - 2, "descending_ramp"]])
    for row in plan["loop_rows"]:
        tracks[f"loop-{row}"] = track(features=[
            [row, "loop"], [row + 1, "loop_extension"]])
    tracks["pipe"] = track(features=[
        [25, "pipe_entry"], *[[row, "pipe"] for row in range(12, 25)], [11, "pipe_exit"]])
    tracks["wall"] = track(features=[[row, "wall_slalom"] for row in range(3, 26)])
    experiments = []

    for car in cars:
        for hz in plan["step_hz"]:
            for transmission in plan["transmissions"]:
                for experiment in plan["scenarios"]:
                    if transmission not in experiment.get("transmissions", plan["transmissions"]):
                        continue
                    if car not in experiment.get("cars", cars):
                        continue
                    for track_id in experiment["tracks"]:
                        name = f"{experiment['name']}-{track_id}-{car.lower()}-{transmission}-{hz}"
                        phases = timeline(experiment["phases"], transmission,
                                          plan["manual_shifts_ms"].get(car, plan["default_shifts_ms"]))
                        settings = {key: experiment[key] for key in ("opponent", "parameters")
                                    if key in experiment}
                        experiments.append(make_case(name, car, track_id, transmission, hz,
                                                     phases, experiment["measures"], **settings))
    for case in plan.get("targeted_cases", []):
        if case["car"] in cars:
            experiments.append(make_case(case["id"], case["car"], case["track"], case["transmission"],
                                         case["step_hz"], case["phases"], case["measures"]))
    if "PMIN" in cars:
        tracks["original_replay_hell5"] = dict(kind="replay_asset", filename="DEFAULT.RPL")
        experiments.append(plan["recorded_loop"])
    suite = dict(schema=SCHEMA, tracks=tracks, experiments=experiments)
    validate(suite)
    return suite
