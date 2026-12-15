"""Reproduce the track catalog from the accepted track tables."""
from __future__ import annotations

import argparse
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CATALOG = ROOT / "docs/native-ready/data/track-elements.json"
START = dict.fromkeys((1, 0x86, 0x93), 0)
START.update(dict.fromkeys((0x87, 0x94, 0xB3), 512))
START.update(dict.fromkeys((0x88, 0x95, 0xB4), 256))
START.update(dict.fromkeys((0x89, 0x96, 0xB5), 768))
CONTINUATIONS = {253: (-1, -1), 254: (0, -1), 255: (-1, 0)}

HILL_ROADS = {
    7: {4: 182, 14: 186, 24: 190, 39: 194, 59: 194, 98: 194},
    8: {5: 183, 15: 187, 25: 191, 36: 195, 56: 195, 95: 195},
    9: {4: 184, 14: 188, 24: 192, 38: 196, 58: 196, 97: 196},
    10: {5: 185, 15: 189, 25: 193, 37: 197, 57: 197, 96: 197},
}
SHAPE_NAMES = {
    "barn": "Barn", "brid": "Bridge ramp", "btur": "Banked large corner",
    "chi1": "Chicane variant 1", "chi2": "Chicane variant 2",
    "elrd": "Elevation transition", "fini": "Start/finish", "gass": "Gas station",
    "lban": "Left banking transition", "loop": "Loop", "offi": "Office",
    "pipe": "Pipe", "ramp": "Elevated ramp", "rban": "Right banking transition",
    "rdup": "Hill straight", "road": "Straight", "stur": "Large corner",
    "tenn": "Tennis court", "tunn": "Tunnel", "turn": "Small corner",
    "inte": "Crossroads", "offl": "Small left split", "offr": "Small right split",
    "palm": "Palm", "bank": "Banked straight", "sofl": "Large left split",
    "sofr": "Large right split", "sram": "Elevated ramp variant",
    "selr": "Elevated deck variant", "elsp": "Elevated crossing", "cact": "Cactus",
    "spip": "Pipe obstacle", "sest": "Elevated large corner", "wroa": "Highway straight",
    "barr": "Barrier", "lco0": "Left up/down corkscrew",
    "rco0": "Right up/down corkscrew", "gwro": "Highway transition",
    "wind": "Windmill", "boat": "Boat", "rest": "Restaurant",
    "hpip": "Half-pipe", "vcor": "Horizontal corkscrew",
    "loo1": "Loop upper overlay", "lco1": "Left corkscrew overlay",
    "rco1": "Right corkscrew overlay", "pip2": "Pipe upper overlay",
    "tun2": "Tunnel roof overlay", "sigl": "Left guide sign", "sigr": "Right guide sign",
    "fenc": "Straight fence",
}
# Inclusive ranges of local plane family and wall record IDs in getpinfo.
PLANE_FAMILIES = {
    0: [[0, 0], [0x83, 0x84]],
    10: [[0, 1]], 11: [[0, 1]],
    16: [[0, 0], [3, 3]], 17: [[0, 0], [3, 3]],
    **dict.fromkeys((18, 19, 20, 21, 22), [[0, 0], [2, 2]]),
    23: [[0, 0], [0x19, 0x22]], 24: [[0, 0], [0x23, 0x2C]],
    25: [[0, 0], [6, 6]], 26: [[0, 0], [7, 0x18]],
    27: [[0, 0], [0x2D, 0x38]], 28: [[0, 0], [0x85, 0x85]],
    29: [[0, 0], [0x46, 0x4E]], 30: [[0, 0], [0x39, 0x44]],
    31: [[0, 0], [0x39, 0x45]], 32: [[0, 0], [0x4F, 0x68]],
    33: [[0, 0], [0x69, 0x82]], 35: [[0, 0], [0x3A, 0x44]],
}
WALL_IDS = {
    10: [[0xBA, 0xBD]], 11: [[0xBA, 0xBA], [0xBC, 0xBC]],
    16: [[0x64, 0x66]], 17: [[0x64, 0x65], [0x67, 0x67]],
    18: [[0x64, 0x65]], 19: [[0x64, 0x65]], 20: [[0x64, 0x65], [0x67, 0x68]],
    21: [[0x69, 0x8C]], 22: [[0x64, 0x65]],
    23: [[0x65, 0x65]], 24: [[0x64, 0x64]], 25: [[0x65, 0x65]],
    26: [[0x7B, 0x8C]], 28: [[0x95, 0x9A]], 29: [[0x9F, 0xA0]],
    30: [[0x9B, 0x9C]], 31: [[0x9B, 0x9E]], 32: [[0x32, 0x63]],
    33: [[0, 0x31]], 34: [[0x8D, 0x94]], 35: [[0xB9, 0xB9]],
    65: [[0xA1, 0xA4]], 66: [[0xA5, 0xA8]], 67: [[0xA9, 0xAC]],
    68: [[0xAD, 0xB0]], 69: [[0xB1, 0xB4]], 70: [[0xB5, 0xB8]],
}


