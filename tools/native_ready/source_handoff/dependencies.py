"""Read GCC dependency rules for the captured and replayed compile commands."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess

TARGET = "handoff-dependencies"


def compiler_environment(gcc):
    env = dict(os.environ, PATH=str(gcc.parent) + os.pathsep + os.environ.get("PATH", ""))
    for key in ("CPATH", "C_INCLUDE_PATH", "DEPENDENCIES_OUTPUT", "SUNPRO_DEPENDENCIES"):
        env.pop(key, None)
    return env


def dependency_paths(rule, cwd):
    """Decode the single Make rule emitted by GCC with our fixed -MT target."""
    target, _, body = re.sub(r"\\\r?\n", " ", rule).partition(":")
    if target != TARGET or not body.strip():
        raise ValueError(f"Invalid GCC dependency rule: {rule[:200]!r}")
    words = re.findall(r"(?:\\[ \t#]|[^\s])+", body)
    return [Path(os.path.abspath(cwd / re.sub(r"\\([ \t#])", r"\1", word).replace("$$", "$")))
            for word in words]


def project_includes(rule, source, cwd, project_roots, external_roots):
    paths = dependency_paths(rule, cwd)
    if source not in paths:
        raise ValueError(f"GCC dependency rule is missing its translation unit: {source}")
    names = set()
    for path in paths:
        if path == source:
            continue
        if any(path.is_relative_to(base) for base in external_roots):
            continue
        for base, prefix in project_roots:
            if path.is_relative_to(base):
                names.add((Path(prefix) / path.relative_to(base)).as_posix())
                break
        else:
            raise ValueError(f"Include is outside the declared compiler inputs for {source}: {path}")
    return sorted(names)


def scan(specs, cwd, project_roots, external_roots, gcc):
    """Run GCC's preprocessor on the original arguments, without emitting objects."""
    env = compiler_environment(gcc)

    def includes(spec):
        args = list(spec.arguments)
        output = args.index("-o")
        del args[output:output + 2]
        args.remove("-c")
        proc = subprocess.run([*args, "-M", "-MT", TARGET], cwd=cwd, env=env,
                              capture_output=True, text=True, timeout=90)
        if proc.returncode:
            raise RuntimeError(f"Dependency scan failed for {spec.source}: {proc.stderr[-5000:]}")
        return spec.object, project_includes(proc.stdout, spec.source, cwd, project_roots, external_roots)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(includes, specs))
