"""Produce a compact state ownership index from the accepted-source census."""

import argparse
import ast
from bisect import bisect_right
from collections import defaultdict
import json
from pathlib import Path
import re

from . import layouts

ROOT = Path(__file__).resolve().parents[3]
DOMAINS = {
    "immutable_game_data": "GameData",
    "vehicle_definitions": "VehicleDefinition",
    "track_resources": "TrackData",
    "race_configuration": "RaceConfiguration",
    "persistent_simulation_state": "SimulationState",
    "vehicle_state": "VehicleState",
    "opponent_state": "OpponentState",
    "replay_state": "ReplayState",
    "rng_state": "RngState",
    "input_state": "InputState",
    "camera_state": "CameraState",
    "presentation_state": "PresentationState",
    "audio_state": "AudioState",
    "editor_state": "EditorState",
    "temporary_scratch": "Routine or subsystem workspace",
    "resource_cache": "ResourceCache",
    "platform_state": "PlatformState",
    "historical_compatibility_state": "LegacyCompatibilityState",
    "unresolved": None,
}
SUBSYSTEMS = {
    "simulation": "persistent_simulation_state",
    "track_replay": "track_resources",
    "menu_ui": "presentation_state",
    "render_video": "presentation_state",
    "audio": "audio_state",
    "input": "input_state",
    "camera": "camera_state",
    "resource_io": "resource_cache",
    "timer_platform": "platform_state",
    "pinned_runtime": "historical_compatibility_state",
}
REVIEW = {
    "core": ("persistent_simulation_state", True, False, "full_extent", False, False, "initsim; gotosim restores", "initsim has mode-specific partial reset"),
    "randomseeds": ("rng_state", True, False, "live_six_bytes", False, False, "main/mysetseeds", "gotosim restores from checkpoint seed"),
    "sigframe": ("persistent_simulation_state", True, False, "race_driver", False, False, "initworld", "run_game consumes latch"),
    "gm_playmode": ("race_configuration", True, False, "race_driver", False, False, "run_game and mainkey use mode transitions", None),
    "g_rpl_init": ("persistent_simulation_state", True, False, "staging", False, False, "initworld", "run_game arms staging"),
    "g_sgateopn": ("persistent_simulation_state", True, False, "staging", False, False, "initworld", "run_game initializes gate angle by path"),
    "pen_flag_count": ("presentation_state", False, True, "only_if_matching_dashboard", False, False, "run_game; doreplay", "moveplayer decrements per frame"),
    "globalgamesettings": ("race_configuration", True, False, "configuration_identity", False, False, "main/initgame, replay load or menu selection", None),
    "gmconfigbackup": ("race_configuration", False, False, "only_if_restoring_menu", False, False, "menu/replay transitions", None),
    "rate_frame": ("race_configuration", True, False, "configuration_identity", False, False, "run_game selects frame rate", None),
    "g_cvxintvl": ("replay_state", False, False, "derive", False, True, "initsim (rate_frame * 30)", "initsim"),
    "cvxs_a": ("replay_state", False, False, "checkpoint_ring_pointee", False, False, "main/resmem (22400 bytes)", "initsim(-1) invalidates 20 slots"),
    "g_tdreplay16buf": ("replay_state", True, False, "ordered_input_pointee", False, False, "race/replay buffer setup", None),
    "tmr2": ("replay_state", False, False, "outer_driver_cursor", False, False, "initworld", "gotosim and doreplay update cursor"),
    "elaptm1": ("replay_state", True, False, "outer_elapsed_offset", False, False, "initsim(-1)", "moveeverything advances when ring compacts"),
    "opponent_spd_tbl": ("track_resources", True, False, "resource_identity", False, False, "loaded from sped resource", None),
    "race_stats": ("persistent_simulation_state", False, False, "only_if_restoring_results_ui", False, False, "finishgame copies summary", None),
    "g_penaltytm": ("presentation_state", False, True, "last_penalty_if_restoring_dashboard", False, False, "moveplayer computes increment before adding it to core", None),
    "matrix_transform_view": ("temporary_scratch", False, False, "derive", True, True, "movecar overwrites before dependent call", "each movecar entry"),
    "g_planidx2": ("temporary_scratch", False, False, "derive", True, True, "movecar assigns -1", "each movecar entry"),
    "table_lookup": ("race_configuration", True, False, "derive", False, True, "initsim binds 10/20 Hz steering table", "initsim"),
    "postable": ("track_resources", True, False, "derive", False, True, "frontend main builds row * 1024", None),
    "z_ctr_pos": ("track_resources", True, False, "derive", False, True, "frontend main builds row * 1024 + 512", None),
    "simdp7": ("vehicle_definitions", True, False, "vehicle_identity_and_coefficients", False, True, "getsimdata copies simd and rebuilds aero table", "load selected vehicle"),
    "ophys_7": ("vehicle_definitions", True, False, "vehicle_identity_and_coefficients", False, True, "getsimdata copies simd and rebuilds aero table", "load selected vehicle"),
    "audio_frmarr": ("audio_state", False, True, "audio_continuity_only", False, False, "myupdatesfx fills audio records", None),
    "g_corkscrew_type_flag": ("temporary_scratch", None, None, None, None, None, "getpinfo writes", None),
    "camera_button_count_mode": ("camera_state", False, True, "resource_identity", False, False, "static initializer", None),
}

