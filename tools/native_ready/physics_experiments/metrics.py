"""Step-domain measurements for the engine-neutral trajectory projection."""

from __future__ import annotations

import math
from statistics import median

UNITS = {}


def unit(symbol, *names):
    UNITS.update(dict.fromkeys(names, symbol))


unit("mph", "peak_mph", "steady_top_mph", "coast_start_mph", "brake_start_mph",
     "brake_end_mph", "turn_entry_mph", "turn_speed_mph", "grip_limit_entry_mph",
     "takeoff_mph", "landing_mph", "loop_entry_mph", "loop_foot_mph", "impact_before_mph",
     "impact_after_mph", "recorded_crash_impact_mph", "opponent_before_mph",
     "opponent_after_mph", "contact_player_before_mph", "contact_player_after_mph",
     "max_airborne_speed_split_mph", "power_peak_mph", "power_lift_speed_drop_mph",
     "max_gripped_corner_at_mph")
unit("mph/s", "launch_mean_accel_mph_s", "coast_mean_decel_mph_s")
unit("s", "zero_to_60_s", "zero_to_100_s", "brake_to_zero_s",
     "steer_rise_90_s", "steer_return_s", "airtime_s", "suspension_settle_s",
     "power_retention_s", "power_post_landing_retention_s", "power_post_lift_retention_s")
unit("tile", "brake_to_zero_tiles", "turn_radius_tiles", "jump_range_tiles",
     "jump_height_tiles", "loop_peak_height_tiles")
unit("tile/s", "landing_vertical_tiles_s")
unit("deg", "steer_peak_deg", "loop_max_abs_pitch_deg")
unit("deg/s", "max_corner_yaw_deg_s", "max_gripped_corner_yaw_deg_s")
unit("step", "grip_limit_step", "grip_recovery_step", "takeoff_step",
     "landing_step", "loop_foot_step", "loop_inverted_step", "loop_exit_step", "wall_impact_step",
     "opponent_contact_step", "power_step", "power_clamp_step")
unit("raw", "landing_max_suspension_delta_raw")
unit("boolean", "loop_completed", "power_retention_censored")
unit("surface_code:count", "wheel_surface_counts")
unit("events", "shifts")


def first(samples, predicate):
    return next((sample for sample in samples if predicate(sample)), None)


def phase_window(samples, label):
    start = next((i for i, sample in enumerate(samples) if sample["phase"] == label), len(samples))
    end = next((i for i in range(start, len(samples)) if samples[i]["phase"] != label), len(samples))
    return samples[start:end]


def valid(sample):
    return not sample["player"]["crashed"]


def speed(sample):
    return sample["player"]["speed_mph"]


def distance(sample):
    return sample["player"]["planar_path_tiles"]


def shift_events(samples):
    events = []
    for before, after in zip(samples, samples[1:]):
        if before["player"]["gear"] != after["player"]["gear"]:
            events.append(dict(step=after["step"], from_gear=before["player"]["gear"],
                               to_gear=after["player"]["gear"], trigger_mph=speed(before),
                               engagement_steps=None))
        if before["player"]["shifting"] and not after["player"]["shifting"] and events:
            events[-1]["engagement_steps"] = after["step"] - events[-1]["step"]
    return events


def straight(case, samples, track):
    hz = case["step_hz"]
    surface = {"pavement": 1, "dirt": 2, "ice": 3}.get(track.get("approach_surface"))
    samples = samples[:next((i for i, row in enumerate(samples) if not valid(row)), len(samples))]
    if not samples:
        return {}
    clean_launch = []
    for sample in samples:
        if ("throttle" not in sample["controls"] or
                (surface is not None and sample["player"]["wheel_surface_codes"] != [surface] * 4)):
            break
        clean_launch.append(sample)
    out = {"peak_mph": max(map(speed, clean_launch), default=None), "steady_top_mph": None,
           "zero_to_60_s": None, "zero_to_100_s": None, "launch_mean_accel_mph_s": None,
           "shifts": shift_events(samples)}
    if len(clean_launch) >= hz:
        out["launch_mean_accel_mph_s"] = speed(clean_launch[hz - 1])
    for target in (60, 100):
        hit = first(clean_launch, lambda s: speed(s) >= target)
        if hit:
            out[f"zero_to_{target}_s"] = hit["time_s"]
    plateau = clean_launch[-3 * hz:]
    if (len(plateau) == 3 * hz and not any(s["player"]["shifting"] for s in plateau)
            and max(map(speed, plateau)) - min(map(speed, plateau)) <= 0.5):
        out["steady_top_mph"] = median(map(speed, plateau))
    coast = phase_window(samples, "coast")
    brake = phase_window(samples, "brake")
    out.update(coast_start_mph=None, coast_mean_decel_mph_s=None, brake_start_mph=None,
               brake_end_mph=None, brake_to_zero_s=None, brake_to_zero_tiles=None)
    if coast and coast[0]["step"] > 1:
        start = samples[coast[0]["step"] - 2]
        out["coast_start_mph"] = speed(start)
        out["coast_mean_decel_mph_s"] = (
            (speed(start) - speed(coast[-1])) * hz / (coast[-1]["step"] - start["step"]))
    if brake and brake[0]["step"] > 1:
        start = samples[brake[0]["step"] - 2]
        stop = first(brake, lambda s: speed(s) == 0)
        out.update(brake_start_mph=speed(start), brake_end_mph=speed(brake[-1]))
        if stop:
            out["brake_to_zero_s"] = (stop["step"] - start["step"]) / hz
            out["brake_to_zero_tiles"] = distance(stop) - distance(start)
    return out


