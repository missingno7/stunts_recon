from __future__ import annotations

import math
import unittest

from tools.native_ready.physics_experiments.metrics import metrics
from tools.native_ready.physics_experiments.suite import track


def sample(step, phase, speed, *, x=7.5, y=0, z=None, wheels=4, steering=0,
           pitch=0, roll=0, margin=0, suspension=0, vertical=0, gear=1,
           shifting=False, wall=False, contact=False, crashed=False, impact=0,
           coupled=None):
    if z is None:
        z = step / 10
    controls = {"accelerate": ["throttle"], "coast": [], "brake": ["brake"],
                "turn": ["steer_left"], "return": []}[phase]
    return dict(step=step, time_s=step / 10, phase=phase, controls=controls,
                race=dict(impact_speed_mph=impact),
                player=dict(speed_mph=speed, position_tiles=[x, y, z], crashed=crashed,
                            planar_path_tiles=step / 10, gear=gear, shifting=shifting,
                            wheels_in_contact=wheels, wheel_surface_codes=[1] * wheels
                            + [0] * (4 - wheels), heading_deg=0, pitch_deg=pitch,
                            roll_deg=roll, yaw_rate_deg_per_s=10, steering_deg=steering,
                            grip_margin_raw=margin, suspension_raw=[suspension] * 4,
                            vertical_speed_tiles_per_s=vertical, wall_impact=wall,
                            contact=contact, engine_coupled_speed_mph=speed
                            if coupled is None else coupled))


def extract(measures, samples, fixture=None):
    return metrics(dict(step_hz=10, measures=measures), samples,
                   fixture if fixture else track())


class MetricTests(unittest.TestCase):
    def test_longitudinal_distinguishes_peak_and_distance_to_stop(self):
        rows = [sample(1, "accelerate", 12), sample(2, "accelerate", 61, gear=2, shifting=True),
                sample(3, "accelerate", 101, gear=2), sample(4, "coast", 95, gear=2),
                sample(5, "coast", 90, gear=2), sample(6, "brake", 40, gear=2),
                sample(7, "brake", 0, gear=2)]
        result = extract(["straight"], rows)
        self.assertEqual(result["zero_to_60_s"], 0.2)
        self.assertEqual(result["zero_to_100_s"], 0.3)
        self.assertEqual(result["peak_mph"], 101)
        self.assertIsNone(result["steady_top_mph"])
        self.assertEqual(result["coast_mean_decel_mph_s"], 55)
        self.assertEqual(result["brake_to_zero_s"], 0.2)
        self.assertAlmostEqual(result["brake_to_zero_tiles"], 0.2)
        self.assertEqual(result["shifts"], [dict(step=2, from_gear=1, to_gear=2,
                                                 trigger_mph=12, engagement_steps=1)])
        self.assertIsNone(extract(["straight"], rows[:-1])["brake_to_zero_tiles"])

    def test_steering_places_grip_and_radius_in_distinct_measurements(self):
        rows = [sample(1, "accelerate", 35)]
        rows += [sample(step, "turn", 35, x=7.5 + 2 * math.cos(step / 10),
                        z=5 + 2 * math.sin(step / 10), steering=20,
                        margin=-3 if step >= 4 else 6)
                 for step in range(2, 8)]
        rows += [sample(8, "return", 34, steering=3, margin=2),
                 sample(9, "return", 33, steering=0, margin=2)]
        result = extract(["steering"], rows)
        self.assertEqual(result["steer_rise_90_s"], 0.1)
        self.assertEqual(result["steer_return_s"], 0.2)
        self.assertAlmostEqual(result["turn_radius_tiles"], 2)
        self.assertEqual(result["turn_speed_mph"], 35)
        self.assertEqual(result["grip_limit_step"], 4)
        self.assertEqual(result["grip_recovery_step"], 8)

    def test_airborne_landing_and_continuous_settling(self):
        rows = [sample(1, "accelerate", 100), sample(2, "accelerate", 101, wheels=0, y=0.25),
                sample(3, "accelerate", 101, wheels=0, y=0.5),
                sample(4, "accelerate", 97, wheels=2, y=0.2, suspension=20, vertical=-3)]
        rows += [sample(step, "accelerate", 98, suspension=4) for step in range(5, 10)]
        result = extract(["jump"], rows)
        self.assertEqual(result["takeoff_step"], 2)
        self.assertEqual(result["landing_step"], 4)
        self.assertEqual(result["airtime_s"], 0.2)
        self.assertAlmostEqual(result["jump_range_tiles"], 0.3)
        self.assertEqual(result["jump_height_tiles"], 0.5)
        self.assertEqual(result["landing_vertical_tiles_s"], -3)
        self.assertEqual(result["landing_max_suspension_delta_raw"], 20)
        self.assertEqual(result["suspension_settle_s"], 0.1)
        self.assertIsNone(extract(["jump"], rows[:3])["airtime_s"])

    def test_loop_requires_inversion_and_exit(self):
        fixture = track(features=[[24, "loop"], [25, "loop_extension"]])
        rows = [sample(1, "accelerate", 100, z=3.9),
                sample(2, "accelerate", 103, z=4.2),
                sample(3, "accelerate", 97, z=5.1, y=0.9, pitch=15, roll=176),
                sample(4, "accelerate", 96, z=6.1)]
        result = extract(["loop"], rows, fixture)
        self.assertEqual(result["loop_entry_mph"], 103)
        self.assertEqual(result["loop_inverted_step"], 3)
        self.assertTrue(result["loop_completed"])
        self.assertFalse(extract(["loop"], rows[:3], fixture)["loop_completed"])
        self.assertIsNone(extract(["loop"], rows[:1], fixture)["loop_completed"])

    def test_contact_and_power_retention_expose_distinct_windows(self):
        rows = [sample(1, "accelerate", 180, coupled=245, wheels=0),
                sample(2, "accelerate", 242, wheels=0),
                sample(3, "accelerate", 245),
                sample(4, "accelerate", 245),
                sample(5, "accelerate", 80, wall=True, contact=True, impact=245, crashed=True)]
        result = extract(["powergear", "wall", "opponent"], rows)
        self.assertEqual(result["power_step"], 2)
        self.assertEqual(result["power_retention_s"], 0.3)
        self.assertEqual(result["power_post_landing_retention_s"], 0.2)
        self.assertFalse(result["power_retention_censored"])
        self.assertEqual(result["max_airborne_speed_split_mph"], 65)
        self.assertEqual(result["wall_impact_step"], 5)
        self.assertEqual(result["opponent_contact_step"], 5)
        self.assertEqual(result["impact_before_mph"], 245)
        self.assertEqual(result["impact_after_mph"], 80)
        self.assertEqual(result["recorded_crash_impact_mph"], 245)
        censored = extract(["powergear"], rows[:-1])
        self.assertTrue(censored["power_retention_censored"])
        self.assertEqual(censored["power_retention_s"], 0.2)