REVIEW.update({
    "trkptrpath": ("track_resources", False, False, "camera_continuity_only", False, True, "frontend arena allocation; track compiler fills points", "track build"),
    "trk_sample_count": ("track_resources", False, False, "camera_continuity_only", False, True, "track compiler", "track build"),
    "td13_replay_hdr": ("replay_state", False, False, "legacy_export_arena", False, True, "main partitions trackBlock; race save writes header", None),
    "td14tb": ("track_resources", True, False, "element_plane_or_asset_identity", False, False, "main partitions trackBlock; track/replay load fills map", "track load"),
    "td15p_9": ("track_resources", True, False, "terrain_plane_or_asset_identity", False, False, "main partitions trackBlock; track/replay load fills map", "track load"),
    "poly_link_list": ("temporary_scratch", False, True, "derive", False, True, "INIT_BUFFERS resets list cursors", "render frame"),
    "polyinfo_reset_marker": ("temporary_scratch", False, True, "derive", False, True, "INIT_BUFFERS writes sentinel", "render frame"),
    "line_input_font_header": ("presentation_state", False, True, "rebind_font", False, True, "font setup updates segment word", None),
    "last_track_rotation": ("temporary_scratch", True, False, "invalidate_with_plane_rotation_cache", False, True, "initialized to 9999", None),
    "plane_rotation_cache": ("temporary_scratch", True, False, "invalidate_with_last_track_rotation", False, True, "BSS; move_on_plane fills on cache miss", None),
    "fallback_rotation_cache": ("temporary_scratch", True, False, "invalidate_with_f36f40_whlData", False, True, "BSS; move_on_plane fills on cache miss", None),
})

# These sets share reviewed use categories and initialization contracts.
for name in ("signsizeinfo", "sfpostsizeinfo", "pointsizeinfo", "gravity",
             "speed_recovery_divisors", "collision_point_x_signs", "collision_point_y_signs"):
    REVIEW[name] = ("immutable_game_data", True, False, "asset_build_identity", False, False,
                    "linked parameter table consumed by carsim", None)
for name in ("lnoffsets", "gterrtrk", "r_zp", "row_ctr_zs", "xcols", "trackctrpos2"):
    REVIEW[name] = ("track_resources", True, False, "derive", False, True,
                    "frontend main derives from row or column number", None)
for name in ("road_trk", "td_18_ref", "td19hdl", "tdfrompathrow22", "g_column_of_trkdata21_pth",
             "g_trackpiecescounter", "g_td01_track_filecpy", "trackdata_penalty_related", "trksign"):
    REVIEW[name] = ("track_resources", True, False, "compiled_track_identity", False, True,
                    "frontend assigns arena slots; track compiler supplies values", "track rebuild")
for name in ("wallrecrecord", "g_planlist", "terheight", "trklst"):
    REVIEW[name] = ("track_resources", True, False, "asset_build_identity", False, False, None, None)
