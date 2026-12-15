"""Compare the TRK route model and coordinate probes against locked DOS routines."""
from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import Counter
from pathlib import Path

from .catalog import ROOT
from .model import PLANE, Track, TrackError, catalog, compile_route

sys.path.insert(0, str(ROOT / "build/python"))

from tools.porting.diffharness import MemoryRegion, MemoryWrite, RealModeRunner, RoutineCase
from tools.porting.diffharness.oracle import DGROUP_PARAGRAPH, OracleImage, dgroup_segment
from tools.porting.format_reference import decompress, parse_archive

DS = dgroup_segment()
MAP = 0x5000
COLLISION = 0x6000
ROWS = range(30)

# Independent buffers for each object initialized by frontend.c:main. The two
# input planes remain contiguous as in the actual game allocation.
ROUTE_BUFFERS = {
    "g_td01_track_filecpy": 2 * PLANE, "trackdata_penalty_related": 2 * PLANE,
    "g_td08d": 96, "trkptrpath": 384, "trksign": 288, "td6_ptr_b": 128, "trackdat7": 128,
    "road_trk": PLANE, "td_18_ref": PLANE, "td19hdl": PLANE,
    "g_column_of_trkdata21_pth": PLANE, "tdfrompathrow22": PLANE, "trkd23adr": 48,
}


def words(*values):
    return struct.pack(f"<{len(values)}H", *(v & 65535 for v in values))


def vectors(positions):
    return b"".join(struct.pack("<3h", *p) for p in positions)


def asset_chunks(path):
    data = path.read_bytes()
    if data[:4] != len(data).to_bytes(4, "little"):
        data, _ = decompress(data)
    return {entry["name"]: data[entry["start"]:entry["end"]]
            for entry in parse_archive(data)["entries"]}


def resource_summary(root):
    game = root / "GAME.PRE"
    if game.is_file():
        chunks = asset_chunks(game)
        print("GAME plane/wall byte extents:", len(chunks["plan"]), len(chunks["wall"]), flush=True)
    profiles = Counter()
    for path in sorted(root.glob("CAR*.RES")):
        simd = asset_chunks(path)["simd"]
        profiles[struct.unpack_from("<6h", simd, 0xB4)] += 1
    if profiles:
        print("SIMD grip profiles:", dict(profiles), flush=True)
    opponent_sizes = Counter()
    for path in sorted(root.glob("OPP*.PRE")):
        chunks = asset_chunks(path)
        opponent_sizes[(len(chunks["path"]), len(chunks["sped"]))] += 1
    if opponent_sizes:
        print("Opponent path/speed byte extents:", dict(opponent_sizes), flush=True)


