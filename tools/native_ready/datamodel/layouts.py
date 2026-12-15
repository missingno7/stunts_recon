"""Compute layouts of selected accepted C records under the MSC medium ABI."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from porting import state_model as prior

CANONICAL = {
    "GAMESTATE": "game/carsim.c", "CARSTATE": "include/car.h",
    "GAMEINFO": "include/gamerec.h", "SIMD": "include/carstate.h",
    "TRACKOBJECT": "include/trkobj.h", "TRKOBJINFO": "game/trkscene.c",
    "SHAPE3D": "include/shape3d.h", "SHAPE2D": "include/shp2rec.h",
    "SPRITE": "include/sprite.h", "VECTOR": "include/math3d.h",
    "VECTORLONG": "include/math3d.h", "POINT2D": "include/math3d.h",
    "MATRIX": "include/matrix.h", "MAT3": "include/math3d.h",
    "PLANE": "include/matrix.h", "WALLREC": "include/track.h",
    "TRACKRESULT": "include/track.h", "SHAPE3DHEADER": "include/shapes3d.h",
    "TRKOBJINFO_LINK_BYTES": "include/track.h",
    "GAMESTATE_SNAPSHOT": "include/gamerec.h",
    "AUDIO_CAR_FRAME": "include/audio.h", "LOOKAHEAD_TILE": "include/gamerec.h",
    "HighScoreRecord": "include/gamerec.h", "AudioEvent": "include/audio.h",
    "ENGINESOUND": "include/audio.h",
}
PRIMITIVES = {
    spelling: (width, signed)
    for width, signed, spellings in (
        (1, True, ("char", "signed char", "I8", "I8S")),
        (1, False, ("unsigned char", "U8")),
        (2, True, ("int", "short", "short int", "signed", "signed short", "signed int", "I16", "I16S")),
        (2, False, ("unsigned", "unsigned int", "unsigned short", "U16", "U16S")),
        (4, True, ("long", "signed long", "I32")),
        (4, False, ("unsigned long", "U32")),
    )
    for spelling in spellings
}
MEMBER = re.compile(r"(?P<ptr>\*\s*)?(?P<name>[A-Za-z_]\w*)(?P<dims>(?:\s*\[\s*(?:0x[\da-fA-F]+|\d+)\s*\])*)$")
INLINE = re.compile(r"^(struct|union)\s*\{(.*)\}\s*(\w+)$", re.S)


def split_outer(text, separator):
    depth = start = 0
    for offset, char in enumerate(text):
        if char in "{[(":
            depth += 1
        elif char in "}])":
            depth -= 1
        elif char == separator and depth == 0:
            yield text[start:offset].strip()
            start = offset + 1
    if text[start:].strip():
        yield text[start:].strip()


def align(offset, alignment):
    return (offset + alignment - 1) // alignment * alignment


def members(statement, packing, resolve):
    nested = INLINE.fullmatch(statement)
    if nested:
        kind, body, name = nested.groups()
        shape = aggregate(body, packing, kind == "union", resolve)
        yield name, kind, [], shape["size"], shape["alignment"], None, shape["fields"]
        return
    for index, declarator in enumerate(split_outer(statement, ",")):
        member = MEMBER.search(declarator)
        if member is None:
            raise ValueError(f"Unsupported member {declarator!r}")
        if index == 0:
            base = " ".join(declarator[:member.start()].split())
        dims = [int(x, 0) for x in re.findall(r"0x[\da-fA-F]+|\d+", member["dims"])]
        spelling = base
        if member["ptr"]:
            width = 4 if re.search(r"\b(far|FAR|huge|HUGE)\b", base) else 2
            spelling += " *"
            alignment, signed = 2, None
        elif base.startswith(("struct ", "union ")):
            shape = resolve(base.split()[-1])
            width, alignment, signed = shape["size"], shape["alignment"], None
        else:
            width, signed = PRIMITIVES[base]
            alignment = min(width, 2)
        yield member["name"], spelling, dims, width, alignment, signed, None


def aggregate(body, packing, union, resolve):
    fields = []
    extent = 0
    aggregate_align = 1
    for statement in split_outer(body, ";"):
        for name, spelling, dims, width, natural_align, signed, children in members(statement, packing, resolve):
            alignment = min(packing, natural_align)
            aggregate_align = max(aggregate_align, alignment)
            offset = 0 if union else align(extent, alignment)
            size = width
            for dim in dims:
                size *= dim
            field = dict(name=name, offset=offset, size=size, element_bytes=width,
                         extents=dims, declaration=spelling, signed=signed)
            if children is not None:
                field["members"] = children
            fields.append(field)
            extent = max(extent, offset + size)
    size = align(extent, aggregate_align)
    padding = []
    covered = 0
    for field in fields:
        if field["offset"] > covered:
            padding.append([covered, field["offset"] - covered])
        covered = max(covered, field["offset"] + field["size"])
    if covered < size:
        padding.append([covered, size - covered])
    return dict(size=size, alignment=aggregate_align, fields=fields, padding=padding)


def build():
    definitions = defaultdict(list)
    for folder, suffix in (("include", "*.h"), ("game", "*.c"), ("lib", "*.c")):
        for path in sorted((ROOT / folder).glob(suffix)):
            text = path.read_text(encoding="utf-8")
            relative = path.relative_to(ROOT).as_posix()
            for definition in prior.type_definitions(text, prior.mask_noncode(text), relative):
                definitions[definition["tag"]].append(definition)

    def calculate(definition):
        raw = prior.mask_noncode(definition["raw"])
        body = raw[raw.index("{") + 1:raw.rindex("}")]
        path = definition["source"]

        def dependency(tag):
            candidates = definitions[tag]
            local = [d for d in candidates if d["source"] == path and d["line"] < definition["line"]]
            selected = local or [d for d in candidates if d["source"] == CANONICAL.get(tag, path)]
            if len(selected) != 1:
                raise ValueError(f"Ambiguous {tag} dependency for {path}:{definition['line']}")
            return calculate(selected[0])

        result = aggregate(body, definition["pack"] or 2, definition["kind"] == "union", dependency)
        result.update(source=path, line=definition["line"], evidence_class="DERIVED")
        return result

    output = {}
    for tag, preferred in CANONICAL.items():
        views = [calculate(d) for d in definitions[tag]]
        output[tag] = dict(canonical=next(v for v in views if v["source"] == preferred),
                           other_views=[v for v in views if v["source"] != preferred])
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    from .semantics import describe
    result = {"schema": "native-ready-canonical-types-v1",
              "abi": "MSC 16-bit medium-model. Little-endian, default two-byte packing, code and far data pointers are 16:16.",
              "records": describe(build())}
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
