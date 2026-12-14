"""Summarize format fields across available original CAR resource archives."""

import argparse
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/porting"))
from format_reference import parse_archive


def summarize(assets):
    chunks = []
    for path in sorted(assets.glob("CAR*.RES")):
        raw = path.read_bytes()
        for row in parse_archive(raw)["entries"]:
            if row["name"] == "simd":
                if row["length"] != 0x308:
                    raise ValueError(f"{path.name} has an unexpected SIMD extent")
                chunks.append(raw[row["start"]:row["end"]])
    if not chunks:
        raise ValueError("No simd resource entries were available")
    result = {"simd_chunks": len(chunks), "scalar_ranges": {}, "opaque_spans": {}}
    for offset, fmt, count in ((0, "B", 1), (2, "H", 1), (6, "h", 1),
                               (0x3A, "B", 1), (0x3B, "B", 104),
                               (0x12C, "h", 1), (0x202, "h", 1)):
        numbers = [n for raw in chunks for n in struct.unpack_from(f"<{count}{fmt}", raw, offset)]
        result["scalar_ranges"][f"0x{offset:03x}"] = [min(numbers), max(numbers)]
    for start, stop in ((1, 2), (0xA3, 0xA4), (0xA6, 0xB4), (0xBE, 0xC8), (0x304, 0x308)):
        variants = {chunk[start:stop] for chunk in chunks}
        result["opaque_spans"][f"0x{start:03x}"] = {
            "size": stop - start, "distinct_spans": len(variants),
            "all_zero": all(not any(span) for span in variants),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summarize(args.assets), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
