"""Explore the effect of replacing a local record with an existing shared view."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re

from .candidates import decode, encode
from .metrics import ROOT, mask
from declaration_proof import declaration_compare
from object_equivalence import first_difference
from rename import compile_object
from compiler import CompileFailure


@dataclass(frozen=True)
class Case:
    tag: str
    source: str
    header: str
    anchors: tuple
    type_dependency: tuple | None = None


CASES = (
    Case("GAMESTATE", "game/trkscene.c", "gamestat.h",
         ('#include "car.h"', '#include "game.h"', '#include "dlgcolor.h"'),
         ("CARSTATE", "car.h")),
    Case("GAMESTATE", "game/frontend.c", "gamestat.h",
         ('#include "car.h"', '#include "xformrec.h"', '#include "ui.h"')),
    Case("SIMD", "game/frontend.c", "carstate.h",
         ('#include "car.h"', '#include "xformrec.h"', '#include "ui.h"')),
    Case("SIMD", "game/race.c", "carstate.h",
         ('#include "gamestat.h"', '#include "trkobj.h"', '#include "game.h"', '#include "ui.h"')),
    Case("SPRITE", "lib/mcgawnd.c", "sprite.h",
         ('#include "types.h"', '#include "input.h"', '#include "video.h"')),
    Case("SHAPE3D", "game/trkconst.c", "shape3d.h",
         ('#include "trkobj.h"', '#include "track.h"', 'struct TRACKOBJECT objtypes[215]')),
    Case("SHAPE2D", "lib/unflipsz.c", "shp2rec.h",
         ('#include "memory.h"', '#include "types.h"', '#include "files.h"')),
    Case("SHAPE2D", "game/uires.c", "shp2rec.h",
         ('#include "types.h"', '#include "input.h"', '#include "video.h"')),
    Case("TRKOBJINFO", "game/race.c", "trkinfo.h",
         ('#include "gamestat.h"', '#include "trkobj.h"', '#include "game.h"', '#include "ui.h"'),
         ("TRKOBJINFO_LINK_BYTES", "track.h")),
)


def record_span(text, tag):
    code, _ = mask(text)
    start = re.search(r"(?m)^[ \t]*struct[ \t]+" + re.escape(tag) + r"\s*\{", code)
    if start is None:
        raise ValueError(f"No definition for {tag}")
    depth = 1
    for brace in re.finditer(r"[{}]", code[start.end():]):
        depth += 1 if brace[0] == "{" else -1
        if depth == 0:
            end = start.end() + brace.end()
            if code[end:end + 1] != ";":
                raise ValueError(f"{tag} has a compound declaration")
            return start.start(), end + 1
    raise ValueError(f"Unclosed definition for {tag}")


def variants(case, original, shared):
    """Vary definition placement around named file-scope declaration boundaries."""
    start, end = record_span(original, case.tag)
    marker_start = original.rfind("\n", 0, start - 1) + 1
    if original[marker_start:start].lstrip().startswith("/* Local view:"):
        start = marker_start
    if original[end:end + 1] == "\n":
        end += 1
    control = original[:start] + original[end:]
    positions = {"in-place": start}
    for index, anchor in enumerate(case.anchors, 1):
        offset = control.index(anchor)
        positions[f"before-{index}"] = offset
        if anchor.startswith("#include"):
            positions[f"after-{index}"] = control.index("\n", offset) + 1
    for name, pos in positions.items():
        dependency = case.type_dependency[1] if case.type_dependency else None
        prerequisite = f'#include "{dependency}"\n' if dependency else ""
        declaration = prerequisite + f'#include "{case.header}"\n'
        yield f"{name}-include", control[:pos] + declaration + control[pos:]
        if name == "in-place" or name.startswith("after-"):
            earlier = control[:pos]
            # Keep prerequisite declarations in their guarded owner headers.
            yield f"{name}-inline", earlier + prerequisite + shared + "\n" + control[pos:]


def semantic_summary(before, after):
    old_names = [row["name"] for row in before[0].communals]
    new_names = [row["name"] for row in after[0].communals]
    named = declaration_compare(before, after, {})
    return {
        "raw_identical": before[1] == after[1],
        "first_raw_difference": first_difference(before[1], after[1]),
        "declaration_comparison": named,
        "communal_order_before": old_names,
        "communal_order_after": new_names,
        "first_communal_order_difference": first_difference(old_names, new_names, "COMDEF"),
        "added_externals": sorted(set(after[0].externals) - set(before[0].externals)),
        "removed_externals": sorted(set(before[0].externals) - set(after[0].externals)),
    }


COMPENSATION = {
    ("GAMESTATE", "game/trkscene.c"): (
        r"(?m)^[ \t]*extern I8 g_cursurfacekindvalue;\nI8 g_cursurfacekindvalue;\n",
        ("int postable", "int z_ctr_pos", "short pl_i", "I8 test_pln",
         "short hgthgt", "struct VECTOR car_dvecs", "struct VECTOR opponent_pointc"),
    ),
    ("TRKOBJINFO", "game/race.c"): (
        r"(?m)^char cam_idg;\n",
        ("short vidflg4_is1", "unsigned char timeraud", "U16S  elaptm1",
         "unsigned short tmr2", "char gm_playmode", "struct RECTANGLE boundglassrect",
         "char replaybar_toggle", '#include "mousebuf.h"'),
    ),
}


def compensate(case, placement, candidate):
    """Move a reordered first declaration across neighboring file-scope anchors."""
    configuration = COMPENSATION.get((case.tag, case.source))
    if configuration is None or placement not in ("in-place-include", "after-1-include"):
        return
    pattern, anchors = configuration
    match = re.search(pattern, candidate)
    if not match:
        raise ValueError(f"No first-declaration probe site for {case.tag}")
    declaration = match[0]
    control = candidate[:match.start()] + candidate[match.end():]
    for index, anchor in enumerate(anchors, 1):
        site = re.search(r"(?m)^" + re.escape(anchor), control)
        if not site:
            raise ValueError(f"No declaration anchor {anchor!r}")
        yield f"{placement}-move-{index}", control[:site.start()] + declaration + control[site.start():]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tag", action="append", choices=[case.tag for case in CASES])
    parser.add_argument("--path", action="append", help="Limit to an exact canonical source path")
    parser.add_argument("--compensate", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "results.jsonl").open("w", encoding="utf-8") as results:
        for case in CASES:
            if args.tag and case.tag not in args.tag:
                continue
            if args.path and case.source not in args.path:
                continue
            path = ROOT / case.source
            recipe = json.loads((ROOT / "recipes" / (path.stem + ".json")).read_text())
            if recipe.get("source") != case.source:
                raise ValueError(f"Recipe has unexpected source for {case.tag}")
            raw = path.read_bytes()
            source = decode(raw)
            code, _ = mask(source)
            local = re.search(rf"(?m)^[ \t]*struct[ \t]+{case.tag}\s*\{{", code)
            if not local and f'#include "{case.header}"' in source:
                row = {"tag": case.tag, "source": case.source, "test": "already-shared",
                       "header": f"include/{case.header}"}
                print(case.tag, case.source, "uses", row["header"], flush=True)
                results.write(json.dumps(row) + "\n")
                continue
            header = decode((ROOT / "include" / case.header).read_bytes())
            start, end = record_span(header, case.tag)
            before = compile_object(recipe, raw)
            seen = set()
            trials = list(variants(case, source, header[start:end]))
            if args.compensate:
                trials += [edit for placement, candidate in trials for edit in compensate(case, placement, candidate)]
            for variant, candidate in trials:
                if candidate in seen:
                    continue
                seen.add(candidate)
                saved = args.output / f"{case.tag}-{path.stem}-{variant}.c"
                candidate_raw = encode(candidate, raw)
                saved.write_bytes(candidate_raw)
                row = {"tag": case.tag, "source": case.source, "test": variant, "candidate": str(saved)}
                try:
                    after = compile_object(recipe, candidate_raw)
                    row.update(semantic_summary(before, after))
                except (CompileFailure, ValueError) as error:
                    row["error"] = str(error)[-2000:]
                print(case.tag, variant, row.get("raw_identical"), row.get("first_communal_order_difference"),
                      "FAILED" if "error" in row else "", flush=True)
                results.write(json.dumps(row, default=str) + "\n")
                results.flush()


if __name__ == "__main__":
    main()

