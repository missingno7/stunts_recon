"""Add reviewed field semantics and direct member-use leads to the layout index."""

from collections import defaultdict
import re

from . import layouts

# Record-wide lifecycle, persistence and representation. Field-specific overrides
# below are evidence-backed; an open value has never been inferred from its name.
RECORDS = {
    "GAMESTATE": ("initsim; partial reset by mode", "Full 0x460-byte in-memory rewind record", "Separate simulation, camera history and presentation side effects; retain explicit legacy codec"),
    "CARSTATE": ("initcar seeds both vehicle instances; initsim supplies starts and transmissions", "Two embedded copies per checkpoint", "Vehicle dynamics and route progress with explicit fixed-width arithmetic"),
    "GAMEINFO": ("Frontend selection or replay header load", "0x1A-byte RPL prefix; active and backup instances", "RaceConfiguration plus wire-only ReplayHeader"),
    "SIMD": ("getsimdata copies resource, then replaces aerorestable", "External vehicle input; fresh arena pointers on reload", "VehicleDefinition plus DashboardDefinition and generated drag span"),
    "TRACKOBJECT": ("trackconst initialized catalog and trkscene use", "Linked static data; referenced by track code, not directly saved", "Catalog entry with IDs for route metadata and full/low LOD geometry"),
    "TRKOBJINFO": ("trackconst initialized element blocks", "Linked static data; route graph and opponent input", "Route block with explicit typed optional route/camera variant"),
    "SHAPE3D": ("makeobjdef populates runtime descriptor", "Rebuild from four-byte asset header and resource spans", "Decoded mesh plus original immutable index/cull metadata"),
    "SHAPE2D": ("Sprite loader or window allocator creates header", "16-byte legacy asset wire header when serialized", "Bitmap + integer dimensions and typed origin/hotspot/format attributes"),
    "SPRITE": ("sprite_make_window places descriptor and row table; setup copies descriptor", "Process-local window descriptor", "Window or bitmap clip and explicit row-stride/table span"),
    "VECTOR": ("Caller-owned local/resource/embedded state", "Little-endian signed words in embedded records and asset vertex stream", "Vec3 of int16_t tagged by coordinate space"),
    "VECTORLONG": ("Caller-owned, including initcar and movecar", "Embedded checkpoint values", "World position with int32_t components and scale-aware operations"),
    "POINT2D": ("Caller-owned or asset table", "Depends on containing record", "2D fixed-width point tagged by coordinate space"),
    "MATRIX": ("makematrix, xformx, xformy, xformz and caller copies", "Derived cache or PLANE member", "Q14 matrix with explicit column-major serialization"),
    "MAT3": ("Same initialization as MATRIX wrapper", "Depends on containing record", "9 signed Q14 coefficients"),
    "PLANE": ("Track resource and model/road selection", "Track input; no live pointer slot serialization", "Track collider plane with fixed-point transform"),
    "WALLREC": ("Track resource and wall selection", "Track input", "Track wall orientation and anchor"),
    "TRACKRESULT": ("gettlistpoint writes through route-center pointer", "Aliases route spans in CARSTATE", "Typed route query result"),
    "SHAPE3DHEADER": ("Parsed directly by makeobjdef", "Four asset bytes", "Checked unsigned counts and retained reserved byte"),
    "GAMESTATE_SNAPSHOT": ("finishgame copies core+0x13c when didrace bit 2 is clear", "Race summary for evaluation; not the live checkpoint", "RaceResult"),
    "AudioEvent": ("Audio decoder or timer queue", "Audio protocol fields with a distinct native runtime layout", "Typed event with explicit codec"),
    "ENGINESOUND": ("Static profile supplied to audio_init_engine", "Linked model metadata; runtime far names are asset references", "Immutable engine sound profile and resource IDs"),
    "AUDIO_CAR_FRAME": ("myupdatesfx populates the frame ring", "Audio continuity only", "Presentation sample generated from vehicle state"),
    "LOOKAHEAD_TILE": ("Renderer direction-specific tables", "Static presentation input", "Signed row and column deltas plus detail code"),
    "HighScoreRecord": ("Frontend file load or result insertion", "52-byte HIG entry, seven per file", "Explicit HIG codec and typed score representation"),
    "TRKOBJINFO_LINK_BYTES": ("Overlay in track catalog", "Interpret in enclosing route record context", "Discriminated linked route metadata"),
}

