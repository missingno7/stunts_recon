"""Capture locked DEFAULT camera clearance, listener and next-step commits."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

from tools.native_ready.render.machine_capture import Capture
from tools.porting.diffharness.oracle import DEFAULT_ASSETS


CASES = {
    "bank": dict(mode=1, eye=(3584, 4, 25088), target=(3584, 30, 25350), angles=(0, 0, 0)),
    "ramp": dict(mode=1, eye=(17920, 4, 19968), target=(17920, 30, 20250), angles=(0, 0, 0)),
    "vertical-forward": dict(mode=2, eye=(0, 0, 0), target=(7680, 300, 5990), angles=(0, 256, 0)),
}


def configured(assets, case):
    capture = Capture(assets)
    capture.compile_track((assets / "DEFAULT.TRK").read_bytes())
    capture.load_race_shapes()
    capture.initialize_physics()
    capture.put("renderlevel", "B", 4)
    capture.install_sprite()
    capture.put("cammd", "B", case["mode"])
    capture.put("campitch", "h", 80)
    capture.put("camheading", "h", 464)
    capture.put("camlen", "h", 210)
    capture.put("core", "3h", *case["eye"], at=0x120)
    capture.put("core", "3h", *(value - 5 for value in case["eye"]), at=0x12C)
    capture.set_car(tuple(v * 64 for v in case["target"]), case["angles"])
    capture.put("core", "3i", *(v * 64 for v in (case["target"][0], case["target"][1],
                                                    case["target"][2] - 12)), at=0x152 + 12)
    capture.put("core", "H", 19, at=0x140)
    capture.put("core", "B", 1, at=0x3F5)
    capture.put("gm_playmode", "h", 2)
    capture.put("inrepflg", "B", 1)
    capture.put("replay_state_cache", "B", 1)
    off, segment = capture.get("g_tdreplay16buf", "HH")
    capture.uc.mem_write((segment << 4) + off + 19, bytes((5,)))
    return capture


def observed_listener(capture):
    capture.put("inrepflg", "B", 0)
    capture.put("replay_state_cache", "B", 0)
    capture.put("sndposrecord", "B", 0)
    capture.call("myupdatesfx")
    offsets = capture.get("audio_frmarr", "6h", at=6)
    now = capture.get("core", "3i", 0x152)
    past = capture.get("core", "3i", 0x152 + 12)
    return dict(previous=tuple((p >> 6) + v for p, v in zip(past, offsets[:3])),
                current=tuple((p >> 6) + v for p, v in zip(now, offsets[3:])),
                record_player_offsets=offsets)


def plane(capture, id_):
    off, segment = capture.get("g_planlist", "HH")
    values = struct.unpack("<17h", capture.read_far((off + 34 * id_, segment), 34))
    return dict(id=id_, angles_yz_xy=values[:2], origin=values[2:5],
                normal=values[5:8], rotation_q14=values[8:])


def physics_commit(capture):
    core = capture.machine.read_ds(capture.near("core"), 1120)
    return dict(frame=capture.get("core", "H", 0x140)[0],
                position_q6=capture.get("core", "3i", 0x152),
                rotation_xyz=capture.get("core", "3h", 0x152 + 24),
                steering=capture.get("core", "h", 0x152 + 32)[0],
                suspension=capture.get("core", "4h", 0x152 + 84),
                chase=capture.get("core", "3h", 0x120),
                trackside_sample=capture.get("core", "B", 0x3F7)[0],
                raw_gamestate_sha256=hashlib.sha256(core).hexdigest())


def experiment(assets=DEFAULT_ASSETS):
    result = {}
    for label, inputs in CASES.items():
        observations = {}
        camera = None
        for draws in (0, 1, 3):
            capture = configured(assets, inputs)
            for _ in range(draws):
                observed, _ = capture.render(complete=True)
                if camera is None:
                    camera = dict(observed, plane=plane(capture, observed["plane_id"]))
                elif observed != {k: v for k, v in camera.items() if k != "plane"}:
                    raise AssertionError(f"camera changed under repeated world draw for {label}")
            capture.call("movesim")
            observations[str(draws)] = physics_commit(capture)
        if observations["0"] != observations["1"] or observations["0"] != observations["3"]:
            raise AssertionError(f"next simulation commit changes with world draw count for {label}")
        listener = observed_listener(configured(assets, inputs))
        result[label] = dict(inputs=inputs, camera=camera, listener=listener, next_commits=observations)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = experiment(args.assets)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    for label, row in result.items():
        camera = row["camera"]
        print(f"{label}: {camera['unclamped_eye']} -> {camera['eye']}, plane {camera['plane_id']}, "
              f"next frame {row['next_commits']['0']['frame']} matches after 0, 1 and 3 world draws")


if __name__ == "__main__":
    main()
