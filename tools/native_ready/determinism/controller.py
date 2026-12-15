"""Replay controller capture using one semantic input script on DOS and SDL3."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

from tools.porting import boundary_bindings
from tools.porting.original_tick_oracle import capture
from tools.porting.scenario_oracle import Script

from .harness import CORE_SIZE, PREFIX, ROOT, digest, layout, read_tape, run

GDB = Path("C:/msys64/mingw32/bin/gdb.exe")
LOAD_BASE = 0x8240
META_START = 0x2B8F2
META_END = 0x36468
FIRST_TAPE = (0, 0, 1, 1)


def mouse(script, frame, x, buttons):
    script.event(6, frame, "dos.mouse.normalized", dict(u=x / 320, v=0.25, buttons=buttons))


def live_script(path):
    s = Script()
    s.intro()
    s.key(2, 0, 28)
    s.answer()
    s.key(6, 2, 50)  # M enables mouse driving during staging.
    s.key(13, 0, 28, 4)
    mouse(s, 50, 188, 2)  # End staging through the controller's mouse-button path.
    mouse(s, 51, 130, 1)
    mouse(s, 90, 160, 0)
    s.key(6, 620, 1)
    for visit in (1, 2):
        s.mouse(22, 0, 130, 184, visit)
        s.key(22, 0, 28, visit)
    s.mouse(22, 0, 130, 164, 3)
    s.key(22, 0, 28, 3)
    for visit, keys in [(5, (80, 80, 28)), (6, (80, 28)), (7, (80, 80, 80, 80, 28))]:
        s.mouse(13, 0, 0, 0, visit)
        for at, scan in enumerate(keys):
            s.key(13, at, scan, visit)
    mouse(s, 624, 194, 2)
    mouse(s, 628, 160, 0)
    s.key(6, 636, 1)
    s.key(22, 0, 1, 4)
    s.text(2, [46, 38, 24, 31, 22, 19, 18])  # CLOSURE.RPL
    s.point(24, 0xFFFFFFFF, "saved", stop=True)
    s.write(path)


def load_script(path):
    s = Script()
    s.intro()
    s.mouse(2, 0, 285, 140)
    s.key(2, 0, 28)
    s.mouse(13, 0, 0, 0, 3)
    for at, scan in enumerate((80, 80, 80, 28)):
        s.key(13, at, scan, 3)
    s.key(11, 0, 46)
    s.key(11, 1, 28)
    s.answer()
    s.point(22, 0, "loaded", stop=True)
    s.write(path)


def stage_script(path):
    s = Script()
    s.intro()
    s.key(2, 0, 28)
    s.answer()
    s.write(path)


def memory_symbols():
    return {name.lstrip("_"): record["load_address"] for name, record in
            json.loads((ROOT / "layout/data-symbols.json").read_text())["symbols"].items()}


def dos_capture(out, script, dosbox, *, replay=None, ticks=5000, step_limit=0):
    # These are instructions inside the locked routine extents. At 0701B AL
    # contains the byte just loaded at 07018. At 07073 SI/ES:DI name the copy.
    # The next instruction is REP MOVSW, which can visit its PC per word.
    taps = {
        "input": (0x0701B,), "copy": (0x07073,),
        "finished": (0x070F5, 0x071CA, 0x071E6),
        "seeked": (0x06FFA, 0x07007), "init": (0x06F39,), "logo": (0x093FA,),
    }
    image = boundary_bindings.OracleImage.load().load_image
    expected = {0x0701B: "8846fc", 0x07073: "b93002f2a5", 0x093F5: "c606199102"}
    for address, encoding in expected.items():
        if not image[address:].startswith(bytes.fromhex(encoding)):
            raise ValueError(f"observer instruction mismatch at {address:#x}")
    commands = [
        f"0 on_exec lin {LOAD_BASE + address:x} 2048 dump {LOAD_BASE + META_START:x} "
        f"{META_END - META_START:x} {label}-{address:x}"
        for label, offsets in taps.items() for address in offsets
    ]
    commands.extend((
        f"0 on_exec lin {LOAD_BASE + 0x06F3A:x} 32 dump ss:sp+4 2 seek-target",
        f"0 on_exec lin {LOAD_BASE + 0x06B02:x} 32 dump ss:sp+4 2 init-argument",
    ))
    write_text = Path.write_text
    configure = boundary_bindings.configuration

    def add_commands(path, content, *args, **kwargs):
        if path == out / "safety.txt":
            content = "\n".join(commands) + "\n" + content
        return write_text(path, content, *args, **kwargs)

    def compact_bindings(*args):
        lines, rows = configure(*args)
        return [line for line in lines if not line.startswith(("BC ", "BF ", "BR ", "BG "))], rows

    with patch.object(Path, "write_text", add_commands), patch.object(
            boundary_bindings, "configuration", compact_bindings):
        capture(SimpleNamespace(output=out, script=script, dosbox=dosbox, ticks=ticks, audio="ad15",
                                cycles=30000, timeout=150 if ticks > 6000 else 100,
                                frames=0, steps=step_limit, boundaries=True,
                                graphics=False, no_rasters=True, replay=replay))
    with (out / "original.jsonl").open(encoding="utf-8") as stream:
        attached = next(row for row in map(json.loads, stream) if row["kind"] == "attached")
    if attached["load_segment"] * 16 != LOAD_BASE:
        raise ValueError(f"unexpected DOS load base in {out}")


def native_capture(out, script, executable, gdb, assets, *, replay=None):
    out.mkdir()
    isolated = out / "assets"
    shutil.copytree(assets, isolated, ignore=shutil.ignore_patterns("diagnostics", "saves"))
    if replay:
        shutil.copyfile(replay, isolated / "CORPUS.RPL")
    config = out / "config.json"
    config.write_text(json.dumps(dict(manual_word_check=True, renderer="faithful", frame_rate=20,
                                      detail_level=0, drawing_path="dirty_rects")), encoding="utf-8")
    options = [
        f"--assets={isolated.as_posix()}", f"--config={config.as_posix()}",
        f"--trace={(out / 'trace.jsonl').as_posix()}", f"--input-script={script.as_posix()}",
        f"--diagnostics-dir={(out / 'diagnostics').as_posix()}",
        f"--test-startup-seed={(ROOT / 'tests/fixtures/sdl3/startup-seed.json').as_posix()}",
        "--seed=1", "--clock=manual", "--run-ticks=5000", "--hidden", "--audio-output=none",
    ]
    # Debugger breakpoints observe the existing wrapper and original calls.
    # port_trace_sim_step runs after the update, before the next tick.
    meta = ('core.game_frame, tmr2, elaptm1, gm_playmode, (unsigned char)core.game_inputmode, '
            'globalgamesettings.game_recordedframes, g_cvxintvl, rate_frame, '
            'g_rpl_init, g_sgateopn, sigframe, mousedrive')
    seed = ", ".join(f"(unsigned char)randomseeds[{i}]" for i in range(6))
    script_lines = ["set pagination off", "set confirm off"]
    for function, kind, value in (
        ("movesim", "input", "(unsigned char)g_tdreplay16buf[core.game_frame]"),
        ("port_trace_sim_step", "finished", "-1"),
        ("gotosim", "seek-target", "(unsigned short)frame"),
        ("port_classic_checkpoint", "slot", "(unsigned int)index"),
    ):
        script_lines.extend([
            f"break {function}", "commands", "silent",
            f'printf "nr {kind} %d %d %d %d %d %d %d %d %d %d %d %d %d '
            f'%02x%02x%02x%02x%02x%02x\\n", {value}, {meta}, {seed}',
            "continue", "end",
        ])
    script_lines.append("run " + " ".join(f'"{option}"' for option in options))
    debugger_script = out / "debugger.txt"
    debugger_script.write_text("\n".join(script_lines) + "\n", encoding="ascii", newline="\n")
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    env["PATH"] = os.pathsep.join((str(gdb.parent), "C:/msys64/mingw32/bin", env.get("PATH", "")))
    with (out / "run.log").open("wb") as stream:
        subprocess.run([gdb, "-n", "-batch", "-x", debugger_script, executable], cwd=out,
                       env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=100, check=True)
    if not (out / "trace.jsonl").is_file():
        raise ValueError(f"GDB did not observe the native process in {out}")


def decode_dos(out):
    symbols = memory_symbols()

    def collect(path):
        receipt = json.loads(path.read_text(encoding="utf-8"))
        start = int(receipt["dump_address"], 16) - LOAD_BASE
        image = path.with_suffix(".bin").read_bytes()
        kind = path.name.split(".")[0]
        row = dict(kind=kind, time=receipt["emulated_ms"])
        if kind in ("seek-target", "init-argument"):
            row["value"] = int.from_bytes(image, "little", signed=kind == "init-argument")
            return row

        def raw(name, width, extra=0):
            at = symbols[name] - start + extra
            value = image[at:at + width]
            if at < 0 or len(value) != width:
                raise ValueError(f"incomplete {name} capture in {path}")
            return value

        def number(name, width=2, extra=0):
            return int.from_bytes(raw(name, width, extra), "little")

        core = raw("state", CORE_SIZE)
        row.update(
            core=core.hex(), frame=struct.unpack_from("<H", core, 0x140)[0],
            tmr2=number("tmr2"), elapsed=number("elaptm1"), mode=number("gm_playmode", 1),
            input_mode=core[0x3F5], recorded=number("globalgamesettings", extra=24),
            interval=number("g_cvxintvl"), rate=number("rate_frame"),
            phase=number("g_rpl_init", 1), gate=number("g_sgateopn"),
            signal=number("sigframe", 1),
            attract=number("menutimeout", 1) if start <= symbols["menutimeout"] else None,
            mouse=number("mousedrive", 1) if start <= symbols["mousedrive"] else None,
            kevin=raw("randomseeds", 6).hex(), geometry=[
                number("idxtrk", 1), number("tagtrk", 1), number("g_hillf", 1),
                number("st_hdg"),
            ],
        )
        regs = receipt["registers"]
        row["race"] = [row["elapsed"], row["signal"], row["phase"], row["gate"],
                       number("pen_flag_count", 1), number("g_penaltytm")]
        if kind.startswith("input-"):
            row["value"] = int(regs["eax"], 16) & 255
            if row["frame"] != int(regs["ebx"], 16) & 0xFFFF:
                raise ValueError(f"input read cursor mismatch in {path}")
        if kind.startswith("copy-"):
            offset, segment = struct.unpack("<HH", raw("cvxs_a", 4))
            destination = int(regs["es"], 16) * 16 + (int(regs["edi"], 16) & 0xFFFF)
            relative = destination - (segment * 16 + offset)
            if relative % CORE_SIZE or relative // CORE_SIZE != row["frame"] // row["interval"]:
                raise ValueError(f"checkpoint destination mismatch in {path}")
            row["slot"] = relative // CORE_SIZE
            row["destination"] = destination
            first = number("resptr1") + 0x2B770 - start
            last = number("resptr2") + 0x2B770 - start
            if 0 <= first <= last <= len(image) - 18 and (last - first) % 18 == 0:
                row["low_arena"] = [
                    [image[i:i + 12].split(b"\0")[0].decode("ascii"),
                     *struct.unpack_from("<HHH", image, i + 12)]
                    for i in range(first, last + 1, 18)
                ]
        return row

    patterns = ("input-*", "copy-*", "finished-*", "seek*", "init-*", "logo-*")
    return sorted((collect(path) for pattern in patterns for path in out.glob(pattern + ".*.json")),
                  key=lambda row: row["time"])


def native_rows(out):
    fields = ("value", "frame", "tmr2", "elapsed", "mode", "input_mode", "recorded",
              "interval", "rate", "phase", "gate", "signal", "mouse")
    with (out / "run.log").open(encoding="utf-8", errors="replace") as stream:
        rows = [dict(kind=kind, **dict(zip(fields, map(int, values), strict=True)), kevin=kevin)
                for line in stream if line.startswith("nr ")
                for _, kind, *values, kevin in [line.split()]]
    with (out / "trace.jsonl").open(encoding="utf-8") as stream:
        cores = [row["bytes_hex"] for row in map(json.loads, stream)
                 if row["event_type"] == "state_snapshot"]
    finished = [row for row in rows if row["kind"] == "finished"]
    for row, core in zip(finished, cores, strict=True):
        row["core"] = core
    return rows


def steps(rows):
    out = []
    entry = None
    seeks = []
    pending_seek = None
    for row in rows:
        kind = row["kind"].split("-")[0]
        if kind == "input":
            if entry is not None:
                raise ValueError("two input reads without a completed step")
            entry = row
        elif kind == "finished":
            if entry is None or entry["frame"] + 1 != row["frame"]:
                raise ValueError("step input and completed frame disagree")
            out.append(dict(step=row["frame"], input=entry["value"], mode=row["mode"],
                            core=row["core"], kevin=row["kevin"], checkpoint=entry.get("checkpoint"),
                            tmr2=row["tmr2"], recorded=row["recorded"],
                            true_frame=row["frame"] + row["elapsed"],
                            phase=row["phase"], gate=row["gate"], rate=row["rate"],
                            signal=row["signal"], input_mode=row["input_mode"], mouse=row["mouse"]))
            if pending_seek is not None:
                pending_seek["first_step_index"] = len(out) - 1
                pending_seek["first_old_frame"] = entry["frame"]
                seeks.append(pending_seek)
                pending_seek = None
            entry = None
        elif row["kind"] == "seek-target":
            pending_seek = dict(target=row["value"])
        elif kind == "seeked" and pending_seek is not None:
            pending_seek["returned_frame"] = row["frame"]
            if row["kind"] == "seeked-6ffa":
                pending_seek.update(restored_frame=row["frame"], kevin=row["kevin"])
        elif kind == "copy" or row["kind"] == "slot":
            slot = row["slot"] if kind == "copy" else row["value"]
            if entry is not None:
                entry["checkpoint"] = slot
            elif pending_seek is not None and row["kind"] == "slot":
                pending_seek.setdefault("slot", slot)
    if entry is not None:
        raise ValueError("unfinished step capture")
    return out, seeks


def first_fields(row):
    names = (
        "game_frame", "game_inputmode", "game_checkpoint_valid", "game_speed_frame_sum",
        "game_chase_camera_pos[0].x", "game_chase_camera_pos[0].y",
        "game_chase_camera_pos[0].z",
        "playerstate.car_posWorld1.lx", "playerstate.car_posWorld1.ly",
        "playerstate.car_posWorld1.lz", "playerstate.car_rotate.x",
        "playerstate.car_rotate.y", "playerstate.car_rotate.z",
        "playerstate.car_currpm", "playerstate.car_speed2", "playerstate.car_current_gear",
        "playerstate.car_36MwhlAngle",
        "playerstate.car_route_center.x", "playerstate.car_route_center.y",
        "playerstate.car_route_center.z", "playerstate.car_route_point_index",
        "opponentstate.car_posWorld1.lx", "opponentstate.car_posWorld1.ly",
        "opponentstate.car_posWorld1.lz",
    )
    core = bytes.fromhex(row["core"])
    return {f.name: int.from_bytes(core[f.offset:f.offset + f.width], "little", signed=f.signed)
            for f in layout("GAMESTATE")[0] if f.name in names}


def sample(row):
    return {key: value for key, value in row.items() if key != "core"} | {
        "gameplay_sha256": digest(row, "gameplay"),
        "raw_sha256": digest(row, "raw"),
        "fields": first_fields(row),
    }


def compare_steps(original, native):
    keys = ("step", "input", "mode", "kevin", "tmr2", "recorded", "true_frame",
            "phase", "gate", "rate", "signal", "input_mode", "mouse", "checkpoint")
    if not original or not native:
        raise ValueError("the controller capture has no steps")
    match = Counter()
    first = {}
    for i, (a, b) in enumerate(zip(original, native)):
        for key in (*keys, "gameplay", "raw"):
            if key == "mouse" and a[key] is None:
                continue
            if key == "raw" and raw_agrees(a, b):
                match[key] += 1
                continue
            left = digest(a, key) if key in ("gameplay", "raw") else a[key]
            right = digest(b, key) if key in ("gameplay", "raw") else b[key]
            if key != "raw" and left == right:
                match[key] += 1
                continue
            if key in first:
                continue
            changed = dict(ordinal=i + 1, original=left, native=right)
            if key in ("gameplay", "raw"):
                af, bf = first_fields(a), first_fields(b)
                changed["selected_field_differences"] = {
                    name: [af[name], bf[name]] for name in af if af[name] != bf[name]}
            if key == "raw":
                changed["first_core_byte_offset"] = next((
                    at for at, (left_byte, right_byte) in
                    enumerate(zip(bytes.fromhex(a["core"]), bytes.fromhex(b["core"]), strict=True))
                    if left_byte != right_byte), None)
            first[key] = changed
    return dict(counts=[len(original), len(native)], equal_counts=dict(match), first_difference=first)


def raw_agrees(original, native):
    return original["input"] == native["input"] and original["core"] == native["core"]


def arena_overwrites(copy):
    base = copy["destination"]
    start, end = 20 * CORE_SIZE, 40 * CORE_SIZE
    result = []
    for name, paragraphs, segment, flags in copy["low_arena"]:
        lo = max(start, segment * 16 - base)
        hi = min(end, (segment + paragraphs) * 16 - base)
        if flags == 2 and lo < hi:
            result.append(dict(resource=name, first=lo, end=hi))
    if (not result or result[0]["resource"] != "cvx" or result[0]["first"] != start
            or result[-1]["end"] != end
            or any(a["end"] != b["first"] for a, b in zip(result, result[1:]))):
        raise ValueError("race allocation does not account for the full adjacent checkpoint span")
    return result


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def combined_report(out, executable, assets):
    dos = decode_dos(out / "controller-dos")
    org, org_seeks = steps(dos)
    nat, nat_seeks = steps(native_rows(out / "controller-native"))
    old, old_seeks = steps(decode_dos(out / "restore-dos"))
    new, _ = steps(native_rows(out / "restore-native"))
    original_save = out / "controller-dos/assets/CLOSURE.RPL"
    native_save = out / "controller-native/saves/closure.rpl"
    tapes = read_tape(original_save), read_tape(native_save)
    basic = decode_dos(out / "first-dos")
    setup = steps(basic)[0]
    copy = next(row for row in basic if row["kind"].startswith("copy"))
    stage_copy = next(row for row in dos if row["kind"].startswith("copy"))
    logo = next(row for row in decode_dos(out / "logo-dos") if row["kind"].startswith("logo"))
    arena = next(row for row in decode_dos(out / "arena10-dos") if row["kind"].startswith("copy"))
    if arena["rate"] != 10 or arena_overwrites(arena) != arena_overwrites(stage_copy):
        raise ValueError("the 10 Hz loaded profile uses a different adjacent allocation span")
    stage_steps = [row for row in org if row["mode"] == 1]
    native_stage = [row for row in nat if row["mode"] == 1]
    active_steps = [row for row in org if row["mode"] != 1]
    native_active = [row for row in nat if row["mode"] != 1]
    if ([s["target"] for s in org_seeks] != [620, 619] or
            [s["target"] for s in nat_seeks] != [620, 619]):
        raise ValueError("the controller did not perform both nonzero seeks")
    if [row["input"] for row in setup] != list(FIRST_TAPE):
        raise ValueError("the worked fixture did not consume its complete tape")
    if len(old) != len(tapes[0]) - PREFIX or len(new) != len(tapes[1]) - PREFIX:
        raise ValueError("fresh load did not replay the complete saved tape")
    def pre_copy(row):
        return {key: row[key] for key in ("frame", "slot", "kevin", "geometry", "phase", "gate")} | {
            "core_sha256": hashlib.sha256(bytes.fromhex(row["core"])).hexdigest(),
            "fields": first_fields(row),
        }

    result = dict(
        scope="One DEFAULT live session and its fresh-process replay load",
        live_track_sha256=hash_file(assets / "DEFAULT.TRK"),
        original_save_sha256=hash_file(original_save), native_save_sha256=hash_file(native_save),
        executable_sha256=hash_file(executable),
        save_identical=tapes[0] == tapes[1],
        stage=compare_steps(stage_steps, native_stage),
        live_and_seeks=compare_steps(active_steps, native_active),
        fresh_load=compare_steps(old, new),
        seeks={
            label: [seek | {"first_state": sample(rows[seek["first_step_index"]])}
                    for seek in seeks]
            for label, rows, seeks in (("original", org, org_seeks), ("native", nat, nat_seeks))
        },
        boundaries={
            label: {
                "first_live": sample(next(row for row in rows if row["mode"] == 0)),
                "before_seek": sample(rows[seeks[0]["first_step_index"] - 1]),
                "after_first_seek": sample(rows[seeks[1]["first_step_index"] - 1]),
                "after_second_seek": sample(next(row for row in rows[seeks[1]["first_step_index"]:]
                                                  if row["mode"] == 2 and row["step"] == 619)),
                "first_continued": sample(next(row for row in rows[seeks[1]["first_step_index"]:]
                                                if row["mode"] == 0)),
                "last_before_save": sample(rows[-1]),
            }
            for label, rows, seeks in (("original", org, org_seeks), ("native", nat, nat_seeks))
        },
        first_after_fresh_load=[sample(old[0]), sample(new[0])],
        first_after_fresh_load_seek=old_seeks,
        first_commit=dict(
            stock_replay_sha256=hash_file(assets / "DEFAULT.RPL"),
            short_replay_sha256=hash_file(out / "first.rpl"),
            original_playback=[sample(row) for row in setup],
            playback_pre_copy=pre_copy(copy),
            original_stage=sample(stage_steps[0]),
            native_stage=sample(native_stage[0]),
            stage_pre_copy=pre_copy(stage_copy),
        ),
        original_mode_two=dict(input_mode=logo["input_mode"], frame=logo["frame"],
                               kevin=logo["kevin"], instruction="093f5"),
        dos_arena_10hz=dict(checkpoint_base=arena["destination"],
                            tape_sha256=hash_file(out / "arena10.rpl"),
                            adjacent_allocations=arena_overwrites(arena)),
    )
    if (out / "demo-dos").is_dir():
        demo = decode_dos(out / "demo-dos")
        result["original_attract_demo"] = [
            {name: row[name] for name in ("frame", "mode", "input_mode", "attract", "kevin")}
            for row in demo if row["kind"].startswith("finished")
        ]
    if (out / "stage-natural").is_dir():
        staged = steps(decode_dos(out / "stage-natural"))[0]
        result["natural_stage"] = {
            "last_staged": sample([row for row in staged if row["mode"] == 1][-1]),
            "first_neutral_live": [sample(row) for row in staged if row["mode"] == 0][:3],
        }
    direct = out / "first-direct/steps.jsonl"
    if direct.is_file():
        with direct.open(encoding="utf-8") as stream:
            rows = list(map(json.loads, stream))
        result["first_commit"]["native_direct"] = [
            {"step": row["step"], "input": row["input"], "kevin": row["kevin"],
             "tick": row["tick"], "draws": row["draws"], "fields": first_fields(row),
             "matches_original_raw": raw_agrees(expected, row)}
            for row, expected in zip(rows, setup, strict=True)
        ]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--dosbox", type=Path)
    parser.add_argument("--gdb", type=Path, default=GDB)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets",
                        help="native asset directory, with DOS using the repository's locked assets")
    parser.add_argument("--demo", action="store_true", help="also wait through the DOS menu idle timeout")
    parser.add_argument("--natural-stage", action="store_true",
                        help="also capture the automatic gate approach without any live controls")
    parser.add_argument("--summarize", action="store_true", help="read existing captures")
    args = parser.parse_args(argv)
    out, exe, assets = args.output.resolve(), args.exe.resolve(), args.assets.resolve()
    if not args.summarize:
        if not args.dosbox:
            parser.error("--dosbox is required when generating captures")
        dosbox = args.dosbox.resolve()
        out.mkdir(parents=True, exist_ok=False)
        live, restore, intro = (out / f"{name}.json" for name in ("live", "load", "logo"))
        live_script(live)
        load_script(restore)
        Script().write(intro)
        short = out / "first.rpl"
        stock = read_tape(assets / "DEFAULT.RPL")
        short.write_bytes(stock[:24] + struct.pack("<H", len(FIRST_TAPE)) +
                          stock[26:PREFIX] + bytes(FIRST_TAPE))
        dos_capture(out / "controller-dos", live, dosbox)
        native_capture(out / "controller-native", live, exe, args.gdb, assets)
        dos_capture(out / "restore-dos", restore, dosbox,
                    replay=out / "controller-dos/assets/CLOSURE.RPL")
        native_capture(out / "restore-native", restore, exe, args.gdb, assets,
                       replay=out / "controller-native/saves/closure.rpl")
        dos_capture(out / "first-dos", restore, dosbox, replay=short)
        dos_capture(out / "logo-dos", intro, dosbox, ticks=1300)
        arena = out / "arena10.rpl"
        header = bytearray(read_tape(out / "controller-dos/assets/CLOSURE.RPL")[:PREFIX])
        header[22] = 10
        struct.pack_into("<H", header, 24, 4)
        arena.write_bytes(header + bytes(4))
        dos_capture(out / "arena10-dos", restore, dosbox, replay=arena)
        if args.natural_stage:
            stage_path = out / "stage.json"
            stage_script(stage_path)
            dos_capture(out / "stage-natural", stage_path, dosbox, ticks=1850)
        if args.demo:
            demo_path = out / "demo.json"
            demo = Script()
            demo.intro()
            demo.write(demo_path)
            dos_capture(out / "demo-dos", demo_path, dosbox, ticks=6900, step_limit=3)
        kevin = steps(decode_dos(out / "first-dos"))[0][0]["kevin"]
        run(exe, short, out / "first-direct", assets=assets, mode="direct", kevin=kevin)
    report = combined_report(out, exe, assets)
    (out / "controller.json").write_text(json.dumps(report, indent=2) + "\n",
                                        encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in ("stage", "live_and_seeks", "fresh_load",
                                                   "save_identical")}, indent=2))
    return int(not report["save_identical"] or any(
        result["counts"][0] != result["counts"][1] or result["first_difference"]
        for result in (report["live_and_seeks"], report["fresh_load"])))


if __name__ == "__main__":
    raise SystemExit(main())
