
#!/usr/bin/env python3
"""Materialize SDL3 compiler inputs and the active GCC include closure."""
from __future__ import annotations

import argparse
from collections import defaultdict
import importlib.util
import json
from pathlib import Path, PurePosixPath
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
BUILDER = ROOT / "port/build.py"
BUILD = ROOT / "build"
DEFAULT_OUTPUT = BUILD / "native-source"
sys.path.insert(0, str(ROOT / "port"))
sys.path.insert(0, str(ROOT / "tools/porting"))

if not __package__:
    sys.path.insert(0, str(ROOT))
    __package__ = "tools.native_ready.source_handoff"

from .build_inputs import build_arguments, capture, relative
from .dependencies import scan
from .provenance import ProductionTrace, digest, predecessor, provenance

import host_probe_modes as probe

SCHEMA = "stunts-native-source-handoff-v2"
OPL = "dependencies/nuked-opl3"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")


def load_builder():
    spec = importlib.util.spec_from_file_location("source_handoff_sdl_build", BUILDER)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def under_build(path):
    path = path.resolve()
    if not path.is_relative_to(BUILD.resolve()) or path == BUILD.resolve():
        raise ValueError(f"Expected a dedicated directory below build/: {path}")
    return path


def input_hashes(repository_includes=()):
    """Fingerprint preparation inputs and actual repository includes."""
    directories = ("port", "game", "lib", "include", "recipes",
                   "tools/porting/port_include", "tools/porting/host")
    paths = {path for directory in directories for path in (ROOT / directory).rglob("*")
             if path.is_file() and path.suffix.lower() in {".c", ".h", ".py", ".json"}}
    paths.update(ROOT / name for name in (
        "layout/manifest.json", "tools/cdecls.py", "tools/porting/port-layer.json",
        "tools/porting/host_probe_modes.py", "tools/porting/host_probe_declarations.py",
        "tools/porting/project_headers.py", "tools/porting/semantic_audit.py"))
    paths.update(ROOT / name for name in repository_includes)
    return {path.relative_to(ROOT).as_posix(): digest(path.read_bytes())
            for path in sorted(paths)}


def input_fingerprint(hashes=None):
    if hashes is None:
        hashes = input_hashes()
    return digest(json.dumps(hashes, sort_keys=True).encode("utf-8"))


def repository_includes(closure):
    return sorted({name for includes in closure for name in includes
                   if not name.startswith(("host-build/", "boundary-overlay/", OPL + "/"))})


def check_current_inputs(manifest):
    if manifest["schema"] != SCHEMA:
        raise ValueError("Materialize the current production build first")
    includes = repository_includes(unit["project_includes"] for unit in manifest["translation_units"])
    if manifest["input_fingerprint"] != input_fingerprint(input_hashes(includes)):
        raise ValueError("Materialize the current production inputs first")


def historical_providers():
    providers = defaultdict(list)
    for row in read_json(ROOT / "tools/porting/port-layer.json")["rows"]:
        if row["kind"] not in ("asm", "host"):
            continue
        for provider in row.get("portable") or []:
            location = provider["source"]
            if location.startswith("port/"):
                providers[location, predecessor(provider["name"])].append(dict(
                    source=row.get("original_module"), name=row["name"],
                    load_offset=row.get("original_address"),
                    mapping=row.get("mapping_status"), evidence=row["id"]))
    return providers


def existing_paths(output):
    """Only overwrite old files produced by this exporter."""
    tree = output / "tree"
    if tree.is_symlink():
        raise ValueError(f"Symlinks are unsupported in the materialized tree: {tree}")
    if not tree.exists():
        return set()
    marker = output / "manifest.json"
    if not marker.is_file():
        raise ValueError(f"Existing tree has no materializer manifest: {tree}")
    old = read_json(marker)
    if old.get("schema") not in (SCHEMA, "stunts-native-source-handoff-v1"):
        raise ValueError(f"Unrecognized materializer manifest: {marker}")
    known = {row["path"] for row in old["files"]}
    actual = {file.relative_to(tree).as_posix() for file in tree.rglob("*") if file.is_file()}
    if not actual <= known:
        raise ValueError(f"Unexpected files in {tree}: {sorted(actual - known)}")
    if any(path.is_symlink() for path in (tree, *tree.rglob("*"))):
        raise ValueError(f"Symlinks are unsupported in the materialized tree: {tree}")
    return actual


