"""Dump static placement or assemble one fixed-step world scene from semantic inputs."""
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


def sine_table(image):
    symbols = json.loads((ROOT / "layout/data-symbols.json").read_text())["symbols"]
    return struct.unpack_from("<257h", image.load_image, symbols["_sinetable"]["load_address"])


def sine(table, angle):
    quadrant, index = divmod(angle & 1023, 256)
    value = table[256 - index if quadrant & 1 else index]
    return -value if quadrant & 2 else value


def word(value):
    return ((value + 32768) & 65535) - 32768


def fixedmult(left, right):
    return word((word(left) * word(right) + 8192) >> 14)


def wheel_anchors(vertices, steering, suspension, table, *, front_written=False):
    """Rebuild the four groups of six car-local anchors from the undeformed car1."""
    if len(vertices) != 24 or len(suspension) != 4:
        raise ValueError("car1 needs 24 visual anchors and four suspension values")
    sin = sine(table, steering >> 1)
    cos = sine(table, (steering >> 1) + 256)
    wheels = []
    for wheel, offset in enumerate(suspension):
        group = vertices[wheel * 6:wheel * 6 + 6]
        y_offset = (abs(offset) >> 6) * (-1 if offset < 0 else 1)
        if wheel < 2 and (steering or front_written):
            ox = word(group[0][0] + group[3][0]) >> 1
            oz = group[0][2]
            group = [(word(ox + fixedmult(oz - z, sin) + fixedmult(ox - x, cos)),
                      y, word(oz + fixedmult(ox - x, sin) + fixedmult(oz - z, cos)))
                     for x, y, z in group]
        wheels.append([(x, word(y - y_offset), z) for x, y, z in group])
    return wheels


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
                if overlay and any(i is not None for i in
                                   (catalog.rows[overlay].high, catalog.rows[overlay].low)):
                    emit("overlay", tile, tile, overlay, position)
                emit("road_or_scenery", tile, tile, element, position)
            if ground:
                emit("terrain", tile, tile, 215 + ground, (x, elevation, z))

    for row in range(30):
        for col in range(30):
            if element_at(col, row) >= 0xFD and (col, row) not in covered:
                raise ValueError(f"orphan continuation marker at {(col, row)}")
    return out


def world_tile(position):
    return position[0] >> 10, 29 - (position[2] >> 10)


