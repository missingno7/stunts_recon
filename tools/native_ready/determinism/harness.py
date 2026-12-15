"""Manual-clock simulation experiments against the normal SDL3 build."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache
import hashlib
from itertools import zip_longest
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from tools.porting.scenario_oracle import Script

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "build" / "workers" / "nr-determinism"
PREFIX = 1828
CORE_SIZE = 0x460
PROFILES = ("gameplay", "continuation", "state", "raw")
EXTERNAL = ("elaptm1", "sigframe", "g_rpl_init", "g_sgateopn",
            "pen_flag_count", "g_penaltytm")


@dataclass(frozen=True)
class Field:
    name: str
    offset: int
    width: int
    signed: bool = True


@lru_cache(maxsize=None)
def layout(kind):
    if kind in ("VECTOR", "VECTORLONG"):
        width = 2 if kind == "VECTOR" else 4
        axes = ("x", "y", "z") if width == 2 else ("lx", "ly", "lz")
        return tuple(Field(axis, i * width, width) for i, axis in enumerate(axes)), width * 3

    path = ROOT / ("game/carsim.c" if kind == "GAMESTATE" else "include/car.h")
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(encoding="latin-1"), flags=re.S)
    body = source.split(f"struct {kind} {{", 1)[1].split("};", 1)[0].strip()
    fields = []
    offset = 0
    lengths = {"char": 1, "short": 2, "long": 4,
               "I8": 1, "U8": 1, "I16S": 2, "U16S": 2, "I32": 4}
    for declaration in body.rstrip(";").split(";"):
        match = re.fullmatch(
            r"\s*(struct \w+|(?:unsigned )?\w+)\s+(\w+)(?:\[(\d+)\])?\s*",
            declaration)
        if not match:
            raise ValueError(f"{path}: unmapped {kind} field {declaration!r}")
        type_name, name, count = match.groups()
        if type_name.startswith("struct "):
            children, width = layout(type_name.split()[1])
        else:
            width = lengths[type_name.split()[-1]]
            signed = not (type_name.startswith("unsigned ") or type_name.startswith("U"))
            children = (Field("", 0, width, signed),)
        count = int(count or 1)
        if width > 1:
            offset += offset % 2
        for index in range(count):
            prefix = name if count == 1 else f"{name}[{index}]"
            fields.extend(Field(prefix + ("." + child.name if child.name else ""),
                                offset + index * width + child.offset,
                                child.width, child.signed) for child in children)
        offset += width * count
    expected = CORE_SIZE if kind == "GAMESTATE" else 0xD0
    if offset != expected:
        raise ValueError(f"{kind} layout has {offset} bytes, expected {expected}")
    return tuple(fields), offset


@lru_cache(maxsize=None)
def core_fields(profile):
    fields, _ = layout("GAMESTATE")
    visual_only = ("game_chase_camera_", "game_track_camera_index",
                   "game_player_guidance", "game_opponent_pass_side")
    checkpoint_metadata = ("kevinseed", "game_checkpoint_valid")
    excluded = visual_only + checkpoint_metadata
    if profile == "gameplay":
        excluded += ("game_debris_",)
    return tuple(field for field in fields
                 if field.name != "field_45F"
                 and not field.name.endswith((".field_B8", ".field_BA"))
                 and (profile == "state" or (
                     not field.name.endswith((".car_audio_flags", ".car_is_braking",
                                              ".car_is_accelerating")) and
                     not field.name.startswith(excluded))))


def read_rows(path):
    previous = None
    with path.open(encoding="ascii") as stream:
        for line in stream:
            row = json.loads(line)
            before = previous
            previous = row["step"]
            state = bytes.fromhex(row["core"])
            if (len(state) != CORE_SIZE or previous != int.from_bytes(state[0x140:0x142], "little")
                    or (before is not None and before + 1 != previous)
                    or len(bytes.fromhex(row["kevin"])) != 6
                    or len(row["race"]) != len(EXTERNAL)):
                raise ValueError(f"{path}: invalid or noncontiguous state at step {previous}")
            yield row


def field_values(row, profile):
    core = bytes.fromhex(row["core"])
    yield "input", bytes([row["input"]]), False
    if profile == "raw":
        for offset, byte in enumerate(core):
            yield f"core[0x{offset:03x}]", bytes([byte]), False
        return
    for field in core_fields(profile):
        yield field.name, core[field.offset:field.offset + field.width], field.signed
    if profile in ("continuation", "state"):
        for i, byte in enumerate(bytes.fromhex(row["kevin"])):
            yield f"kevin_live[{i}]", bytes([byte]), False
        indices = range(len(EXTERNAL)) if profile == "state" else (0, 1, 2, 3)
        for i in indices:
            yield EXTERNAL[i], row["race"][i].to_bytes(2, "little"), i >= 3


def digest(row, profile):
    value = hashlib.sha256(f"stunts-determinism-v1/{profile}\0".encode("ascii"))
    for name, raw, _ in field_values(row, profile):
        value.update(name.encode("ascii") + b"\0" + raw)
    return value.hexdigest()


def value_at(row, where, profile):
    for name, raw, signed in field_values(row, profile):
        if name == where:
            return int.from_bytes(raw, "little", signed=signed)
    return None


def compare(left, right, *, profile="gameplay", start=1, radius=2):
    if start < 1 or radius < 0:
        raise ValueError("comparison needs a positive start step and nonnegative radius")
    rows = (list(row for row in read_rows(path) if row["step"] >= start)
            for path in (left, right))
    reference, candidate = rows
    if not reference and not candidate:
        raise ValueError(f"both streams lack comparison rows starting at {start}")
    compared = 0
    for index, (a, b) in enumerate(zip_longest(reference, candidate)):
        if a is None or b is None or a["step"] != b["step"]:
            left_step, right_step = a and a["step"], b and b["step"]
            step = min(value for value in (left_step, right_step) if value is not None)
            return dict(equal=False, profile=profile, steps_compared=compared,
                        first_difference=dict(step=step, field="step", left=left_step,
                                              right=right_step))
        if index == 0 and a["step"] != start:
            raise ValueError(f"comparison starts at {a['step']}, requested {start}")
        compared += 1
        for (name, av, _), (_, bv, _) in zip(field_values(a, profile), field_values(b, profile)):
            if av == bv:
                continue
            def neighbours(records):
                return [dict(step=row["step"], input=row["input"], tick=row["tick"],
                             value=value_at(row, name, profile), sha256=digest(row, profile))
                        for row in records[max(0, index - radius):index + radius + 1]]
            return dict(equal=False, profile=profile, steps_compared=compared,
                        first_difference=dict(step=a["step"], field=name,
                                              left=value_at(a, name, profile),
                                              right=value_at(b, name, profile)),
                        neighbours=dict(left=neighbours(reference), right=neighbours(candidate)))
    return dict(equal=True, profile=profile, steps_compared=compared,
                last_sha256=digest(reference[-1], profile))


def read_tape(path, inputs=None):
    raw = path.read_bytes()
    if len(raw) < PREFIX:
        raise ValueError("truncated replay header or embedded track")
    if raw[22] not in (10, 20):
        raise ValueError("expected a 10 or 20 Hz replay")
    frames = int.from_bytes(raw[24:26], "little")
    if not 1 <= frames <= 12000 or len(raw) != PREFIX + frames:
        raise ValueError("invalid Stunts 1.1 replay extent")
    if inputs is None:
        return raw
    supplied = json.loads(inputs.read_text(encoding="utf-8"))
    if (not isinstance(supplied, list) or not 1 <= len(supplied) <= 12000 or
            any(type(value) is not int or not 0 <= value <= 255 for value in supplied)):
        raise ValueError("--inputs expects a JSON array of 1â€“12000 input bytes")
    return raw[:24] + len(supplied).to_bytes(2, "little") + raw[26:PREFIX] + bytes(supplied)


def write_boot_script(path):
    script = Script()
    script.intro()
    script.mouse(2, 0, 285, 140)
    script.key(2, 0, 28)
    script.mouse(13, 0, 0, 0, 3)
    for i, scan in enumerate((80, 80, 80, 28)):
        script.key(13, i, scan, 3)
    script.key(11, 0, 46)
    script.key(11, 1, 28)
    script.answer()
    script.write(path)


def run(executable, replay, output, *, assets=ROOT / "assets", steps=None, mode="direct",
        inputs=None, save_at=None, load=None, restore="race", kevin="010203040506",
        startup_seed=1, elapsed=0, draw_every=1, present_every=1, repeat=1, camera=0,
        detail=0, drawing="dirty_rects", renderer="faithful", window="960x720",
        audio="ad15", audio_output="none", audio_bank=None, host_trace=False, timeout=60):
    tape = read_tape(replay, inputs)
    count = len(tape) - PREFIX
    steps = count if steps is None else steps
    if not 1 <= steps <= count or save_at is not None and not 0 <= save_at < steps:
        raise ValueError("step/snapshot bounds exceed the replay extent")
    if mode == "race" and (save_at is not None or load is not None or elapsed):
        raise ValueError("snapshot and elapsed offsets require direct stepping")
    if audio_bank and (audio != "none" or audio_bank not in ("ad15", "pc15")):
        raise ValueError("audio bank aliasing requires the disabled driver and ad15 or pc15")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    isolated = output / "assets"
    isolated.mkdir()
    for path in assets.iterdir():
        if path.is_file() and path.name.upper() != "CORPUS.RPL":
            shutil.copyfile(path, isolated / path.name)
    if audio_bank:
        for path in isolated.iterdir():
            if (path.name[:2].lower() == audio_bank[:2] and
                    path.suffix.lower() in (".vce", ".sfx", ".kms", ".slb", ".dvc", ".dsf")):
                shutil.copyfile(path, isolated / ("NO" + path.name[2:]))
    (isolated / "CORPUS.RPL").write_bytes(tape)
    script = output / "input.json"
    write_boot_script(script)
    trace = output / "steps.jsonl"
    command = [
        str(executable.resolve()), f"--assets={isolated}", f"--input-script={script}",
        f"--config={output / 'config.json'}", f"--diagnostics-dir={output / 'diagnostics'}",
        "--hidden", "--clock=manual", f"--run-ticks={2500 + steps * 12}", "--test-auto-protection",
        f"--seed={startup_seed}", f"--detail-level={detail}", f"--drawing-path={drawing}",
        f"--renderer={renderer}", f"--window={window}", f"--audio={audio}",
        f"--audio-output={audio_output}", f"--determinism-mode={mode}",
        f"--determinism-trace={trace}", f"--determinism-steps={steps}",
        f"--determinism-kevin={kevin}", f"--determinism-draw-every={draw_every}",
        f"--determinism-present-every={present_every}", f"--determinism-repeat={repeat}",
        f"--determinism-camera={camera}", f"--determinism-elapsed={elapsed}",
    ]
    if host_trace:
        command.append(f"--trace={output / 'host.jsonl'}")
    if save_at is not None:
        command.extend((f"--determinism-save-frame={save_at}",
                        f"--determinism-save={output / 'snapshot.bin'}"))
    if load is not None:
        command.extend((f"--determinism-load={load.resolve()}", f"--determinism-restore={restore}"))
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    env["PATH"] = os.pathsep.join((r"C:\msys64\mingw32\bin", env.get("PATH", "")))
    with (output / "stdout.log").open("wb") as stdout, (output / "stderr.log").open("wb") as stderr:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                timeout=timeout, check=False)
    if result.returncode:
        raise ValueError(f"port exited {result.returncode}. See {output / 'stderr.log'}")
    rows = list(read_rows(trace))
    if (not rows or rows[-1]["step"] != steps or (load is None and rows[0]["step"] != 1)
            or any(tape[PREFIX + row["step"] - 1] != row["input"] for row in rows)
            or save_at is not None and not (output / "snapshot.bin").is_file()):
        raise ValueError(f"incomplete or unexpected step stream in {output}")
    summary = dict(schema="stunts-determinism-v1", first=rows[0]["step"], last=rows[-1]["step"],
                   tape_sha256=hashlib.sha256(tape).hexdigest(),
                   executable_sha256=hashlib.sha256(executable.read_bytes()).hexdigest(),
                   guest_draws=rows[-1]["draws"], first_tick=rows[0]["tick"],
                   last_tick=rows[-1]["tick"], command=command, audio_bank_alias=audio_bank,
                   hashes={profile: digest(rows[-1], profile) for profile in PROFILES})
    if host_trace:
        with (output / "host.jsonl").open(encoding="utf-8") as stream:
            events = list(map(json.loads, stream))
        presents = [event for event in events if event.get("event_type") == "host_present"]
        sink = [event for event in events if event.get("event_type") == "audio_sink"]
        if sink:
            summary["audio_sink"] = sink[-1]
        summary["host_presents"] = len(presents)
        summary["unique_presented_publications"] = len({event["frame_id"] for event in presents})
        summary["race_host_presents"] = sum(
            rows[0]["tick"] - 1 <= event["raw_tick_id"] < rows[-1]["tick"] for event in presents)
    (output / "receipt.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def batch(executable, replay, output, plan, *, assets, steps):
    variants = json.loads(plan.read_text(encoding="utf-8"))
    if not isinstance(variants, dict) or not variants:
        raise ValueError("batch plan must map case names to run settings")
    results = {}
    baseline = None
    for name, settings in variants.items():
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name) or not isinstance(settings, dict):
            raise ValueError(f"invalid batch entry {name!r}")
        for setting in ("inputs", "load"):
            if setting in settings:
                settings[setting] = plan.parent / settings[setting]
        try:
            result = run(executable, replay, output / name, assets=assets, steps=steps, **settings)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            results[name] = dict(error=str(error))
            continue
        trace = output / name / "steps.jsonl"
        if baseline is None:
            baseline = trace
        result["comparison"] = {profile: compare(baseline, trace, profile=profile)
                                for profile in PROFILES}
        results[name] = result
    output.mkdir(parents=True, exist_ok=True)
    (output / "batch.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, dest="executable",
                        default=ROOT / "build/sdl3/stunts.exe",
                        help="native executable for run and batch")
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "batch"):
        command = commands.add_parser(action)
        command.add_argument("replay", type=Path)
        command.add_argument("output", type=Path)
        command.add_argument("--exe", type=Path, dest="executable",
                             default=argparse.SUPPRESS,
                             help="override the native executable for this run")
        command.add_argument("--assets", type=Path, default=ROOT / "assets")
        command.add_argument("--steps", type=int)
    probe = commands.choices["run"]
    probe.add_argument("--mode", choices=("direct", "race", "stage"), default="direct",
                       help="direct (default) bypasses the race loop; race uses the playback "
                            "loop; stage is the isolated staging probe")
    probe.add_argument("--inputs", type=Path)
    probe.add_argument("--save-at", type=int)
    probe.add_argument("--load", type=Path)
    probe.add_argument("--restore", choices=("core", "checkpoint", "rng", "phase", "angle", "race"), default="race")
    probe.add_argument("--kevin", default="010203040506")
    probe.add_argument("--startup-seed", type=int, default=1)
    probe.add_argument("--elapsed", type=int, default=0)
    probe.add_argument("--camera", type=int, choices=range(4), default=0)
    probe.add_argument("--detail", type=int, choices=range(5), default=0)
    probe.add_argument("--drawing", choices=("dirty_rects", "full"), default="dirty_rects")
    probe.add_argument("--renderer", choices=("faithful", "modern", "projected"), default="faithful")
    probe.add_argument("--window", default="960x720")
    probe.add_argument("--audio", choices=("ad15", "pc15", "none"), default="ad15")
    probe.add_argument("--audio-output", choices=("none", "device"), default="none")
    probe.add_argument("--audio-bank", choices=("ad15", "pc15"), help="alias local resource names for --audio none")
    for option in ("draw-every", "present-every", "repeat"):
        probe.add_argument(f"--{option}", type=int, default=1)
    probe.add_argument("--host-trace", action="store_true")
    commands.choices["batch"].add_argument("plan", type=Path)
    comp = commands.add_parser("compare")
    comp.add_argument("left", type=Path)
    comp.add_argument("right", type=Path)
    comp.add_argument("--profile", default="gameplay", choices=PROFILES)
    comp.add_argument("--start", type=int, default=1)
    comp.add_argument("--radius", type=int, default=2)
    hashes = commands.add_parser("hashes")
    hashes.add_argument("trace", type=Path)
    hashes.add_argument("--profile", default="gameplay", choices=PROFILES)
    options = vars(parser.parse_args())
    action = options.pop("action")
    if action not in ("run", "batch"):
        options.pop("executable")
    try:
        if action == "hashes":
            for row in read_rows(options["trace"]):
                print(json.dumps(dict(step=row["step"], sha256=digest(row, options["profile"]))))
            return 0
        info = {"run": run, "batch": batch, "compare": compare}[action](**options)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(info, indent=2))
    if action == "batch" and any("error" in result for result in info.values()):
        return 2
    return int(action == "compare" and not info["equal"])


if __name__ == "__main__":
    sys.exit(main())