def source_tree(stage, trace, specs, closure, dependency, sdl, builder):
    files, units = {}, []
    providers = historical_providers()
    manifest = read_json(ROOT / "layout/manifest.json")
    rows = read_json(stage / "host-build/compile-report.json")["sources"]
    owners = {item["source"]: item["owner"] for item in rows}
    recipes = {item["id"]: item["recipe"] for item in manifest["owners"] if "recipe" in item}

    def add(destination, payload, origin, original, steps=(), inputs=(), *, inventory_functions=True):
        before = original.decode("latin-1").replace("\r\n", "\n")
        after = payload.decode("latin-1").replace("\r\n", "\n")
        changes, functions = provenance(destination, origin, before, after, steps, providers,
                                        inventory_functions=inventory_functions)
        files[destination] = (payload, dict(
            path=destination, sha256=digest(payload), source=origin,
            origin_sha256=digest(original) if origin else None,
            inputs=list(inputs), transformations=changes, functions=functions,
        ))

    includes = sorted({name for paths in closure.values() for name in paths})
    for name in repository_includes(closure.values()):
        raw = (ROOT / name).read_bytes()
        add(name, raw, name, raw)
    for name in includes:
        if not name.startswith("host-build/include/"):
            continue
        path = stage / name
        origin = name.replace("host-build/include/", "tools/porting/port_include/", 1)
        raw = path.read_bytes()
        original = (ROOT / origin).read_bytes()
        steps = trace.rewrites[name]
        if path.name == "stunts_structs.h":
            steps = [(trace.anchor("aggregate_header.write_text", "abi",
                                   "Apply target widths and pointer-bearing aggregate views to the executable header."),
                      path.read_text(encoding="latin-1"))]
        add(name, raw, origin, original, steps)

    for name in builder.NUKED_OPL3_FILES:
        path = dependency / name
        raw = path.read_bytes()
        add(f"{OPL}/{name}", raw, f"Nuked-OPL3@{builder.NUKED_OPL3_COMMIT}/{name}", raw,
            inputs=["port/dependencies.py"], inventory_functions=(name != "LICENSE"))

    for spec in specs:
        source = spec.source
        filename = relative(source, [(stage, ""), (dependency, OPL), (ROOT, "")]).lstrip("/")
        arguments = build_arguments(spec.arguments, stage=stage, dependency=dependency, sdl=sdl, root=ROOT)
        units.append(dict(path=filename, object=spec.object, arguments=arguments,
                          project_includes=closure[spec.object]))
        if filename.startswith("host-build/overlay/"):
            origin = filename.removeprefix("host-build/overlay/")
            orig = (ROOT / origin).read_bytes()
            key = owners[origin]
            units[-1]["accepted_owner"] = key
            config = Path(spec.arguments[spec.arguments.index("-include", spec.arguments.index("-include") + 1) + 1])
            config_name = config.relative_to(stage).as_posix()
            inputs = ["layout/manifest.json", recipes[key],
                      "tools/porting/port_include/declaration-evidence.json"]
            # The configure stage consumes the expanded source and the pinned
            # declarations. See the trace for exact generator/rewrite sites.
            add(config_name, config.read_bytes(), origin, b"",
                trace.rewrites["config:" + origin], inputs)
            files[config_name][1]["origin_sha256"] = digest(orig)
            raw = source.read_bytes()
            add(filename, raw, origin, orig, trace.rewrites[filename],
                [config_name, *trace.header_inputs[origin]])
        elif filename.startswith("boundary-overlay/"):
            origin = "port/" + filename.removeprefix("boundary-overlay/")
            add(filename, source.read_bytes(), origin, (ROOT / origin).read_bytes(),
                trace.rewrites[filename], ["port/boundary_adapter.py"])
        elif filename not in files:
            raw = source.read_bytes()
            add(filename, raw, filename, raw)
    if missing := set(includes) - files.keys():
        raise ValueError(f"Missing provenance for compiler inputs: {sorted(missing)}")
    external = dict(toolchain=["MinGW GCC predefines, system headers, CRT and libgcc"],
                    sdl="@SDL@/include and @SDL@/lib")
    return files, units, external


