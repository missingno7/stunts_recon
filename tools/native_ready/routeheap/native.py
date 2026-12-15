"""Run the same two replay files and script with the private faithful build."""
import argparse
import json
import os
import shutil
import subprocess

from capture import ROOT, WORK, cases, prior, script, tape


def run(folder, kind, audio, cycle, inspect=False, build=WORK / "sdl3"):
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
        (folder / "costs.gdb").write_text(f"""set pagination off
break uires.c:{check}
commands
silent
printf "window %d %u\\n", required, availmem()
continue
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
    parser.add_argument("--out", default="native-evidence")
    parser.add_argument("--inspect", action="store_true", help="dump last native costs under i686 GDB")
    args = parser.parse_args()
    dest = (WORK / args.out).resolve()
    if WORK not in dest.parents:
        parser.error("choose a new directory inside the worker")
    for name, kind, audio, cycle in cases():
        print(name, flush=True)
        run(dest / name, kind, audio, cycle, args.inspect and kind in ("branch", "drive"))
