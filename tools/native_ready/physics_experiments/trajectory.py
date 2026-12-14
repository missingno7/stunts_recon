"""Read all CARSTATE fields and normalize the experiment observations."""

from __future__ import annotations

import gzip
import json
import math
import re
from itertools import zip_longest

from tools.porting.replay_corpus import rows, state_fields

from .schema import input_steps

STATE_BYTES = 1120
CAR_BYTES = 208
POSITION_PER_TILE = 64 * 1024
VELOCITY_PER_MPH = 256
ANGLE_PER_TURN = 1024


def field_layout(root):
    """Reuse the reviewed offsets, and check type and extent independently."""
    header = (root / "include/car.h").read_text().split("struct CARSTATE {", 1)[1]
    declarations = header.split("};", 1)[0].split(";")
    types = {}
    for declaration in declarations:
        if not declaration.strip():
            continue
        match = re.fullmatch(
            r"\s*(struct VECTOR(?:LONG)?|(?:unsigned )?(?:short|char))\s+"
            r"(\w+)(?:\[(\d+)\])?\s*", declaration)
        if not match:
            raise ValueError(f"unrecognized CARSTATE field: {declaration!r}")
        kind, name, count = match.groups()
        types[name] = (kind.startswith("unsigned "), int(count or 1)
                       * (3 if kind.startswith("struct ") else 1))
    fields = state_fields()
    result = {}
    for role, start in (("playerstate", 338), ("opponentstate", 546)):
        leaves = []
        counts = dict.fromkeys(types, 0)
        end = start
        for field, offset, width in fields:
            if not field.startswith(role + "."):
                continue
            field = field[len(role) + 1:]
            base = re.split(r"[.\[]", field, maxsplit=1)[0]
            unsigned, _ = types[base]
            if offset != end:
                raise ValueError(f"non-contiguous {role} at {field}")
            end += width
            counts[base] += 1
            leaves.append((field, offset, width, not unsigned))
        if end - start != CAR_BYTES or counts != {k: v[1] for k, v in types.items()}:
            raise ValueError(f"incomplete {role} field map")
        result[role] = leaves
    result["game"] = [(name, offset, width, name in {"game_jumpCount", "game_pEndFrame", "game_oEndFrame"})
                      for name, offset, width in fields
                      if name in {"game_frame", "game_impactSpeed", "game_topSpeed",
                                  "game_jumpCount", "game_pEndFrame", "game_oEndFrame"}]
    return result


def decode(raw, layout):
    if len(raw) != STATE_BYTES:
        raise ValueError(f"expected {STATE_BYTES} GAMESTATE bytes, found {len(raw)}")
    return {role: {name: int.from_bytes(raw[offset:offset + width], "little", signed=signed)
                   for name, offset, width, signed in fields}
            for role, fields in layout.items()}


def snapshots(path, *, original=False, expected_hz=None):
    """Yield every state in capture order, requiring the native step metadata."""
    pending = None
    for row in rows(path):
        if original:
            if row.get("kind") == "state":
                yield bytes.fromhex(row["bytes_hex"])
            continue
        if row.get("event_type") == "simulation_step":
            if pending is not None:
                raise ValueError("simulation step without state")
            pending = row
        if row.get("event_type") == "state_snapshot":
            if (pending is None or pending["sim_step_id"] != row["sim_step_id"]
                    or row["state_type"] != "GAMESTATE"
                    or pending["runtime_mode"] != "replay"
                    or pending["rate_target_hz"] != expected_hz):
                raise ValueError("state does not belong to the requested replay step")
            raw = bytes.fromhex(row["bytes_hex"])
            if int.from_bytes(raw[320:322], "little") != pending["game_frame"]:
                raise ValueError("state frame differs from simulation step metadata")
            pending = None
            yield raw
    if pending is not None:
        raise ValueError("capture ended before last state")


