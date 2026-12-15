"""Presentation-only sampler for fixed-step endpoints and explicit cut events."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def lerp(a, b, weight):
    return tuple(x + (y - x) * weight for x, y in zip(a, b, strict=True))


def turn_lerp(a, b, weight):
    delta = (b - a + 512) % 1024 - 512
    if delta == -512:
        return b % 1024
    return (a + weight * delta) % 1024


def quaternion_slerp(a, b, weight):
    dot = sum(x*y for x, y in zip(a, b, strict=True))
    if dot < 0:
        b, dot = tuple(-y for y in b), -dot
    if dot > .9995:
        value = lerp(a, b, weight)
        norm = math.sqrt(sum(x*x for x in value))
        return tuple(x / norm for x in value)
    theta = math.acos(dot)
    scale = math.sin(theta)
    return tuple((math.sin((1-weight)*theta)*x + math.sin(weight*theta)*y) / scale
                 for x, y in zip(a, b, strict=True))


def sample(previous, current, sample_ms):
    """Sample caller-selected time. A cut immediately selects the new endpoint."""
    cut = (previous is None or previous["epoch"] != current["epoch"]
           or previous["tick"] + 1 != current["tick"]
           or previous["time_ms"] >= current["time_ms"])
    if cut:
        previous = current
        weight = 1.0
    else:
        weight = min(1.0, max(0.0, (sample_ms - previous["time_ms"])
                              / (current["time_ms"] - previous["time_ms"])))
    camera = current["camera"]
    old_camera = previous["camera"]
    camera_keys = ("mode", "target_id", "target_generation", "sample_id", "camera_epoch")
    camera_cut = cut or any(camera[key] != old_camera[key] for key in camera_keys)
    camera_weight = 1.0 if camera_cut else weight
    camera_eye = lerp(old_camera["eye"], camera["eye"], camera_weight)
    camera_heading = turn_lerp(old_camera["heading"], camera["heading"], camera_weight)
    prior = {entity["id"]: entity for entity in previous["entities"]}
    entities = {}
    for entity in current["entities"]:
        old = prior.get(entity["id"])
        entity_cut = (cut or old is None or any(entity[key] != old[key] for key in
                                               ("generation", "parent", "mesh", "continuity_epoch")))
        if entity_cut:
            old = entity
        entity_weight = 1.0 if entity_cut else weight
        entities[entity["id"]] = dict(generation=entity["generation"],
                                      position=lerp(old["position"], entity["position"], entity_weight),
                                      orientation=quaternion_slerp(old["orientation"], entity["orientation"],
                                                                   entity_weight),
                                      paint=entity["paint"] if entity_weight == 1 else old["paint"],
                                      cut=entity_cut)
    return dict(alpha=weight, timeline_cut=cut, camera_cut=camera_cut, camera_eye=camera_eye,
                camera_heading=camera_heading, entities=entities)


def golden_observations(golden):
    snapshots = golden["snapshots"]
    result = []
    for refresh in golden["refreshes"]:
        older, newer = refresh["pair"]
        pose = sample(None if older is None else snapshots[older], snapshots[newer], refresh["sample_ms"])
        car = pose["entities"]["car:player"]
        debris = pose["entities"].get("debris:0")
        result.append(dict(refresh_ms=refresh["refresh_ms"], alpha=pose["alpha"],
                           timeline_cut=pose["timeline_cut"], camera_cut=pose["camera_cut"],
                           eye_x=pose["camera_eye"][0], heading=pose["camera_heading"],
                           car_x=car["position"][0], car_paint=car["paint"],
                           debris=None if debris is None else
                           [debris["generation"], debris["position"][0], debris["cut"]]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("golden", type=Path)
    args = parser.parse_args()
    golden = json.loads(args.golden.read_text(encoding="utf-8"))
    observed = golden_observations(golden)
    if observed != golden["expected"]:
        raise SystemExit(json.dumps(observed, indent=2))
    print(f"{len(observed)} presentation refreshes match the hand-authored oracle")


if __name__ == "__main__":
    main()