class Machine:
    def __init__(self, assets):
        self.oracle = OracleImage.load(assets)
        self.runner = RealModeRunner(self.oracle, instruction_budget=2_000_000)
        self.symbols = json.loads((ROOT / "layout/data-symbols.json").read_text())["symbols"]

    def address(self, name):
        return self.symbols["_" + name]["load_address"] - DGROUP_PARAGRAPH * 16

    def write(self, name, data):
        return MemoryWrite(DS, self.address(name), data)

    def region(self, name, size=2):
        return MemoryRegion(name, DS, self.address(name), size)

    def input_cells(self, track):
        yield MemoryWrite(MAP, 0, track.to_bytes())
        yield self.write("td14tb", words(0, MAP))
        yield self.write("td15p_9", words(PLANE, MAP))
        for name, sequence in (
            ("lnoffsets", (30 * (29 - i) for i in ROWS)),
            ("gterrtrk", (30 * i for i in ROWS)),
            ("xcols", (1024 * i for i in ROWS)),
            ("trackctrpos2", (1024 * i + 512 for i in ROWS)),
            ("r_zp", (1024 * (29 - i) for i in ROWS)),
            ("row_ctr_zs", (1024 * (29 - i) + 512 for i in ROWS)),
            ("postable", (1024 * i for i in ROWS)),
            ("z_ctr_pos", (1024 * i + 512 for i in ROWS)),
        ):
            yield self.write(name, words(*sequence))

    def route(self, track):
        memory = list(self.input_cells(track))
        compare = [self.region("g_trackpiecescounter"), self.region("st_hdg"),
                   self.region("g_road_piece_id", 1), self.region("trk_sample_count", 1),
                   MemoryRegion("element", MAP, 0, PLANE)]
        offset = 2 * PLANE
        for name, size in ROUTE_BUFFERS.items():
            memory.append(self.write(name, words(offset, MAP)))
            compare.append(MemoryRegion(name, MAP, offset, size))
            offset += size

        # Give the original allocator a free interval between its existing
        # low and high descriptor sentinels. Both allocation calls execute
        # normally. No routine body or asset bytes are modified.
        image = self.oracle.load_image
        low = struct.unpack_from("<H", image, self.symbols["_resptr1"]["load_address"])[0]
        high = struct.unpack_from("<H", image, self.symbols["_resendptr1"]["load_address"])[0]
        memory.extend([MemoryWrite(DS, low + 14, words(0x5400)),
                       MemoryWrite(DS, high + 14, words(0x5800))])
        return self.runner.call(RoutineCase("TRK route", "compiletrack",
                                            memory=memory, compare=compare))

    def assert_route(self, track):
        result = self.route(track)
        try:
            expected = compile_route(track)
        except TrackError as e:
            if e.code is None or result.registers["ax"] & 255 != e.code:
                raise
            return None
        if result.registers["ax"] & 255:
            raise AssertionError(f"machine compiletrack returned {result.registers['ax'] & 255}")
        nodes, signs, samples = expected.nodes, expected.signs, expected.samples
        sign_map = bytearray([255] * PLANE)
        for index, sign in enumerate(signs):
            x, row = sign.cell
            sign_map[30 * (29 - row) + x] = index
        comparison = {
            "g_trackpiecescounter": words(len(nodes)), "st_hdg": words(expected.start_heading),
            "g_road_piece_id": bytes([len(signs)]), "trk_sample_count": bytes([len(samples)]),
            "element": bytes(4 if 0xB6 <= code < 0xFD and i != PLANE - 1 else code
                             for i, code in enumerate(track.element_plane)),
            "g_td01_track_filecpy": words(*(n.following if n.following is not None else -1 for n in nodes),
                                       *([-1] * (PLANE - len(nodes)))),
            "trackdata_penalty_related": words(*(n.secondary if n.secondary is not None else -1 for n in nodes),
                                              *([-1] * (PLANE - len(nodes)))),
            "road_trk": bytes(n.code for n in nodes),
            "td_18_ref": bytes(n.block + 16 * n.reversed for n in nodes),
            "g_column_of_trkdata21_pth": bytes(n.cell[0] for n in nodes),
            "tdfrompathrow22": bytes(n.cell[1] for n in nodes),
            "td19hdl": bytes(sign_map),
            "g_td08d": words(*(s.yaw for s in signs)),
            "trkd23adr": bytes(s.kind for s in signs),
            "trksign": vectors(s.position for s in signs),
            "trackdat7": words(*(s.terrain_height for s in samples)),
            "td6_ptr_b": bytes(2 * len(samples)),
            "trkptrpath": vectors(s.position for s in samples),
        }
        for name, wanted in comparison.items():
            got = result.memory[name][:len(wanted)]
            if wanted != got:
                at = next(i for i, (a, b) in enumerate(zip(wanted, got)) if a != b)
                raise AssertionError(f"{name}[{at}]: model={wanted[at]:#04x} machine={got[at]:#04x}")
        return expected

    def terrain_pad_probe(self):
        maps = bytearray(2 * PLANE)
        for x, row, code in ((10, 10, 1), (10, 9, 6), (11, 9, 7),
                             (11, 10, 4), (11, 11, 9), (10, 11, 8)):
            maps[30 * (29 - row) + x] = code
        outputs = []
        for terrain in (0, 19, 20):
            maps[PLANE:2 * PLANE - 1] = bytes([terrain]) * (PLANE - 1)
            result = self.route(Track.from_bytes(maps))
            outputs.append(result.registers["ax"] & 255)
        maps[PLANE:2 * PLANE - 1] = bytes(PLANE - 1)
        maps[2 * PLANE - 2] = 19
        outputs.append(self.route(Track.from_bytes(maps)).registers["ax"] & 255)
        if outputs != [0, 11, 11, 0]:
            raise AssertionError(f"terrain padding controls returned {outputs}")
        return outputs

    def contact_probe(self):
        # The four asymmetric marks occupy the addressed cells and the cells
        # that a wrong row pairing would select. Track topology is immaterial.
        maps = bytearray(2 * PLANE)
        maps[4 * 30 + 7] = 4
        maps[25 * 30 + 7] = 14
        maps[PLANE + 25 * 30 + 7] = 6
        maps[PLANE + 4 * 30 + 7] = 1
        pos = (7 * 1024 + 512, 460, 4 * 1024 + 512)
        memory = list(self.input_cells(Track.from_bytes(maps)))
        memory.extend((self.write("g_planlist", words(0, COLLISION)),
                       MemoryWrite(DS, 0xD000, vectors((pos, pos)))))
        state = ("pl_i", "hgthgt", "x_course_part", "road_elem_ctrz")
        result = self.runner.call(RoutineCase(
            "asymmetric getpinfo map", "getpinfo", args=[0xD000, 0xD006],
            memory=memory, compare=[*(self.region(name) for name in state),
                                    self.region("g_cursurfacekindvalue", 1)]))
        expected = dict(zip(state, (0, 452, pos[0], pos[2])))
        actual = {name: int.from_bytes(result.memory[name], "little") for name in state}
        if actual != expected or result.memory["g_cursurfacekindvalue"] != b"\x01":
            raise AssertionError(f"getpinfo observed {actual}, surface {result.memory['g_cursurfacekindvalue'].hex()}")
        return actual

    def auxiliary_probe(self):
        maps = bytearray(2 * PLANE)
        maps[19 * 30 + 7] = 0x55  # Horizontal corkscrew, yaw zero, extends toward editor row 11.
        maps[18 * 30 + 7] = 0xFE
        track = Track.from_bytes(maps)
        positions = []
        for row in (10, 11):
            result = self.runner.call(RoutineCase(
                "corkscrew auxiliary points", "getwpinfo", args=[7, row, 0xD000],
                memory=list(self.input_cells(track)), compare=[MemoryRegion("points", DS, 0xD000, 12)]))
            if result.registers["ax"] != 2:
                raise AssertionError(f"getwpinfo returned {result.registers['ax']} points")
            positions.append(list(struct.iter_unpack("<3h", result.memory["points"])))
        expected = [[(7620, 0, 18944), (7740, 0, 19968)],
                    [(7620, 0, 16896), (7740, 0, 17920)]]
        if positions != expected:
            raise AssertionError(f"getwpinfo parent and child points differ from {expected}: {positions}")
        # Legal footprint at the last row. Its auxiliary read lands on the
        # low word of the adjacent chhtsample far pointer in the DOS image.
        maps = bytearray(2 * PLANE)
        maps[30 + 7] = 0x55
        maps[7] = 0xFE
        boundary = list(self.input_cells(Track.from_bytes(maps)))
        if self.address("r_zp") + 30 * 2 != self.address("chhtsample"):
            raise AssertionError("r_zp[30] no longer reaches chhtsample")
        z_by_seed = []
        for seed in (128, 640):
            result = self.runner.call(RoutineCase(
                "boundary corkscrew auxiliary points", "getwpinfo", args=[7, 29, 0xD000],
                memory=[*boundary, self.write("chhtsample", words(seed, 0x5900))],
                compare=[MemoryRegion("points", DS, 0xD000, 12)]))
            actual = list(struct.iter_unpack("<3h", result.memory["points"]))
            if result.registers["ax"] != 2 or actual != [(7620, 0, seed - 512), (7740, 0, seed + 512)]:
                raise AssertionError(f"getwpinfo boundary probe with chhtsample offset {seed}: {actual}")
            z_by_seed.append([p[2] for p in actual])
        return positions, z_by_seed

    def plane_probe(self, asset):
        plane_data = asset_chunks(asset)["plan"]
        if len(plane_data) != 536 * 34:
            raise AssertionError("unexpected GAME plan extent")
        # Include the cached-index path, its alternate-table path, negative
        # nonintegral projections and a rotated loop surface.
        vectors_to_test = [(0, 0), (12, 12), (13, 12), (14, 14), (186, 0), (341, 341), (535, 535)]
        observations = []
        position = (7713, 241, 4553)
        base = (7680, 2, 4608)
        for index, cached in vectors_to_test:
            memory = [MemoryWrite(COLLISION, 0, plane_data), self.write("g_planlist", words(0, COLLISION)),
                      self.write("pl_i", words(cached)),
                      self.write("plncurrptr", words(cached * 34, COLLISION))]
            for name, value in zip(("x_course_part", "hgthgt", "road_elem_ctrz"), base):
                memory.append(self.write(name, words(value)))
            result = self.runner.call(RoutineCase(
                "plane signed distance", "plane_distance", args=[index, *position], memory=memory))
            origin_normal = struct.unpack_from("<6h", plane_data, index * 34 + 4)
            origin, normal = origin_normal[:3], origin_normal[3:]
            delta = [p - b - o for p, b, o in zip(position, base, origin)]
            dot = sum(d * n for d, n in zip(delta, normal))
            expected = delta[1] if index < 4 else abs(dot) // 8192 * (-1 if dot < 0 else 1)
            got = struct.unpack("<h", words(result.registers["ax"]))[0]
            if got != expected:
                raise AssertionError(f"plane {index}: {got} != {expected}")
            observations.append((index, got))
        return observations

    def opponent_spill_probe(self, asset):
        source = asset.read_bytes()
        archive_data = source if source[:4] == len(source).to_bytes(4, "little") else decompress(source)[0]
        archive = parse_archive(archive_data)
        entries = {entry["name"]: entry for entry in archive["entries"]}
        speed = entries["sped"]
        path = entries["path"]
        if (speed["length"], path["length"], path["end"]) != (16, 186, speed["start"]):
            raise AssertionError("unexpected opponent archive layout")
        image = self.oracle.load_image
        low = struct.unpack_from("<H", image, self.symbols["_resptr1"]["load_address"])[0]
        high = struct.unpack_from("<H", image, self.symbols["_resendptr1"]["load_address"])[0]
        # Cache the real decoded archive under the first name openresource asks
        # for. DOS checkmodule performs its normal cache-to-live move.
        paragraphs = (len(archive_data) + 15) // 16
        spot = speed["start"] + 64
        if spot < paragraphs * 16:
            raise AssertionError("spill control must start past the allocation")
        choices = []
        for first, second in ((10, 1), (1, 10)):
            memory = [
                MemoryWrite(DS, low + 14, words(0x5400)), MemoryWrite(DS, high + 14, words(0x5800)),
                self.write("resendptr1", words(high - 18)),
                MemoryWrite(DS, high - 18, b"opp1.res".ljust(12, b"\0") + words(paragraphs, 0x5700, 1)),
                MemoryWrite(0x5700, 0, archive_data),
                MemoryWrite(0x5400, spot, bytes([first, second])),
                self.write("textrespfxchr", b"e"),
                MemoryWrite(DS, self.address("globalgamesettings") + 6, b"\x01"),
            ]
            for name, offset, content in (
                ("g_td01_track_filecpy", 0, words(1, 0, 0)),
                ("trackdata_penalty_related", 8, words(2, -1, -1)),
                ("road_trk", 16, bytes([1, 64, 65])),
                ("td3", 32, b"\xff" * 14),
            ):
                memory.extend((self.write(name, words(offset, MAP)), MemoryWrite(MAP, offset, content)))
            result = self.runner.call(RoutineCase(
                "opponent archive route weights", "opponentcompile", memory=memory,
                compare=[MemoryRegion("td3", MAP, 32, 14), self.region("opponent_spd_tbl", 16)]))
            if result.memory["opponent_spd_tbl"] != archive_data[speed["start"]:speed["end"]]:
                raise AssertionError("machine did not use this archive's speed table")
            chosen = struct.unpack("<7h", result.memory["td3"])
            expected = (0, 1 if first < second else 2, 0, 0, 1, -1, -1)
            if chosen != expected:
                raise AssertionError(f"opponent route: {chosen} != {expected}")
            choices.append(chosen[1])
        return choices


    def alias_probe(self):
        image = self.oracle.load_image
        descriptors = catalog()["elements_and_internal_descriptors"]
        terrain = catalog()["terrain"]
        address = self.symbols["_objtypes"]["load_address"]
        scene2 = self.symbols["_scene2"]["load_address"]
        scene3 = self.symbols["_scene3"]["load_address"]
        shapes = self.address("g_shapes3d")
        if (scene2 - address, scene3 - scene2) != (215 * 14, 19 * 14):
            raise AssertionError("scene descriptor stride or adjacency changed")
        for index in (215, 222, 223, 224, 225):
            row = terrain[index - 215]
            actual = struct.unpack_from("<7H", image, address + index * 14)
            expected = (0, row["yaw"], *(shapes + 22 * s for s in row["shape_slots"]))
            if actual[:4] != expected:
                raise AssertionError(f"visual alias {index} mismatch: {actual[:4]} != {expected}")
        return sorted({215, *(r["overlay_index"] for r in descriptors
                            if (r["overlay_index"] or 0) >= 215)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    args = parser.parse_args()
    machine = Machine(args.assets)
    resource_summary(args.assets)
    print("getpinfo asymmetric world-row probe:", machine.contact_probe(), flush=True)
    print("linked visual aliases:", machine.alias_probe(), flush=True)
    print("terrain 0/19/20 and bottom-right 19 compile results:", machine.terrain_pad_probe(), flush=True)
    print("getwpinfo parent and child points:", machine.auxiliary_probe(), flush=True)
    if (args.assets / "GAME.PRE").is_file():
        print("plane distances:", machine.plane_probe(args.assets / "GAME.PRE"), flush=True)
    if (args.assets / "OPP1.PRE").is_file():
        print("opponent route after swapping memory after sped:",
              machine.opponent_spill_probe(args.assets / "OPP1.PRE"), flush=True)
    tracks = sorted(p for p in args.assets.rglob("*") if p.is_file() and p.suffix.lower() == ".trk")
    if not tracks:
        parser.exit(1, "No .TRK files found\n")
    count = 0
    for path in tracks:
        try:
            route = machine.assert_route(Track.from_bytes(path.read_bytes()))
        except (ValueError, AssertionError, RuntimeError) as error:
            raise type(error)(f"{path.name}: {error}") from error
        if route is not None:
            count += len(route.nodes)
    print(f"{len(tracks)} machine route comparisons passed, {count} route nodes")


if __name__ == "__main__":
    main()
