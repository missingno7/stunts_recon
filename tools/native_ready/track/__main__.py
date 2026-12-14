"""Inspect or validate standalone .TRK files with the portable track model."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .model import Track, TrackError, compile_route, logical_elements, placement_errors, terrain_errors


def track_paths(path):
    if path.is_file():
        return [path]
    return sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() == ".trk")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help=".TRK files or directories to scan recursively")
    parser.add_argument("--json", action="store_true", help="emit logical elements, issues and route records")
    parser.add_argument("--editor", action="store_true", help="also fail on original editor placement restrictions")
    args = parser.parse_args()
    paths = sorted({p for root in args.paths for p in track_paths(root)})
    for root in args.paths:
        if not root.exists():
            parser.error(f"path does not exist: {root}")
    if not paths:
        parser.error("no .TRK files found")
    failed = False
    for path in paths:
        try:
            raw = path.read_bytes()
            track = Track.from_bytes(raw)
            if track.to_bytes() != raw:
                raise TrackError("TRK does not round-trip")
            elements, owners, footprints = logical_elements(track)
            errors = terrain_errors(track) + footprints
            editor = placement_errors(track, owners)
            route = None
            if not errors:
                try:
                    route = compile_route(track)
                except TrackError as e:
                    errors.append(e)
            result = {
                "file": str(path), "scenery": track.scenery, "terrain_trailer": track.terrain_trailer,
                "elements": [asdict(element) for element in elements.values()],
                "route": asdict(route) if route else None,
                "errors": [str(issue) for issue in errors],
                "editor_issues": [str(issue) for issue in editor],
            }
            failed |= bool(errors or (args.editor and editor))
        except (OSError, TrackError) as e:
            result = {"file": str(path), "errors": [str(e)], "editor_issues": []}
            failed = True
        if args.json:
            print(json.dumps(result))
        elif result["errors"]:
            print(f"{path}: " + "; ".join(result["errors"]))
        else:
            route = result["route"]
            print(f"{path}: {len(result['elements'])} elements, {len(route['nodes'])} route nodes, "
                  f"{len(route['signs'])} signs, {len(route['samples'])} camera samples, "
                  f"{len(result['editor_issues'])} editor issues")
            if args.editor:
                for issue in result["editor_issues"]:
                    print(f"  {issue}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