for name in ("td3", "st_hdg", "idxtrk", "tagtrk", "g_hillf"):
    REVIEW[name] = ("track_resources", True, False, "active_track_and_start", False, True,
                    "track/opponent or logo setup", None)
for name in ("nextpos_normalip", "pl_i", "plncurrptr", "road_num", "element_min_wall", "wall_wallelement",
             "g_cursurfacekindvalue", "test_pln", "hgthgt", "x_course_part", "road_elem_ctrz"):
    REVIEW[name] = ("temporary_scratch", True, False, "recompute_query", True, True,
                    "getpinfo or movecar fills query result", "each relevant collision query")
for name in ("centerpos", "veh_position", "veh_z", "rotxvehicle", "yrotrotveh", "anglerotate_car",
             "tvec2", "pln_rot_output", "pln_rotate_z", "car_roty_pln", "car_rotate_xc", "frwhl_angadjusted"):
    REVIEW[name] = ("temporary_scratch", True, False, "derive", True, True,
                    "movecar and move_on_plane stage and consume current car operands", None)
for name in ("wallanchor_x", "wallanchor_z", "wall_facingang"):
    REVIEW[name] = ("temporary_scratch", True, False, "recompute_query", True, True,
                    "getpinfo sets fields on selected wall route", "conditional collision query write")
REVIEW.update({
    "inrepflg": ("replay_state", False, False, "outer_replay_audio_control", False, False,
                "race/replay start and transition", None),
    "replay_state_cache": ("audio_state", False, True, "audio_continuity_only", False, False,
                           "startup initializer -1; myupdatesfx caches inrepflg", None),
    "cammd": ("camera_state", False, True, "presentation_mode", False, False, None, None),
    "intraffic": ("camera_state", False, True, "presentation_mode", False, False,
                "race setup and replay reset", None),
    "viewyshift": ("camera_state", False, True, "presentation_mode", False, False,
                  "doreplay updates manual view height", None),
    "frmcs_time": ("race_configuration", False, False, "derive", False, True,
                  "initsim computes 100 / rate_frame", "initsim"),
})


for name in ("TerName", "scene3", "intro_color_max", "animation_outline_color", "performGraphColor",
             "txt_bounds_bottom", "numid", "bitmapdash", "entry_score_index", "spdneedlegaugeclr",
             "g_dastbmpbuf", "dasm_shp_7", "dasty", "rfy5", "scrorder_idxs"):
    REVIEW.setdefault(name, ("presentation_state", False, True, None, None, None, None, None))
for name in ("statemgmtcpy", "gamerptrs", "hscore_trk11_ptr", "fntndat", "g_miscfile_ptr", "skyres_handle",
             "game2res_pointer", "material_clrlist_ptr", "material_color_table_pointer",
             "material_pattern_table_pointer", "material_pattern2_table_ptr"):
    REVIEW.setdefault(name, ("resource_cache", None, None, "rebind_resources", False, None, None, None))
for name in ("track04_plyraero", "trackdata_05_opp_aerotbl"):
    REVIEW[name] = ("vehicle_definitions", True, False, "derive_and_rebind", False, True,
                    "frontend main partitions arena; getsimdata fills coefficients", "vehicle load")
REVIEW.update({
    "one_through_fourteen_table": ("immutable_game_data", None, None, None, None, None,
                                  "linked initializer; consumer unresolved", None),
    "line_edit_x": ("input_state", False, True, "text_entry_only", False, None, "get_pstring", "get_pstring"),
    "line_edit_y": ("input_state", False, True, "text_entry_only", False, None, "get_pstring", "get_pstring"),
    "flagsdown": ("input_state", True, False, "normalized_input_after_sampling", False, None, "getmousepos", None),
    "g_audchnkvalue": ("audio_state", False, True, "audio_continuity_only", False, None, "audio_init_chunk", None),
    "frm_rate2": ("race_configuration", True, False, "startup_frame_rate", False, False, "initmodes", "msetrender"),
    "g_vid_flag6": ("platform_state", None, None, None, False, None, "initmodes", None),
    "pass_check_flag": ("historical_compatibility_state", True, False, "outer_race_driver", False, False,
                        "frontend main and getprotection", None),
    "resbuftext": ("temporary_scratch", False, True, "derive", False, True, "caller formats text", None),
})


