"""Summarize saved compiler and replay experiments without rebuilding the port."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "build/workers/nr-portability"


def summarize(work=WORK):
    result = {"compiler": {}, "host_probes": {}, "replays": {}}
    for variant in ("baseline", "warnings", "x64", "perturbed", "undefined-trap"):
        path = work / "experiments" / variant / "compiler.json"
        if not path.is_file():
            continue
        records = json.loads(path.read_text(encoding="utf-8"))
        objects = [r for r in records if r["kind"] == "object"]
        warnings = Counter(m.group(1) or "uncategorized" for r in objects
                           for m in re.finditer(r"warning: [^\n]*?(?: \[(-W[^\]]+)\])?$",
                                                r["stderr"], re.M))
        failures = [{"source": r["command"][r["command"].index("-c") + 1],
                     "errors": [line.strip() for line in r["stderr"].splitlines()
                                if "error:" in line]}
                    for r in objects if r["returncode"]]
        commands = objects[:1]
        result["compiler"][variant] = {
            "objects": len(objects), "successful_objects": sum(not r["returncode"] for r in objects),
            "links": sum(r["kind"] == "link" for r in records),
            "successful_links": sum(r["kind"] == "link" and not r["returncode"] for r in records),
            "warning_count": sum(warnings.values()), "warning_categories": dict(warnings),
            "first_object_command": commands[0]["command"] if commands else [],
            "failed_sources": len(failures), "first_failure": failures[:1],
        }
    for mode in ("compat", "strict-central"):
        path = work / f"host-{mode}" / "results.json"
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            result["host_probes"][mode] = {k: data[k] for k in (
                "compiler", "source_count", "mode_detail", "syntax_failures", "object_failures")}
    for mode in ("dirty_rects", "full"):
        path = work / "experiments" / f"layout-replay-{mode}" / "comparison.json"
        if path.is_file():
            result["replays"][mode] = json.loads(path.read_text(encoding="utf-8"))
    result["clip_controls"] = {}
    for path in sorted((work / "experiments").glob("clip-*/run.log")):
        text = path.read_text(encoding="utf-8")
        writes = [int(x) for x in re.findall(r"nr-portability rectclip index=(\d+)", text)]
        result["clip_controls"][path.parent.name] = {
            "writes_at_or_above_15": len(writes), "maximum_index": max(writes, default=None)}
    result["msvc_asan"] = {}
    for mode in ("compiler", "compiler-atomics"):
        path = work / "msvc-native-asan" / f"{mode}.json"
        if path.is_file():
            records = json.loads(path.read_text(encoding="utf-8"))
            result["msvc_asan"][mode] = {
                "objects": len(records), "successful_objects": sum(not r["returncode"] for r in records),
                "failed_sources": [Path(r["source"]).name for r in records if r["returncode"]]}
    for name in ("link", "replay", "arithmetic-result"):
        path = work / "msvc-native-asan" / f"{name}.json"
        if path.is_file():
            row = json.loads(path.read_text(encoding="utf-8"))
            result["msvc_asan"][name] = {k: row[k] for k in (
                "returncode", "build_exit", "run_exit") if k in row}
            if name == "replay":
                output = row["output"]
                detector = re.search(r"ERROR: AddressSanitizer: ([\w-]+)", output)
                site = re.search(r"#0 .*? in (\w+) (.*?:\d+)", output)
                storage = re.search(r"global variable '(\w+)'", output)
                result["msvc_asan"][name].update(
                    detector=detector.group(1) if detector else None,
                    site=list(site.groups()) if site else None,
                    storage=storage.group(1) if storage else None)
    path = work / "semantic-current/report.json"
    if path.is_file():
        report = json.loads(path.read_text(encoding="utf-8"))
        result["semantic_current"] = {"status": report["status"], "summary": report["summary"]}
    snapshot = work / "source"
    receipt = {}
    for parent in ("game", "lib", "port", "tools/porting"):
        for path in sorted((snapshot / parent).rglob("*")):
            if not path.is_file() or path.suffix not in (".c", ".h", ".py", ".json"):
                continue
            relative = path.relative_to(snapshot).as_posix()
            receipt[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    if receipt:
        result["source_snapshot"] = {
            "path": str(snapshot), "files": len(receipt),
            "receipt_sha256": hashlib.sha256(json.dumps(receipt, sort_keys=True).encode()).hexdigest(),
            "current_changed_paths": [name for name, digest in receipt.items()
                if not (ROOT / name).is_file() or
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest],
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=WORK)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = json.dumps(summarize(args.work), indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
