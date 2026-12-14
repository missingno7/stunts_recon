"""Walk direct source call leads and enumerate candidate globals in the tick closure."""

import argparse
from collections import defaultdict, deque
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from porting import state_model as prior

C_CALL = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
ASM_CALL = re.compile(r"\bcall\s+(?:(?:far|near)\s+ptr\s+)?([A-Za-z_]\w*)", re.I)


def call_index(root):
    bodies = {}
    for folder in ("game", "lib"):
        for path in sorted((root / folder).iterdir()):
            if path.suffix.casefold() not in {".c", ".asm"}:
                continue
            text = path.read_text(encoding="ascii")
            rel = path.relative_to(root).as_posix()
            if path.suffix == ".c":
                functions, _, code = prior.c_functions(text)
                for name, first, last in functions:
                    header_end = code.index("{", first, last)
                    bodies[(rel, name)] = set(C_CALL.findall(code[header_end:last]))
            else:
                lines = text.splitlines()
                for line_number, name in prior.asm_functions(text).items():
                    body = lines[line_number - 1].partition(";")[0]
                    bodies.setdefault((rel, name), set()).update(n.lstrip("_") for n in ASM_CALL.findall(body))
    by_name = defaultdict(set)
    for path, name in bodies:
        by_name[name].add((path, name))
    return bodies, by_name


def build(ownership, roots):
    bodies, by_name = call_index(ROOT)
    seeds = set().union(*(by_name[root] for root in roots))
    missing = [root for root in roots if not by_name[root]]
    if missing:
        raise ValueError(f"No bodies for {missing}")
    reached = set(seeds)
    queue = deque(sorted(seeds))
    graph = {}
    while queue:
        key = queue.popleft()
        targets = set().union(*(by_name[name] for name in bodies[key]))
        graph[":".join(key)] = [":".join(target) for target in sorted(targets)]
        queue.extend(sorted(targets - reached))
        reached.update(targets)
    candidate_globals = []
    for row in ownership["globals"]:
        uses = []
        for access in ("readers", "writers", "address_escapes"):
            matching = sorted(set(row[access]) & graph.keys())
            if matching:
                uses.append([access, matching])
        if uses:
            candidate_globals.append({"name": row["name"], "address": row["address"],
                                      "domain": row["domain"], "uses": uses})
    return {"schema": "native-ready-static-closure-v1", "roots": roots,
            "limits": "Conservative same-name direct source call leads only. Procedure pointers, macro-expanded calls, jump-table dispatch, data pointer indirection, and paths through outside providers require separate review. A reachable reader does not establish read-before-write.",
            "call_edges": graph, "global_candidates": candidate_globals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ownership", type=Path, default=ROOT / "docs/native-ready/data/state-ownership.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("roots", nargs="*", default=["movesim", "gotosim"])
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = build(json.loads(args.ownership.read_bytes()), args.roots)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f'{len(report["call_edges"])} routine leads, {len(report["global_candidates"])} global leads')


if __name__ == "__main__":
    main()
