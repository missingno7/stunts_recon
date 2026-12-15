"""Replay a target directly, or reload it from another replay in one DOS process."""
import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "layout/oracle.lock.json").exists())
sys.path[:0] = [str(ROOT), str(ROOT / "build/python")]
from tools.porting import boundary_bindings as bindings
from tools.porting.original_tick_oracle import capture
from tools.porting.scenario_oracle import Script
from tools.native_ready.track.model import Track, compile_route

WORK = ROOT / "build/workers/nr-routeheap"
OBSERVER = ROOT / "build/workers/replaycorpus/observer/dosbox-x.exe"
DEAD = ROOT / "build/replays/zak/ZCT069_18BONZAIJOE.RPL"
DATA = 0x2b770
SYMBOLS = json.loads((ROOT / "layout/data-symbols.json").read_text())["symbols"]
CONFIG = bindings.configuration


def tape(kind):
    if kind == "dead":
        return DEAD.read_bytes()
    header = bytearray((ROOT / "assets/DEFAULT.RPL").read_bytes()[:26])
    track = (ROOT / "assets/DEFAULT.TRK").read_bytes()
    frames = 180
    if kind == "row":
        track = bytearray(1802)
        track[4:8] = bytes([8, 136, 9, 254])
        track[34:38] = bytes([4, 0, 4, 85])
        track[64:67] = bytes([6, 5, 7])
        compile_route(Track.from_bytes(track))
    elif kind in ("branch", "drive"):
        if kind == "drive":
            frames = 700
        header[6:11] = b"\x03PMIN"
    elif kind in ("prior", "same", "jagu"):
        track = (ROOT / "assets/FAST.TRK").read_bytes()
        header[:4] = {"prior": b"COUN", "same": b"PMIN", "jagu": b"JAGU"}[kind]
        header[6:11] = b"\x03" + header[:4]
        frames = 8
    else:
        raise ValueError(kind)
    name = {"row": b"ROW", "branch": b"DEFAULT", "drive": b"DEFAULT"}.get(kind, b"FAST")
    header[13:22] = name.ljust(9, b"\0")
    header[24:26] = frames.to_bytes(2, "little")
    return bytes(header + track) + b"\x01" * frames


def prior(cycle):
    return tape({2: "same", 3: "jagu"}.get(cycle, "prior"))


def script(path, cycle):
    s = Script()
    s.intro()
    s.mouse(2, 0, 285, 140)
    s.key(2, 0, 28)
    s.mouse(13, 0, 0, 0, 3)
    for i, scan in enumerate([80, 80, 80, 28]):
        s.key(13, i, scan, 3)
    s.key(11, 0, 30 if cycle else 46)
    s.key(11, 1, 28)
    s.answer()
    if cycle:
        s.key(22, 0, 1)
        s.mouse(13, 0, 0, 0, 8)
        for i, scan in enumerate([80, 80, 80, 28]):
            s.key(13, i, scan, 8)
        s.key(11, 0, 46, 2)
        s.key(11, 1, 28, 2)
        s.mouse(22, 0, 253, 164, 2)
        s.key(22, 0, 28, 2)
        s.mouse(22, 1, 0, 0, 2)
    s.write(path)