def circle_radius(a, b, c):
    """Circumradius of three observed X/Z points, absent for collinear data."""
    points = [(row["player"]["position_tiles"][0], row["player"]["position_tiles"][2])
              for row in (a, b, c)]
    (ax, az), (bx, bz), (cx, cz) = points
    twice_area = abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax))
    if twice_area <= 1e-8:
        return None
    ab, bc, ca = (math.dist(points[i], points[j]) for i, j in ((0, 1), (1, 2), (2, 0)))
    return ab * bc * ca / (2 * twice_area)


def steering(case, samples, track):
    hz = case["step_hz"]
    turn = [s for s in phase_window(samples, "turn") if valid(s)]
    if not turn:
        return {}
    after = [s for s in phase_window(samples[turn[-1]["step"]:], "return") if valid(s)]
    peak = max(abs(s["player"]["steering_deg"]) for s in turn)
    rise = first(turn, lambda s: peak > 0 and abs(s["player"]["steering_deg"]) >= 0.9 * peak)
    neutral = first(after, lambda s: s["player"]["steering_deg"] == 0)
    grip = first(turn, lambda s: s["player"]["wheels_in_contact"] == 4
                 and s["player"]["grip_margin_raw"] < 0)
    recovered = grip and first(samples[grip["step"]:], lambda s: valid(s)
                               and s["player"]["wheels_in_contact"] == 4
                               and s["player"]["grip_margin_raw"] >= 0)
    radius, radius_speed = None, None
    interval = max(3, (6 * hz + 9) // 10)
    for start in range(len(turn) - interval + 1):
        window = turn[start:start + interval]
        speeds = [speed(s) for s in window]
        surface = window[0]["player"]["wheel_surface_codes"]
        if (min(speeds) <= 0 or max(speeds) - min(speeds) > 2
                or len(set(surface)) != 1 or surface[0] == 0
                or any(s["player"]["wheel_surface_codes"] != surface
                       or abs(s["player"]["steering_deg"]) < 0.9 * peak for s in window)):
            continue
        radius = circle_radius(window[0], window[interval // 2], window[-1])
        if radius is not None:
            radius_speed = median(speeds)
            break
    gripped = max((s for s in turn if s["player"]["wheels_in_contact"] == 4
                   and s["player"]["grip_margin_raw"] >= 0),
                  key=lambda s: abs(s["player"]["yaw_rate_deg_per_s"] or 0), default=None)
    return dict(max_gripped_corner_yaw_deg_s=abs(gripped["player"]["yaw_rate_deg_per_s"] or 0)
                if gripped else None, max_gripped_corner_at_mph=speed(gripped) if gripped else None,
                turn_entry_mph=speed(samples[max(0, turn[0]["step"] - 2)]),
                steer_peak_deg=peak, steer_rise_90_s=(rise["step"] - turn[0]["step"] + 1) / hz if rise else None,
                steer_return_s=(neutral["step"] - after[0]["step"] + 1) / hz if neutral else None,
                grip_limit_step=grip["step"] if grip else None,
                grip_limit_entry_mph=speed(grip) if grip else None,
                grip_recovery_step=recovered["step"] if recovered else None,
                turn_radius_tiles=radius, turn_speed_mph=radius_speed,
                max_corner_yaw_deg_s=max((abs(s["player"]["yaw_rate_deg_per_s"] or 0)
                                          for s in turn if s["player"]["wheels_in_contact"] == 4),
                                         default=None))


def jump(case, samples, track):
    hz = case["step_hz"]
    takeoff = first(samples[1:], lambda s: valid(s) and s["player"]["wheels_in_contact"] == 0)
    out = dict.fromkeys(("takeoff_step", "takeoff_mph", "landing_step", "landing_mph",
                         "airtime_s", "jump_range_tiles", "jump_height_tiles",
                         "landing_vertical_tiles_s", "landing_max_suspension_delta_raw",
                         "suspension_settle_s"))
    if takeoff is None:
        return out
    before = samples[takeoff["step"] - 2]
    out.update(takeoff_step=takeoff["step"], takeoff_mph=speed(before))
    landing = first(samples[takeoff["step"]:], lambda s: s["player"]["wheels_in_contact"] > 0)
    if landing is None:
        return out
    interval = samples[before["step"] - 1:landing["step"]]
    baseline = before["player"]["suspension_raw"]
    base_height = before["player"]["position_tiles"][1]

    def suspension_delta(sample):
        return max(abs(value - rest) for value, rest in
                   zip(sample["player"]["suspension_raw"], baseline))

    after = samples[landing["step"] - 1:]
    settled = next((window[0] for window in (after[i:i + 5] for i in range(len(after) - 4))
                    if all(valid(s) and s["player"]["wheels_in_contact"] == 4
                           and suspension_delta(s) <= 4 for s in window)), None)
    ax, _, az = before["player"]["position_tiles"]
    bx, _, bz = landing["player"]["position_tiles"]
    out.update(landing_step=landing["step"], landing_mph=speed(landing),
               airtime_s=(landing["step"] - takeoff["step"]) / hz,
               jump_range_tiles=math.hypot(ax - bx, az - bz),
               jump_height_tiles=max(s["player"]["position_tiles"][1] for s in interval) - base_height,
               landing_vertical_tiles_s=landing["player"]["vertical_speed_tiles_per_s"],
               landing_max_suspension_delta_raw=max(map(suspension_delta, after[:hz])),
               suspension_settle_s=(settled["step"] - landing["step"]) / hz if settled else None)
    return out


def loop(case, samples, track):
    params = case.get("parameters", {})
    if "loop_primary_cell_file" in params:
        column, z_cell = params["loop_primary_cell_file"]
    else:
        column, row = next((col, row) for col, row, kind in track["features"] if kind == "loop")
        z_cell = 29 - row
    entry_z, exit_z = z_cell - 1, z_cell + 1
    lane_x = column + 0.5
    start = params.get("measurement_from_step", 1)
    section = [s for s in samples if abs(s["player"]["position_tiles"][0] - lane_x) < 0.75
               and entry_z <= s["player"]["position_tiles"][2] < exit_z and s["step"] >= start]
    if not section:
        return dict.fromkeys(("loop_entry_mph", "loop_max_abs_pitch_deg", "loop_peak_height_tiles",
                              "loop_foot_mph", "loop_foot_step", "loop_inverted_step",
                              "loop_exit_step", "loop_completed"))
    foot = first(section, lambda s: valid(s) and s["player"]["position_tiles"][2] >= z_cell)

    def up_component(sample):
        player = sample["player"]
        return math.cos(math.radians(player["pitch_deg"])) * math.cos(math.radians(player["roll_deg"]))

    # The Euler representation can express an inversion with a yaw flip and roll.
    # Require an elevated inverted pose inside the element, followed by an upright exit.
    inverted = first(section, lambda s: valid(s) and up_component(s) <= -0.5
                     and s["player"]["position_tiles"][1] >= 0.6
                     and s["player"]["wheels_in_contact"] >= 2)
    exited = inverted and first(samples[inverted["step"]:], lambda s: valid(s)
                                and abs(s["player"]["position_tiles"][0] - lane_x) < 0.75
                                and s["player"]["position_tiles"][2] >= z_cell + 0.5
                                and s["player"]["position_tiles"][1] < 0.25
                                and abs(s["player"]["pitch_deg"]) <= 15
                                and up_component(s) >= 0.5)
    completed = bool(exited and all(valid(s) for s in samples[section[0]["step"] - 1:exited["step"]]))
    return dict(loop_entry_mph=speed(section[0]), loop_foot_mph=speed(foot) if foot else None,
                loop_foot_step=foot["step"] if foot else None,
                loop_max_abs_pitch_deg=max(abs(s["player"]["pitch_deg"]) for s in section),
                loop_peak_height_tiles=max(s["player"]["position_tiles"][1] for s in section),
                loop_inverted_step=inverted["step"] if inverted else None,
                loop_exit_step=exited["step"] if completed else None, loop_completed=completed)


def collision(case, samples, track, *, opponent=False):
    field = "contact" if opponent else "wall_impact"
    hit = first(samples, lambda s: s["player"][field])
    out = dict.fromkeys(("opponent_contact_step", "contact_player_before_mph", "contact_player_after_mph",
                         "opponent_before_mph", "opponent_after_mph")
                        if opponent else ("wall_impact_step", "impact_before_mph",
                                          "impact_after_mph", "recorded_crash_impact_mph"))
    if hit:
        previous = samples[hit["step"] - 2] if hit["step"] > 1 else None
        if opponent:
            before_opponent = previous.get("opponent") if previous else None
            after_opponent = hit.get("opponent")
            out.update(opponent_contact_step=hit["step"], contact_player_after_mph=speed(hit),
                       contact_player_before_mph=speed(previous) if previous else None,
                       opponent_before_mph=before_opponent["speed_mph"] if before_opponent else None,
                       opponent_after_mph=after_opponent["speed_mph"] if after_opponent else None)
        else:
            crash = hit["race"]["impact_speed_mph"]
            out.update(wall_impact_step=hit["step"], impact_after_mph=speed(hit),
                       impact_before_mph=speed(previous) if previous else None,
                       recorded_crash_impact_mph=crash or None)
    return out


def powergear(case, samples, track):
    cutoff = case.get("parameters", {}).get("power_speed_mph", 240)
    separated = [s for s in samples if valid(s) and s["player"]["wheels_in_contact"] == 0]
    split = max((s["player"]["engine_coupled_speed_mph"] - speed(s) for s in separated),
                default=None)
    power = first(samples, lambda s: valid(s) and speed(s) >= cutoff)
    retained = []
    if power:
        for sample in samples[power["step"] - 1:]:
            if not valid(sample) or speed(sample) < cutoff:
                break
            retained.append(sample)
    censored = bool(power and retained[-1]["step"] == samples[-1]["step"])
    landing_steps = None
    lift_steps = None
    lift_drop = None
    clamp = first(retained, lambda s: any(
        position in (0xF00 / 65536, 0x1DF0FF / 65536)
        for position in s["player"]["position_tiles"][::2]))
    if power:
        flight = first(retained, lambda s: s["player"]["wheels_in_contact"] == 0)
        if flight:
            landed = first(samples[flight["step"]:], lambda s: valid(s)
                           and s["player"]["wheels_in_contact"] == 4)
            if landed and landed["step"] <= retained[-1]["step"] + 1:
                ground_end = first(samples[landed["step"] - 1:], lambda s: not valid(s)
                                   or speed(s) < cutoff or s["player"]["wheels_in_contact"] != 4)
                landing_steps = (ground_end or samples[-1])["step"] - landed["step"]
        lift = first(samples[power["step"] - 1:], lambda s: "throttle" not in s["controls"])
        if lift and lift["step"] <= retained[-1]["step"] + 1:
            if lift["step"] > 1:
                lift_drop = speed(samples[lift["step"] - 2]) - speed(lift)
            lift_end = first(samples[lift["step"] - 1:], lambda s: not valid(s)
                             or speed(s) < cutoff or "throttle" in s["controls"])
            lift_steps = (lift_end or samples[-1])["step"] - lift["step"]
    return dict(power_step=power["step"] if power else None,
                power_retention_s=(len(retained) - censored) / case["step_hz"] if power else None,
                power_post_landing_retention_s=landing_steps / case["step_hz"] if landing_steps is not None else None,
                power_post_lift_retention_s=lift_steps / case["step_hz"] if lift_steps is not None else None,
                power_retention_censored=censored if power else None,
                power_clamp_step=clamp["step"] if clamp else None,
                power_lift_speed_drop_mph=lift_drop,
                power_peak_mph=max((speed(s) for s in samples if valid(s)), default=None),
                max_airborne_speed_split_mph=split)


EXTRACTORS = {"straight": straight, "steering": steering, "jump": jump, "loop": loop,
              "wall": collision, "opponent": lambda c, s, t: collision(c, s, t, opponent=True),
              "powergear": powergear}


def metrics(case, samples, track):
    result = {}
    for measure in case["measures"]:
        result.update(EXTRACTORS[measure](case, samples, track))
    surface_counts = {}
    for sample in samples:
        for surface in sample["player"]["wheel_surface_codes"]:
            key = str(surface)
            surface_counts[key] = surface_counts.get(key, 0) + 1
    result["wheel_surface_counts"] = surface_counts
    return result