WHEEL_GROUPS = ("pts_set", "secondveccar", "veccar", "car_dvecs",
                "veco", "secondoveh", "opponent_pointc", "veh_od")
for name in WHEEL_GROUPS:
    REVIEW[name] = ("presentation_state", False, True, "derive_from_vehicle_geometry", False, True,
                    "init_3dcars supplies six vertices for one wheel", "car shape load")


REVIEW["g_matrix_yrot"] = ("temporary_scratch", True, False, "invalidate_with_mat_y_rot_angle",
                           False, True, "makematrix fills on a non-cardinal cache miss", None)
for name in ("mat_quarter_turn", "mat_half_turn", "mat_three_quarters_turn", "mat_no_turn"):
    REVIEW[name] = ("immutable_game_data", True, False, "derive", False, True,
                    "INIT_MATRIX computes the four cardinal Y matrices", None)


ADJACENCY = {
    "td13_replay_hdr": "0x1a bytes immediately before td14tb in the allocation",
    "td14tb": "0x385-byte element plane immediately before td15p_9",
    "td15p_9": "0x385-byte terrain plane immediately before g_tdreplay16buf",
    "g_tdreplay16buf": "Stream immediately follows the two maps; legacy save writes from header in one transfer",
    "poly_link_list": "Index 400 reaches polyinfo_reset_marker",
    "polyinfo_reset_marker": "Aliases index 400 of the polygon link list",
    "line_input_font_header": "Four-byte pointer view includes the adjacent fontdefseg word",
    **{name: "settires reads a full 24-vector span across four adjacent 6-vector allocations"
       for name in WHEEL_GROUPS},
}

SPECIAL_ACCESSES = {
    "cvxs_a": {
        "pointee_writers": ["game/carsim.c:initsim", "game/carsim.c:movesim", "game/race.c:moveeverything"],
        "pointee_readers": ["game/carsim.c:gotosim", "game/race.c:moveeverything"],
    },
    "g_tdreplay16buf": {
        "pointee_writers": ["game/race.c:moveeverything", "game/race.c:replay loading paths"],
        "pointee_readers": ["game/carsim.c:movesim", "game/race.c:replay saving paths"],
    },
    "core": {
        "pointee_writers": ["game/carsim.c:initcar", "game/carsim.c:movecar", "game/carsim.c:doengine",
                            "game/carsim.c:dohandling", "game/rpmrand.ASM:mygetseeds"],
        "pointee_readers": ["game/rpmrand.ASM:mysetseeds"],
    },
    "plncurrptr": {"alias_note": "Interior of the plane resource or catalog. Companion g_planlist covers the backing allocation."},
    "material_clrlist_ptr": {"alias_note": "Signed-word pointer in carsim, full MATERIALCLRLIST in renderer. Some operations replace the binding during a scene change."},
}


def read(path):
    return json.loads(path.read_bytes())


def compact(items):
    return sorted({f"{item['source']}:{item['function']}" for item in items})


def classify(name, row):
    if name in REVIEW:
        return REVIEW[name], "VERIFIED_SOURCE"
    source = row["owner_subsystem"]
    funcs = row["readers"] + row["writers"]
    replay = row.get("replay_determinism")
    replay = replay.get("class") if isinstance(replay, dict) else replay
    if replay == "immutable_table_or_configuration":
        owner = "immutable_game_data"
    elif replay in ("normalized_replay_input_or_cursor", "replay_presentation_or_selection_state"):
        owner = "replay_state"
    elif replay in ("recomputed_transform_cache", "derived_simulation_frame_scratch"):
        owner = "temporary_scratch"
    elif replay == "deterministic_race_configuration":
        owner = "race_configuration"
    elif funcs and all(x["source"] == "game/trackedt.c" for x in funcs):
        owner = "editor_state"
    else:
        owner = SUBSYSTEMS.get(source, "unresolved")
    # Keep unanswered closure and restore questions explicit. A device-looking
    # name and a direct-use heuristic do not establish noninterference.
    values = (owner, None, None, None, None, None, None, None)
    return values, "INFERRED" if owner != "unresolved" else "UNKNOWN"


