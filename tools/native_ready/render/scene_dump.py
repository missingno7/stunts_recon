"""Dump static race instances before camera selection and primitive processing."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import struct

from tools.porting.diffharness.oracle import OracleImage, ROOT
from tools.porting.format_reference import parse_track


@dataclass(frozen=True)
class Row:
    yaw: int
    high: int | None
    low: int | None
    overlay: int
    paint: int
    flags: int
    footprint: int


@dataclass(frozen=True)
class Catalog:
    rows: tuple[Row, ...]
    names: tuple[str, ...]
    hill_height: int
    fence_codes: tuple[int, ...]
    fence_yaws: tuple[int, ...]


@dataclass(frozen=True)
class Instance:
    kind: str
    tile: tuple[int, int]
    owner_tile: tuple[int, int]
    row: int | None
    position: tuple[int, int, int]
    yaw: int
    mesh_high: str | None
    mesh_low: str | None
    paint: int | str
    keep_insertion: bool


def load_catalog(image: OracleImage) -> Catalog:
    """Decode initialized shape references from the verified load image."""
    data = json.loads((ROOT / "layout/data-symbols.json").read_text())
    symbols = data["symbols"]

    def address(name):
        return symbols["_" + name]["load_address"]

    first = address("objtypes")
    if (address("scene2"), address("scene3")) != (first + 215 * 14, first + 234 * 14):
        raise ValueError("unexpected DOS scene table layout")
    shape_base = address("g_shapes3d") - data["frame_load_address"]
    blob = image.load_image
    names_at = address("aBarn")
    names = tuple(blob[names_at + i * 5:names_at + i * 5 + 4].decode("ascii")
                  for i in range(116))

    def model(word):
        if word == 0:
            return None
        index, remainder = divmod(word - shape_base, 22)
        if remainder or not 0 <= index < 130:
            raise ValueError(f"unbound DOS shape descriptor {word:#06x}")
        return index

    rows = []
    for i in range(247):
        _, yaw, high, low, overlay, paint, flags, footprint, _, _ = struct.unpack_from(
            "<HhHHBbBBBB", blob, first + i * 14
        )
        rows.append(Row(yaw, model(high), model(low), overlay, paint, flags, footprint))
    return Catalog(
        tuple(rows), names, struct.unpack_from("<h", blob, address("terheight") + 2)[0],
        struct.unpack_from("<8B", blob, address("fence_codes")),
        struct.unpack_from("<8h", blob, address("shape_rot")),
    )


def center(col, row):
    return 1024 * col + 512, 0, 1024 * (29 - row) + 512


def occupied(footprint):
    return tuple((dx, dz) for dz in range(1 + (footprint & 1))
                 for dx in range(1 + (footprint >> 1)))


# game/trkscene.c:roadupcheck, after compiletrack normalizes the source plane.
SLOPE_ROADS = {
    7: {4: 0xB6, 14: 0xBA, 24: 0xBE, 39: 0xC2, 59: 0xC2, 98: 0xC2},
    8: {5: 0xB7, 15: 0xBB, 25: 0xBF, 36: 0xC3, 56: 0xC3, 95: 0xC3},
    9: {4: 0xB8, 14: 0xBC, 24: 0xC0, 38: 0xC4, 58: 0xC4, 97: 0xC4},
    10: {5: 0xB9, 15: 0xBD, 25: 0xC1, 37: 0xC5, 57: 0xC5, 96: 0xC5},
}
CONTINUATIONS = {(1, 1): 0xFD, (0, 1): 0xFE, (1, 0): 0xFF}


def fence_side(col, row):
    if col == 0:
        return 7 if row == 0 else 5 if row == 29 else 6
    if col == 29:
        return 1 if row == 0 else 3 if row == 29 else 2
    return 0 if row == 0 else 4 if row == 29 else None


def build_static_scene(track, catalog):
    """Assemble camera-independent tile geometry and explicit overlay relations."""
    elements, terrain = track["element_plane"], track["terrain_plane"]
    out = []
    covered = set()

    def element_at(x, row):
        return elements[30 * (29 - row) + x]

    def terrain_at(x, row):
        return terrain[30 * row + x]

    def mesh(index):
        return None if index is None else catalog.names[index].rstrip("\0")

    def emit(kind, tile, owner, index, position, yaw=None):
        entry = catalog.rows[index]
        painted = kind in {"road_or_scenery", "overlay"}
        paint = (entry.paint if entry.paint >= 0 else "cycle") if painted else 0
        out.append(Instance(kind, tile, owner, index, position,
                            entry.yaw if yaw is None else yaw, mesh(entry.high),
                            mesh(entry.high if kind == "terrain" else entry.low),
                            paint, bool(entry.flags & 1) if painted else True))

    for row in range(30):
        for col in range(30):
            tile = (col, row)
            side = fence_side(col, row)
            if side is not None:
                emit("boundary", tile, tile, catalog.fence_codes[side],
                     center(col, row), catalog.fence_yaws[side])
            raw = element_at(col, row)
            if raw >= 0xFD:
                continue
            element = 4 if raw >= 0xB6 else raw
            ground = terrain_at(col, row)
            if element and ground in SLOPE_ROADS:
                element, ground = SLOPE_ROADS[ground].get(element, 0), 0
            x, _, z = center(col, row)
            elevation = catalog.hill_height if ground == 6 else 0

            if element:
                footprint = catalog.rows[element].footprint
                if not 0 <= footprint <= 3:
                    raise ValueError(f"invalid footprint for element {element:#x}")
                cells = occupied(footprint)
                for dx, dz in cells:
                    cell = (col + dx, row + dz)
                    if cell in covered or max(cell) > 29:
                        raise ValueError(f"overlapping or out-of-range element at {cell}")
                    if (dx or dz) and element_at(*cell) != CONTINUATIONS[dx, dz]:
                        raise ValueError(f"missing continuation marker at {cell}")
                    covered.add(cell)
                if elevation:
                    ground = 0
                    for dx, dz in cells:
                        sub_tile = col + dx, row + dz
                        sx, _, sz = center(*sub_tile)
                        # game/render.c uses descriptor index 0x3B2 / 22.
                        out.append(Instance("hill_support", sub_tile, tile, None,
                                            (sx, elevation, sz), 0, mesh(43), mesh(43), 0, True))
                elif 0x69 <= element <= 0x6C:
                    for dx, dz in occupied(3):
                        sub_tile = col + dx, row + dz
                        other_ground = terrain_at(*sub_tile)
                        if other_ground:
                            emit("terrain", sub_tile, tile, 215 + other_ground, center(*sub_tile))
                    ground = 0
                position = (x + (512 if footprint & 2 else 0), elevation,
                            z - (512 if footprint & 1 else 0))
                overlay = catalog.rows[element].overlay
                if overlay and catalog.rows[overlay].high is not None:
                    emit("overlay", tile, tile, overlay, position)
                emit("road_or_scenery", tile, tile, element, position)
            if ground:
                emit("terrain", tile, tile, 215 + ground, (x, elevation, z))

    for row in range(30):
        for col in range(30):
            if element_at(col, row) >= 0xFD and (col, row) not in covered:
                raise ValueError(f"orphan continuation marker at {(col, row)}")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", type=Path)
    parser.add_argument("--assets", type=Path, help="directory with the original MCGA oracle inputs")
    parser.add_argument("--out", type=Path, required=True, help="diagnostic JSON path under build/")
    args = parser.parse_args()
    track = parse_track(args.track.read_bytes())
    scene = build_static_scene(track, load_catalog(OracleImage.load(args.assets)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({
        "format": "stunts-static-scene-v1",
        "track": args.track.name,
        "scenery_id": track["element_trailer"],
        "mesh_search_order": ["GAME1.P3S", "GAME2.P3S"],
        "coordinates": "X east, Y up, Z north; 1024 units per tile; 1024 angle units per turn",
        "instances": [asdict(instance) for instance in scene],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{args.track.name}: {len(scene)} static instances")


if __name__ == "__main__":
    main()
