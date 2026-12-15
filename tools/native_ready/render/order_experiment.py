"""Measure original ordering and scoped software models of prospective GPU passes."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from tools.native_ready.render.machine_capture import Capture, archive_chunks, vertices
from tools.native_ready.render.scene_dump import center
from tools.porting.diffharness.oracle import DEFAULT_ASSETS
from tools.porting.format_reference import PRIM_TYPE_MAP, parse_shape3d_chunk
from tools.porting.render_geometry_audit import polygon_checks

MATERIAL_COUNT = 129


def material_table(machine, name):
    pointer, = machine.get(name, "H")
    return machine.get(pointer, f"{MATERIAL_COUNT}H")


def point_inside(points, x, y):
    inside = False
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


def scoped_layer_sample(polygons, framebuffer, palette):
    """Choose shared sample positions by geometry and then read the indexed result."""
    high = polygons[-1]["points"]
    pixels = [palette[p["material"]] for p in polygons]
    sample = None
    original_indices = Counter()
    for y in range(max(0, min(p[1] for p in high)), min(200, 1 + max(p[1] for p in high))):
        for x in range(max(0, min(p[0] for p in high)), min(320, 1 + max(p[0] for p in high))):
            if not all(point_inside(row["points"], x + .5, y + .5) for row in polygons):
                continue
            actual = framebuffer[320*y+x]
            original_indices[actual] += 1
            if sample is None:
                sample = dict(pixel=(x, y), strict_depth_less=pixels[0],
                              ordered_equal_depth=pixels[-1], original=actual)
    if sample is not None:
        sample["shared_centers_by_original_index"] = dict(original_indices)
    return sample


def stock_layers(machine):
    def frame(eye, car):
        machine.set_car(tuple(v * 64 for v in car))
        machine.put("core", "3h", *eye, at=0x120)
        camera, submissions = machine.render(primitives=True)
        return camera, submissions, machine.draw()

    def lookup(submissions, tile, mesh, ordinal):
        submission, = (r for r in submissions if r["tile"] == tile and r["mesh"] == mesh)
        row, = (r for r in submission["primitive_records"] if r["ordinal"] == ordinal)
        return dict(row, tile=tile, mesh=mesh, object_order=submission["order"],
                    object_depth_key=submission.get("object_depth_key"))

    palette = material_table(machine, "material_clrlist_ptr")
    machine.put("renderlevel", "B", 1)
    machine.put("cammd", "B", 1)
    machine.put("core", "B", 1, at=0x3F5)
    camera, submissions, field = frame((7680, 620, 13000), (7680, 530, 13970))
    tile = (7, 16)
    raised = [lookup(submissions, tile, mesh, i) for mesh, i in
              (("high", 0), ("road", 0), ("road", 1))]
    raised_sample = scoped_layer_sample(raised, field, palette)
    if raised_sample is None:
        raise AssertionError("raised-road witness lost its shared indexed sample")
    raised_result = dict(camera=camera, primitives=raised, sample=raised_sample,
                         tile_submissions=[r for r in submissions if r["tile"] == tile])

    pipe_results = []
    for row, name in ((11, "pipe"), (12, "hpip"), (13, "pipe")):
        x, _, z = center(22, row)
        camera, submissions, field = frame((x, 100, z - 850), (x, 100, z + 280))
        faces = [lookup(submissions, (22, row), name, i) for i in (4, 5)]
        sample = scoped_layer_sample(faces, field, palette)
        if sample is None:
            raise AssertionError(f"pipe witness {(22, row)} lost its shared indexed sample")
        pipe_results.append(dict(camera=camera, primitives=faces, sample=sample))
    return dict(raised=raised_result, pipes=pipe_results)


def draw_face(machine, operation, color, points):
    machine.uc.mem_write(0xA0000, bytes(65536))
    flat = tuple(v for point in points for v in point)
    if operation == "drawpolyp":
        machine.put(0xDF50, f"{len(flat)}h", *flat)
        args = (color, len(points), 0xDF50)
    else:
        args = (color, len(points), *flat)
    machine.call(operation, args)
    return machine.read_far((0, 0xA000), 320*200)


def concave_near(machine):
    chunk = archive_chunks(machine.assets / "GAME1.P3S")["sofl"]
    descriptor, position = 0xDF40, (-370, -6, 810)
    machine.shape(descriptor, "sofl", chunk)
    primitives = machine.submit_shape(descriptor, position, flags=2)
    row, = (r for r in primitives if r["ordinal"] == 13)
    machine.install_sprite()
    mask = draw_face(machine, "drawpolyp", 19, row["points"])
    source = parse_shape3d_chunk(chunk)["primitive_records"][13]["vertex_indices"]
    source_z = [vertices(chunk, i, 1)[0][2] + position[2] for i in source]
    contour = row["points"]
    triangles = [[contour[0], contour[i], contour[i + 1]] for i in range(1, len(contour) - 1)]
    counts = Counter()
    for i, index in enumerate(mask):
        x, y = i % 320 + .5, i // 320 + .5
        covered = index != 0
        simple = point_inside(contour, x, y)
        fan = any(point_inside(triangle, x, y) for triangle in triangles)
        counts["original_coverage"] += covered
        counts["simple_even_odd_difference"] += covered != simple
        counts["triangle_fan_difference"] += covered != fan
        counts["fan_outside_simple"] += fan and not simple
    return dict(shape="GAME1.P3S:sofl", position=position, source_z=source_z,
                primitive=row, coverage=dict(counts))


def continuation_sweep(machine):
    vertices_ = [(-50, -40, 0), (-50, 40, 0), (50, 40, 0), (50, -40, 0)]
    selected = 1 << (31 - 11)
    result = []
    for parent, middle, last in ((True, True, True), (False, True, True),
                                  (True, False, True), (True, False, False)):
        masks = [selected if accepted else selected >> 1 for accepted in (parent, middle, last)]
        data = (bytes((4, 4, 1, 0)) + b"".join(struct.pack("<3h", *v) for v in vertices_)
                + struct.pack("<4I", *masks, selected) + struct.pack("<4I", 0, 0, 0, 0)
                + b"".join(bytes((3, flag, 19, 0, 1, 2)) for flag in (1, 3, 3, 1)) + bytes(3))
        machine.shape(0xDF40, "continuation-fixture", data)
        rows = machine.submit_shape(0xDF40, (0, 0, 500), radius=1)
        result.append(dict(primary_masks=masks + [selected], visited=rows,
                           emitted=[r["ordinal"] for r in rows if "queue_index" in r]))
    return result


def stipple_overlap(machine):
    """Compare a cutout mask over an opaque quad at one fixed lattice window."""
    points = [(-80, -80, 0), (-80, 80, 0), (80, 80, 0), (80, -80, 0)]
    opaque, stipple = 101, 22
    chunk = (bytes((4, 2, 1, 0)) + b"".join(struct.pack("<3h", *p) for p in points) + bytes([255])*16
             + bytes((4, 1, opaque, 0, 1, 2, 3, 4, 3, stipple, 0, 1, 2, 3)) + bytes(3))
    machine.shape(0xDF40, "pattern-fixture", chunk)
    rows = machine.submit_shape(0xDF40, (0, 0, 500), flags=2)
    frame = machine.draw()
    phase = material_table(machine, "material_pattern2_table_ptr")[stipple]
    palette = material_table(machine, "material_clrlist_ptr")
    cover = 0
    mismatches = 0
    for y in range(96, 104):
        for x in range(152, 168):
            bit = 7 - (x % 8) + (8 if y % 2 == 0 else 0)
            written = bool(phase & (1 << bit))
            mismatches += frame[320*y+x] != palette[stipple if written else opaque]
            cover += written
    return dict(primitives=rows, patch=(152, 96, 168, 104), pattern_word=phase,
                foreground=palette[stipple], background=palette[opaque], written=cover,
                transparent=128-cover, cutout_mismatches=mismatches)


def area2(points):
    return sum(ax*by-bx*ay for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]))


def wheel_faces(machine, points):
    def quad():
        color, count, *xy = machine.get(machine.reg("sp"), "10h", 4)
        if count != 4:
            raise ValueError("unexpected tire quad arity")
        faces.append(("preRender_wheel_helper4", color, list(zip(xy[::2], xy[1::2]))))

    def polygon():
        color, count, ptr = machine.get(machine.reg("sp"), "hhH", 4)
        contour = list(struct.iter_unpack("<2h", machine.machine.read_ds(ptr, count*4)))
        faces.append(("drawpolyp", color, contour))

    faces = []
    machine.install_sprite()
    hooks = [machine.watch("preRender_wheel_helper4", quad), machine.watch("drawpolyp", polygon)]
    machine.put(0xDF30, "8h", *(v for point in points for v in point))
    machine.uc.mem_write(0xA0000, bytes(65536))
    try:
        machine.call("solidtire", (0xDF30, 0x2500, 38, 39, 40))
    finally:
        for hook in hooks:
            machine.uc.hook_del(hook)
    full = machine.read_far((0, 0xA000), 320*200)
    all_faces, area_only = bytearray(len(full)), bytearray(len(full))
    zero_area = []
    for i, (operation, color, contour) in enumerate(faces):
        frame = draw_face(machine, operation, color, contour)
        ink = [(pixel, value) for pixel, value in enumerate(frame) if value]
        collapsed = area2(contour) == 0
        if collapsed:
            zero_area.append(dict(ordinal=i, emission_order=i, coverage=len(ink)))
        for pixel, value in ink:
            all_faces[pixel] = value
            if not collapsed:
                area_only[pixel] = value
    if all_faces != full or len(faces) != 19:
        raise AssertionError("observed wheel face stream failed indexed recomposition")
    return dict(zero_area=zero_area,
                area_only_pixel_difference=sum(a != b for a, b in zip(full, area_only)),
                recomposition_equal=True)


def wheels(machine):
    results = []
    for archive, name in (("STANSX.P3S", "car0"), ("STAUDI.P3S", "car0"),
                          ("STCOUN.P3S", "car0"), ("STFGTO.P3S", "car0"),
                          ("STLM02.P3S", "car0"), ("GAME2.P3S", "truk")):
        machine.shape(0xDF40, name, archive_chunks(machine.assets / archive)[name])
        fixture = machine.parity.MENU_FIXTURE
        rows = machine.submit_shape(0xDF40, fixture["pos"], radius=fixture["unk"],
                                    projection=fixture["projection"], clip=fixture["clip"],
                                    camera=fixture["camera"], rotation=fixture["rotation"])
        wheel = next(r for r in rows if r.get("queue_type") == 3)
        results.append(dict(asset=f"{archive}:{name}", parent_primitive=wheel,
                            **wheel_faces(machine, wheel["points"])))
    return results


def classification(machine):
    modes = material_table(machine, "material_pattern_table_pointer")
    archives = sorted(machine.assets.glob("ST*.P3S"))
    archives.extend(machine.assets / name for name in ("GAME1.P3S", "GAME2.P3S"))
    result = []
    for archive in archives:
        for name, chunk in archive_chunks(archive).items():
            shape = parse_shape3d_chunk(chunk)
            xyz = vertices(chunk, 0, shape["vertices"])
            for i, record in enumerate(shape["primitive_records"]):
                typ = PRIM_TYPE_MAP[record["type"]]
                geometry = (polygon_checks(record["vertex_indices"], xyz, "") if typ == 0 else None)
                raster_only = geometry is None or not geometry["weakly_convex"]
                layer = (record["flags"] & 2 != 0 or name == "pip2"
                         or (name, i) in {("high", 0), ("road", 0), ("pipe", 4), ("hpip", 4)})
                for paint, mat in enumerate(record["materials"]):
                    mode = modes[mat] if typ == 0 else None
                    category = ("reference_raster_only" if raster_only else "stipple_cutout" if mode
                                else "explicit_layer" if layer else "stable_depth")
                    result.append(dict(mesh=f"{archive.name}:{name}", ordinal=i, paint=paint,
                                       material=mat, pattern_mode=mode, explicit_layer=layer,
                                       reference_raster_only=raster_only, category=category))
    return result


def experiment(assets=DEFAULT_ASSETS):
    machine = Capture(assets)
    machine.compile_track((assets / "DEFAULT.TRK").read_bytes())
    machine.load_race_shapes()
    layers = stock_layers(machine)
    # A fresh routine fixture supplies its own resource segments and queue.
    machine = Capture(assets)
    return dict(layers=layers, concave=concave_near(machine),
                continuation=continuation_sweep(machine), stipple=stipple_overlap(machine), wheels=wheels(machine),
                classifications=classification(machine))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = experiment(args.assets)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(dict(classes=Counter(row["category"] for row in result["classifications"]),
               zero_area=sum(len(row["zero_area"]) for row in result["wheels"]),
               concave=result["concave"]["coverage"]))


if __name__ == "__main__":
    main()