def recorded_closure(manifest, specs, coverage):
    if manifest["schema"] != SCHEMA or manifest["coverage"] != coverage:
        raise ValueError("Dependency receipt must match the export schema and build profile")
    closure = {unit["object"]: unit["project_includes"] for unit in manifest["translation_units"]}
    if set(closure) != {spec.object for spec in specs}:
        raise ValueError("Dependency receipt must cover every production object")
    for includes in closure.values():
        for name in includes:
            path = PurePosixPath(name)
            if not name or path.is_absolute() or ".." in path.parts or ":" in name or "\\" in name:
                raise ValueError(f"Invalid project include path in dependency receipt: {name!r}")
    check_current_inputs(manifest)
    return closure


def materialize(output=DEFAULT_OUTPUT, *, gcc=None, sdl_root=None, coverage=False,
                dependencies_from=None):
    """Write compiler inputs, ordered invocations and provenance under build/."""
    output = under_build(output)
    old = existing_paths(output)
    initial = input_hashes()
    builder_hash = digest(BUILDER.read_bytes())
    builder = load_builder()
    trace = ProductionTrace(BUILDER)
    gcc = (gcc or builder.DEFAULT_GCC).resolve()
    sdl = (sdl_root or builder.DEFAULT_SDL).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="prepare-", dir=output) as temp:
        stage = Path(temp)
        specs, dependency = capture(builder, probe, stage, trace, gcc, sdl, coverage=coverage)
        receipt = read_json(dependencies_from) if dependencies_from is not None else None
        if receipt is None:
            closure = scan(specs, ROOT, [(stage, ""), (dependency, OPL), (ROOT, "")],
                           [sdl, gcc.parent.parent], gcc)
        else:
            closure = recorded_closure(receipt, specs, coverage)
        repo_includes = repository_includes(closure.values())
        for name in set(repo_includes) - initial.keys():
            initial[name] = digest((ROOT / name).read_bytes())
        files, units, external = source_tree(stage, trace, specs, closure, dependency, sdl, builder)
    final_inputs = input_hashes(repo_includes)
    if initial != final_inputs:
        changed = sorted(name for name in initial.keys() | final_inputs.keys()
                         if initial.get(name) != final_inputs.get(name))
        raise RuntimeError("Production inputs changed during materialization: " + ", ".join(changed))
    result = dict(
        schema=SCHEMA, evidence_class="VERIFIED_SOURCE", builder_sha256=builder_hash,
        input_fingerprint=input_fingerprint(initial),
        coverage=coverage, command_directory="@TREE@", dependency_method="GCC -M under captured flags",
        source_form="compiler input before preprocessing, with the original flags and include precedence",
        function_mapping="Lexical definitions with input file/line where present. Historical provider candidates retain the port-layer mapping basis.",
        successful_link_policy="A supported build links without generated stubs. The diagnostic stub path depends on linker failures and is outside this export.",
        external_inputs=external, translation_units=units,
        files=[item[1] for _, item in sorted(files.items())],
    )
    if receipt is not None and receipt != result:
        raise ValueError("Dependency receipt differs from the current prepared sources or commands")
    tree = output / "tree"
    for name, (payload, _) in files.items():
        path = tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    for name in old - files.keys():
        (tree / name).unlink()
    write_json(output / "manifest.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--gcc", type=Path, help="GCC for the production-profile dependency scan")
    parser.add_argument("--sdl-root", type=Path, help="SDL development SDK for the dependency scan")
    parser.add_argument("--coverage", action="store_true", help="capture the GCC coverage profile")
    parser.add_argument("--dependencies-from", type=Path, metavar="MANIFEST",
                        help="reuse an identical profile's dependency receipt without invoking GCC")
    args = parser.parse_args()
    result = materialize(args.out, gcc=args.gcc, sdl_root=args.sdl_root, coverage=args.coverage,
                         dependencies_from=args.dependencies_from)
    print(f"{len(result['translation_units'])} translation units, {len(result['files'])} files")
    print(args.out / "manifest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
