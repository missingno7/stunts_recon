
"""Execute the existing build's text stages with an in-process command recorder."""
from __future__ import annotations

import contextlib
from dataclasses import dataclass
import io
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch


@dataclass
class Compilation:
    source: Path
    object: str
    arguments: list[str]


def untraced(function):
    """The build frame records the returned text; skip private parser calls."""
    def call(*args, **kwargs):
        trace = sys.gettrace()
        try:
            sys.settrace(None)
            return function(*args, **kwargs)
        finally:
            sys.settrace(trace)
    return call


def capture(builder, probe, stage, trace, gcc, sdl, *, coverage=False):
    """Reuse the actual build order and command construction without subprocesses."""
    compilations = []

    def record(command, **_):
        if "-c" in command:
            source = Path(command[command.index("-c") + 1])
            obj = Path(command[command.index("-o") + 1]).relative_to(stage)
            compilations.append(Compilation(source, obj.as_posix(), list(command)))
        elif not ({"-fsyntax-only", "-dumpmachine"} & set(command)):
            raise RuntimeError(f"Unrecognized production command: {command}")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    dependency = builder.nuked_opl3_root(fetch=False)
    declaration_module = probe.declarations
    with (
        patch("subprocess.Popen", side_effect=RuntimeError("Process launch attempted during materialization")),
        patch.object(builder, "BUILD", stage),
        patch.object(builder, "nuked_opl3_root", lambda: dependency),
        patch.object(builder, "checked_run", record),
        patch.object(probe, "subprocess", SimpleNamespace(run=record)),
        patch.object(probe, "local_config", untraced(probe.local_config)),
        patch.object(probe, "transformed_source", untraced(probe.transformed_source)),
        patch.multiple(probe, **{name: getattr(probe, name) for name in
                       ("ROOT", "PORT", "HOST", "WORK", "GCC", "STRICT_CENTRAL", "FLAGS")}),
        patch.object(declaration_module, "ROOT", declaration_module.ROOT),
        patch.dict(declaration_module.ALIASES),
        patch.dict(declaration_module.HOST_OVERRIDES),
        patch.object(sys, "path", list(sys.path)),
    ):
        # Probe writes provisional compile-report.json. No part of that report
        # is exported because its syntax/compile exit statuses are synthetic.
        previous = sys.gettrace()
        try:
            sys.settrace(trace)
            with contextlib.redirect_stdout(io.StringIO()):
                game, _ = builder.build_game_objects(gcc, coverage=coverage)
                port = builder.compile_port_sources(gcc, sdl, coverage=coverage)
        finally:
            sys.settrace(previous)
    if [Path(stage / spec.object) for spec in compilations] != [*game, *port]:
        raise RuntimeError("The recorder did not see every production object command")
    return compilations, dependency


def relative(path, roots):
    for base, prefix in roots:
        if path.is_relative_to(base):
            rest = path.relative_to(base).as_posix()
            return prefix.rstrip("/") + ("/" + rest if rest != "." else "")
    raise RuntimeError(f"Unmapped compiler path: {path}")


def build_arguments(command, *, stage, dependency, sdl, root):
    """Use symbolic paths so two exports have identical manifests."""
    converted = ["@GCC@"]
    path_value = False
    for argument in command[1:]:
        if path_value:
            path = Path(argument)
            if converted[-1] == "-o":
                converted.append(relative(path, [(stage, "@OBJECTS@")]))
            else:
                converted.append(relative(path, [
                    (sdl, "@SDL@"), (stage, "@TREE@"),
                    (dependency, "@TREE@/dependencies/nuked-opl3"), (root, "@TREE@"),
                ]))
        else:
            converted.append(argument)
        path_value = argument in ("-c", "-o", "-I", "-include")
    return converted
