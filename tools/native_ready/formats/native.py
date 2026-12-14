"""Compare portable PVS/PES transforms with the SDL3 resource harness."""

import argparse
from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess

from .archive import decode_archive, encode_archive
from .compression import decompress
from .graphics import unflip_archive

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "build" / "workers" / "nr-assets"


def compare(assets: Path, compiler: str, work: Path) -> dict[str, int]:
    work.mkdir(parents=True, exist_ok=True)
    executable = work / "native-resource-check.exe"
    output = work / "native-resource-output.bin"
    env = dict(os.environ)
    env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
    subprocess.run([
        compiler, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "-ffunction-sections", "-fdata-sections", "-fwhole-program",
        "-DPORT_BUILD", "-Iport", "tests/sdl3/resource_harness.c",
        "-Wl,--gc-sections", "-o", str(executable),
    ], cwd=ROOT, env=env, check=True, timeout=60)
    totals = {"PVS": 0, "PES": 0}
    try:
        for path in sorted(assets.iterdir()):
            kind = path.suffix[1:].upper()
            if kind not in totals:
                continue
            archive = decode_archive(decompress(path.read_bytes())[0])
            transformed, _ = unflip_archive(archive, kind)
            expected = encode_archive(replace(archive, entries=tuple(
                replace(entry, data=transformed[entry.relative_offset]) for entry in archive.entries
            )))
            subprocess.run([str(executable), "--unflip-" + kind.lower(), str(path.resolve()), str(output)],
                           cwd=ROOT, env=env, check=True, timeout=30)
            if output.read_bytes() != expected:
                raise AssertionError(f"SDL3 transform differs for {path.name}")
            totals[kind] += 1
    finally:
        output.unlink(missing_ok=True)
    return totals


def main() -> None:
    mingw = Path("C:/msys64/mingw32/bin/gcc.exe")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--work", type=Path, default=WORK)
    parser.add_argument("--cc", default=os.environ.get("CC") or (str(mingw) if mingw.is_file()
                                                                 else shutil.which("gcc")))
    args = parser.parse_args()
    if not args.cc:
        parser.error("GCC unavailable; pass --cc")
    print(compare(args.assets.resolve(), args.cc, args.work.resolve()))


if __name__ == "__main__":
    main()

