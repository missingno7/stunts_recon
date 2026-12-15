"""Compare a fixed-step DEFAULT scene with locked drawworld submissions."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from tools.native_ready.render.machine_capture import Capture
from tools.native_ready.render.scene_dump import build_world_scene, sine_table
from tools.porting.diffharness.oracle import DEFAULT_ASSETS
from tools.porting.format_reference import parse_track


def step_inputs(machine, anchors, tick, submissions, debris_generation, front_written):
    read = machine.get
    gate_tile = tuple(read(name, "b")[0] for name in ("idxtrk", "tagtrk"))
    car = 0x152
    finish = next((row for row in submissions if (row["mesh"] or "").startswith("STCOUN.P3S:car")), None)
    active = read("core", "B", 0x42A)[0]
    debris = [dict(slot=i, generation=debris_generation, origin=read("core", "B", 0x443 + i)[0],
                   shape=read("core", "B", 0x42B + i)[0],
                   offset_q6=tuple(read("core", "i", at + 4*i)[0] for at in (0, 0x60, 0xC0)),
                   angles=tuple(read("core", "h", at + 2*i)[0] for at in (0x2FE, 0x32E, 0x35E)))
              for i in range(24) if active and read("core", "h", 0x38E + 2*i)[0]]
    vehicle = dict(role="player", archive="STCOUN.P3S", generation=0,
                   position_q6=read("core", "3i", car), angles_xyz=read("core", "3h", car + 24),
                   steering=read("core", "h", car + 32)[0], suspension=read("core", "4h", car + 84),
                   front_steering_written=front_written,
                   paint=read("globalgamesettings", "B", 4)[0],
                   braking=bool(read("core", "B", car + 0xBC)[0]),
                   crash_phase=read("core", "B", car + 0xC9)[0], wheel_vertices=anchors)
    if finish:
        vehicle["submission_tile"] = finish["tile"]
    return dict(tick=tick, timeline_epoch=0, frame=read("core", "H", 0x140)[0],
                clock=read("g_clocks", "H")[0], input_mode=read("core", "B", 0x3F5)[0],
                detail=read("renderlevel", "B")[0], cars=[vehicle],
                low_lod_tiles=sorted({row["tile"] for row in submissions if row["tile_lod"]}),
                gate=dict(tile=gate_tile, phase=read("g_sgateopn", "h")[0],
                          yaw=read("st_hdg", "h")[0],
                          height=read("terheight", "h", 2 * read("g_hillf", "B")[0])[0]),
                signs=machine.signs(), debris=debris)


def compare(scene, submissions):
    def key(mesh, position, angles, paint):
        return mesh, tuple(position), tuple(a & 1023 for a in angles), paint

    world = {}
    for inst in scene["instances"]:
        if inst["kind"] != "wheel" and inst["selected"]:
            transform = inst["transform"]
            world.setdefault(key(inst["mesh"], transform["position"], transform["rotation_zxy"],
                                 inst["paint"]), []).append(inst)
    counts = Counter()
    for row in submissions:
        matches = world.get(key(row["mesh"], row["position"], row["angles"], row["paint"]), [])
        if not matches:
            raise AssertionError(f"missing scene instance for original submission {row}")
        candidate = matches.pop(0)
        counts[candidate["kind"]] += 1
        if candidate["kind"] == "gate":
            if tuple(v[0] for v in row["anchors"]) != tuple(candidate["arm_x"]):
                raise AssertionError("gate X vertices disagree")
            if any(v[2] != candidate["arm_z"] for v in row["anchors"]):
                raise AssertionError("gate Z vertices disagree")
        elif candidate["kind"] == "car" and candidate["lod"] == "high":
            wheels = [i for i in scene["instances"] if i["parent"] == candidate["id"] and i["kind"] == "wheel"]
            if row["anchors"] != [v for wheel in wheels for v in wheel["anchor_vertices"]]:
                raise AssertionError("settires anchor vertices disagree")
            counts["wheel"] += len(wheels)
    return dict(counts)


def experiment(assets=DEFAULT_ASSETS):
    capture = Capture(assets)
    raw = (assets / "DEFAULT.TRK").read_bytes()
    capture.compile_track(raw)
    anchors = capture.load_race_shapes()
    capture.initialize_physics()
    capture.put("renderlevel", "B", 1)
    capture.put("cammd", "B", 1)
    capture.put("globalgamesettings", "B", 2, at=4)
    capture.put("gm_playmode", "h", 1)
    capture.put("g_rpl_init", "B", 1)
    capture.put("inrepflg", "B", 1)
    capture.put("replay_state_cache", "B", 1)
    capture.put("g_sgateopn", "h", 120)
    capture.put("core", "H", 8, at=0x140)
    capture.put("core", "3h", 7680, 300, 4650, at=0x120)
    capture.set_car((7680 * 64 + 31, 100 * 64, 5632 * 64 - 17), (15, 12, -8), -173,
                    (130, -130, 63, -63))
    cases = {}

    def record(label, debris_generation=1, front_written=True):
        camera, submissions = capture.render()
        step = step_inputs(capture, anchors, len(cases), submissions, debris_generation, front_written)
        scene = build_world_scene(parse_track(raw), capture.catalog, sine_table(capture.image), step)
        cases[label] = dict(step=step, scene=scene, camera=camera,
                            submissions=submissions, compared=compare(scene, submissions))

    record("gate-before")
    capture.call("movesim")
    record("gate-after")
    capture.put("core", "B", 1, at=0x3F5)
    capture.call("finishgame", (1, 0))
    capture.call("move_explode")
    record("crash")

    sign = next(s for s in capture.signs() if s["index"] == 4)
    capture.put("core", "24h", *([0] * 24), at=0x38E)
    capture.set_car((7680 * 64, 580 * 64, 14600 * 64), steering=51)
    capture.put("core", "3h", 7680, 670, 13720, at=0x120)
    record("intact-sign")
    capture.put("core", "B", 1, at=0x3FA + sign["index"])
    capture.call("init_explode", (sign["index"] + 2, 0, 0))
    capture.call("move_explode")
    record("broken-sign", debris_generation=2)

    capture.set_car((7680 * 64, 580 * 64, 14600 * 64))
    record("steering-return", debris_generation=2)

    capture.set_car((23040 * 64, 100 * 64, 19300 * 64))
    capture.put("core", "3h", 23040, 240, 16100, at=0x120)
    record("pipe-low-lod", debris_generation=2)
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cases = experiment(args.assets)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8", newline="\n")
    by_label = {label: row["compared"] for label, row in cases.items()}
    print(json.dumps(by_label))


if __name__ == "__main__":
    main()
