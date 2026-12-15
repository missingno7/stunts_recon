"""Run the same two replay files and script with the private faithful build."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

if __package__:
    from .capture import ROOT, WORK, cases, prior, script, tape
else:
    from capture import ROOT, WORK, cases, prior, script, tape

FIX_WORK = ROOT / "build/workers/nr-routefix"


def run(folder, kind, audio, cycle, inspect=False, build=ROOT / "build/sdl3", arena=False):
    build = build.resolve()
    folder.mkdir(parents=True)
    shutil.copytree(build / "runtime/assets", folder / "assets")
    (folder / "assets/APRIOR.RPL").write_bytes(prior(cycle))
    (folder / "assets/CORPUS.RPL").write_bytes(tape(kind))
    script(folder / "input.json", cycle)
    (folder / "config.json").write_text(json.dumps(dict(manual_word_check=True,
        renderer="faithful", frame_rate=20, detail_level=0, drawing_path="dirty_rects")))
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    env["PATH"] = os.pathsep.join(("C:/msys64/mingw32/bin", "C:/tools/sdl3-3.4.16-i686/bin", env["PATH"]))
    steps = (8 if cycle else 0) + dict(row=170, branch=50, dead=155, drive=650)[kind]
    cmd = [build / "stunts.exe", "--assets=assets", "--config=config.json",
           "--diagnostics-dir=diagnostics", "--trace=trace.jsonl", "--input-script=input.json",
           f"--test-startup-seed={ROOT / 'tests/fixtures/sdl3/startup-seed.json'}",
           "--seed=1", "--clock=manual", f"--run-ticks={12000 if cycle == 3 else 2200}", "--audio-output=none",
           f"--stop-after-sim-steps={steps}", f"--audio={audio}"]
    if inspect:
        overlay = build / "host-build/overlay/game/trkscene.c"
        line = next(i + 1 for i, text in enumerate(overlay.read_text().splitlines(), 1)
                    if "port_classic_opponent_costs(res, tbl, route_costs);" in text)
        dialog = overlay.with_name("uires.c")
        check = next(i for i, text in enumerate(dialog.read_text().splitlines(), 1)
                     if "availmem() <= required" in text)
        allocator = """
set $i = 0
set $sum = 0
while $i < sizeof(s_allocations) / sizeof(s_allocations[0])
  if s_allocations[$i].live && s_allocations[$i].space == 0
    printf "live %05x %6u %s\\n", s_allocations[$i].linear, s_allocations[$i].padded_size, s_allocations[$i].owner
    set $sum = $sum + s_allocations[$i].padded_size
  end
  set $i = $i + 1
end
printf "sum %u\\n", $sum
""" if arena else ""
        (folder / "costs.gdb").write_text(f"""set pagination off
break uires.c:{check}
commands
silent
printf "window %d %u\\n", required, availmem()
{allocator}continue
end
break trkscene.c:{line}
commands
silent
dump binary memory costs.bin &route_costs[0] &route_costs[256]
continue
end
break initsim
commands
silent
dump binary memory td3.bin (char*)td3 (char*)td3+1802
continue
end
run
""")
        cmd = ["C:/msys64/mingw32/bin/gdb.exe", "-nx", "-q", "-batch",
               "-x", "costs.gdb", "--args", *cmd]
    with (folder / "run.log").open("w") as log:
        subprocess.run(cmd, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT,
                       timeout=90, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="production")
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build/sdl3")
    parser.add_argument("--case", action="append", choices=[name for name, *_ in cases()])
    parser.add_argument("--inspect", action="store_true", help="dump last native costs under i686 GDB")
    parser.add_argument("--arena", action="store_true", help="include native live spans at window checks")
    args = parser.parse_args()
    dest = (FIX_WORK / args.out).resolve()
    if FIX_WORK not in dest.parents:
        parser.error("choose a new directory inside the worker")
    for name, kind, audio, cycle in cases():
        if args.case and name not in args.case:
            continue
        print(name, flush=True)
        inspect = (args.inspect or args.arena) and kind in ("branch", "drive")
        run(dest / name, kind, audio, cycle, inspect, args.build_dir, args.arena)