def build_world_scene(track, catalog, table, step):
    """Resolve one immutable scene from fixed-step state and compiled-track products.

    Optional low-LOD tiles and detail choose variants without changing logical IDs.
    The producer owns case-specific debris generations and its timeline epoch.
    """
    detail = step.get("detail", 0)
    low_tiles = {tuple(tile) for tile in step.get("low_lod_tiles", [])}
    generation = step.get("track_generation", 0)
    paint = (step["frame"] or step.get("clock", 0)) % 16 // 4
    instances = []

    def emit(id_, kind, mesh, position, angles, paint, group, *, parent=None,
             gen=generation, selected=True, **fields):
        instances.append(dict(id=id_, generation=gen, kind=kind, mesh=mesh,
                              transform=dict(position=position, rotation_zxy=angles),
                              paint=paint, parent=parent, draw_group=group,
                              selected=selected and mesh is not None, **fields))

    def tile_id(kind, tile):
        return f"tile:{tile[0]}:{tile[1]}:{kind}"

    for inst in build_static_scene(track, catalog):
        low = inst.owner_tile in low_tiles and inst.kind not in {"terrain", "hill_support"}
        parent = (tile_id("road_or_scenery", inst.owner_tile)
                  if inst.kind in {"overlay", "hill_support"} else None)
        emit(tile_id(inst.kind, inst.tile), inst.kind,
             inst.mesh_low if low else inst.mesh_high, inst.position, (0, 0, inst.yaw),
             paint if inst.paint == "cycle" else inst.paint,
             "tile_immediate" if inst.keep_insertion else "tile_sorted", parent=parent,
             tile=inst.tile, owner_tile=inst.owner_tile, lod="low" if low else "high",
             variants={"high": inst.mesh_high, "low": inst.mesh_low})

    gate = step["gate"]
    if step["input_mode"] == 0:
        col, row = gate["tile"]
        x, _, z = center(col, row)
        yaw, phase = gate["yaw"], gate["phase"]
        def displacement(angle):
            return (fixedmult(sine(table, yaw + 512 + angle), 438)
                    + fixedmult(sine(table, yaw + 256 + angle), 36))

        extent = fixedmult(sine(table, phase + 256), 36) - 36
        lift = fixedmult(sine(table, phase), 36) + 56
        emit("start_gate", "gate", catalog.names[0x98A // 22].strip("\0"),
             (x + displacement(0), gate["height"], z + displacement(256)), (0, 0, yaw),
             min(phase >> 6, 3), "tile_sorted", tile=gate["tile"], phase=phase,
             arm_vertex_indices=(8, 9, 10, 11), arm_x=(extent, extent, -extent, -extent),
             arm_z=lift, lod="fixed")

    signs = {sign["index"]: sign for sign in step.get("signs", [])}
    for index, sign in signs.items():
        if not sign["broken"]:
            descriptor = catalog.rows[212 + sign["arrow"]].high
            emit(f"sign:{index}", "sign", catalog.names[descriptor].strip("\0"),
                 sign["position"], (0, 0, sign["yaw"]), 0, "tile_sorted",
                 tile=sign["tile"], lod="fixed")

    cars = {car["role"]: car for car in step["cars"]}
    for role, car in cars.items():
        position = tuple(word(p >> 6) for p in car["position_q6"])
        if car["crash_phase"] == 2:
            continue
        tile = tuple(car.get("submission_tile", world_tile(position)))
        low = tile in low_tiles or detail > 2
        gen = car["generation"]
        mesh = f"{car['archive']}:{'car2' if low else 'car1'}"
        emit(f"car:{role}", "car", mesh, position, tuple(word(-a) for a in reversed(car["angles_xyz"])),
             car["paint"], "tile_sorted_car", gen=gen, tile=tile, lod="low" if low else "high",
             position_q6=car["position_q6"], braking=car["braking"], crash_phase=car["crash_phase"],
             variants={"high": f"{car['archive']}:car1", "low": f"{car['archive']}:car2"})
        for i, anchors in enumerate(wheel_anchors(car["wheel_vertices"], car["steering"],
                                                car["suspension"], table,
                                                front_written=car.get("front_steering_written", False))):
            emit(f"car:{role}:wheel:{i}", "wheel", f"{car['archive']}:car1",
                 (0, 0, 0), (0, 0, 0), car["paint"], "embedded_wheel", parent=f"car:{role}",
                 gen=gen, transform_space="parent", anchor_vertices=anchors,
                 selected=not low, lod="high")

    for debris in step.get("debris", []):
        origin = debris["origin"]
        shape = debris["shape"]
        descriptor = catalog.rows[234 + shape].high
        if origin < 2:
            role = ("player", "opponent")[origin]
            car = cars[role]
            parent = f"car:{role}"
            parent_generation = car["generation"]
            base = car["position_q6"]
            frag_paint = car["paint"]
            mesh = f"{car['archive']}:exp{descriptor - 116 - 4 * origin}"
        else:
            sign = signs[origin - 2]
            parent = f"sign:{origin - 2}"
            parent_generation = generation
            base = tuple(v * 64 for v in sign["position"])
            frag_paint = 0
            mesh = catalog.names[descriptor].strip("\0")
        position_q6 = tuple(((b + off + 2**31) & (2**32 - 1)) - 2**31
                            for b, off in zip(base, debris["offset_q6"], strict=True))
        emit(f"debris:{debris['slot']}", "debris", mesh, tuple(word(p >> 6) for p in position_q6),
             tuple(word(-a) for a in debris["angles"]), frag_paint, "tile_sorted", parent=parent,
             gen=debris["generation"], parent_generation=parent_generation, position_q6=position_q6,
             lod="fixed")

    return dict(format="stunts-world-scene-v1", frame=step["frame"], tick=step["tick"],
                session_id=step.get("session_id", 0), timeline_epoch=step["timeline_epoch"],
                track_generation=generation,
                transforms="world unless marked parent; original makematrix(z,x,y,0) turn units",
                mesh_search_order=["GAME1.P3S", "GAME2.P3S"], instances=instances)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", type=Path)
    parser.add_argument("--assets", type=Path, help="directory with the original MCGA oracle inputs")
    parser.add_argument("--step", type=Path, help="fixed-step semantic input JSON")
    parser.add_argument("--out", type=Path, required=True, help="diagnostic JSON path under build/")
    args = parser.parse_args()
    track = parse_track(args.track.read_bytes())
    image = OracleImage.load(args.assets)
    catalog = load_catalog(image)
    if args.step:
        data = build_world_scene(track, catalog, sine_table(image), json.loads(args.step.read_text()))
        data["track"] = args.track.name
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"{args.track.name}: {len(data['instances'])} world instances")
        return
    scene = build_static_scene(track, catalog)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({
        "format": "stunts-static-scene-v1",
        "track": args.track.name,
        "scenery_id": track["element_trailer"],
        "mesh_search_order": ["GAME1.P3S", "GAME2.P3S"],
        "coordinates": "X east, Y up, Z north; 1024 units per tile; 1024 angle units per turn",
        "instances": [asdict(instance) for instance in scene],
    }, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{args.track.name}: {len(scene)} static instances")


if __name__ == "__main__":
    main()