def literal_macros():
    candidates = defaultdict(set)
    pattern = re.compile(r"^\s*#define\s+(\w+)\s+(0x[0-9a-fA-F]+|[0-9]+)(?:[uUlL]+)?\s*(?://.*|/\*.*\*/\s*)?$", re.M)
    for folder, suffix in (("include", "*.h"), ("game", "*.c"), ("lib", "*.c")):
        for path in (ROOT / folder).glob(suffix):
            for name, value in pattern.findall(path.read_text(encoding="ascii")):
                candidates[name].add(int(value, 0))
    return {name: next(iter(values)) for name, values in candidates.items() if len(values) == 1}


def declaration_extent(row, sizes, macros):
    """Use explicit C types when older state-model sizing missed current macros."""
    if row["size_bytes"] is not None:
        return row["size_bytes"], row.get("size_basis")
    spelling = row.get("type") or ""
    declaration = row.get("declaration") or ""
    match = re.fullmatch(r"([^\[\]]+?)\s*((?:\[[^\]]*\]\s*)*)", spelling)
    if not match or not declaration:
        return None, None
    base, dims = match.groups()
    base = " ".join(base.split())
    dimensions = re.findall(r"\[([^\]]*)\]", dims)
    if "*" in base:
        width = 4 if re.search(r"\b(far|FAR|huge|HUGE)\b", base) else 2
    elif base.startswith("struct "):
        width = sizes.get(base.split()[-1])
    else:
        width = layouts.PRIMITIVES.get(base, (None, None))[0]
    if width is None:
        return None, None
    if dimensions == [""] and width == 1:
        literal = re.search(r'=\s*("[^"\n]*")\s*;', declaration)
        if literal:
            return len(ast.literal_eval(literal[1])) + 1, "DERIVED initialized C string incl. NUL"
    for dim in dimensions:
        if dim in macros:
            width *= macros[dim]
        elif re.fullmatch(r"(?:0x[0-9a-fA-F]+|[0-9]+)", dim):
            width *= int(dim, 0)
        else:
            return None, None
    return width, "DERIVED MSC medium-model explicit C declaration"


