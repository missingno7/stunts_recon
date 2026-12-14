
#!/usr/bin/env python3
"""Replay exported compiler commands and compare raw COFF objects."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "tools.native_ready.source_handoff"

from .materialize import OPL, ROOT, SCHEMA, digest, load_builder, read_json, under_build, write_json


def comparison_inputs(manifest, tree, baseline, dependency):
    for row in manifest["files"]:
        name = row["path"]
        actual = (tree / name).read_bytes()
        if digest(actual) != row["sha256"]:
            raise ValueError(f"Materialized file differs from its manifest: {name}")
        if name.startswith(("host-build/", "boundary-overlay/")):
            reference = baseline / name
        elif name.startswith(OPL + "/"):
            reference = dependency / Path(name).name
        else:
            reference = ROOT / name
        if reference.read_bytes() != actual:
            raise ValueError(f"Materialized bytes differ from baseline input: {name}")


def verify(materialized, baseline, out, *, jobs=4):
    materialized, baseline, out = map(Path.resolve, (materialized, baseline, out))
    out = under_build(out)
    tree = materialized / "tree"
    if out == baseline or out.is_relative_to(baseline) or out.is_relative_to(materialized):
        raise ValueError("Keep replay objects in a separate build directory")
    manifest = read_json(materialized / "manifest.json")
    report = read_json(baseline / "build-report.json")
    if manifest["schema"] != SCHEMA or manifest["coverage"] or report["coverage_instrumented"]:
        raise ValueError("Raw object replay currently supports the standard build profile")
    if report["function_stub_count"] or report["data_stub_count"]:
        raise ValueError("Baseline must be a successful stub-free build")
    gcc, sdl = Path(report["compiler"]), Path(report["sdl3_root"])
    dependency = load_builder().nuked_opl3_root(fetch=False)
    comparison_inputs(manifest, tree, baseline, dependency)

    # Keep debug source paths and __FILE__ values at the baseline spelling.
    # These options change only path presentation. Production defines,
    # include order, optimization, diagnostics and all codegen flags are kept.
    maps = [(tree, ROOT), (tree / "host-build", baseline / "host-build"),
            (tree / "boundary-overlay", baseline / "boundary-overlay"),
            (tree / OPL, dependency)]
    prefix_flags = [f"-ffile-prefix-map={a}={b}" for a, b in maps]
    substitutions = {"@GCC@": gcc, "@TREE@": tree, "@SDL@": sdl, "@OBJECTS@": out}
    env = dict(os.environ, PATH=str(gcc.parent) + os.pathsep + os.environ.get("PATH", ""))

    def resolve(argument):
        base, _, suffix = argument.partition("/")
        return str(substitutions[base] / suffix) if base in substitutions else argument

    def replay(unit):
        reference = baseline / unit["object"]
        destination = out / unit["object"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        args = [resolve(arg) for arg in unit["arguments"]]
        proc = subprocess.run([args[0], *prefix_flags, *args[1:]], cwd=ROOT, env=env,
                              capture_output=True, timeout=90)
        if proc.returncode:
            raise RuntimeError(f"Compile failed for {unit['path']}: "
                               + proc.stderr.decode(errors="replace")[-5000:])
        expected, actual = reference.read_bytes(), destination.read_bytes()
        return dict(path=unit["path"], object=unit["object"], exact=expected == actual,
                    baseline_sha256=digest(expected), replay_sha256=digest(actual))

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = list(pool.map(replay, manifest["translation_units"]))
    expected_count = report["game_c_objects"] + report["port_objects"]
    if len(rows) != expected_count or len({item["object"] for item in rows}) != expected_count:
        raise ValueError("Materialized object count or identities differ from the baseline")
    result = dict(method="byte comparison of complete COFF objects including debug data",
                  exact=sum(row["exact"] for row in rows), objects=len(rows),
                  normalization_flags=prefix_flags, results=rows)
    write_json(out / "comparison.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    report = verify(args.source, args.baseline, args.out, jobs=args.jobs)
    print(f"{report['exact']}/{report['objects']} complete objects match")
    if report["exact"] != report["objects"]:
        print("Different:", ", ".join(row["path"] for row in report["results"] if not row["exact"]))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
