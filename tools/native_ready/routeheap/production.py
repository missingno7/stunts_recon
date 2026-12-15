"""Compare all route-heap histories from an isolated production port build."""
import argparse
import json
from pathlib import Path

if __package__:
    from . import capture, native, report
else:
    import capture
    import native
    import report


def compare(original, candidate, case, machine):
    name, kind, audio, cycle = case
    result = report.measure(original / name, candidate / name, machine, kind, audio, cycle)
    report.require(result.get("native_exact_prefix") == result["target_steps"],
                   f"{name}: {result}")
    if kind in ("branch", "drive"):
        expected_differences = 157 if cycle == 2 else 0
        report.require(result["native_changed_costs"] == expected_differences, f"{name}: cost bytes")
        report.require(result["native_td3_node10"] == result["td3_node10"], f"{name}: route")
    return {key: val for key, val in result.items() if key.startswith("native_")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path, default=capture.WORK / "evidence")
    parser.add_argument("--native", type=Path, default=native.FIX_WORK / "production")
    args = parser.parse_args()
    machine = report.Machine(capture.ROOT / "assets")
    results = {case[0]: compare(args.captures, args.native, case, machine) for case in capture.cases()}
    print(json.dumps(results, indent=2))
