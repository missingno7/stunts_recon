"""Stunts 1.1 fixture track and digital replay encoders."""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

from .schema import input_steps

TRACK_BYTES = 1802
TRACK_SIDE = 30
START = {"pavement": 0x01, "dirt": 0x86, "ice": 0x93}
STRAIGHT = {"pavement": 0x04, "dirt": 0x0E, "ice": 0x18}
ELEMENTS = {"ramp": 0x26, "descending_ramp": 0x27, "gap": 0,
            "loop": 0x40, "loop_extension": 0xFE, "pipe": 0x44, "pipe_entry": 0x46, "pipe_exit": 0x47, "wall_slalom": 0x73}
TRANSMISSION_BYTE = {"manual": 0, "automatic": 1}
CONTROL_BIT = {"throttle": 1, "brake": 2, "steer_right": 4,
               "steer_left": 8, "shift_up": 16, "shift_down": 32}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def track_bytes(track, assets):
    if track["kind"] == "replay_asset":
        return read_replay_asset(track["filename"], assets)[26:1828]
    if track["kind"] == "asset":
        name = track["filename"]
        if Path(name).name != name or not name.upper().endswith(".TRK"):
            raise ValueError(f"invalid local track filename: {name!r}")
        data = (assets / name).read_bytes()
        if len(data) != TRACK_BYTES:
            raise ValueError(f"{name}: expected {TRACK_BYTES} track bytes")
        return data

    if track["kind"] != "rectangular_test_track":
        raise ValueError(f"unsupported track kind: {track['kind']}")
    data = bytearray(TRACK_BYTES)
    left, top, right, bottom = track["rectangle"]
    start_col, start_row = track["start_cell"]
    if not (0 <= left < right < TRACK_SIDE and 0 <= top < bottom < TRACK_SIDE
            and start_col == left and top < start_row < bottom):
        raise ValueError("invalid test rectangle or start")
    surface = track["approach_surface"]

    def put(col, row, code):
        # The element plane has the opposite row order to the terrain plane.
        data[TRACK_SIDE * (TRACK_SIDE - 1 - row) + col] = code

    for row in range(top + 1, bottom):
        put(left, row, STRAIGHT[surface])
        put(right, row, STRAIGHT["pavement"])
    for col in range(left + 1, right):
        put(col, top, 5)
        put(col, bottom, 5)
    for col, row, code in ((left, top, 6), (right, top, 7),
                           (left, bottom, 8), (right, bottom, 9)):
        put(col, row, code)
    put(start_col, start_row, START[surface])
    for col, row, element in track.get("features", []):
        if col != left or not top < row < start_row:
            raise ValueError(f"feature is outside the approach lane: {col}, {row}")
        put(col, row, ELEMENTS[element])
    return bytes(data)


def replay_bytes(case, track):
    hz, steps = case["step_hz"], case["steps"]
    if hz not in (10, 20) or not 1 <= steps <= 12000:
        raise ValueError("Stunts 1.1 replay requires 10 or 20 Hz and 1 to 12000 steps")
    if len(track) != TRACK_BYTES:
        raise ValueError("wrong embedded track extent")
    opponent = case.get("opponent")
    if opponent:
        opponent_fields = (opponent["personality"], opponent["car"].encode("ascii"),
                           0, TRANSMISSION_BYTE[opponent["transmission"]])
    else:
        opponent_fields = (0, b"\xffMIN", 0, 0)
    header = struct.pack("<4sBBB4sBB9sHH", case["car"].encode("ascii"), 0,
                         TRANSMISSION_BYTE[case["transmission"]], *opponent_fields,
                         b"PHYS", hz, steps)
    inputs = bytes(sum(CONTROL_BIT[control] for control in controls)
                   for _, controls in input_steps(case))
    return header + track + inputs





def read_replay_asset(name, assets):
    if Path(name).name != name or not name.upper().endswith(".RPL"):
        raise ValueError(f"invalid local replay filename: {name!r}")
    raw = (assets / name).read_bytes()
    if len(raw) < 1829 or len(raw) != 1828 + struct.unpack_from("<H", raw, 24)[0]:
        raise ValueError(f"{name}: wrong replay extent")
    return raw


def import_replay(case, track, assets):
    """Project a verified local asset onto the semantic controls of this case."""
    raw = read_replay_asset(track["filename"], assets)
    if (hashlib.sha256(raw).hexdigest() != case["timeline_source"]["sha256"]
            or raw[:4].decode("ascii") != case["car"]
            or raw[5] != TRANSMISSION_BYTE[case["transmission"]]
            or raw[6] != 0 or raw[22] != case["step_hz"]
            or case["steps"] > len(raw) - 1828):
        raise ValueError(f"{case['id']}: replay identity or configuration differs")
    controls = raw[1828:1828 + case["steps"]]
    if any(value & ~0x3F for value in controls):
        raise ValueError(f"{case['id']}: replay uses unsupported input bits")
    anchors = []
    previous = None
    for step, value in enumerate(controls):
        if value != previous:
            anchors.append(dict(step=step, phase="recorded",
                                controls=[control for control, bit in CONTROL_BIT.items()
                                          if value & bit]))
        previous = value
    return raw, {**case, "timeline": anchors}