def config(out, script, frames, graphics, track, archive, cycle):
    lines, reviewed = CONFIG(out, script, frames, graphics)
    lines = [line for line in lines if line.split()[0] not in ("BC", "BF", "BR", "BG")]
    (out.parent / "assets/APRIOR.RPL").write_bytes(prior(cycle))

    def hook(name, argc, bits, regions):
        cs, ip = bindings.resolve(name).far_at(0x1010)
        lines.append(f"BC {name} {(cs << 16) | ip:x} {argc} {bits} 0")
        for label, arg, size, offset in regions:
            for i in range(0, size, 512):
                key = label if not i else f"{label}_{i}"
                lines.append(f"BR {name} {key} {arg} {min(size-i,512)} 1 {offset+i:x}")

    common = [(key, -1, size, SYMBOLS["_" + key]["load_address"]) for key, size in
              [("chhtsample", 4), ("g_td01_track_filecpy", 4), ("globalgamesettings", 26),
               ("g_trackpiecescounter", 2), ("road_trk", 4), ("tdfrompathrow22", 4),
               ("g_column_of_trkdata21_pth", 4)]]
    arena = []
    if track:
        arena = [(label, -1, size, track + offset) for label, size, offset in (
            ("wrap", 2, 0xfffe), ("primary", 1802, 0), ("alt", 1802, 1802),
            ("td3", 1806, 3604), ("road", 902, 0x527d), ("cols", 902, 0x64b8),
            ("rows", 902, 0x683d))]
        arena.append(("modules", -1, 1800, DATA + 0x481c))
    hook("initsim", 1, 0, common + arena)
    hook("closeresource", 2, 0, [("archive", -1, 2048, archive)] if archive else [])
    hook("file_decomp_vle", 4, 0, [("archive", -1, 2048, archive)] if archive else [])
    hook("getwpinfo", 3, 16, [("points", 2, 12, 0), common[0]])
    hook("findcar", 2, 16, [("anchor", 0, 2, 0), ("distance", 1, 2, 0),
                             ("car", -1, 12, DATA + 0x8e76), ("cell", -1, 8, DATA + 0x901a),
                             ("wrap", -1, 2, track + 0xfffe),
                             ("marker", -1, 1, DATA + 0xc5e9),
                             ("mark247", -1, 1, DATA + 0xc5ea + 247),
                             ("mark6428", -1, 1, DATA + 0xc5ea + 6428),
                             ("altTail", -1, 2, track + 0x708),
                             ("roadTail", -1, 1, track + 0x527d),
                             ("colTail", -1, 1, track + 0x64b8),
                             ("rowTail", -1, 1, track + 0x683d)])
    hook("finishgame", 2, 0, [])
    return lines, reviewed


def rows(folder):
    with (folder / "boundaries.jsonl").open() as stream:
        return sorted((r for line in stream if '"name":"int' not in line and (r := json.loads(line)).get("kind") == "boundary"),
                      key=lambda r: r["order"])


def region(row, label, when="before"):
    return b"".join(bytes.fromhex(r[when]) for r in row["regions"]
                    if r["name"] == label or (r["name"].startswith(label + "_") and r["name"][len(label)+1:].isdigit()))


def run(folder, kind, audio, cycle, dosbox, **addresses):
    folder.mkdir(parents=True)
    replay = folder / "target.rpl"
    replay.write_bytes(tape(kind))
    inputs = folder / "input.json"
    script(inputs, cycle)
    with patch.object(bindings, "configuration", lambda *a: config(*a, cycle=cycle, **addresses)):
        capture(argparse.Namespace(output=folder / "dos", dosbox=dosbox, replay=replay,
                                   script=inputs, audio=audio, ticks=5500 if kind == "drive" else (2200 if cycle else 550),
                                   timeout=150,
                                   cycles=30000, steps=(8 if cycle else 0) +
                                   dict(row=170, branch=50, dead=155, drive=650)[kind],
                                   no_rasters=True, boundaries=True))
    with (folder / "dos/original.jsonl").open() as stream:
        attached = next(r for line in stream if (r := json.loads(line))["kind"] == "attached")
    if attached["load_segment"] != 0x824:
        raise ValueError("observer load address changed, recalibrate relative regions")
    records = rows(folder / "dos")
    init = [x for x in records if x["name"] == "initsim"][-1]
    if region(init, "globalgamesettings")[:11] != tape(kind)[:11]:
        raise ValueError(f"{folder} failed to load target")
    return records


def cases():
    for audio in ("ad15", "pc15"):
        for kind in ("branch", "dead", "row"):
            for cycle in ((0, 1, 2, 3) if kind == "branch" else (0, 1, 3)):
                yield f"{kind}-{audio}-{cycle}", kind, audio, cycle
    yield "drive-ad15-3", "drive", "ad15", 3


def series(folder, dosbox, profile):
    for name, kind, audio, cycle in cases():
        if profile and profile != audio:
            continue
        track = (0x4577 if audio == "ad15" else 0x4523) * 16 - 0x8240
        archive = None
        if kind in ("branch", "drive"):
            pilot = run(folder / ("pilot-" + name), "branch", audio, cycle, dosbox,
                        track=track, archive=None)
            offset, segment = [r["args"] for r in pilot if r["name"] == "closeresource"][-1]
            archive = segment * 16 + offset - 0x8240
        run(folder / name, kind, audio, cycle, dosbox, track=track, archive=archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="evidence")
    parser.add_argument("--dosbox", type=Path, default=OBSERVER)
    parser.add_argument("--audio", choices=("ad15", "pc15"))
    args = parser.parse_args()
    folder = (WORK / args.out).resolve()
    if WORK not in folder.parents:
        parser.error("choose a new directory inside the worker")
    series(folder, args.dosbox, args.audio)
