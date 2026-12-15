"""Measure the original low-arena top at each COUN load-dialog window check."""
import argparse
import json
import struct
from unittest.mock import patch

if __package__:
    from . import capture
    from .native import FIX_WORK
else:
    import capture
    from native import FIX_WORK


def windows(folder, audio, observer):
    base_config = capture.config
    module_base = 0x481C

    def config(*args, **kwargs):
        lines, reviewed = base_config(*args, **kwargs)
        name = "point_in_rectangle"
        cs, ip = capture.bindings.resolve(name).far_at(0x1010)
        lines.append(f"BC {name} {(cs << 16) | ip:x} 4 16 0")
        for label in ("_resptr2", "_resendptr2"):
            lines.append(f"BR {name} {label} -1 2 1 {capture.SYMBOLS[label]['load_address']:x}")
        for offset in range(0, 1800, 450):
            address = capture.DATA + module_base + offset
            lines.append(f"BR {name} modules_{offset} -1 450 1 {address:x}")
        return lines, reviewed

    track = (0x4577 if audio == "ad15" else 0x4523) * 16 - 0x8240
    with patch.object(capture, "config", config):
        records = capture.run(folder, "branch", audio, 1, observer, track=track, archive=None)

    result = []
    for row in records:
        if row["name"] != "point_in_rectangle":
            continue
        modules = capture.region(row, "modules")

        def descriptor(label):
            at, = struct.unpack("<H", capture.region(row, label))
            return struct.unpack_from("<12sHHH", modules, at - module_base)

        name, paragraphs, start, state = descriptor("_resptr2")
        _, _, ceiling, _ = descriptor("_resendptr2")
        if state != 2:
            raise ValueError(f"expected a live low descriptor, got state {state}")
        x1, x2, y1, y2 = row["args"]
        result.append(dict(
            order=row["order"], frame=row["frame"], required=(x2 - x1) * (y2 - y1) + 18,
            free=(ceiling - start - paragraphs) * 16, result=row["result"],
            top_owner=name.split(b"\0")[0].decode("ascii"),
            low_end_segment=start + paragraphs, ceiling_segment=ceiling))
    return result


if __name__ == "__main__":
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="arena")
    parser.add_argument("--dosbox", type=Path, default=capture.OBSERVER)
    args = parser.parse_args()
    dest = (FIX_WORK / args.out).resolve()
    if FIX_WORK not in dest.parents:
        parser.error("choose a new directory inside the worker")
    results = {audio: windows(dest / audio, audio, args.dosbox) for audio in ("ad15", "pc15")}
    print(json.dumps(results, indent=2))
