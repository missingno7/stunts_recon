"""Versioned, engine-independent experiment inputs."""

from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA = "stunts-vehicle-experiments-v1"
CONTROLS = ("throttle", "brake", "steer_left", "steer_right", "shift_up", "shift_down")
TRANSMISSIONS = ("manual", "automatic")
ASSET_ID = re.compile(r"[A-Z0-9]{4}\Z")
NAME = re.compile(r"[a-z0-9][a-z0-9_-]*\Z")
MEASUREMENTS = ("straight", "steering", "jump", "loop", "wall", "opponent", "powergear")


def read_suite(path):
    suite = json.loads(Path(path).read_text(encoding="utf-8"))
    if "definitions" in suite:
        suite = suite["definitions"]
    suite = expand_packed(suite)
    validate(suite)
    return suite


def expand_packed(suite):
    if "programs" not in suite:
        return suite
    programs, cases = suite["programs"], []
    for case in suite["experiments"]:
        if "timeline_source" in case:
            cases.append(case)
            continue
        reference = case["timeline_program"]
        if type(reference) is not int or not 0 <= reference < len(programs):
            raise ValueError(f"{case['id']}: invalid timeline program reference")
        cases.append({**{k: v for k, v in case.items() if k != "timeline_program"},
                      "timeline": programs[reference]})
    return {**{k: v for k, v in suite.items() if k != "programs"}, "experiments": cases}


def expand_phases(phases, hz):
    """Expand human-authored millisecond intervals into exact step offsets."""
    timeline = []
    step = 0
    for label, duration_ms, controls in phases:
        scaled = duration_ms * hz
        if scaled <= 0 or scaled % 1000:
            raise ValueError(f"{label}: duration is not a whole number of steps at {hz} Hz")
        timeline.append({"step": step, "phase": label, "controls": controls})
        step += scaled // 1000
    return timeline, step


def make_case(name, car, track, transmission, hz, phases, measures, **settings):
    timeline, steps = expand_phases(phases, hz)
    return dict(id=name, car=car, track=track, start="starting_grid",
                transmission=transmission, step_hz=hz, steps=steps,
                timeline=timeline, measures=measures, **settings)


def validate(suite):
    if suite.get("schema") != SCHEMA or not isinstance(suite.get("tracks"), dict):
        raise ValueError("unrecognized experiment schema or missing tracks")
    seen = set()
    for case in suite["experiments"]:
        name = case["id"]
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in seen:
            raise ValueError(f"invalid or duplicate experiment id: {name!r}")
        seen.add(name)
        if not ASSET_ID.fullmatch(case["car"]) or case["transmission"] not in TRANSMISSIONS:
            raise ValueError(f"{name}: invalid car or transmission")
        if case["start"] != "starting_grid" or case["track"] not in suite["tracks"]:
            raise ValueError(f"{name}: invalid track or start")
        hz, steps = case["step_hz"], case["steps"]
        if type(hz) is not int or hz < 1 or type(steps) is not int or steps < 1:
            raise ValueError(f"{name}: invalid step rate or count")
        if not case["measures"] or set(case["measures"]) - set(MEASUREMENTS):
            raise ValueError(f"{name}: unknown measurement")
        if case.get("opponent"):
            opponent = case["opponent"]
            if (not ASSET_ID.fullmatch(opponent["car"])
                    or opponent["transmission"] not in TRANSMISSIONS
                    or type(opponent["personality"]) is not int
                    or not 1 <= opponent["personality"] <= 6):
                raise ValueError(f"{name}: invalid opponent")
        if "timeline_source" in case:
            source = case["timeline_source"]
            if ("timeline" in case or source.get("kind") != "stunts_1_1_digital_replay"
                    or source.get("first_input_step") != 0
                    or not re.fullmatch(r"[0-9a-f]{64}", source.get("sha256", ""))):
                raise ValueError(f"{name}: invalid external replay control source")
            continue
        timeline = case["timeline"]
        if not timeline or timeline[0]["step"] != 0:
            raise ValueError(f"{name}: timeline must begin at step 0")
        previous = -1
        for anchor in timeline:
            step, controls = anchor["step"], anchor["controls"]
            if type(step) is not int or not previous < step < steps:
                raise ValueError(f"{name}: unordered or out-of-range control step")
            if not isinstance(anchor["phase"], str) or not NAME.fullmatch(anchor["phase"]):
                raise ValueError(f"{name}: invalid phase name")
            if (not isinstance(controls, list) or set(controls) - set(CONTROLS)
                    or len(controls) != len(set(controls))):
                raise ValueError(f"{name}: invalid or repeated control")
            for pair in (("throttle", "brake"), ("steer_left", "steer_right"),
                         ("shift_up", "shift_down")):
                if set(pair) <= set(controls):
                    raise ValueError(f"{name}: conflicting controls {pair}")
            previous = step


def input_steps(case):
    """Yield the complete control snapshot and phase applied at each advance."""
    timeline = case["timeline"]
    stops = [anchor["step"] for anchor in timeline[1:]] + [case["steps"]]
    for anchor, stop in zip(timeline, stops):
        for _ in range(anchor["step"], stop):
            yield anchor["phase"], anchor["controls"]
