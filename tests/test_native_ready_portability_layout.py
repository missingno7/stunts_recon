"""Check serialized record sizes on every installed MinGW architecture."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools/native_ready/portability"


class SerializedLayoutTests(unittest.TestCase):
    def test_wire_records(self):
        candidates = [Path(f"C:/msys64/{name}/bin/gcc.exe")
                      for name in ("mingw32", "mingw64", "ucrt64")]
        compilers = [path for path in candidates if path.is_file()]
        fallback = shutil.which(os.environ.get("CC", "gcc"))
        if not compilers and fallback:
            compilers = [Path(fallback)]
        if not compilers:
            self.skipTest("C compiler unavailable")
        for compiler in compilers:
            with self.subTest(compiler=compiler):
                env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep +
                           os.environ.get("PATH", ""))
                result = subprocess.run(
                    [str(compiler), "-std=c11", "-Wall", "-Wextra", "-Werror",
                     "-fsyntax-only", "-I", str(ROOT / "tools/porting/port_include"),
                     "-I", str(ROOT / "include"), str(TOOLS / "layout_probe.c")],
                    env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
