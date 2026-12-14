"""Instrument dirty-rectangle extent in scratch copies of production objects."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from probe import GCC32, ROOT, SCRATCH

sys.path.insert(0, str(ROOT))
from tests.test_sdl3_replay_playback import RUN_TICKS, STARTUP_SEED, write_replay_input


def replace_option(args, option, path):
    args[args.index(option) + 1] = str(path)


def run_control(variant, expand):
    original = SCRATCH / variant
    work = SCRATCH / f"clip-{variant}-{'expanded' if expand else 'observed'}"
    work.mkdir(parents=True, exist_ok=True)
    records = json.loads((original / "compiler.json").read_text(encoding="utf-8"))
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    env["PATH"] = str(GCC32.parent) + os.pathsep + env.get("PATH", "")

    replacements = {}
    diagnostics = []
    for name in (("polygon", "render") if expand else ("polygon",)):
        record = next(row for row in records if row["kind"] == "object" and
                      Path(row["command"][row["command"].index("-c") + 1]).name == f"{name}.c")
        args = record["command"].copy()
        source = Path(args[args.index("-c") + 1])
        config = Path(args[args.index("-include", args.index("-include") + 1) + 1])
        text = source.read_text(encoding="latin-1")
        if name == "polygon":
            anchor = "arg_rect_array_ptr[*arg_rect_array_length_ptr] = *rect;"
            assert text.count(anchor) == 1
            text = "extern void nr_clip_overflow(int);\n" + text.replace(
                anchor,
                'if (arg_rect_array_ptr == rectclip && *arg_rect_array_length_ptr >= 15) {\n'
                '    nr_clip_overflow((int)*arg_rect_array_length_ptr);\n'
                '}\n' + anchor,
            )
        if expand:
            text = text.replace("rectclip[15]", "rectclip[45]")
            config_text = config.read_text(encoding="latin-1").replace("rectclip[15]", "rectclip[45]")
            config = work / config.name
            config.write_text(config_text, encoding="latin-1")
            args[args.index("-include", args.index("-include") + 1) + 1] = str(config)
        copy = work / source.name
        copy.write_text(text, encoding="latin-1")
        obj = work / f"{name}.o"
        replacements[args[args.index("-o") + 1]] = str(obj)
        replace_option(args, "-c", copy)
        replace_option(args, "-o", obj)
        result = subprocess.run(args, cwd=ROOT, env=env, text=True, errors="replace",
                                capture_output=True, timeout=60)
        diagnostics.append(result.stderr)
        if result.returncode:
            raise RuntimeError("\n".join(line for line in result.stderr.splitlines() if "error:" in line))

    monitor = work / "monitor.c"
    monitor.write_text(
        '#include <stdio.h>\n#include <stdlib.h>\n'
        'void nr_clip_overflow(int index) {\n'
        '    fprintf(stderr, "nr-portability rectclip index=%d\\n", index);\n'
        '    if (index >= 45) abort();\n'
        '}\n', encoding="ascii",
    )
    monitor_object = work / "monitor.o"
    subprocess.run([str(GCC32), "-c", str(monitor), "-o", str(monitor_object)],
                   env=env, check=True, timeout=30)
    args = next(row["command"] for row in records if row["kind"] == "link").copy()
    args.insert(1, str(monitor_object))
    args = [replacements.get(arg, arg) if not arg.startswith("-Wl,-Map,") else
            f"-Wl,-Map,{(work / 'link.map').as_posix()}" for arg in args]
    exe = work / "stunts.exe"
    replace_option(args, "-o", exe)
    subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=60)
    shutil.copyfile(original / "SDL3.dll", work / "SDL3.dll")
    trace = work / "trace.jsonl"
    event_script = work / "input.json"
    write_replay_input(event_script)
    result = subprocess.run([
        str(exe), f"--trace={trace}", f"--diagnostics-dir={work / 'diagnostics'}",
        f"--assets={ROOT / 'assets'}", f"--input-script={event_script}",
        f"--test-startup-seed={STARTUP_SEED}", "--test-auto-protection",
        "--clock=manual", f"--run-ticks={RUN_TICKS}", "--audio-output=none",
        "--drawing-path=dirty_rects",
    ], cwd=ROOT, env=env, capture_output=True, text=True, errors="replace", timeout=60)
    (work / "compiler.log").write_text("\n".join(diagnostics), encoding="utf-8")
    (work / "run.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    over = [int(line.split("=")[-1]) for line in result.stderr.splitlines()
            if line.startswith("nr-portability rectclip index=")]
    (work / "result.json").write_text(json.dumps({
        "variant": variant, "expanded": expand, "exit_code": result.returncode,
        "writes_at_or_above_15": len(over), "maximum_index": max(over, default=None),
    }, indent=2) + "\n", encoding="utf-8")
    print(variant, "expanded", expand, "exit", result.returncode,
          "writes at index >=15", len(over), "highest logged index", max(over, default=None))


if __name__ == "__main__":
    run_control(sys.argv[1], sys.argv[2] == "expanded")
