"""Run a semantic input fixture at original and SDL3 guest boundaries."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "layout/oracle.lock.json").is_file())
HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "docs/native-ready/data"
SCANS = (0x48, 0x50, 0x4B, 0x4D, 0x1E, 0x2C)
DEVICE = {"keyboard": 0, "mouse": 1, "joystick_keyboard_priority": 2}


def words(*values):
    return struct.pack("<" + "H" * len(values), *(value & 65535 for value in values))


def sample_arguments(operation):
    device = DEVICE[operation["device"]]
    steer = operation.get("steering", 0)
    x = 160 + steer + (18 if steer > 0 else -18 if steer < 0 else 0)
    throttle, brake = operation.get("throttle", False), operation.get("brake", False)
    digital = operation.get("digital_steering", 0)
    shift = operation.get("shift", 0)
    keys = ((0 if device == 1 else throttle | (brake << 1))
            | (4 if digital < 0 else 8 if digital > 0 else 0)
            | (16 if shift > 0 else 32 if shift < 0 else 0))
    return device, x, brake | (throttle << 1), keys


def encoded(script):
    yield str(script["start_frame"])
    for row in script["operations"]:
        op, frame = row["op"], row["frame"]
        if op == "sample":
            values = (0, frame, *sample_arguments(row))
        elif op == "finalize":
            values = (1, frame, row["angle"], row["speed_q8"], 0, 0)
        else:
            values = ({"pause": 2, "focus_lost": 3, "focus_gained": 4}[op], frame, 0, 0, 0, 0)
        yield " ".join(map(str, values))


def machine(script, assets):
    sys.path[:0] = [str(ROOT), str(ROOT / "build/python")]
    from tools.porting.diffharness import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.emulator import REGS, RealModeRunner
    from tools.porting.diffharness.oracle import OracleImage, dgroup_segment

    ds, tape_segment, tape_base = dgroup_segment(), 0x6000, 0x100
    tape, ring, pending, held = bytes([255]) * 80, bytes(64), bytes(64), bytes(90)
    tmr2 = script["start_frame"]
    x, buttons = 160, 0

    def int33(cpu):
        assert cpu.reg_read(REGS["ax"]) == 3
        for reg, value in (("bx", buttons), ("cx", 2 * x), ("dx", 100)):
            cpu.reg_write(REGS[reg], value)

    oracle = OracleImage.load(assets)
    runner = RealModeRunner(oracle, interrupt_handlers={0x33: int33})
    for row in script["operations"]:
        op, frame = row["op"], row["frame"]
        data = {
            0x8E64: words(frame), 0x9EBE: words(tape_base, tape_segment),
            0x8B22: ring, 0x8B7A: pending, 0x7592: words(tmr2),
            0x924C: words(tmr2), 0x9260: words(20), 0xA6AA: b"\1",
            0x926A: b"\0", 0xA642: words(0), 0xA2B4: words(0), 0x911A: b"\0",
        }
        routine, args = None, []
        if op == "sample":
            device, new_x, new_buttons, keys = sample_arguments(row)
            if device == 1:
                x, buttons = new_x, new_buttons
            keyboard = bytearray(90)
            for i, scan in enumerate(SCANS):
                keyboard[scan] = (keys >> i) & 1
            held = bytes(keyboard)
            data.update({
                0x182: bytes([device == 1]), 0x4690: bytes([device == 2]),
                0x446A: held, 0x4BAA: words(1), 0x43A2: words(0x50),
                0x43A8: words(0x50), 0x43C4: words(0),
            })
            routine, args = "moveeverything", [0]
        elif op == "finalize":
            data.update({0x8E96: words(row["angle"]), 0x8EA2: words(row["speed_q8"]),
                         0x9278: words(0x060A)})
            routine = "mousesteer"
        elif op == "pause":
            data.update({0xA642: words(2), 0x9D48: b"\1", 0x8B74: b"\0",
                         0xACF7: b"\0", 0x9274: words(0), 0x95AE: words(0),
                         0x8C84: words(0), 0x922C: words(5), 0x931A: words(1)})
            routine = "gameint"
        elif op == "focus_lost":
            # DOS equivalent of releasing each held key and mouse button.
            # DOS exposes no window-focus event to the game.
            keyboard = bytearray(held)
            for scan in SCANS:
                if keyboard[scan]:
                    irq = RealModeRunner(oracle, io_ports={0x60: scan | 0x80, 0x61: 0},
                                         writable_ports={0x20, 0x61})
                    state = irq.call(RoutineCase("focus break", "kb_int9_handler", [0x0202],
                        memory=[MemoryWrite(ds, 0x446A, keyboard)],
                        compare=[MemoryRegion("held", ds, 0x446A, 90)])).memory
                    keyboard[:] = state["held"]
            held, buttons = bytes(keyboard), 0
        if routine:
            state = runner.call(RoutineCase(op, routine, args, memory=[
                *(MemoryWrite(ds, offset, value) for offset, value in data.items()),
                MemoryWrite(tape_segment, tape_base, tape)], compare=[
                MemoryRegion("tape", tape_segment, tape_base, len(tape)),
                MemoryRegion("ring", ds, 0x8B22, len(ring)),
                MemoryRegion("flags", ds, 0x8B7A, len(pending)),
                MemoryRegion("tmr2", ds, 0x7592, 2),
            ])).memory
            tape, ring, pending = (state[key] for key in ("tape", "ring", "flags"))
            tmr2 = int.from_bytes(state["tmr2"], "little")
        yield [tape[frame], tmr2, held[0x1e], x, buttons,
               *[i for i, value in enumerate(pending) if value]]


def function(source, name):
    """Extract one definition from a generated C translation unit."""
    match = re.search(r"(?m)^[^;\n]*\b" + name + r"\([^;]*?\)\s*\{", source)
    if not match:
        raise ValueError(f"generated definition missing: {name}")
    end = match.end()
    nesting = 1
    while nesting:
        nesting += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[match.start():end]


def compile_probe(build, work, source, name, extra=()):
    host = build / "host-build"
    compiler = Path(json.loads((host / "compile-report.json").read_text())["compiler"])
    sdk = Path(os.environ.get("SDL3_ROOT", "C:/tools/sdl3-3.4.16-i686"))
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join((str(compiler.parent), str(sdk / "bin"), env.get("PATH", "")))
    env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", TEMP=str(work), TMP=str(work))
    destination = work / (name + ".c")
    destination.write_text(source, encoding="latin-1")
    executable = work / (name + ".exe")
    includes = [ROOT / "port", ROOT / "include", sdk / "include"]
    result = subprocess.run([str(compiler), "-std=gnu11", "-O0", "-DPORT_BUILD=1", "-Wno-error=incompatible-pointer-types",
        "-ffunction-sections", "-fdata-sections", *(f"-I{path}" for path in includes),
        str(destination), *map(str, extra), "-Wl,--gc-sections",
        f"-L{sdk / 'lib'}", "-lSDL3", "-o", str(executable)],
        cwd=work, env=env, text=True, capture_output=True, timeout=60)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return executable, env


def native(script, build, work):
    source = (build / "host-build/overlay/game/race.c").read_text(encoding="latin-1")
    windows = "\n".join(function(source, name) for name in ("gameint", "moveeverything", "mousesteer"))
    curve = re.search(r"I8 replay_axis_magnitude\[34\] = \{[^}]+\};", source).group()
    harness = (HERE / "live_input_probe.inc").read_text()
    executable, env = compile_probe(build, work, harness.replace("/* GENERATED WINDOWS */",
        curve + "\n" + windows), "race", [ROOT / "port/input.c"])
    result = subprocess.run([str(executable)], cwd=work, env=env, text=True,
                            input="\n".join(encoded(script)) + "\n", capture_output=True, timeout=10)
    if result.returncode:
        raise RuntimeError(result.stderr or f"native probe exited {result.returncode}")
    return [list(map(int, line.split())) for line in result.stdout.splitlines()]


def expected(script):
    tmr2, upshift = script["start_frame"], 0
    mouse_x, mouse_buttons = 160, 0
    for row in script["operations"]:
        if row["op"] == "sample":
            tmr2 += 1
            upshift = int(row.get("shift", 0) > 0)
            if row["device"] == "mouse":
                mouse_x, mouse_buttons = row["mouse_position_buttons"]
        elif row["op"] == "focus_lost":
            upshift = mouse_buttons = 0
        yield [row["expected"], tmr2, upshift, mouse_x, mouse_buttons, *row["pending"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", type=Path, default=DATA / "live-input-script.json")
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    script = json.loads(args.script.read_text())
    actual = dict(original=list(machine(script, args.assets)),
                  port=native(script, args.build.resolve(), args.work.resolve()),
                  expected=list(expected(script)))
    print(json.dumps(actual, indent=2))
    return int(not actual["original"] == actual["port"] == actual["expected"])


if __name__ == "__main__":
    raise SystemExit(main())





