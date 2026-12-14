"""Inventory and decode local assets, emitting structural measurements only."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from .archive import decode_archive, encode_archive
from .audio import decode_audio_bank, decode_driver, decode_mt32_plb
from .binary import FormatError
from .compression import decompress
from .graphics import decode_font, decode_shape2d, decode_shape3d
from .records import (
    decode_car, decode_highscores, decode_opponent, decode_replay, decode_track,
    encode_highscores, encode_replay, encode_track, validate_terrain,
)

ROOT = Path(__file__).resolve().parents[3]
COMPRESSED = {"PRE", "PVS", "PES", "P3S", "XVS"}
GRAPHICS = {"PVS", "PES", "ESH", "XVS", "VSH"}
DIRECTORY = GRAPHICS | {"PRE", "RES", "P3S", "3SH"}
AUDIO_BANKS = {"KMS", "VCE", "SFX", "DVC", "DSF", "SLB", "PKM", "PVC", "PSF", "PDV", "PDS", "PSL"}


def describe(path: Path) -> dict:
    kind = path.suffix[1:].upper()
    supported = DIRECTORY | AUDIO_BANKS | {"DRV", "PLB", "FNT", "TRK", "RPL", "HIG"}
    if kind not in supported:
        return {"kind": kind, "physical_bytes": path.stat().st_size, "classification": "inventory only"}
    data = path.read_bytes()
    row = {"kind": kind, "physical_bytes": len(data), "measurements": {}}
    info = row["measurements"]
    if kind in COMPRESSED:
        data, passes = decompress(data)
        row["compression"] = [{key: value for key, value in vars(p).items() if value is not None}
                              for p in passes]
        info["rle_passes"] = sum(p.codec == 1 for p in passes)
        info["vle_passes"] = sum(p.codec == 2 for p in passes)

    if kind in DIRECTORY:
        archive = decode_archive(data)
        info["directory_entries"] = len(archive.entries)
        row["decoded_bytes"] = len(data)
        if encode_archive(archive) != data:
            raise FormatError("uncompressed directory round trip differs")
        info["round_trips"] = 1
        if kind in GRAPHICS:
            sprites = decode_shape2d(archive, kind)
            info["sprites"] = len(sprites.sprites)
            info["sprite_pixels"] = sum(len(s.pixels) for s in sprites.sprites)
            info["palettes"] = int(sprites.palette is not None)
            info["explicit_maps"] = int(archive.find(b"!MGA") is not None)
            row["unflip_stopped_at"] = sprites.stopped_at
            row["raw_flip_nibbles"] = dict(Counter(
                s.serialized_header.attributes[2] >> 4 for s in sprites.sprites
            ))
            if sprites.palette:
                row["palette_component_max"] = max(max(rgb) for rgb in sprites.palette)
        if kind in {"P3S", "3SH"}:
            mesh = [decode_shape3d(e.data) for e in archive.entries]
            info["meshes"] = len(mesh)
            info["vertices"] = sum(len(s.vertices) for s in mesh)
            info["primitives"] = sum(len(s.primitives) for s in mesh)
            row["primitive_types"] = dict(Counter(p.type for s in mesh for p in s.primitives))
            row["primitive_flags"] = dict(Counter(p.flags for s in mesh for p in s.primitives))
            row["mesh_header_byte_03"] = dict(Counter(s.header_byte_3 for s in mesh))
            row["mesh_tail_lengths"] = dict(Counter(len(s.tail) for s in mesh))
            info["mesh_even_extents"] = sum(
                (archive.data_offset + entry.relative_offset) % 2 == 0 and len(entry.data) % 2 == 0
                for entry in archive.entries
            )
            info["mesh_two_zero_tail_prefix"] = sum(s.tail.startswith(bytes(2)) for s in mesh)
            info["mesh_nonzero_alignment_bytes"] = sum(bool(s.tail[2]) for s in mesh if len(s.tail) == 3)
        if (simd := archive.find(b"simd")) is not None:
            car = decode_car(simd.data)
            info["simd"] = 1
            row["instrument_counts"] = [car.speed_count, car.tach_count]
            row["instrument_speed_center_y"] = car.speed_center[1]
        if re.fullmatch(r"OPP[1-6]", path.stem.upper()) and kind in {"RES", "PRE"}:
            opponent = decode_opponent(archive)
            info["opponents"] = 1
            row["opponent_path_bytes"] = len(opponent.path)
            row["opponent_speed_bytes"] = len(opponent.speed_table)
            row["opponent_path_nonzero_by_parity"] = [
                sum(bool(value) for value in opponent.path[parity::2]) for parity in range(2)
            ]
        return row

    if kind in AUDIO_BANKS:
        bank = decode_audio_bank(data, kind)
        info["directory_entries"] = len(bank.directory.entries)
        row["audio_declared_bytes"] = bank.directory.declared_size
        info["voices"] = len(bank.voices)
        info["song_directories"] = len(bank.songs)
        info["song_events"] = sum(len(events) for song in bank.songs for events in song.events.values())
        row["voice_sizes"] = dict(Counter(v.size_word for v in bank.voices))
        row["voice_trailing_sizes"] = dict(Counter(len(v.directory_tail) for v in bank.voices))
        info["song_inner_entries"] = sum(len(song.directory.entries) for song in bank.songs)
        info["unresolved_audio_refs"] = sum(
            reference.upper() not in {e.name.upper() for e in song.directory.entries}
            for song in bank.songs
            for reference in (
                [name for name, _ in song.header.tracks] if song.header else []
            ) + [event.payload for events in song.events.values() for event in events
                 if event.command == 0xE6]
        )
        return row

    if kind == "PLB":
        bank = decode_mt32_plb(data)
        info["mt32_patches"] = len(bank.patches)
        info["mt32_timbres"] = sum(p.timbre is not None for p in bank.patches)
        row["patch_tail_bytes"] = len(bank.tail)
    elif kind == "DRV":
        driver = decode_driver(data, channel_mode=path.stem.upper() == "MT15")
        info["driver_targets"] = len(driver.common_targets) + len(driver.channel_targets)
        row["driver_targets"] = list(driver.common_targets + driver.channel_targets)
    elif kind == "FNT":
        font = decode_font(data)
        info["glyphs"] = len(font.glyphs)
        row["font_height"] = font.height
        row["font_variable_width"] = font.variable_width
    elif kind == "TRK":
        track = decode_track(data)
        if encode_track(track) != data:
            raise FormatError("track round trip differs")
        info["terrain_edges"] = validate_terrain(track)
        info["round_trips"] = 1
        row["skybox"] = track.skybox
        row["terrain_trailer"] = track.terrain[-1]
        row["terrain_codes"] = sorted(set(track.terrain[:900]))
        row["element_codes"] = sorted(set(track.elements[:900]))
    elif kind == "RPL":
        replay = decode_replay(data)
        if encode_replay(replay) != data:
            raise FormatError("replay round trip differs")
        info["frames"] = len(replay.inputs)
        info["terrain_edges"] = validate_terrain(replay.track)
        info["round_trips"] = 1
        row["upper_input_bits"] = sum(bool(x & 0xC0) for x in replay.inputs)
    elif kind == "HIG":
        scores = decode_highscores(data)
        if encode_highscores(scores) != data:
            raise FormatError("high-score round trip differs")
        info["score_rows"] = len(scores)
        info["round_trips"] = 1
        row["score_byte_10"] = dict(Counter(x.opaque_byte for x in scores))
        row["unterminated_score_slots"] = sum(
            b"\0" not in slot for score in scores for slot in (score.player, score.vehicle, score.opponent)
        )
    return row


def decode_all(assets: Path) -> dict:
    rows = {}
    errors = {}
    totals = Counter()
    paths = sorted(path for path in assets.rglob("*") if path.is_file())
    for path in paths:
        name = path.relative_to(assets).as_posix()
        try:
            if "diagnostics" in path.relative_to(assets).parts[:-1]:
                row = {"kind": path.suffix[1:].upper(), "physical_bytes": path.stat().st_size,
                       "classification": "generated diagnostic"}
            else:
                row = describe(path)
            rows[name] = row
            totals.update(row.get("measurements", {}))
        except (FormatError, OSError) as exc:
            errors[name] = str(exc)
    return {
        "files": len(paths), "inventory_only": sum("classification" in row for row in rows.values()),
        "typed": sum("classification" not in row for row in rows.values()),
        "extensions": dict(sorted(Counter(path.suffix.upper() for path in paths).items())),
        "totals": dict(sorted(totals.items())), "assets": rows, "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--report", type=Path,
                        default=ROOT / "build" / "workers" / "nr-assets" / "decode-all.json")
    args = parser.parse_args()
    if not args.assets.is_dir() or not any(args.assets.iterdir()):
        parser.error(f"asset directory is absent or empty: {args.assets}")
    report = decode_all(args.assets)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "assets"}, indent=2))
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())

