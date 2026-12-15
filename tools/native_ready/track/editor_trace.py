"""Capture editor transactions in a private build of the original-game observer."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

from .catalog import ROOT
from tools.porting import original_tick_oracle, scenario_oracle
from tools.porting.dosbox_observer import build as observer_build

EXTENSION = Path(__file__).with_name("editor_observer.inc")
WORK = ROOT / "build/workers/nr-editor"
SEED_ELEMENTS = [(10, 10, 1), (10, 9, 6), (11, 9, 7), (11, 10, 4), (11, 11, 9),
                 (10, 11, 8), (8, 6, 11), (9, 6, 255), (8, 7, 254), (9, 7, 253)]
SEED_TERRAIN = [(12, 6, 1), (13, 6, 7), (14, 6, 11)]


def build(out):
    original = observer_build.HERE
    inputs = out.with_name(out.name + "-inputs")
    inputs.mkdir(parents=True, exist_ok=True)
    for path in original.iterdir():
        if path.is_file():
            shutil.copyfile(path, inputs / path.name)
    symbols = json.loads((ROOT / "layout/data-symbols.json").read_text())["symbols"]
    score_order = symbols["_scrorder_idxs"]["load_address"]
    include = inputs / "stunts_observer.inc"
    source = include.read_text(encoding="utf-8")
    anchor = '#include "stunts_boundary.inc"'
    hook = 'uint32_t relative=pc-stunts_base;'
    if source.count(anchor) != 1 or source.count(hook) != 1:
        raise ValueError("observer insertion sites moved")
    source = source.replace(anchor, f'{anchor}\n#define EDITOR_SCORE_ORDER {score_order}\n'
                            '#define EDITOR_SCORE_ORDER_BYTES 14\n' + EXTENSION.read_text())
    source = source.replace(hook, hook + '\n    static const bool editor_enabled = getenv("STUNTS_EDITOR_FIXTURE") != nullptr;'
                            '\n    if (editor_enabled) EditorInstruction(relative);')
    include.write_text(source, encoding="utf-8", newline="\n")
    with patch.object(observer_build, "HERE", inputs):
        observer_build.build(out, rebuild=out.exists())
    receipt = out / "observer-build.json"
    data = json.loads(receipt.read_text())
    # Retain hashes of both upstream dependencies and the effective patched inputs.
    for path in (original / "stunts_observer.inc", original / "stunts_boundary.inc",
                 original / "core_normal.cpp.patch", EXTENSION):
        data["inputs"][str(path)] = observer_build.sha(path)
    receipt.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def fixture():
    data = bytearray(1802)
    for x, row, code in SEED_ELEMENTS:
        data[(29 - row) * 30 + x] = code
    for x, row, code in SEED_TERRAIN:
        data[901 + row * 30 + x] = code
    data[900], data[1801] = 2, 0xD5
    return bytes(data)


def input_script(path):
    s = scenario_oracle.Script()
    s.intro()
    s.key(18, 0, 28, 2)
    s.key(2, 0, 77)
    s.key(2, 1, 28)
    s.key(9, 0, 77)
    s.key(9, 1, 28)
    s.mouse(10, 0, 160, 20)
    for step in range(9):
        s.key(10, step, 28)
    s.key(10, 9, 46)  # C, route check
    # Three setup message boxes precede the editor. Its three syntax failures
    # and the explicit route failure each open their own acknowledgement.
    for visit in range(4, 8):
        s.key(13, 0, 28, visit)
    s.key(10, 10, 28)
    s.text(1, [44, 44, 44, 49, 23, 49, 18])  # ZZZNINE
    s.point(10, 11, "editor-saved", stop=True)
    s.write(path)


def capture(dosbox, out, score_target):
    preparation = out.with_name(out.name + "-inputs")
    preparation.mkdir(parents=True, exist_ok=True)
    source = preparation / "synthetic.trk"
    source.write_bytes(fixture())
    script = preparation / "input.json"
    input_script(script)
    original_run = subprocess.run

    def run_with_score_fixture(command, *args, **kwargs):
        if Path(command[0]).resolve() == dosbox and kwargs.get("cwd") == out:
            sidecar = out / "assets/ZZZNINE.HIG"
            if score_target == "directory":
                sidecar.mkdir()
            else:
                row = b"FIXTURE\0".ljust(50, b"\x00") + b"\xe8\x03"
                sidecar.write_bytes(row * 7)
                (out / "previous-score.sha256").write_bytes(hashlib.sha256(row * 7).hexdigest().encode())
        return original_run(command, *args, **kwargs)

    with (patch.dict(os.environ, STUNTS_EDITOR_FIXTURE=str(source)),
          patch.object(subprocess, "run", side_effect=run_with_score_fixture)):
        original_tick_oracle.capture(argparse.Namespace(
            output=out, script=script, dosbox=dosbox, ticks=1500, audio="ad15", cycles=30000,
            timeout=240, frames=0, boundaries=True, graphics=False, no_rasters=True,
        ))
    with (out / "original.jsonl").open(encoding="utf-8") as stream:
        rows = [row for line in stream if (row := json.loads(line))["kind"] == "editor"]
    (out / "editor.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8", newline="\n")
    if not rows or rows[-1]["stage"] != "after-syntax" or not any(r["stage"] == "after-save" for r in rows):
        raise ValueError("editor capture ended before the complete save sequence")
    return rows


def compact(run, score_failure_run=None):
    """Keep exact synthetic planes as byte deltas in each plane's file order."""
    rows = json.loads((run / "editor.json").read_text(encoding="utf-8"))
    receipt = json.loads((run / "receipt.json").read_text(encoding="utf-8"))
    previous = {"element": bytes(901), "terrain": bytes(901)}
    observations = []
    for row in rows:
        observed = {key: value for key, value in row.items()
                    if key not in {"kind", "wall_us", "raw_tick", "sequence", "element", "terrain"}}
        for field in ("name", "path"):
            observed[field] = bytes.fromhex(row[field]).partition(b"\0")[0].decode("ascii")
        for plane in previous:
            data = bytes.fromhex(row[plane])
            observed[plane + "_writes"] = [[i, new] for i, (old, new) in
                                           enumerate(zip(previous[plane], data)) if old != new]
            observed[plane + "_sha256"] = hashlib.sha256(data).hexdigest()
            previous[plane] = data
        observations.append(observed)
    saved = {}
    for path in (run / "assets").iterdir():
        if path.name.casefold() in {"zzznine.trk", "zzznine.hig"}:
            data = path.read_bytes()
            saved[path.suffix.lower()[1:]] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if set(saved) != {"trk", "hig"}:
        raise ValueError("capture did not produce both ZZZNINE files")
    previous_score = run / "previous-score.sha256"
    result = {"schema": "stunts-original-editor-trace-v1", "engine": "DOSBox-X observer",
              "executable_sha256": receipt["executable_sha256"], "saved": saved,
              "previous_score_sha256": previous_score.read_text(encoding="ascii"),
              "observations": observations}
    if score_failure_run:
        rows = json.loads((score_failure_run / "editor.json").read_text(encoding="utf-8"))
        stages = {"track-write", "score-write", "after-save"}
        result["score_failure"] = [
            {key: (bytes.fromhex(row[key]).decode("ascii") if key == "path" else row[key])
             for key in ("stage", "result", "dirty", "pending", "path")}
            for row in rows if row["stage"] in stages
        ]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observer", type=Path, default=WORK / "observer")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--score-target", choices=("existing", "directory"), default="existing")
    parser.add_argument("--compact-from", type=Path)
    parser.add_argument("--compact-out", type=Path)
    parser.add_argument("--score-failure-from", type=Path)
    options = parser.parse_args()
    if not (options.build or options.out or options.compact_from):
        parser.error("supply --build, --out, or --compact-from")
    if (options.compact_out or options.score_failure_from) and not options.compact_from:
        parser.error("--compact-out and --score-failure-from require --compact-from")
    if options.build:
        build(options.observer.resolve())
    if options.out:
        rows = capture(options.observer.resolve() / "dosbox-x.exe", options.out.resolve(), options.score_target)
        print(f"{len(rows)} editor observations")
    if options.compact_from:
        data = json.dumps(compact(options.compact_from, options.score_failure_from), indent=2) + "\n"
        if options.compact_out:
            options.compact_out.write_text(data, encoding="utf-8", newline="\n")
        else:
            print(data, end="")


if __name__ == "__main__":
    main()
