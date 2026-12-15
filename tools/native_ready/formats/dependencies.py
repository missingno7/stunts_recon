"""Resolve the runtime asset graph without copying asset bytes into tracked files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import struct

from .archive import Archive, decode_archive
from .audio import decode_audio_bank
from .binary import FormatError
from .compression import decompress
from .records import decode_car, decode_replay

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REPORT = ROOT / "build" / "workers" / "nr-assets2" / "asset-inventory.json"
SHAPE2D_EXTENSIONS = (".PVS", ".XVS", ".VSH", ".PES", ".ESH")
SHAPE3D_EXTENSIONS = (".P3S", ".3SH")
CAR_MODEL_ROLE = (
    (0, "player_body", 124), (1, "player_wheels", 126), (2, "player_auxiliary", 128),
    (3, "player_extra_116", 116), (4, "player_extra_117", 117),
    (5, "player_extra_118", 118), (6, "player_extra_119", 119),
    (7, "opponent_resource_copy", None), (8, "opponent_body", 125),
    (9, "opponent_wheels", 127), (10, "opponent_auxiliary", 129),
    (11, "opponent_extra_120", 120), (12, "opponent_extra_121", 121),
    (13, "opponent_extra_122", 122), (14, "opponent_extra_123", 123),
)
STDA_REQUIRED = ("whl1", "whl2", "whl3", "ins2", "gbox", "ins1", "ins3", "inm1", "inm3", "dash")
STDB_REQUIRED = ("gnob", "gnab", "dot ", "dota", "dot1", "dot2")
DRIVER_SONGS = ("skidtitl", "skidslct", "skidvict", "skidover")


def _file_index(root: Path) -> dict[str, Path]:
    return {path.name.upper(): path for path in root.iterdir() if path.is_file()}


def choose_file(root: Path, candidates: tuple[str, ...] | list[str]) -> tuple[Path | None, list[str]]:
    """Return the first case-insensitive existing filename in caller order."""
    files = _file_index(root)
    attempted = [str(candidate) for candidate in candidates]
    return next((files[candidate.upper()] for candidate in attempted if candidate.upper() in files), None), attempted


def _decode_resource(path: Path, *, packed: bool) -> tuple[bytes, list[dict]]:
    raw = path.read_bytes()
    passes: list[dict] = []
    decoded = raw
    if packed:
        decoded, details = decompress(raw)
        passes = [{"codec": item.codec, "input_bytes": item.input_size,
                   "output_bytes": item.output_size} for item in details]
    return decoded, passes


def _archive_summary(path: Path, *, packed: bool) -> tuple[Archive, dict]:
    decoded, passes = _decode_resource(path, packed=packed)
    archive = decode_archive(decoded)
    summary = {
        "file": path.name,
        "physical_bytes": path.stat().st_size,
        "decoded_archive_bytes": len(decoded),
        "directory_entries": len(archive.entries),
        "packed": packed,
        "decode_passes": passes,
    }
    return archive, summary


def _entry_span(archive: Archive, entry_name: str, file_summary: dict,
                *, required: bool = True) -> dict:
    entry = archive.find(entry_name.encode("latin1"))
    if entry is None:
        result = {"fourcc": entry_name, "status": "missing"}
        if required:
            raise FormatError(f"{file_summary['file']} has no {entry_name!r} entry")
        return result
    return {
        "fourcc": entry_name,
        "status": "resolved",
        "archive": file_summary["file"],
        "archive_physical_bytes": file_summary["physical_bytes"],
        "decoded_archive_bytes": file_summary["decoded_archive_bytes"],
        "entry_count": file_summary["directory_entries"],
        "relative_payload_offset": entry.relative_offset,
        "decoded_file_offset": archive.data_offset + entry.relative_offset,
        "byte_extent": len(entry.data),
    }


def _resource(root: Path, candidates: tuple[str, ...] | list[str], *, packed_suffixes: set[str]) -> tuple[Archive | None, dict]:
    path, attempted = choose_file(root, candidates)
    if path is None:
        return None, {"status": "missing", "attempted": attempted}
    archive, summary = _archive_summary(path, packed=path.suffix.upper() in packed_suffixes)
    summary.update({"status": "resolved", "attempted": attempted,
                    "selection_policy": "first existing candidate"})
    return archive, summary


def _find_shape_archive(root: Path, basename: str) -> tuple[Archive | None, dict]:
    return _resource(root, [basename + suffix for suffix in SHAPE2D_EXTENSIONS],
                     packed_suffixes={".PVS", ".XVS", ".PES"})


def _find_shape3d_archive(root: Path, basename: str) -> tuple[Archive | None, dict]:
    return _resource(root, [basename + suffix for suffix in SHAPE3D_EXTENSIONS],
                     packed_suffixes={".P3S"})


def _shape_refs(archive: Archive, summary: dict, names: list[tuple[str, bool]]) -> list[dict]:
    result = []
    for name, required in names:
        try:
            result.append(_entry_span(archive, name, summary, required=required))
        except FormatError as exc:
            result.append({"fourcc": name, "status": "missing", "required": required,
                           "error": str(exc)})
            if required:
                raise
    return result


def _source_fourcc_tables() -> tuple[list[str], list[str]]:
    text = (ROOT / "game" / "trkconst.c").read_text(encoding="utf-8")
    shared = re.search(r"char\s+aBarn\[116\]\[5\]\s*=\s*\{(.*?)\};", text, re.S)
    car = re.search(r"struct\s+car_exp_name_table\s+aCar0\s*=\s*\{\s*\{(.*?)\}\s*,", text, re.S)
    if shared is None or car is None:
        raise FormatError("could not read aBarn/aCar0 resource identifiers from game/trkconst.c")
    shared_names = re.findall(r'"([^"\r\n]+)"', shared.group(1))
    car_names = re.findall(r'"([^"\r\n]+)"', car.group(1))
    if len(shared_names) != 116 or len(car_names) != 15:
        raise FormatError(f"unexpected model tables: {len(shared_names)} shared, {len(car_names)} car")
    return shared_names, car_names


def _car_inventory(root: Path, car_id: str, car_tables: list[str]) -> dict:
    car_id = car_id.upper()
    sim_archive, sim_summary = _resource(
        root, [f"CAR{car_id}.RES", f"CAR{car_id}.PRE"], packed_suffixes={".PRE"})
    if sim_archive is None:
        raise FormatError(f"no CAR{car_id}.RES/PRE resource")
    simd_ref = _entry_span(sim_archive, "simd", sim_summary)
    simd_entry = sim_archive.find(b"simd")
    car = decode_car(simd_entry.data)
    labels = [_entry_span(sim_archive, label, sim_summary, required=False)
              for label in ("gnam", "gsna")]

    shape_base = "ST" + car_id
    geometry, geometry_summary = _find_shape3d_archive(root, shape_base)
    if geometry is None:
        raise FormatError(f"no Shape3D archive for {shape_base}")
    geometry_refs = []
    for slot, name in enumerate(car_tables):
        if slot == 7:
            continue
        role = CAR_MODEL_ROLE[slot][1]
        destination = CAR_MODEL_ROLE[slot][2]
        ref = _entry_span(geometry, name, geometry_summary)
        geometry_refs.append({"slot": slot, "role": role, "runtime_shape_slot": destination,
                              "lookup_policy": "game/trkscene.c:init_3dcars: exact aCar0 FourCC in this ST archive",
                              **ref})

    std_a, std_a_summary = _find_shape_archive(root, "STDA" + car_id)
    std_b, std_b_summary = _find_shape_archive(root, "STDB" + car_id)
    if std_a is None or std_b is None:
        raise FormatError(f"missing STDA/STDB sprites for {car_id}")
    extra_a = [("roof", False), ("dast", False)]
    if std_a.find(b"dast") is not None:
        extra_a.append(("dasm", True))
    refs_a = _shape_refs(std_a, std_a_summary,
                         [(name, True) for name in STDA_REQUIRED] + extra_a)
    digit_names = [f"dig{digit}" for digit in range(10)] if car.speed_center[1] == 0 else []
    refs_b = _shape_refs(std_b, std_b_summary,
                         [(name, True) for name in STDB_REQUIRED]
                         + [(name, True) for name in digit_names])
    return {
        "car_id": car_id,
        "simulation_resource": {
            **sim_summary,
            "lookup_policy": "game/uires.c:openresource: raw .RES first, packed .PRE only if .RES is absent/unreadable",
            "simd": simd_ref,
            "labels": labels,
            "surface_factors_i16": list(car.surface_factors),
            "raw_be_c8": car.bytes_be.hex(),
            "raw_c0_c8": car.trailing_c0.hex(),
        },
        "geometry": {
            **geometry_summary,
            "lookup_policy": "game/uires.c:fluffyload: packed .P3S first, raw .3SH only if .P3S does not load",
            "fourcc_policy": "exact four-byte name; first matching slot in the selected ST archive",
            "references": geometry_refs,
        },
        "dashboard": {
            "std_a": {**std_a_summary, "lookup_policy": "basename extension order .PVS, .XVS, .VSH, .PES, .ESH",
                      "required_fourccs": list(STDA_REQUIRED), "optional_fourccs": ["roof", "dast", "dasm"],
                      "references": refs_a},
            "std_b": {**std_b_summary, "lookup_policy": "basename extension order .PVS, .XVS, .VSH, .PES, .ESH",
                      "required_fourccs": list(STDB_REQUIRED) + digit_names,
                      "digits_loaded_when_speed_center_y_zero": car.speed_center[1] == 0,
                      "references": refs_b},
        },
    }


def _shared_world_inventory(root: Path, names: list[str]) -> dict:
    archives = {}
    for base in ("GAME1", "GAME2"):
        archive, summary = _find_shape3d_archive(root, base)
        if archive is None:
            raise FormatError(f"no shared world archive for {base}")
        archives[base] = (archive, summary)
    resolved = []
    for index, name in enumerate(names):
        chosen = None
        ref = None
        for base in ("GAME1", "GAME2"):
            archive, summary = archives[base]
            if archive.find(name.encode("latin1")) is not None:
                chosen, ref = base, _entry_span(archive, name, summary)
                break
        if chosen is None:
            raise FormatError(f"world model {name!r} is missing from GAME1 and GAME2")
        resolved.append({"aBarn_index": index, "fourcc": name, "chosen_archive": chosen,
                         "archives_checked_in_order": ["GAME1"] if chosen == "GAME1"
                         else ["GAME1", "GAME2"],
                         "lookup_policy": "game/trkscene.c:init_3dpieces: exact GAME1 lookup, then GAME2 on miss",
                         **ref})
    return {
        "archives": {base: summary for base, (_, summary) in archives.items()},
        "lookup_policy": "game/trkscene.c:init_3dpieces: locateshapez in GAME1, fatal exact lookup in GAME2 on miss",
        "resolved_models": resolved,
    }


def _audio_candidates(base: str, family: str, driver_prefix: str,
                      *, extension_mode: bool) -> list[str]:
    if family == "voice":
        extensions = ("dvc", "vce") if extension_mode else ("vce",)
    elif family == "sfx":
        extensions = ("dsf", "sfx") if extension_mode else ("sfx",)
    else:
        extensions = ("kms",)
    candidates = []
    for ext in extensions:
        packed_ext = "P" + ext[:2]
        for prefix in (driver_prefix, "ge", ""):
            candidates.extend((f"{prefix}{base}.{ext}", f"{prefix}{base}.{packed_ext}"))
    candidates.append(base)
    return candidates


def _audio_ref(root: Path, base: str, family: str, driver_prefix: str,
               *, extension_mode: bool) -> dict:
    path, attempted = choose_file(root, _audio_candidates(
        base, family, driver_prefix, extension_mode=extension_mode))
    if path is None:
        return {"logical_name": base, "status": "missing", "attempted": attempted,
                "lookup_policy": "lib/audiores.c: prefix/extension/compression fallback order"}
    raw = path.read_bytes()
    payload = decompress(raw)[0] if path.suffix.upper().startswith(".P") else raw
    suffix = path.suffix.upper().lstrip(".")
    kind = suffix[1:] if suffix.startswith("P") else suffix
    if kind in {"DV", "VC", "DS", "SF", "KM"}:
        kind = {"DV": "DVC", "VC": "VCE", "DS": "DSF", "SF": "SFX", "KM": "KMS"}[kind]
    bank = decode_audio_bank(payload, kind) if kind in {"DVC", "VCE", "DSF", "SFX", "KMS"} else None
    result = {"logical_name": base, "status": "resolved", "chosen_file": path.name,
              "physical_bytes": len(raw), "decoded_bytes": len(payload), "attempted": attempted,
              "lookup_policy": "lib/audiores.c: prefix/extension/compression fallback order"}
    if bank is not None:
        result["directory_entries"] = len(bank.directory.entries)
        if family == "voice":
            result["voice_records"] = len(bank.voices)
        else:
            result["song_directories"] = len(bank.songs)
            result["song_events"] = sum(len(events) for song in bank.songs
                                         for events in song.events.values())
    return result


def _driver_inventory(root: Path, driver: str) -> dict:
    driver = driver.upper()
    prefix = driver[:2]
    driver_path, driver_candidates = choose_file(root, [driver + ".DRV"])
    if driver_path is None:
        return {"driver": driver, "status": "missing", "attempted": driver_candidates}
    return {
        "driver": driver,
        "status": "resolved",
        "driver_file": driver_path.name,
        "driver_bytes": driver_path.stat().st_size,
        "driver_prefix": prefix,
        # startup.c calls audio_load_driver(..., signature=0); the ordinary
        # startup profile therefore skips DVC/DSF compatibility extensions.
        "extension_mode": False,
        "extension_mode_signature": 0,
        "extension_mode_basis": "game/startup.c:startup calls audio_load_driver with signature zero",
        "bank_references": {
            "engine_voice_eng1": _audio_ref(root, "eng1", "voice", prefix, extension_mode=False),
            "menu_voice_skidms": _audio_ref(root, "skidms", "voice", prefix, extension_mode=False),
            "engine_effect_bank": _audio_ref(root, "eng", "sfx", prefix, extension_mode=False),
            "menu_song_banks": [_audio_ref(root, base, "song", prefix, extension_mode=False)
                                 for base in DRIVER_SONGS],
        },
    }


def _collision_machine_fixture(root: Path, plan_span: dict, wall_span: dict,
                               plan_data: bytes, wall_data: bytes) -> dict:
    """Run an asymmetric barrier-cell crossing against original getpinfo."""
    from tools.native_ready.track.machine import COLLISION, DS, PLANE, Machine, Track, words, vectors
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase

    machine = Machine(root)
    maps = bytearray(2 * PLANE)
    maps[4 * 30 + 7] = 115  # Barrier model, yaw zero.
    maps[25 * 30 + 7] = 14
    maps[PLANE + 25 * 30 + 7] = 6
    maps[PLANE + 4 * 30 + 7] = 1
    base_x, base_z = 7 * 1024 + 512, 4 * 1024 + 512
    pos = (base_x + 50, 460, base_z - 256)
    next_pos = (base_x + 50, 460, base_z - 240)
    memory = list(machine.input_cells(Track.from_bytes(maps)))
    wall_buffer_offset = len(plan_data)
    memory.extend((MemoryWrite(COLLISION, 0, plan_data + wall_data),
                   machine.write("g_planlist", words(0, COLLISION)),
                   machine.write("wallrecrecord", words(wall_buffer_offset, COLLISION)),
                   MemoryWrite(DS, 0xD000, vectors((pos, next_pos)))))
    state = ("pl_i", "hgthgt", "x_course_part", "road_elem_ctrz", "wall",
             "wallhgtt", "element_min_wall", "wall_facingang", "wallanchor_x", "wallanchor_z")
    compare = [*(machine.region(name) for name in state),
               machine.region("plncurrptr", 4),
               machine.region("g_cursurfacekindvalue", 1)]
    result = machine.runner.call(RoutineCase(
        "asymmetric barrier crossing with plane and wall selection", "getpinfo",
        args=[0xD000, 0xD006], memory=memory, compare=compare))
    actual = {name: int.from_bytes(result.memory[name], "little", signed=True) for name in state}
    surface = result.memory["g_cursurfacekindvalue"][0]
    wall_index = actual["wall"]
    if not 0 <= wall_index < wall_span["byte_extent"] // 6:
        raise AssertionError(f"selected wall ID {wall_index} has no six-byte row")
    orientation, local_anchor_x, local_anchor_z = struct.unpack_from("<hhh", wall_data, wall_index * 6)
    expected = {"pl_i": 0, "hgthgt": 452, "x_course_part": base_x,
                "road_elem_ctrz": base_z, "wall": 0x92, "wallhgtt": 0x2A,
                "element_min_wall": -1000,
                "wall_facingang": (-orientation) & 0x3FF,
                "wallanchor_x": base_x + local_anchor_x,
                "wallanchor_z": base_z + local_anchor_z}
    plan_pointer = struct.unpack("<HH", result.memory["plncurrptr"])
    if actual != expected or surface != 1 or plan_pointer != (0, COLLISION):
        raise AssertionError(f"asymmetric getpinfo fixture differs: {actual}, surface {surface}")
    return {
        "evidence": "VERIFIED_MACHINE",
        "routine": "getpinfo",
        "fixture": "existing asymmetric Machine.contact_probe map layout, queried as barrier model 115 with a short crossing",
        "world_cell_x_z": [7, 4],
        "element_plane_world_offset": 4 * 30 + 7,
        "terrain_plane_world_offset": PLANE + 25 * 30 + 7,
        "mirror_marks": {"element": 14, "terrain": 1},
        "queried_marks": {"element": 115, "terrain": 6},
        "current_local_x_z": [50, -256],
        "next_local_x_z": [50, -240],
        "selected": {
            "physical_model": 34,
            "plane_index": actual["pl_i"],
            "plane_family": 0,
            "element_yaw": 0,
            "height_bias": actual["hgthgt"],
            "contact_surface_class": surface,
            "wall_id": actual["wall"],
            "wall_height_limit": actual["wallhgtt"],
            "wall_facing_angle": actual["wall_facingang"],
            "wall_anchor_x_z": [actual["wallanchor_x"], actual["wallanchor_z"]],
        },
        "plan_entry": plan_span,
        "selected_plan_row": {"row_index": actual["pl_i"],
                              "entry_byte_offset": plan_span["decoded_file_offset"] + actual["pl_i"] * 34,
                              "byte_extent": 34},
        "wall_entry": wall_span,
        "selected_wall_row": {
            "row_index": wall_index,
            "entry_byte_offset": wall_span["decoded_file_offset"] + wall_index * 6,
            "byte_extent": 6,
            "orientation_i16": orientation,
            "local_anchor_x_z": [local_anchor_x, local_anchor_z],
        },
    }


def build_inventory(assets: Path, *, car_ids: tuple[str, str] | None = None,
                    drivers: tuple[str, ...] = ("AD15", "PC15"), run_machine: bool = True) -> dict:
    files = _file_index(assets)
    default_path = files.get("DEFAULT.RPL")
    if default_path is None:
        raise FormatError("DEFAULT.RPL is required for the DEFAULT inventory")
    default_raw = default_path.read_bytes()
    replay = decode_replay(default_raw)
    if car_ids is None:
        # Replay game setup treats opponent_type==0 as no opponent; preserve the
        # serialized opponent bytes as header data in that case.
        if replay.opponent_type == 0:
            player_id = replay.player_car.decode("ascii").upper()
            available_ids = sorted(name[3:7] for name in files
                                   if re.fullmatch(r"CAR[A-Z0-9]{4}\.RES", name))
            second = next((name for name in available_ids if name != player_id), None)
            if second is None:
                raise FormatError("DEFAULT.RPL has no opponent and there is no second CAR{id}.RES")
        else:
            second = replay.opponent_car.decode("ascii")
        car_ids = (replay.player_car.decode("ascii"), second)
    car_ids = tuple(value.upper() for value in car_ids)
    if len(car_ids) != 2 or car_ids[0] == car_ids[1]:
        raise FormatError("resolved inventory requires two distinct car IDs")
    shared_names, car_tables = _source_fourcc_tables()
    game_archive, game_summary = _resource(assets, ["GAME.RES", "GAME.PRE"], packed_suffixes={".PRE"})
    if game_archive is None:
        raise FormatError("GAME.RES/GAME.PRE is required for race collision resources")
    plan_span = _entry_span(game_archive, "plan", game_summary)
    wall_span = _entry_span(game_archive, "wall", game_summary)
    plan_entry = game_archive.find(b"plan")
    wall_entry = game_archive.find(b"wall")
    plan_rows = len(plan_entry.data) // 34 if len(plan_entry.data) % 34 == 0 else None
    wall_rows = len(wall_entry.data) // 6 if len(wall_entry.data) % 6 == 0 else None

    report = {
        "schema": "stunts-native-ready-resolved-assets-v1",
        "generated_from_local_assets": True,
        "scope": {
            "default_file": default_path.name,
            "car_ids": list(car_ids),
            "driver_profiles": list(drivers),
            "note": "If DEFAULT.RPL opponent_type is zero, the second car is the lexicographically first installed CAR{id}.RES distinct from the player; pass two --car values to choose explicitly.",
        },
        "default": {
            "file": default_path.name,
            "physical_bytes": len(default_raw),
            "replay_header": {
                "player_car": replay.player_car.decode("latin1"),
                "opponent_car": replay.opponent_car.decode("latin1"),
                "opponent_type": replay.opponent_type,
                "track_name_raw": replay.track_name.hex(),
                "fps": replay.fps,
                "input_count": len(replay.inputs),
            },
            "embedded_track": {"file_offset": 26, "byte_extent": 1802},
            "lookup_policy": "game/race.c:loadreplay reads DEFAULT.RPL as a direct binary replay; the map is embedded at byte 26",
        },
        "cars": [_car_inventory(assets, car_id, car_tables) for car_id in car_ids],
        "world_models": _shared_world_inventory(assets, shared_names),
        "collision_resources": {
            "game_archive": {**game_summary,
                              "lookup_policy": "game/uires.c:openresource: GAME.RES before GAME.PRE",
                              "entries": [plan_span, wall_span]},
            "plan": {**plan_span, "record_size": 34, "record_count": plan_rows},
            "wall": {**wall_span, "record_size": 6, "record_count": wall_rows},
        },
        "audio_profiles": [_driver_inventory(assets, driver) for driver in drivers],
    }
    if run_machine:
        try:
            report["collision_fixture"] = _collision_machine_fixture(
                assets, plan_span, wall_span, plan_entry.data, wall_entry.data)
        except (ImportError, FileNotFoundError) as exc:
            report["collision_fixture"] = {"status": "not_run", "reason": str(exc)}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--car", action="append", dest="cars", help="car ID; supply exactly twice")
    parser.add_argument("--driver", action="append", dest="drivers", help="driver profile such as AD15/PC15")
    parser.add_argument("--skip-machine", action="store_true", help="leave the DOS getpinfo fixture unexecuted")
    args = parser.parse_args()
    if not args.assets.is_dir():
        parser.error(f"asset directory is absent: {args.assets}")
    cars = tuple(args.cars) if args.cars else None
    if cars is not None and len(cars) != 2:
        parser.error("--car must be supplied exactly twice")
    report = build_inventory(args.assets.resolve(), car_ids=cars,
                             drivers=tuple(args.drivers or ("AD15", "PC15")),
                             run_machine=not args.skip_machine)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")
    counts = {
        "cars": len(report["cars"]),
        "shared_model_references": len(report["world_models"]["resolved_models"]),
        "collision_plan_bytes": report["collision_resources"]["plan"]["byte_extent"],
        "collision_wall_bytes": report["collision_resources"]["wall"]["byte_extent"],
        "driver_profiles": len(report["audio_profiles"]),
        "fixture": report.get("collision_fixture", {}).get("evidence", "not_run"),
        "report": str(args.report),
    }
    print(json.dumps(counts, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
