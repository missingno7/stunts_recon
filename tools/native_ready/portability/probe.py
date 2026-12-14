"""Run native portability experiments with production adapters and isolated outputs."""
from __future__ import annotations

import argparse
from collections import Counter
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SCRATCH = ROOT / "build/workers/nr-portability/experiments"
GCC32 = Path("C:/msys64/mingw32/bin/gcc.exe")
GCC64 = Path("C:/msys64/mingw64/bin/gcc.exe")
SDL64 = Path("C:/tools/sdl3-3.4.16-mingw/SDL3-3.4.16/x86_64-w64-mingw32")
WARNINGS = [
    "-Wall", "-Wextra", "-Wpedantic", "-Wconversion", "-Wsign-conversion",
    "-Wshadow", "-Wpointer-arith", "-Wcast-align=strict", "-Wcast-qual",
    "-Wstrict-aliasing=3", "-Warray-bounds=2", "-Wstrict-prototypes",
    "-Wmissing-prototypes", "-Wcast-function-type", "-Wformat=2",
    "-Wshift-overflow=2", "-Wstrict-overflow=2", "-Wundef",
]

build = None
host_probe_modes = None


def run_build(args):
    work = SCRATCH / args.variant
    work.mkdir(parents=True, exist_ok=True)
    records = []
    actual_run = subprocess.run
    mode = args.variant
    gcc = args.gcc or (GCC64 if mode == "x64" else GCC32)
    sdl = args.sdl_root or (SDL64 if mode == "x64" else build.DEFAULT_SDL)
    sanitizer = ("undefined" if mode == "undefined-trap" else
                 mode if mode in {"address", "undefined"} else None)

    def compiler_run(command, **kwargs):
        kwargs.setdefault("timeout", 90)
        if Path(command[0]).resolve() != gcc.resolve():
            return actual_run(command, **kwargs)

        command = list(command)
        compiling = "-c" in command
        syntax = "-fsyntax-only" in command
        linking = "-lSDL3" in command
        extra = []
        if mode in {"warnings", "x64"} and compiling:
            extra.extend(WARNINGS)
            if mode == "warnings":
                extra.extend(("-O2", "-Wno-error=type-limits"))
        if mode == "perturbed":
            if compiling:
                extra.append("-fdata-sections")
            if linking:
                order = [i for i, arg in enumerate(command) if arg.endswith(".o")]
                objects = [command[i] for i in order]
                for i, obj in zip(order, reversed(objects)):
                    command[i] = obj
                extra.append("-Wl,--sort-common=descending")
        if sanitizer and (compiling or linking):
            extra.extend((f"-fsanitize={sanitizer}", "-fno-omit-frame-pointer"))
            if compiling:
                extra.append("-O1")
            if mode == "undefined-trap":
                extra.append("-fsanitize-undefined-trap-on-error")
        if linking:
            extra.append(f"-Wl,-Map,{(work / 'link.map').as_posix()}")
        command.extend(extra)
        result = actual_run(command, **kwargs)
        if compiling or syntax or linking:
            records.append({
                "kind": "object" if compiling else "syntax" if syntax else "link",
                "command": command, "returncode": result.returncode,
                "stdout": result.stdout, "stderr": result.stderr,
            })
        return result

    try:
        with (patch.object(subprocess, "run", compiler_run),
              patch.object(build, "prepare_assets", lambda source: source)):
            if mode != "x64":
                build.build(argparse.Namespace(gcc=gcc, sdl_root=sdl, build_dir=work,
                                               assets_source=ROOT / "assets"))
            else:
                build.prepare_environment(gcc)
                build.BUILD = work
                overlay = work / "host-build"
                _, preparation = build.build_game_objects(gcc, work_dir=overlay, prepare_only=True)
                for index, row in enumerate(preparation["sources"], 1):
                    host_probe_modes.run_one(row["source"], Path(row["overlay"]),
                                             Path(row["config"]), index)
                build.compile_port_sources(gcc, sdl)
    finally:
        (work / "compiler.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
        for kind in ("object", "link"):
            rows = [row for row in records if row["kind"] == kind]
            warnings = Counter(
                match.group(1) or "uncategorized"
                for row in rows
                for match in re.finditer(r"warning: [^\n]*?(?: \[(-W[^\]]+)\])?$",
                                         row["stderr"], re.M)
            )
            print(kind, len(rows), "successful", sum(r["returncode"] == 0 for r in rows),
                  "warnings", sum(warnings.values()), warnings.most_common())


def run_probe(mode):
    original_collect = host_probe_modes.collect_sources

    def collect_in_scratch(*args, **kwargs):
        host_probe_modes.WORK = SCRATCH / f"host-{mode}"
        return original_collect(*args, **kwargs)

    with patch.object(host_probe_modes, "collect_sources", collect_in_scratch):
        host_probe_modes.run_port_mode(build.ROOT, GCC64, mode)


def sanitizer_smoke():
    work = SCRATCH / "sanitizer-smoke"
    work.mkdir(parents=True, exist_ok=True)
    source = work / "probe.c"
    source.write_text(
        "#include <limits.h>\n"
        "int main(int argc, char **argv) {\n"
        "    if (argc == 1) return 0;\n"
        "#ifdef ADDRESS\n"
        "    volatile int a[1] = {0}; return a[argc];\n"
        "#else\n"
        "    volatile int value = INT_MAX; return value + argc;\n"
        "#endif\n"
        "}\n", encoding="ascii",
    )
    compilers = [GCC32, GCC64, Path("C:/msys64/ucrt64/bin/gcc.exe"),
                 Path("C:/msys64/clang64/bin/clang.exe")]
    external_clang = shutil.which("clang")
    if external_clang:
        compilers.append(Path(external_clang))
    for cc in compilers:
        if not cc.is_file():
            print(cc, "absent")
            continue
        env = dict(os.environ, PATH=str(cc.parent) + os.pathsep + os.environ.get("PATH", ""))
        print(cc, subprocess.run([str(cc), "--version"], env=env, capture_output=True,
                                 text=True, timeout=15).stdout.splitlines()[:1])
        for kind in ("undefined", "address"):
            exe = work / f"{cc.parent.parent.name}-{kind}.exe"
            command = [str(cc), f"-fsanitize={kind}", "-g", str(source), "-o", str(exe)]
            if kind == "address":
                command.append("-DADDRESS")
            compiled = subprocess.run(command, env=env, capture_output=True,
                                      text=True, errors="replace", timeout=30)
            print(kind, "compile/link", compiled.returncode, compiled.stdout, compiled.stderr)
            if compiled.returncode == 0:
                for argv in ([str(exe)], [str(exe), "trigger"]):
                    result = subprocess.run(argv, env=env, capture_output=True,
                                            text=True, errors="replace", timeout=20)
                    print(kind, "run", result.returncode, result.stdout, result.stderr)


def run_replay(drawing_path):
    from tests.test_sdl3_replay_playback import RUN_TICKS, STARTUP_SEED, write_replay_input

    work = SCRATCH / f"layout-replay-{drawing_path}"
    work.mkdir(parents=True, exist_ok=True)
    input_path = work / "input.json"
    write_replay_input(input_path)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    env["PATH"] = str(GCC32.parent) + os.pathsep + env.get("PATH", "")
    nm = GCC32.with_name("nm.exe")
    data = {}
    traces = {}
    for build_name in ("baseline", "baseline-repeat", "perturbed"):
        executable_dir = "baseline" if build_name == "baseline-repeat" else build_name
        exe = SCRATCH / executable_dir / "stunts.exe"
        symbols = subprocess.run([str(nm), "-n", str(exe)], env=env, capture_output=True,
                                 text=True, timeout=20, check=True).stdout
        data[build_name] = {
            name: int(address, 16)
            for address, name in re.findall(r"^([0-9a-f]+) [bBdD] (\S+)$", symbols, re.M)
        }
        trace = work / f"{build_name}.jsonl"
        diagnostics = work / f"{build_name}-diagnostics"
        result = subprocess.run([
            str(exe), f"--trace={trace}", f"--diagnostics-dir={diagnostics}",
            f"--assets={ROOT / 'assets'}", f"--input-script={input_path}",
            f"--test-startup-seed={STARTUP_SEED}", "--test-auto-protection",
            "--clock=manual", f"--run-ticks={RUN_TICKS}", "--audio-output=none",
            f"--drawing-path={drawing_path}",
        ], cwd=ROOT, env=env, capture_output=True, text=True, errors="replace", timeout=60)
        (work / f"{build_name}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        if result.returncode != 0:
            raise RuntimeError(f"{build_name} replay exited {result.returncode}")
        observations = {"simulation_step": [], "state_snapshot": [], "frame_complete": [],
                        "video_publication": [], "host_stop": []}
        with trace.open(encoding="utf-8") as file:
            for line in file:
                event = json.loads(line)
                if event["event_type"] in observations:
                    kind = event["event_type"]
                    event.pop("host_ns", None)
                    if kind == "frame_complete":
                        event.pop("frame_id", None)
                    observations[kind].append(event)
        traces[build_name] = observations
    base = data["baseline"]
    moved = data["perturbed"]
    focus = [("_pts_set", "_secondveccar"), ("_pos_pt", "_ancv2"),
             ("_row_ctr_zs", "_mousebut")]
    report = {
        "common_data_symbols": len(base.keys() & moved.keys()),
        "moved_data_symbols": sum(base[n] != moved[n] for n in base.keys() & moved.keys()),
        "pair_distances": {
            name: {f"{a} to {b}": addresses[b] - addresses[a]
                   for a, b in focus if a in addresses and b in addresses}
            for name, addresses in data.items()
        },
        "observations": {name: {kind: len(rows) for kind, rows in trace.items()}
                         for name, trace in traces.items()},
        "difference": {},
    }
    for name in ("baseline-repeat", "perturbed"):
        differences = report["difference"][name] = {}
        for kind, baseline in traces["baseline"].items():
            candidate = traces[name][kind]
            if baseline == candidate:
                continue
            mismatch = [(i, sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k)))
                        for i, (a, b) in enumerate(zip(baseline, candidate)) if a != b]
            differences[kind] = {
                "lengths": [len(baseline), len(candidate)],
                "unequal_aligned_rows": len(mismatch),
                "first_aligned_difference": mismatch[0] if mismatch else None,
            }
            if kind == "frame_complete" and mismatch:
                i = mismatch[0][0]
                differences[kind]["first_step"] = baseline[i]["sim_step_id"]
                differences[kind]["first_game_frame"] = baseline[i]["game_frame"]
                differences[kind]["first_tick"] = baseline[i]["raw_tick_id"]
            if kind == "video_publication":
                differences[kind]["baseline_reasons"] = Counter(
                    row["publication_reason"] for row in baseline)
                differences[kind]["candidate_reasons"] = Counter(
                    row["publication_reason"] for row in candidate)
    (work / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=("baseline", "warnings", "x64", "perturbed", "address",
                                            "undefined", "undefined-trap", "compat", "strict-central",
                                            "sanitizer-smoke", "replay"))
    parser.add_argument("--gcc", type=Path)
    parser.add_argument("--sdl-root", type=Path)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--drawing-path", choices=("dirty_rects", "full"), default="dirty_rects")
    args = parser.parse_args()
    source = args.source_root.resolve()
    sys.path[:0] = [str(source / "port"), str(source / "tools/porting"), str(ROOT)]
    os.environ.setdefault("NUKED_OPL3_ROOT", str(ROOT / "build/dependencies/nuked-opl3"))
    global build, host_probe_modes
    build = importlib.import_module("build")
    host_probe_modes = importlib.import_module("host_probe_modes")
    if args.variant in {"compat", "strict-central"}:
        run_probe(args.variant)
    elif args.variant == "sanitizer-smoke":
        sanitizer_smoke()
    elif args.variant == "replay":
        run_replay(args.drawing_path)
    else:
        run_build(args)


if __name__ == "__main__":
    main()
