from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.native_ready.source_handoff.dependencies import dependency_paths, project_includes
from tools.native_ready.source_handoff.materialize import (
    BUILD, ROOT, digest, input_fingerprint, input_hashes, load_builder, materialize,
)
from tools.native_ready.source_handoff.verify import compile_unit


SCRATCH = BUILD / "workers/nr-handoff2"


class SourceHandoffDependenciesTest(unittest.TestCase):
    def test_make_rule_handles_continuations_escaped_words_and_drive_letters(self):
        cwd = Path.cwd()
        source = (cwd / "example.c").as_posix()
        rule = f"handoff-dependencies: {source} dir\\ name/part.inc \\\r\n data\\#1$$.blob\r\n"
        self.assertEqual(dependency_paths(rule, cwd), [
            cwd / "example.c", cwd / "dir name/part.inc", cwd / "data#1$.blob",
        ])

    def test_replay_rejects_checkout_include_outside_the_export(self):
        cwd = Path.cwd()
        tree = cwd / "export"
        rule = "handoff-dependencies: example.c ../port/classic_song_tracks.inc\n"
        with self.assertRaisesRegex(ValueError, "outside the declared compiler inputs"):
            project_includes(rule, tree / "example.c", tree, [(tree, "")], [])

    def test_current_audio_overlay_compiles_with_only_exported_project_files(self):
        builder = load_builder()
        gcc, sdl = builder.DEFAULT_GCC, builder.DEFAULT_SDL
        if not gcc.is_file() or not (sdl / "include/SDL3/SDL.h").is_file():
            self.skipTest("The MinGW i686 GCC and SDL3 development SDK are required")
        try:
            builder.nuked_opl3_root(fetch=False)
        except RuntimeError as error:
            self.skipTest(str(error))

        SCRATCH.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix="include closure ", dir=SCRATCH) as temp:
            path = Path(temp)
            exported = path / "export"
            manifest = materialize(exported, gcc=gcc, sdl_root=sdl)
            unit = next(row for row in manifest["translation_units"]
                        if row["path"] == "host-build/overlay/lib/audiores.c")
            include = "port/classic_song_tracks.inc"
            self.assertIn(include, unit["project_includes"])
            file = next(row for row in manifest["files"] if row["path"] == include)
            self.assertIn("audio_map_song_tracks", {row["name"] for row in file["functions"]})
            tree = exported / "tree"
            self.assertEqual((tree / include).read_bytes(), (ROOT / include).read_bytes())
            self.assertEqual(file["sha256"], digest((tree / include).read_bytes()))
            inputs = input_hashes({name for row in manifest["translation_units"]
                                   for name in row["project_includes"] if (ROOT / name).is_file()})
            self.assertEqual(manifest["input_fingerprint"], input_fingerprint(inputs))
            inputs[include] = digest(b"different include bytes")
            self.assertNotEqual(manifest["input_fingerprint"], input_fingerprint(inputs))
            self.assertTrue(compile_unit(unit, tree, path / "objects", gcc, sdl).is_file())


if __name__ == "__main__":
    unittest.main()