# A meaning is distinct from the declaration and any physical calibration.
FIELDS = {
    "GAMESTATE": {
        "game_frame": ("Frame index before next tick", "frames", "0 on init; replay uses the pre-increment index", "game/carsim.c:movesim; game/carsim.c:gotosim"),
        "game_end_delay_elapsed": ("End transition elapsed ticks", "frames", "0 initially", "game/carsim.c:initsim; game/carsim.c:movesim; game/carsim.c:finishgame"),
        "game_end_delay_limit": ("End transition target ticks", "frames", "1 on init, rate or 4*rate by outcome, extended during moving crash", "game/carsim.c:initsim; game/carsim.c:movesim; game/carsim.c:finishgame"),
        "game_3F6autoLoadEvalFlag": ("Player race end reason", None, "0 running, 1 crash, 2 speed-suppressing crash, 3 finish, 4 immediate end. Crash input 5 maps to 1 after speed suppression.", "game/carsim.c:finishgame; game/race.c:run_game"),
        "game_inputmode": ("Simulation input phase", None, "0 waiting/staging, 1 recorded input active, 2 logo simulation", "game/carsim.c:initsim; game/carsim.c:movesim; game/carsim.c:initlogo"),
        "game_checkpoint_valid": ("Checkpoint validity byte", None, "0 invalid, 1 valid", "game/carsim.c:initsim; game/carsim.c:gotosim"),
        "kevinseed": ("Tick boundary capture of live Kevin RNG", None, "Six raw bytes. Only refreshed on a checkpoint tick.", "game/carsim.c:movesim; game/carsim.c:gotosim; game/rpmrand.ASM:mygetseeds"),
        "game_penalty": ("Accumulated route time penalty", "frames", "0 on init; add g_penaltytm on penalty path", "game/carsim.c:moveplayer; game/carsim.c:finishgame"),
        "game_speed_frame_sum": ("Sum of player movement speed samples", "Q8 mph samples", "0 on init", "game/carsim.c:initsim; game/carsim.c:moveplayer; game/frontend.c:evaluation"),
        "game_total_finish": ("Player finish time including penalties and compacted elapsed time", "frames", "0 before finish", "game/carsim.c:finishgame"),
        "game_opponent_finish_time": ("Opponent finish time including elapsed compacted time", "frames", "0 before finish", "game/carsim.c:finishgame"),
        "game_opponent_speed_limit": ("Opponent target speed used by engine", "mph before conversion to Q8", None, "game/carsim.c:moveopponent; game/carsim.c:gettlistpoint"),
        "game_debris_vertical_step": ("Signed per-fragment vertical velocity step", "raw legacy step", "24 signed 16-bit values; 48-byte declaration elsewhere is a byte view", "game/carsim.c:init_explode; game/carsim.c:update_crash_debris"),
        "game_track_object_broken": ("Broken track object flags", None, "0 at reset", "game/carsim.c:initsim; game/carsim.c:movecar; game/render.c:drawworld"),
        "field_45F": ("Unresolved final checkpoint byte", None, None, "game/carsim.c:movesim,gotosim copy complete extent"),
    },
    "CARSTATE": {
        "car_posWorld1": ("Current world position", "64 long units per short-map unit", None, "game/carsim.c:initcar; game/carsim.c:movecar"),
        "car_posWorld2": ("Previous world position for current move", "64 long units per short-map unit", None, "game/carsim.c:movecar"),
        "car_rotate": ("Legacy Euler angles; x is heading as consumed by collision and camera", "1024/turn", None, "game/carsim.c:movecar; game/carsim.c:calccoll"),
        "car_speed": ("Engine-coupled speed", "unsigned Q8 mph", "0 stopped; specific doengine branches cap at 245 mph or test 250 mph", "game/carsim.c:doengine"),
        "car_speed2": ("Road speed used for displacement", "unsigned Q8 mph", "0 stopped. Can differ from engine speed.", "game/carsim.c:movecar; game/carsim.c:doengine"),
        "car_trackdata3_index": ("Active route segment", None, "-1 signifies unavailable route segment", "game/carsim.c:moveplayer; game/race.c:movehelicopters"),
        "car_fpsmul2": ("Gear-knob display hold countdown after shift", "frames", "0 idle. Loaded with rate_frame + rate_frame/2 on accepted shift; decremented outside gear transition.", "game/carsim.c:doengine; game/race.c:dodash"),
        "car_transmission": ("Transmission selection", None, "0 manual; nonzero automatic for doengine", "game/carsim.c:initcar; game/carsim.c:doengine"),
        "car_crashBmpFlag": ("Vehicle crash/finish outcome", None, "0 active, 1 crash, 2 suppressed motion, 3 finish", "game/carsim.c:finishgame"),
        "car_route_has_link": ("Route query link flag", None, None, "game/carsim.c:gettlistpoint; game/race.c:movehelicopters"),
        "car_rc3": ("Unresolved wheel words; zeroed by initcar", None, None, "game/carsim.c:initcar"),
        "car_rc4": ("Unresolved wheel words; zeroed at initialization and positive shock", None, None, "game/carsim.c:initcar; game/carsim.c:doshock"),
        "field_B8": ("Unresolved word after TRACKRESULT overlay", None, None, "include/car.h"),
        "field_BA": ("Unresolved word after TRACKRESULT overlay", None, None, "include/car.h"),
    },
    "GAMEINFO": {
        "game_playercarid": ("Four-byte player vehicle asset identifier", "resource ID bytes", None, "include/gamerec.h; game/race.c:run_game"),
        "game_opponentcarid": ("Four-byte opponent vehicle asset identifier", "resource ID bytes", None, "include/gamerec.h; game/race.c:run_game"),
        "game_trackname": ("Nine-byte track file name slot", "filename bytes", None, "include/gamerec.h; game/frontend.c"),
        "game_framespersec": ("Simulation rate in one low byte; legacy header byte 0x17 is C padding", "frames/sec", "10 or 20 normal rate", "include/gamerec.h; game/race.c:run_game"),
        "game_recordedframes": ("Length/cursor bound for recorded input stream", "frames", "wire parser reads unsigned. Preserve 16-bit bits and validate session bounds.", "game/race.c:loadreplay; tools/porting/format_reference.py:parse_replay"),
        "game_opponenttype": ("Opponent selector", None, "0 no opponent; frontend cycles 1 through 6", "game/frontend.c; game/carsim.c:movesim"),
    },
    "SIMD": {
        "num_gears": ("Maximum forward gear index used by shift logic", "gear number", "5 or 6 across eleven stock resources", "game/carsim.c:doengine; resource scan"),
        "car_mass": ("Unsigned divisor of narrowed engine acceleration calculation", "raw coefficient", "15 through 55 across eleven stock resources", "game/carsim.c:doengine; 0x07E4D through 0x07E66"),
        "idle_rpm": ("Initial and low-speed idle rate", "legacy RPM value", "750 through 2000 across eleven stock resources", "game/carsim.c:initcar,doengine; resource scan"),
        "aero_resistance": ("Coefficient for generated drag lookup", "raw", "drag[i] = narrow_i16((i32(coefficient) * i * i) >> 9), i in 0..63", "game/carsim.c:getsimdata"),
        "aerorestable": ("Process-local pointer to derived aerodynamic lookup", None, "Four-byte wire slot precedes runtime overwrite", "game/carsim.c:getsimdata; game/carsim.c:doengine"),
        "idle_torque": ("Unsigned low-RPM torque; original zero-extends the byte", "raw", None, "game/carsim.c:doengine at 0x07e23..0x07e26"),
        "torque_curve": ("Unsigned torque table indexed by RPM >> 7", "raw", "104 entries; validate input/table bounds in new codecs", "game/carsim.c:doengine"),
        "sliding": ("Five signed surface grip coefficients", "raw", "Five-word array including the first word of the split local view", "game/carsim.c:dohandling"),
        "steeringdots": ("Unsigned pairs indexed by steering magnitude", "pixels", "62 bytes", "game/race.c:dodash"),
        "spdpoints": ("Unsigned dashboard points and digit origins, selected via spdcenter.y", "pixels", "208 bytes", "game/race.c:dodash"),
        "revpoints": ("Unsigned tachometer points", "pixels", "256 bytes", "game/race.c:dodash"),
    },
    "TRKOBJINFO": {
        "cameraOverlay": ("Two bytes interpreted together or separately according to route path", None, "Zero pointer falls back to default route/camera data. A nonzero word is a pointer only in the matching consumer context.", "game/carsim.c:gettlistpoint; game/trkscene.c route-build consumers"),
    },
    "SHAPE3D": {
        "numpaints": ("Runtime count occupies one byte", None, "Asset unsigned byte. High byte is untouched by makeobjdef.", "game/uires.c:makeobjdef; original 0x1955a; locked-machine fixture"),
        "reserved": ("Untouched runtime byte adjacent to numpaints", None, None, "game/uires.c:makeobjdef; original 0x1955a; locked-machine fixture"),
    },
    "SPRITE": {
        "sprite_lineofs": ("CS-relative pointer to per-row word offsets", "bytes from bitmap segment base", "First row at 16; add padded pitch per row", "lib/patlines.ASM:sprite_make_wnd; lib/linerend.ASM"),
        "sprite_widthsum": ("Window horizontal width term used by line clip/redraw", "pixels", None, "lib/patlines.ASM:sprite_make_wnd; lib/linerend.ASM"),
    },
}


