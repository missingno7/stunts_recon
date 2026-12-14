"""Attempt MSVC ASan compilation of the saved effective native source commands.

This compiles unchanged source/config views; it does not translate providers or
relax their declarations. A failing object is a bounded toolchain result, not a
runtime ASan result. Generated files stay in the worker's scratch directory.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "build/workers/nr-portability/msvc-native-asan"
DEFAULT_INPUT = ROOT / "build/workers/nr-portability/experiments/baseline/compiler.json"
VCVARS = Path("C:/Program Files/Microsoft Visual Studio/18/Community/VC/Auxiliary/Build/vcvars32.bat")


def configured(inputs, atomics, reuse):
    records = []
    receipt = "compiler-atomics.json" if atomics else "compiler.json"
    if reuse:
        records = json.loads((WORK / receipt).read_text(encoding="utf-8"))
        for row in records:
            if row["returncode"] or not Path(row["command"][-1][3:]).is_file():
                raise RuntimeError("Cannot reuse failed or absent object")
    for index, row in enumerate([] if reuse else json.loads(inputs.read_text(encoding="utf-8"))):
        if row["kind"] != "object":
            continue
        command = row["command"]
        source = Path(command[command.index("-c") + 1])
        args = ["cl", "/nologo", "/std:c11", "/fsanitize=address", "/Z7", "/W4", "/c"]
        if atomics:
            args.append("/experimental:c11atomics")
        for i, value in enumerate(command):
            if value in ("-I", "-include"):
                args.append(("/I" if value == "-I" else "/FI") + command[i + 1])
            elif value.startswith("-D"):
                args.append("/D" + value[2:])
        args += [str(source), f"/Fo{WORK / (str(index) + '_' + source.stem + '.obj')}"]
        result = subprocess.run(args, cwd=WORK, capture_output=True, text=True,
                                errors="replace", timeout=60)
        records.append({"source": str(source), "command": args, "returncode": result.returncode,
                        "stdout": result.stdout, "stderr": result.stderr})
    (WORK / receipt).write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    failed = [r for r in records if r["returncode"]]
    print(f"MSVC ASan effective native objects: {len(records) - len(failed)}/{len(records)} compiled")
    for row in failed:
        print(Path(row["source"]).name, " | ".join(
            line for line in (row["stdout"] + row["stderr"]).splitlines() if "error " in line)[:800])
    if failed:
        print("No native link/run attempted")
    else:
        objects = [r["command"][-1][3:] for r in records]
        libraries = Path("C:/tools/sdl3-3.4.16-i686/lib/libSDL3.dll.a")
        exe = WORK / "stunts.exe"
        args = ["cl", "/nologo", "/fsanitize=address", *objects, str(libraries), "/Fe" + str(exe),
                "/link", "/DEBUG", "/MAP:" + str(WORK / "link.map")]
        link = subprocess.run(args, cwd=WORK, capture_output=True, text=True,
                              errors="replace", timeout=60)
        report = {"command": args, "returncode": link.returncode,
                  "output": link.stdout + link.stderr}
        (WORK / "link.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("MSVC ASan link", link.returncode, report["output"][:2000])
        if link.returncode == 0:
            sys.path.insert(0, str(ROOT))
            from tests.test_sdl3_replay_playback import RUN_TICKS, STARTUP_SEED, write_replay_input
            shutil.copyfile(inputs.parent / "SDL3.dll", WORK / "SDL3.dll")
            script = WORK / "input.json"
            write_replay_input(script)
            command = [str(exe), f"--assets={ROOT / 'assets'}", f"--input-script={script}",
                       f"--test-startup-seed={STARTUP_SEED}", "--test-auto-protection",
                       "--clock=manual", f"--run-ticks={RUN_TICKS}", "--audio-output=none",
                       f"--diagnostics-dir={WORK / 'diagnostics'}"]
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
            run = subprocess.run(command, cwd=WORK, env=env, capture_output=True, text=True,
                                 errors="replace", timeout=60)
            report = {"command": command, "returncode": run.returncode,
                      "output": run.stdout + run.stderr}
            (WORK / "replay.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print("MSVC ASan replay", run.returncode, report["output"][:1600])
    run_arithmetic()


def run_arithmetic():
    arithmetic = ROOT / "tools/native_ready/portability/arithmetic_probe.c"
    command = ["cl", "/nologo", "/std:c11", "/fsanitize=address", "/Z7", "/W4",
               "/I" + str(arithmetic.parent / "include"), str(arithmetic),
               "/Fo" + str(WORK / "arithmetic.obj"), "/Fe" + str(WORK / "arithmetic.exe")]
    build = subprocess.run(command, cwd=WORK, capture_output=True, text=True,
                           errors="replace", timeout=60)
    run = None
    if build.returncode == 0:
        run = subprocess.run([str(WORK / "arithmetic.exe")], cwd=WORK, capture_output=True,
                             text=True, errors="replace", timeout=30)
    result = {"build_command": command, "build_exit": build.returncode,
              "build_output": build.stdout + build.stderr,
              "run_exit": run.returncode if run else None,
              "run_output": run.stdout + run.stderr if run else None}
    (WORK / "arithmetic-result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("MSVC ASan arithmetic", result["build_exit"], result["run_exit"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--configured", action="store_true")
    parser.add_argument("--atomics", action="store_true", help="Enable MSVC experimental C11 atomics")
    parser.add_argument("--reuse-objects", action="store_true", help="Relink previously successful scratch objects")
    parser.add_argument("--arithmetic-only", action="store_true", help="Compile/run only the portable arithmetic program")
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    if args.configured:
        if args.arithmetic_only:
            run_arithmetic()
        else:
            configured(args.inputs, args.atomics, args.reuse_objects)
    elif os.name != "nt" or not VCVARS.is_file():
        print("MSVC x86 environment unavailable")
        sys.exit(2)
    else:
        batch = WORK / "run.bat"
        batch.write_text('@echo off\ncall "' + str(VCVARS) + '" >nul\n'
                         'if errorlevel 1 exit /b 1\n"' + sys.executable + '" "' +
                         str(Path(__file__).resolve()) + '" --configured --inputs "' +
                         str(args.inputs.resolve()) + '"' + (' --atomics' if args.atomics else '') +
                         (' --reuse-objects' if args.reuse_objects else '') +
                         (' --arithmetic-only' if args.arithmetic_only else '') +
                         '\n', encoding="utf-8")
        result = subprocess.run(["cmd.exe", "/d", "/c", str(batch)], cwd=WORK,
                                capture_output=True, text=True, errors="replace", timeout=180)
        name = "run-arithmetic.log" if args.arithmetic_only else "run-atomics.log" if args.atomics else "run.log"
        (WORK / name).write_text(result.stdout + result.stderr, encoding="utf-8")
        print(result.stdout + result.stderr, end="")
        sys.exit(result.returncode)