def build(model, machine_report=None):
    machine_sites = defaultdict(list)
    for function in (machine_report or {}).get("routines", []):
        for name, sites in function.get("registered_absolute_references", {}).items():
            machine_sites[name].append([function["name"], sites[0][0], sites[0][2], len(sites)])
    registry = read(ROOT / "layout/names-registry.json")["names"]
    bindings = read(ROOT / "layout/data-symbols.json")
    rows = sorted(model["data_symbols"], key=lambda r: r["address"])
    assert {r["address"] for r in rows} == {int(addr) for addr, r in registry.items() if r["kind"] == "data"}
    rows += [dict(r, owner_subsystem="menu_ui", storage="initialized",
                  owner_objects=[r["owner_object"]], lifetime={"value": "race UI"},
                  readers=[{"source": "game/race.c", "function": "doreplay"}],
                  writers=[], address_escapes=[{"source": "game/race.c", "function": "doreplay"}])
             for r in model["supplemental_target_object_extents"]]
    sizes = {tag: record["canonical"]["size"] for tag, record in layouts.build().items()}
    sizes.update(RECTANGLE=8, scene_shape=14, coord_pair=4)
    macros = literal_macros()
    runtime = read(ROOT / "layout/manifest.json")["runtime_data_members"]
    ctype = next(r for r in runtime if r["id"] == "library_ctype_192414")["binding"]["storage"]["_DATA"]
    for row in rows:
        row["size_bytes"], row["size_basis"] = declaration_extent(row, sizes, macros)
        if row["name"] == "_ctype" and row["address"] == ctype["start"]:
            row["size_bytes"] = ctype["end"] - ctype["start"]
            row["type"] = "unsigned char[]"
            row["size_basis"] = "pinned ctype.asm _DATA from layout/manifest.json"
    addresses = sorted(r["address"] for r in rows)
    by_address = {r["address"]: r for r in rows}
    strict_aliases = defaultdict(list)
    for symbol, details in bindings["symbols"].items():
        if not details.get("original_instruction_anchors"):
            continue
        address = details["load_address"]
        ix = bisect_right(addresses, address) - 1
        if ix < 0:
            continue
        owner = by_address[addresses[ix]]
        size = owner["size_bytes"]
        if address == owner["address"] or (size is not None and address < owner["address"] + size):
            strict_aliases[owner["name"]].append([symbol, address - owner["address"], details.get("width")])
    result = []
    for row in sorted(rows, key=lambda x: x["address"]):
        name = row["name"]
        (domain, influences, presentation, restore, local, derivable, init, reset), evidence = classify(name, row)
        storage = row["storage"]
        if init is None and storage in {"bss", "communal"}:
            init = "zero at process startup; later writes listed separately"
        if init is None and storage == "initialized":
            init = "loaded-image initializer"
        readers, writers = compact(row["readers"]), compact(row["writers"])
        escapes = compact(row["address_escapes"])
        files = sorted({site.split(":")[0] for site in readers + writers + escapes})
        overlaps = []
        if row["size_bytes"]:
            ix = bisect_right(addresses, row["address"])
            stop = row["address"] + row["size_bytes"]
            overlaps = [by_address[a]["name"] for a in addresses[ix:bisect_right(addresses, stop - 1)]]
        refs = row.get("evidence", [])
        declared = next((x["citation"] for x in refs if isinstance(x, dict) and x.get("kind") == "accepted_c_declaration"), None)
        entry = dict(name=name, address=row["address"], size_bytes=row["size_bytes"], storage=storage,
                     size_basis=row["size_basis"], type=row["type"], link_owners=row["owner_objects"], domain=domain, evidence_class=evidence,
                     declaration_site=declared, lifetime=row["lifetime"]["value"], initialization=init,
                     reset=reset, readers=readers, writers=writers, address_escapes=escapes,
                     influences_future_simulation=influences, presentation_only=presentation, save_restore=restore,
                     could_be_local=local, derivable=derivable, adjacency_reliance=ADJACENCY.get(name), overlapping_views=overlaps,
                     shared_access_sources=files if len(files) > 1 else [],
                     shared_subsystem_lead=row["owner_subsystem"] if row["owner_subsystem"].startswith("shared/") else None)
        if strict_aliases[name]:
            entry["instruction_anchored_aliases"] = sorted(strict_aliases[name])
        if name in WHEEL_GROUPS:
            entry["pointee_readers"] = ["game/trkscene.c:settires"]
        if machine_sites[name]:
            entry["absolute_ds_sites"] = machine_sites[name]
        entry.update(SPECIAL_ACCESSES.get(name, {}))
        result.append(entry)
    return {
        "schema": "native-ready-state-ownership-v1",
        "scope": "Registered globals plus the accepted supplemental object extents. Embedded state is in canonical-types.json.",
        "evidence": ["layout/names-registry.json", "layout/data-symbols.json", "tools/porting/state_model.py"],
        "semantics": "Null means unresolved or path-dependent. Reads and writes are source name sightings with function-level deduplication. No absence proof follows from an empty list. Overlap is of documented views and by itself proves no dependency.",
        "domains": DOMAINS,
        "unregistered_bound_views": [
            {"name": name, "address": bindings["symbols"]["_" + name]["load_address"],
             "size_bytes": width, "access_site": site, "relationship": relationship,
             "evidence_class": "VERIFIED_SOURCE"}
            for name, width, site, relationship in (
                ("mat_y_rot_angle", 2, "game/polygon.c:makematrix", "Y cache key initialized to 0xFFFF"),
                ("f36f40_whlData", 2, "game/carsim.c:move_on_plane", "fallback cache key initialized to 9999"),
                ("fontdefseg", 2, "lib/linerend.ASM", "segment word of the line input font pointer overlay"),
                ("dtatransbuffer", 30, "lib/gfxres.ASM", "DTA prefix followed by foundfilepath"),
                ("foundfilepath", 98, "lib/gfxres.ASM", "filename region follows DTA prefix"),
            )
        ],
        "globals": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--machine", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(build(read(args.model), read(args.machine) if args.machine else None), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