def field_uses(records):
    names = defaultdict(set)
    for tag, record in records.items():
        for view in (record["canonical"], *record["other_views"]):
            fields = view["fields"]
            for row in fields:
                names[row["name"]].add(tag)
    unique = {name: next(iter(tags)) for name, tags in names.items() if len(tags) == 1}
    captures = defaultdict(lambda: defaultdict(set))
    access = re.compile(r"(?:->|\.)\s*([A-Za-z_]\w*)")
    suffix = re.compile(r"(?:\s*\[[^\];]*\])*(?:\s*\.\s*(?:x|y|z|lx|ly|lz))?\s*(\+\+|--|[-+|&*/^]=|=(?!=))")
    for folder in ("game", "lib"):
        for path in sorted((layouts.ROOT / folder).glob("*.c")):
            text = path.read_text(encoding="ascii")
            functions, _, code = layouts.prior.c_functions(text)
            for name, start, end in functions:
                body = code[start:end]
                use = f"{folder}/{path.name}:{name}"
                for match in access.finditer(body):
                    field = match[1]
                    if field not in unique:
                        continue
                    tag = unique[field]
                    tails = suffix.match(body, match.end())
                    if tails:
                        captures[(tag, field)]["direct_writer_leads"].add(use)
                    if not tails or tails[1] != "=":
                        captures[(tag, field)]["direct_reader_leads"].add(use)
    return captures


def describe(records):
    uses = field_uses(records)
    for tag, rec in records.items():
        init, persistence, native = RECORDS[tag]
        rec.update(initialization=init, persistence=persistence, native_recommendation=native)
        for field in rec["canonical"]["fields"]:
            name = field["name"]
            for kind, funcs in uses[(tag, name)].items():
                field[kind] = sorted(funcs)
            review = FIELDS.get(tag, {}).get(name)
            if not review and re.search(r"(^field_|unk|opaque|^reserved$)", name, re.I):
                field["semantic_review"] = {"evidence_class": "UNKNOWN", "meaning": None,
                                            "units": None, "values": None}
            if review:
                meaning, units, values, citation = review
                status = "UNKNOWN" if meaning.startswith("Unresolved") else "VERIFIED_SOURCE"
                if tag == "SHAPE3D":
                    status = "VERIFIED_MACHINE"
                field["semantic_review"] = dict(meaning=meaning, units=units, values=values,
                                                citation=citation, evidence_class=status)
    return records