def hill_variant(terrain, code):
    return HILL_ROADS.get(terrain, {}).get(code, 0)


def _initializer(source, name):
    match = re.search(rf"\b{name}\[\d+\](?:\[\d+\])?\s*=\s*\{{(.*?)\}};", source, re.S)
    if not match:
        raise ValueError(f"initializer missing for {name}")
    return re.sub(r"/\*.*?\*/", "", match[1], flags=re.S)


def _fields(source, name, count, width):
    rows = [r.split(",") for r in re.findall(r"\{([^{}]*)\}", _initializer(source, name))]
    if len(rows) != count or any(len(row) != width for row in rows):
        raise ValueError(f"unexpected extent for {name}")
    return [[field.strip() for field in row] for row in rows]


def _index(field, name):
    if field == "0":
        return None
    return int(re.fullmatch(rf"&{name}\[(\d+)\]", field)[1])


def build_catalog():
    source = (ROOT / "game/trkconst.c").read_text()
    scene = (ROOT / "game/trkscene.c").read_text()
    resources = re.findall(r'"([^"]+)"', _initializer(source, "aBarn"))
    recipe = json.loads((ROOT / "recipes/trkconst.json").read_text())
    public_offsets = {entry["name"][1:]: entry["offset"]
                      for entry in recipe["object_declarations"]["publics"]}
    vectors = {}
    near_bases = {}
    for table in sorted(public_offsets, key=public_offsets.get):
        if table.endswith("_LIST") or table.startswith("shapedata42_"):
            data = bytes(int(x) for x in re.findall(r"\d+", _initializer(source, table)))
            if len(data) != recipe["public_object_sizes"]["_" + table]:
                raise ValueError(f"unexpected vector storage extent for {table}")
            vectors[table] = data
            near_bases[table] = recipe["dgroup_offset"] + public_offsets[table]

    def spans(table, offset, index):
        start = near_bases[table] + offset + index * 12
        return [[name, max(start, base) - base,
                 min(start + 18, base + len(vectors[name])) - max(start, base)]
                for name, base in near_bases.items()
                if start < base + len(vectors[name]) and start + 18 > base]

    def points(spans_):
        if sum(length for _, _, length in spans_) != 18:
            raise ValueError(f"sample/sign vector range is outside the path tables: {spans_}")
        selected = b"".join(vectors[name][start:start + size] for name, start, size in spans_)
        return [list(vector) for vector in struct.iter_unpack("<3h", selected)]

    route_rows = []
    for fields in _fields(source, "shapeinfos", 120, 12):
        count, entry, exit_, entry_type, exit_type, index, angle = map(int, fields[:7])
        table, offset = re.fullmatch(r"(\w+)\s*\+\s*(\d+)", fields[7]).groups()
        offset = int(offset)
        link0, link1, sign, speed = map(int, fields[8:])
        path_spans = spans(table, offset, index)
        row = {
            "count_at_base": count, "entry": [entry, entry_type], "exit": [exit_, exit_type],
            "path_angle": angle, "path_index": index, "path_ref": [table, offset],
            "sample_and_sign_vectors": points(path_spans),
            "sample_and_sign_spans": path_spans,
            "sign_trigger": sign if sign < 128 else sign - 256, "opponent_speed_code": speed,
        }
        override = link0 + 256 * link1
        if override:
            alternate = next(name for name, base in near_bases.items()
                             if base <= override < base + len(vectors[name]))
            alternate_offset = override - near_bases[alternate]
            row["reverse_path_ref"] = [alternate, alternate_offset]
            reverse_spans = spans(alternate, alternate_offset, index)
            row["reverse_sample_and_sign_vectors"] = points(reverse_spans)
            row["reverse_sample_and_sign_spans"] = reverse_spans
        route_rows.append(row)

    def visual(slot):
        if slot is None:
            return None
        if slot < len(resources):
            return resources[slot]
        return {126: "player:car0", 127: "opponent:car0",
                128: "player:car2", 129: "opponent:car2"}[slot]

    def descriptor(fields):
        info, rotation, high, low, overlay, surface, z_bias, footprint, model, extra = fields
        high, low = _index(high, "g_shapes3d"), _index(low, "g_shapes3d")
        rotation, overlay, surface, z_bias, footprint, model, extra = map(
            int, (rotation, overlay, surface, z_bias, footprint, model, extra))
        route = _index(info, "shapeinfos")
        return {
            "yaw": rotation, "footprint": [1 + (footprint >> 1), 1 + (footprint & 1)],
            "shape_slots": [high, low], "shapes": [visual(high), visual(low)],
            "overlay_index": overlay or None,
            "surface_field": surface if surface < 128 else surface - 256,
            "z_bias_flag": z_bias, "physical_model": model,
            "route_rows": [] if route is None else list(range(route, route + route_rows[route]["count_at_base"])),
            "evidence": "VERIFIED_SOURCE",
        }

    descriptors, aliases = [], {}
    for code, fields in enumerate(_fields(source, "objtypes", 215, 10)):
        row = descriptor(fields)
        key = tuple(fields)
        if key in aliases:
            row["descriptor_alias_of"] = aliases[key]
        else:
            aliases[key] = code
        shape = row["shapes"][0]
        row.update(code=code, name="Empty" if code == 0 else SHAPE_NAMES.get(shape, shape),
                   space=("file" if code < 182 else "hill_substitution" if code < 198
                          else "overlay" if code < 212 else "sign" if code < 214 else "fence"))
        if row["physical_model"] == 19:
            row["name"] = "Elevated span"
        if code in START:
            row["start_heading"] = START[code]
            row["special"] = "start/finish race gate"
        if code in (2, 3):
            row["special"] = "reserved car catalog slot"
        elif 0x69 <= code <= 0x6C:
            row["special"] = "emit terrain separately for footprint cells"
        descriptors.append(row)

    terrain_names = ["Flat", "Water"] + ["Water corner"] * 4 + ["Hilltop"] + [
        "Hill slope"] * 4 + ["Outer hill corner"] * 4 + ["Inner hill corner"] * 4
    edges = [list(map(int, re.findall(r"\d+", _initializer(scene, "terrConnData" + side))))
             for side in ("EtoW", "WtoE", "NtoS", "StoN")]
    terrain = []
    for code, fields in enumerate(_fields(source, "scene2", 19, 10)):
        row = descriptor(fields)
        row.update(code=code, name=terrain_names[code],
                   edges=dict(zip(("west", "east", "north", "south"), (edge[code] for edge in edges))))
        row["collision"] = (
            {"plane_families": [0], "height": 450} if code == 6 else
            {"plane_families": [3]} if 7 <= code <= 10 else
            {"plane_families": [0, 4], "height": 0} if 11 <= code <= 14 else
            {"plane_families": [5, 0], "flat_height": 450} if 15 <= code <= 18 else
            {"plane_families": [0], "water": "whole_tile" if code == 1 else "diagonal_half" if code else None}
        )
        if 2 <= code <= 5:
            row["collision"]["water_test_angle"] = (128, 384, 640, 896)[code - 2]
        terrain.append(row)
    return {
        "schema_version": 1,
        "sources": ["game/trkconst.c:objtypes,scene2,shapeinfos,aBarn",
                    "game/trkscene.c:compiletrack,roadupcheck,getpinfo", "game/trackedt.c:trackedit"],
        "notes": ["Names are English labels derived from resource identifiers and dispatch behavior.",
                  "Yaw uses 1024 units per turn. Rectangle dimensions are columns, editor rows.",
                  "A surface field of -1 selects current paint. Contact classification is documented separately.",
                  "Plane families exclude terrain fallback. Routes use separate endpoint types and path angles."],
        "elements_and_internal_descriptors": descriptors, "route_rows": route_rows,
        "terrain": terrain,
        "continuations": [{"code": c, "parent_delta": list(d), "name": "Footprint continuation",
                           "evidence": "VERIFIED_SOURCE"} for c, d in CONTINUATIONS.items()],
        "fallback_codes": {"from": 182, "through": 252, "as": 4},
        "hill_substitutions": HILL_ROADS,
        "render_alias_indices": {str(i): {"terrain_descriptor": i - 215} for i in (215, 222, 223, 224, 225)},
        "collision_models": {str(i): {"plane_family_ranges": PLANE_FAMILIES.get(i, [[0, 0]]),
                                      "wall_id_ranges": WALL_IDS.get(i, [])}
                             for i in sorted({row["physical_model"] for row in descriptors})},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare against the checked-in catalog")
    args = parser.parse_args()
    lines = []
    for key, value in build_catalog().items():
        if isinstance(value, list):
            rows = ",\n".join("    " + json.dumps(row, ensure_ascii=False) for row in value)
            lines.append(f'  "{key}": [\n{rows}\n  ]')
        else:
            lines.append(f'  "{key}": ' + json.dumps(value, ensure_ascii=False))
    result = "{\n" + ",\n".join(lines) + "\n}\n"
    if args.check:
        if CATALOG.read_text(encoding="utf-8") != result:
            parser.exit(1, "Track catalog differs from accepted tables\n")
    else:
        CATALOG.write_text(result, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
