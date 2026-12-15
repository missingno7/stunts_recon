
#!/usr/bin/env python3
"""Join native sources, accepted entries and scoped evidence to reuse policies."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from fnmatch import fnmatchcase
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "tools.native_ready.source_handoff"

from .materialize import ROOT, check_current_inputs, digest, read_json, under_build, write_json
from .policies import ASM_POLICIES, POLICIES, Policy
from .provenance import c_code, definitions
from semantic_mapping import public_extent

LAYOUT = "layout/manifest.json"
ASM = "docs/porting/asm-migration.json"
LAYER = "tools/porting/port-layer.json"
RUNTIME = "docs/porting/runtime-measurements.md"
UNKNOWN = Policy(
    "UNKNOWN", "", "Review the newly encountered source or function family.",
    "Establish mutable ownership from callers and declarations.",
    "The mechanical inventory is available; architectural judgment is pending.",
    "Pending review.", "Review calls, state and historical identity.",
    "An unreviewed route can contain hidden DOS behavior.",
    "Resolve routine contract, active callers and coverage before removal.",
    "No existing subsystem policy covers this source.",
)
ASM_GROUP = {
    "PORTABLE_ALGORITHM": "asm-portable-algorithms",
    "LEGACY_SOFTWARE_RENDERER": "asm-legacy-renderer",
    "PLATFORM": "asm-platform",
    "HISTORICAL_CRT-DEAD-NOP": "asm-crt-and-nops",
}
KEY_ENTRIES = {
    "movesim", "update_car_speed", "run_game", "gameint", "doreplay",
    "mykey", "trackedit", "drawblimpworld", "trans_op", "transmult", "mat_vec",
    "seedrandom", "timer_setup_interrupt", "audio_init_engine", "audiodriver_timer",
}


def source_group(source):
    matches = [group for group, policy in POLICIES.items()
               if any(fnmatchcase(source, pattern) for pattern in policy.sources.split())]
    if len(matches) > 1:
        raise ValueError(f"Overlapping policies for {source}: {matches}")
    return matches[0] if matches else "unreviewed"


def recipe_identities(recipe, registry):
    by_name = defaultdict(list)
    # Single-routine owners need not carry a member table.
    for member in recipe.get("members") or [recipe]:
        address = member.get("start")
        if not isinstance(address, int):
            continue
        registry_row = registry.get(str(address), {})
        names = {member.get("name"), registry_row.get("name"), registry_row.get("inventory_name")}
        if member.get("public"):
            names.add(member["public"].removeprefix("_"))
        identity = dict(name=registry_row.get("name") or member.get("name"),
                        inventory_name=registry_row.get("inventory_name"),
                        public=member.get("public"), load_offset=address,
                        end=member.get("end"), basis="accepted recipe member and exact-address names registry")
        for name in sorted(names - {None}):
            by_name[name].append(identity)
    return by_name


def lexical_calls(body, name, known):
    code = c_code(body).partition("{")[2]
    return sorted((set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", code)) & known) - {name})


def coverage_indexes(layer, semantic):
    by_function, by_asm = defaultdict(list), {}
    for row in layer["rows"]:
        coverage = row.get("execution_coverage") or {}
        evidence = dict(id=row["id"], coverage=coverage.get("classification"),
                        mapping=coverage.get("mapping"), status=row.get("status"),
                        original_compared_functions=coverage.get("original_compared_functions", []),
                        other_test_functions=coverage.get("other_test_functions", []),
                        tests=row.get("prior_original_tests") or [],
                        portable=[(p["source"], p["name"]) for p in row.get("portable") or []],
                        historical_load_offset=row.get("original_address"))
        if row["kind"] == "asm":
            by_asm[row["source_ref"]] = evidence
        if row.get("original_source"):
            by_function[row["original_source"], row["name"]].append(evidence)
        for portable in row.get("portable") or []:
            by_function[portable["source"], portable["name"]].append(evidence)
    audit_by_key = defaultdict(list)
    claims = {item["id"]: item for item in semantic["contracts"]}
    for row in semantic["functions"]:
        value = dict(id=row["id"], coverage=row["coverage"],
                     compiler_contracts=row.get("compile_contracts"),
                     claims=row.get("evidence_claims") or row.get("evidence") or [],
                     risks=row.get("risk_classes") or [])
        if row.get("historical_source"):
            audit_by_key[row["historical_source"], row["historical_name"]].append(value)
        for counterpart in row["portable_counterparts"]:
            key = counterpart["source"], counterpart["name"]
            if value not in audit_by_key[key]:
                audit_by_key[key].append(value)
    return by_function, by_asm, audit_by_key, claims


def inventory(materialized, semantic_path):
    materialized = Path(materialized)
    exported = read_json(materialized / "manifest.json")
    check_current_inputs(exported)
    semantic = read_json(semantic_path)
    if semantic["status"] != "PASS":
        raise ValueError(f"Semantic audit must pass its evidence checks: {semantic_path}")
    for item in semantic["sources"]:
        path = ROOT / item["source"]
        historical = item.get("historical_sha256")
        portable = item.get("portable_sha256")
        overlay = materialized / "tree/host-build/overlay" / item["source"]
        checks = ((path, historical), (overlay if historical else path, portable))
        for checked, expected in checks:
            if expected and (not checked.is_file() or
                             digest(checked.read_text(encoding="latin-1").encode("latin-1")) != expected):
                raise ValueError(f"Semantic audit is stale for {item['source']}; rerun semantic_audit.py")
    ownership = read_json(ROOT / LAYOUT)
    owners = {owner["id"]: owner for owner in ownership["owners"]}
    asm = read_json(ROOT / ASM)
    registry = read_json(ROOT / "layout/names-registry.json")["names"]
    machine = read_json(ROOT / "evidence/functions.json")["functions"]
    machine_by_address = {row["start"]: row for row in machine if row.get("start") is not None}
    callers = defaultdict(set)
    for row in machine:
        for edge in row.get("calls", []):
            callers[edge["target"]].add((row["name"], row.get("start"), edge.get("confidence")))
    by_function, by_asm, audit, claims = coverage_indexes(read_json(ROOT / LAYER), semantic)

    def history(identities, name):
        reverse = set()
        for identity in identities:
            reference = machine_by_address.get(identity["load_offset"]) or {}
            names = {name, identity.get("name"), identity.get("inventory_name"), reference.get("name")}
            for alias in names - {None}:
                reverse.update(callers[alias])
        return [dict(name=caller, load_offset=offset, confidence=confidence)
                for caller, offset, confidence in sorted(reverse, key=str)]

    files = {item["path"]: item for item in exported["files"]}
    c_rows, accepted = [], {}
    effective = []
    include_users = defaultdict(list)
    for unit in exported["translation_units"]:
        for name in unit["project_includes"]:
            include_users[name].append(unit["path"])

    def effective_file(path, kind):
        file = files[path]
        raw = (materialized / "tree" / path).read_bytes()
        if digest(raw) != file["sha256"]:
            raise ValueError(f"Materialized file differs from its manifest: {path}")
        funcs = definitions(raw.decode("latin-1").replace("\r\n", "\n"))
        origin = file["source"]
        source = path if path.startswith("dependencies/") else origin or path
        effective.extend((kind, path, source, definition, lineage)
                         for definition, lineage in zip(funcs.values(), file["functions"], strict=True))

    for unit in exported["translation_units"]:
        path = unit["path"]
        effective_file(path, "effective_c")
        if "accepted_owner" in unit:
            origin = files[path]["source"]
            recipe_path = owners[unit["accepted_owner"]]["recipe"]
            recipe = read_json(ROOT / recipe_path)
            accepted[origin] = (recipe_path, recipe_identities(recipe, registry),
                                definitions((ROOT / origin).read_text(encoding="latin-1")))
    for path in sorted(include_users.keys() - {unit["path"] for unit in exported["translation_units"]}):
        effective_file(path, "effective_include")

    known = {item[3].name for item in effective}
    known.update(definition.name for _, _, funcs in accepted.values() for definition in funcs.values())
    globals_ = set(semantic["global_declarations"])
    effective_by_orig = defaultdict(list)
    native_callers = defaultdict(set)

    def populate(row, body, lookup_keys):
        row["call_candidates"] = lexical_calls(body, row["name"], known)
        row["global_touch_candidates"] = sorted(set(re.findall(r"\b[A-Za-z_]\w*\b", c_code(body))) & globals_)
        row["execution_coverage"] = list({hit["id"]: hit for key in lookup_keys
                                          for hit in by_function[key]}.values())
        row["semantic_coverage"] = list({hit["id"]: hit for key in lookup_keys
                                         for hit in audit[key]}.values())

    for kind, path, source, definition, lineage in effective:
        name = definition.name
        row = dict(kind=kind, name=name, source=source, effective_path=path,
                   line=definition.line, subsystem=source_group(source),
                   materialized_original=lineage["original"],
                   historical_provider_candidates=lineage["historical_candidates"],
                   transformations=lineage["transformations"])
        if kind == "effective_include":
            row["including_translation_units"] = include_users[path]
        lookup_keys = [(source, name)]
        if lineage["original"]:
            original = lineage["original"]
            lookup_keys.append((original["source"], original["name"]))
            effective_by_orig[original["source"], original["name"]].append(
                dict(path=path, name=name, line=definition.line))
        populate(row, definition.body, lookup_keys)
        for callee in row["call_candidates"]:
            native_callers[callee].add(f"{source}::{name}")
        c_rows.append(row)

    for source, (recipe, identities, funcs) in accepted.items():
        for definition in funcs.values():
            name = definition.name
            row = dict(kind="accepted_c", name=name, source=source, line=definition.line,
                       subsystem=source_group(source), recipe=recipe, historical_identity=identities[name],
                       effective_definitions=effective_by_orig[source, name],
                       historical_callers=history(identities[name], name))
            populate(row, definition.body, [(source, name)] +
                     [(source, item["name"]) for item in row["effective_definitions"]])
            c_rows.append(row)
    for row in c_rows:
        row["native_caller_candidates"] = sorted(native_callers[row["name"]])

    asm_rows = []
    locations = {row["owner_id"]: row["module"] for row in asm["owners"]}
    for index, row in enumerate(asm["routines"]):
        source_ref = f"{ASM}#/routines/{index}"
        name = row["routine"]
        extent = public_extent(row, owners, ROOT)
        identity = dict(name=name, public=row["public_symbol"], load_offset=(extent or {}).get("start"),
                        end=(extent or {}).get("end"), basis=(extent or {}).get("basis"))
        refs = row["evidence"]
        mapped = by_asm.get(source_ref)
        asm_rows.append(dict(
            kind="pinned_runtime" if row["source_family"] == "PINNED_RUNTIME" else "asm",
            source=locations.get(row["owner_id"]) or row["owner_id"], name=name,
            subsystem=ASM_GROUP[row["category"]], historical_identity=[identity],
            historical_callers=history([identity], name),
            archive_abi=row["entry_abi"], source_ref=source_ref, evidence=refs,
            purpose=row["semantics"], dependencies=row["platform_dependency"],
            execution_coverage=[mapped] if mapped else [],
            semantic_coverage=list({hit["id"]: hit
                                    for source, portable_name in (mapped or {}).get("portable", [])
                                    for hit in audit[source, portable_name]}.values()),
            native_caller_candidates=sorted(native_callers[name]),
        ))

    # Report machine entries without an accepted file identity as unresolved
    # candidates rather than guessing by reference filename or nearby address.
    known_addresses = {item["load_offset"] for row in c_rows + asm_rows
                       for item in row.get("historical_identity", [])}
    registry_aliases = defaultdict(list)
    for address, alias in registry.items():
        if alias.get("kind") == "code" and alias.get("inventory_name"):
            registry_aliases[alias["inventory_name"]].append(
                dict(load_offset=int(address), canonical_name=alias["name"]))
    unmatched = []
    for row in machine:
        start, end = row.get("start"), row.get("end")
        if start in known_addresses:
            continue
        containing = [owner["id"] for owner in ownership["owners"]
                      if isinstance(start, int) and isinstance(end, int)
                      and owner["start"] <= start < end <= owner["end"]]
        unmatched.append(dict(
            name=row["name"], load_offset=start, end=end,
            evidence_status=row["status"], source=row["source"],
            containing_owners=containing,
            registry_alias_candidates=registry_aliases[row["name"]],
        ))


    return c_rows + asm_rows, claims, unmatched


def summarize(rows, claims):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["subsystem"]].append(row)
    summary = []
    for name, members in sorted(grouped.items()):
        policy = (POLICIES | ASM_POLICIES).get(name, UNKNOWN)
        judgments = asdict(policy)
        judgments.pop("sources")
        runtime_evidence = (f"{RUNTIME} | {policy.runtime_evidence}"
                            if policy.runtime_evidence else None)
        judgments.pop("runtime_evidence")
        layers = {entry["id"]: entry for row in members for entry in row["execution_coverage"]}
        audits = {entry["id"]: entry for row in members for entry in row["semantic_coverage"]}
        coverage = Counter(entry["coverage"] or "unclassified" for entry in layers.values())
        semantic = Counter(flag for entry in audits.values() for flag in entry["coverage"])
        routine_count = Counter(row["kind"] for row in members)
        identities = [identity for row in members for identity in row.get("historical_identity", [])
                      if identity["load_offset"] is not None]
        anchors = [dict(name=entry["name"], load_offset=entry["load_offset"])
                   for entry in identities if entry["name"] in KEY_ENTRIES]
        if not anchors:
            anchors = [dict(name=entry["name"], load_offset=entry["load_offset"])
                       for entry in identities[:2]]
        names = {row["name"] for row in members}
        contract_tests = sorted({test for item in claims.values()
                                 if names.intersection(item.get("routines", []))
                                 for test in item["tests"]})
        dep = Counter(item for row in members for item in row.get("call_candidates", []))
        glob = Counter(item for row in members for item in row.get("global_touch_candidates", []))
        summary.append(dict(
            id=name, evidence_class="INFERRED", **judgments,
            source_locations=sorted({row["source"] for row in members}),
            routine_rows=dict(sorted(routine_count.items())),
            historical_identity_anchors=anchors,
            dependency_candidates=[key for key, _ in sorted(dep.items(), key=lambda p: (-p[1], p[0]))[:10]],
            global_touch_candidates=[key for key, _ in sorted(glob.items(), key=lambda p: (-p[1], p[0]))[:10]],
            validation_coverage=dict(
                port_layer_row_counts=dict(sorted(coverage.items())),
                semantic_audit_row_counts=dict(sorted(semantic.items())),
                semantic_contract_test_candidates=contract_tests,
                runtime_measurements=runtime_evidence,
            ),
        ))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="materialization directory")
    parser.add_argument("--semantic-audit", type=Path, required=True, help="report.json from semantic_audit.py")
    parser.add_argument("--out", type=Path, required=True, help="reviewable subsystem JSON")
    parser.add_argument("--details", type=Path, required=True, help="detailed routine JSON under build/")
    args = parser.parse_args()
    details = under_build(args.details)
    rows, claims, unmatched = inventory(args.source, args.semantic_audit)
    common = dict(
        schema="stunts-native-reuse-inventory-v1",
        evidence_class="VERIFIED_SOURCE",
        source_input_fingerprint=read_json(args.source / "manifest.json")["input_fingerprint"],
        sources=[LAYOUT, "evidence/functions.json", "layout/names-registry.json", ASM,
                 LAYER, "docs/porting/platform-boundary.json", "tools/porting/port_layer_coverage.py",
                 "tools/porting/semantic_audit.py", RUNTIME],
        coverage_limit="Execution counts are scoped joins to selected tests. Static, lexical and name-based links are candidates. Unexercised routes require separate reachability evidence.",
        dependency_limit="GCC dependency rules establish which include files are opened. Definitions in those files, C calls and global touches are lexical candidates. Historical callers retain evidence/functions.json confidence. Indirect calls and ASM register/memory effects need dedicated review.",
    )
    groups = summarize(rows, claims)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    details.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, dict(common, subsystems=groups, machine_entries_without_accepted_identity=len(unmatched)))
    write_json(details, dict(common, functions=rows, semantic_contracts=claims,
                             machine_entries_without_accepted_identity=unmatched))
    print(f"{len(groups)} subsystems, {len(rows)} routine rows, {len(unmatched)} unresolved machine identity joins")


if __name__ == "__main__":
    main()