def quantities(car):
    return dict(
        position_tiles=[car[f"car_posWorld1.{axis}"] / POSITION_PER_TILE for axis in "xyz"],
        speed_mph=car["car_speed2"] / VELOCITY_PER_MPH,
        engine_coupled_speed_mph=car["car_speed"] / VELOCITY_PER_MPH,
        heading_deg=(-car["car_rotate.x"] % ANGLE_PER_TURN) * 360 / ANGLE_PER_TURN,
        pitch_deg=signed_angle(car["car_rotate.y"]),
        roll_deg=signed_angle(car["car_rotate.z"]),
        steering_deg=car["car_steeringAngle"] * 360 / ANGLE_PER_TURN,
        effective_front_steering_deg=(car["car_40MfrontWhlAngle"] >> 2) * 360 / ANGLE_PER_TURN,
        wheel_surface_codes=[car[f"car_surfaceWhl[{index}]"] for index in range(4)],
        wheels_in_contact=sum(car[f"car_surfaceWhl[{index}]"] != 0 for index in range(4)),
        gear=car["car_current_gear"], shifting=bool(car["car_changing_gear"]),
        crashed=car["car_crashBmpFlag"] in (1, 2), contact=bool(car["car_contact_processed"]),
        wall_impact=bool(car["car_audio_flags"] & 0x10),
        grip_margin_raw=car["car_surfacegrip_sum"] - car["car_demandedGrip"],
        suspension_raw=[car[f"car_wheel_suspension_offset[{index}]"] for index in range(4)],
    )


def signed_angle(raw):
    return ((raw + 512) % 1024 - 512) * 360 / 1024


def trajectory(case, state_bytes, layout):
    previous = None
    distance = 0.0
    hz = case["step_hz"]
    result = []
    for step, (raw, control) in enumerate(zip_longest(state_bytes, input_steps(case)), 1):
        if raw is None or control is None:
            raise ValueError(f"{case['id']}: trace length differs from {case['steps']} steps")
        decoded = decode(raw, layout)
        if decoded["game"]["game_frame"] != step:
            raise ValueError(f"{case['id']}: expected game frame {step}, found "
                             f"{decoded['game']['game_frame']}")
        player = quantities(decoded["playerstate"])
        if player["gear"] < 1:
            raise ValueError(f"{case['id']}: unavailable player gear at step {step}")
        if decoded["playerstate"]["car_transmission"] != (case["transmission"] == "automatic"):
            raise ValueError(f"{case['id']}: replay transmission disagrees at step {step}")
        opponent = quantities(decoded["opponentstate"]) if case.get("opponent") else None
        if previous is not None:
            x, _, z = player["position_tiles"]
            old_x, _, old_z = previous["position_tiles"]
            distance += math.hypot(x - old_x, z - old_z)
            player["longitudinal_acceleration_mph_per_s"] = (
                player["speed_mph"] - previous["speed_mph"]) * hz
            player["vertical_speed_tiles_per_s"] = (
                player["position_tiles"][1] - previous["position_tiles"][1]) * hz
            player["yaw_rate_deg_per_s"] = (
                (player["heading_deg"] - previous["heading_deg"] + 180) % 360 - 180) * hz
        else:
            player.update(longitudinal_acceleration_mph_per_s=None,
                          vertical_speed_tiles_per_s=None, yaw_rate_deg_per_s=None)
        player["planar_path_tiles"] = distance
        previous = player
        phase, controls = control
        result.append(dict(step=step, time_s=step / hz, phase=phase, controls=controls,
                           player=player, opponent=opponent,
                           race=dict(impact_speed_mph=decoded["game"]["game_impactSpeed"]
                                     / VELOCITY_PER_MPH),
                           raw_carstate=decoded))
    return result


def write_trajectory(path, case, engine, samples, provenance):
    with gzip.open(path, "wt", encoding="utf-8", newline="\n") as stream:
        metadata = dict(schema="stunts-vehicle-trajectory-v1", case=case, engine=engine,
                        provenance=provenance, state_sample="after_step")
        stream.write(json.dumps(metadata, separators=(",", ":")) + "\n")
        for sample in samples:
            stream.write(json.dumps(sample, separators=(",", ":")) + "\n")
