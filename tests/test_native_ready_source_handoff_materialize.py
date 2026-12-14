
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from tools.native_ready.source_handoff.build_inputs import build_arguments, capture
from tools.native_ready.source_handoff.materialize import BUILD, SCHEMA, existing_paths, write_json
from tools.native_ready.source_handoff.provenance import ProductionTrace, definitions, provenance


class SourceHandoffMaterializeTest(unittest.TestCase):
    def test_function_lineage_for_body_rename_wrapper_and_new_helper(self):
        original = "int main(void) { return 7; }\n"
        renamed = "int stunts_game_main(void) { return 7; }\n"
        effective = renamed + """int main(void) { return stunts_game_main(); }
static int extra(void) { return 5; }
"""
        events = [
            (dict(kind="entry-point", reason="host entry", origin="port/build.py:1"), renamed),
            (dict(kind="hook", reason="bounded capture", origin="port/build.py:2"), effective),
        ]
        steps, rows = provenance("overlay/frontend.c", "game/frontend.c", original,
                                 effective, events, {})
        wrapped, wrapper, helper = rows
        self.assertEqual(wrapped["original"], dict(source="game/frontend.c", name="main", line=1))
        self.assertEqual(wrapper["original"], wrapped["original"])
        self.assertEqual(wrapped["transformations"], [0, 1])
        self.assertIsNone(helper["original"])
        self.assertEqual(helper["transformations"], [1])
        self.assertEqual(steps[0]["after_sha256"], steps[1]["before_sha256"])
        with self.assertRaisesRegex(RuntimeError, "Unrecorded source change"):
            provenance("overlay/frontend.c", "game/frontend.c", original, effective, events[:1], {})

    def test_definition_scanner_keeps_conditionals_and_masks_macro_body(self):
        source = """#define BAD() { \\
    match(fake); }
#if PROFILE
int f(void) { return puts("}"); }
#else
int f(void) { return 1; }
#endif
"""
        functions = definitions(source)
        self.assertEqual(list(functions), [("f", 0), ("f", 1)])
        self.assertEqual([routine.line for routine in functions.values()], [4, 6])

    def test_deterministic_command_rebasing_keeps_flag_order(self):
        root = Path.cwd()
        dep, sdl = (root / part for part in ("dependency", "sdk"))
        plans = []
        for stage in (root / "stage-a", root / "stage-b"):
            args = ["gcc", "-O0", "-include", str(stage / "config.h"),
                    "-I", str(root / "port"), "-I", str(dep), "-I", str(sdl / "include"),
                    "-c", str(stage / "source.c"), "-o", str(stage / "objects/source.o")]
            plans.append(build_arguments(args, stage=stage, dependency=dep, sdl=sdl, root=root))
        self.assertEqual(plans[0], plans[1])
        self.assertEqual(plans[0], ["@GCC@", "-O0", "-include", "@TREE@/config.h",
                                   "-I", "@TREE@/port", "-I", "@TREE@/dependencies/nuked-opl3",
                                   "-I", "@SDL@/include", "-c", "@TREE@/source.c",
                                   "-o", "@OBJECTS@/objects/source.o"])

    def test_command_capture_forbids_process_execution_and_restores_state(self):
        stage = BUILD / "workers/nr-handoff/test-capture"
        gcc, sdk = stage / "gcc-does-not-exist", stage / "sdk"
        declaration = SimpleNamespace(ROOT=stage, ALIASES={}, HOST_OVERRIDES={})
        original_run = SimpleNamespace(run=None)
        probe = SimpleNamespace(declarations=declaration, subprocess=original_run,
                                ROOT=stage, PORT=stage, HOST=stage, WORK=stage, GCC=gcc,
                                local_config=lambda: None, transformed_source=lambda: None,
                                STRICT_CENTRAL=False, FLAGS=[])

        def game(compiler, *, coverage):
            declaration.ALIASES["changed"] = "value"
            probe.subprocess.run([str(compiler), "-fsyntax-only", "a.c"])
            obj = stage / "host-build/out/a.o"
            probe.subprocess.run([str(compiler), "-c", "a.c", "-o", str(obj)])
            return [obj], {}

        builder = SimpleNamespace(BUILD=stage, checked_run=None, build_game_objects=game,
                                  nuked_opl3_root=lambda **_: stage)

        def port(compiler, _sdk, *, coverage):
            obj = stage / "port-obj/b.o"
            builder.checked_run([str(compiler), "-c", "b.c", "-o", str(obj)])
            return [obj]

        builder.compile_port_sources = port
        specs, dependency = capture(builder, probe, stage, lambda *_: None, gcc, sdk)
        self.assertEqual([spec.object for spec in specs], ["host-build/out/a.o", "port-obj/b.o"])
        self.assertEqual(dependency, stage)
        self.assertEqual(declaration.ALIASES, {})
        self.assertIs(probe.subprocess, original_run)
        builder.compile_port_sources = lambda *_a, **_kw: subprocess.run([str(gcc)])
        with self.assertRaisesRegex(RuntimeError, "Process launch attempted"):
            capture(builder, probe, stage, lambda *_: None, gcc, sdk)

    def test_trace_records_ordered_production_assignments(self):
        parent = BUILD / "workers/nr-handoff"
        parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=parent) as tmp:
            sample = Path(tmp) / "build.py"
            sample.write_text("""def build_game_objects():
    for source in ('game/one.c', 'game/two.c'):
        text = 'contents ' + source
        transformed = '[' + text + ']'
        transformed += '\\n'
""", encoding="utf-8")
            trace = ProductionTrace(sample)
            namespace = {}
            exec(compile(sample.read_text(encoding="utf-8"), str(sample), "exec"), namespace)
            import sys
            previous = sys.gettrace()
            try:
                sys.settrace(trace)
                namespace["build_game_objects"]()
            finally:
                sys.settrace(previous)
        for source in ("game/one.c", "game/two.c"):
            steps = trace.rewrites["host-build/overlay/" + source]
            self.assertEqual([value for _, value in steps],
                             ["contents " + source, "[contents " + source + "]",
                              "[contents " + source + "]\n"])

    def test_existing_tree_rejects_unmanaged_headers(self):
        parent = BUILD / "workers/nr-handoff"
        parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=parent) as tmp:
            out = Path(tmp)
            (out / "tree").mkdir()
            (out / "tree/test.h").touch()
            write_json(out / "manifest.json", {"schema": SCHEMA, "files": [{"path": "test.h"}]})
            self.assertEqual(existing_paths(out), {"test.h"})
            (out / "tree/lookalike.h").touch()
            with self.assertRaisesRegex(ValueError, "Unexpected files"):
                existing_paths(out)


if __name__ == "__main__":
    unittest.main()
