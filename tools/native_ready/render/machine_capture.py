"""Locked-image fixtures for track compilation, race submissions and primitive tracing."""
from __future__ import annotations

import json
import struct
import sys

from tools.native_ready.render.scene_dump import center, load_catalog, word
from tools.porting.diffharness.oracle import DEFAULT_ASSETS, OracleImage, ROOT, SymbolMap
from tools.porting.format_reference import decompress, parse_archive, parse_shape3d_chunk


def archive_chunks(path):
    raw = path.read_bytes()
    if path.suffix.upper() != ".RES":
        raw, _ = decompress(raw)
    return {entry["name"]: raw[entry["start"]:entry["end"]]
            for entry in parse_archive(raw)["entries"]}


def vertices(chunk, first, count):
    return list(struct.iter_unpack("<3h", chunk[4 + 6 * first:4 + 6 * (first + count)]))


def ds_offsets():
    data = json.loads((ROOT / "layout/data-symbols.json").read_text())
    return {name[1:]: row["load_address"] - data["frame_load_address"]
            for name, row in data["symbols"].items() if name.startswith("_")}


class Capture:
    POOL_SEG = 0x7800
    CLIP = 0xDF00

    def __init__(self, assets=DEFAULT_ASSETS):
        # Reuse the repository's tested routine boundary and VGA fixture.
        sys.path.insert(0, str(ROOT / "build/python"))
        from tests import test_sdl3_shape_pipeline as parity

        self.parity = parity
        self.image = OracleImage.load(assets)
        self.symbols = SymbolMap()
        self.machine = parity.FrozenMachine(self.image, self.symbols)
        self.uc = self.machine.uc
        self.offset = ds_offsets()
        self.assets = assets
        self.catalog = load_catalog(self.image)
        self.heap = 0x50000
        self.alloc = (0, self.POOL_SEG)
        self.traps = [self.watch("resmem", lambda: self.return_far(*self.alloc)),
                      self.watch("purgememory", lambda: self.return_far())]
        self.call("INIT_MATRIX")
        palette = ("material_clrlist_ptr", "material_color_table_pointer",
                   "material_pattern_table_pointer", "material_pattern2_table_ptr")
        self.call("INIT_PALETTE", (*(self.get(name, "H")[0] for name in palette), 0))
        self.put(self.CLIP, "4h", 0, 320, 0, 200)
        self.call("setprojectp", (35, 33, 320, 200))
        self.chunks = {}
        self.models = {}

    def reg(self, name):
        return self.uc.reg_read(self.parity.REGS[name]) & 65535

    def watch(self, site, callback):
        address = (self.machine.load << 4) + (self.symbols.resolve(site).start
                                                if isinstance(site, str) else site)
        return self.uc.hook_add(self.parity.UC_HOOK_CODE, lambda *_: callback(),
                                begin=address, end=address)

    def call(self, name, args=(), budget=3_000_000):
        self.machine.call(name, args, budget)
        return self.reg("ax")

    def stop(self):
        self.machine.state["returned"] = True
        self.uc.emu_stop()

    def near(self, name):
        return self.offset[name] if isinstance(name, str) else name

    def get(self, name, fmt, at=0):
        return struct.unpack("<" + fmt, self.machine.read_ds(self.near(name) + at,
                                                            struct.calcsize("<" + fmt)))

    def put(self, name, fmt, *values, at=0):
        self.machine.write_ds(self.near(name) + at, struct.pack("<" + fmt, *values))

    def read_far(self, pointer, size):
        off, seg = pointer
        return bytes(self.uc.mem_read((seg << 4) + off, size))

    def reserve(self, size, data=b""):
        address = self.heap
        self.heap = (address + size + 15) & ~15
        if self.heap > 0x70000 or len(data) > size:
            raise ValueError("capture fixture heap exhausted")
        if data:
            self.uc.mem_write(address, data)
        return 0, address >> 4

    def pointer(self, name, data=b"", size=None):
        ptr = self.reserve(size if size is not None else len(data), data)
        self.put(name, "HH", *ptr)
        return ptr

    def return_far(self, ax=0, dx=0):
        sp = self.reg("sp")
        ip, cs = struct.unpack("<HH", self.read_far((sp, self.reg("ss")), 4))
        for name, value in (("ax", ax), ("dx", dx), ("ip", ip), ("cs", cs), ("sp", sp + 4)):
            self.uc.reg_write(self.parity.REGS[name], value)

    def compile_track(self, raw):
        for name, entries in {
            "lnoffsets": (30 * (29 - i) for i in range(30)),
            "gterrtrk": (30 * i for i in range(30)),
            "r_zp": (1024 * (29 - i) for i in range(30)),
            "row_ctr_zs": (center(0, i)[2] for i in range(30)),
            "postable": (1024 * i for i in range(30)),
            "z_ctr_pos": (1024 * i + 512 for i in range(30)),
            "xcols": (1024 * i for i in range(30)),
            "trackctrpos2": (center(i, 0)[0] for i in range(30)),
        }.items():
            self.put(name, "30h", *entries)
        self.pointer("td14tb", raw[:901])
        self.pointer("td15p_9", raw[901:1801], 901)
        for name, size in {
            "g_td01_track_filecpy": 1802, "trackdata_penalty_related": 1802, "td3": 1802,
            "td19hdl": 901, "g_column_of_trkdata21_pth": 901, "tdfrompathrow22": 901,
            "road_trk": 901, "td_18_ref": 901, "coursedataappend_address": 0x7AC,
            "g_td08d": 96, "trksign": 288, "trkd23adr": 48,
            "trkptrpath": 384, "td6_ptr_b": 128, "trackdat7": 128,
        }.items():
            self.pointer(name, size=size)
        self.alloc = self.reserve(0x380)
        result = self.call("compiletrack") & 255
        if result:
            raise ValueError(f"original compiletrack returned {result}")
        self.alloc = (0, self.POOL_SEG)
        game = archive_chunks(self.assets / "GAME.PRE")
        self.pointer("g_planlist", game["plan"])
        self.pointer("wallrecrecord", game["wall"])

    def initialize_physics(self):
        self.machine.write_ds(self.near("ophys_7"), self.machine.read_ds(self.near("simdp7"), 776))
        self.pointer("track04_plyraero", size=128)
        self.pointer("trackdata_05_opp_aerotbl", size=128)
        self.put("simdp7", "HH", *self.get("track04_plyraero", "HH"), at=0x304)
        self.put("ophys_7", "HH", *self.get("trackdata_05_opp_aerotbl", "HH"), at=0x304)
        self.pointer("g_tdreplay16buf", size=64)
        self.put("rate_frame", "h", 20)
        # getsimdata materializes these tables from the loaded SIMD coefficient.
        aero_offset = self.get("simdp7", "h", 56)[0]
        aero = tuple(word(aero_offset * i * i >> 9) for i in range(64))
        for name in ("track04_plyraero", "trackdata_05_opp_aerotbl"):
            off, seg = self.get(name, "HH")
            self.uc.mem_write((seg << 4) + off, struct.pack("<64h", *aero))
        self.call("initsim", (-2,))

    def signs(self):
        cells = self.read_far(self.get("td19hdl", "HH"), 900)
        positions = self.read_far(self.get("trksign", "HH"), 288)
        yaws = self.read_far(self.get("g_td08d", "HH"), 96)
        arrows = self.read_far(self.get("trkd23adr", "HH"), 48)
        return [dict(index=index, tile=(slot % 30, 29 - slot // 30),
                     position=struct.unpack_from("<3h", positions, index * 6),
                     yaw=struct.unpack_from("<h", yaws, index * 2)[0], arrow=arrows[index],
                     broken=bool(self.get("core", "B", 0x3FA + index)[0]))
                for slot, index in enumerate(cells) if index != 255]

    def shape(self, descriptor, label, chunk):
        offset, segment = self.reserve(len(chunk), chunk)
        nv, np, paints, reserved = chunk[:4]
        primary = offset + 4 + nv * 6
        secondary = primary + np * 4
        prim = secondary + np * 4
        self.put(descriptor, "4H2B6H", nv, offset + 4, segment, np, paints, reserved,
                 prim, segment, primary, segment, secondary, segment)
        self.chunks[descriptor] = (chunk, parse_shape3d_chunk(chunk))
        self.models[descriptor] = label

    def load_race_shapes(self):
        shared = archive_chunks(self.assets / "GAME2.P3S")
        shared.update(archive_chunks(self.assets / "GAME1.P3S"))
        base = self.near("g_shapes3d")
        for i, label in enumerate(self.catalog.names):
            name = label.strip("\0")
            self.shape(base + i * 22, name, shared[name])
        player = archive_chunks(self.assets / "STCOUN.P3S")
        for i, name in ((124, "car0"), (126, "car1"), (128, "car2"),
                        *((116 + i, f"exp{i}") for i in range(4))):
            self.shape(base + i * 22, f"STCOUN.P3S:{name}", player[name])

        # Populate exactly the source arrays init_3dcars supplies to settires.
        anchors = vertices(player["car1"], 8, 24)
        for i, (origin, source) in enumerate(zip(("pos_pt", "ancv2"), ("pts_set", "secondveccar"))):
            group = anchors[i * 6:i * 6 + 6]
            ox, oz = word(group[0][0] + group[3][0]) >> 1, group[0][2]
            self.put(origin, "3h", ox, 0, oz)
            self.put(source, "18h", *(k for x, y, z in group for k in (ox - x, y, oz - z)))
        for i, source in enumerate(("veccar", "car_dvecs"), 2):
            self.put(source, "18h", *(k for v in anchors[i * 6:i * 6 + 6] for k in v))
        car = archive_chunks(self.assets / "CARCOUN.RES")
        self.machine.write_ds(self.near("simdp7"), car["simd"])
        return anchors

    def set_car(self, position, angles=(0, 0, 0), steering=0, suspension=(0, 0, 0, 0)):
        car = self.near("core") + 0x152
        self.put(car, "6i", *position, *position)
        self.put(car, "3h", *angles, at=24)
        self.put(car, "h", steering, at=32)
        self.put(car, "4h", *suspension, at=84)

    def primitive_hooks(self, current_rows, descriptor):
        def candidate():
            chunk, shape = self.chunks[descriptor()]
            base, segment = self.get(descriptor(), "HH", 10)
            offset, current_segment = self.get(0x6100, "HH")
            if segment != current_segment:
                raise ValueError("original primitive pointer left the resource segment")
            stream_offset = offset - base + shape["primitive_offset"]
            ordinal, primitive = next((i, row) for i, row in enumerate(shape["primitive_records"])
                                      if row["offset"] == stream_offset)
            primary, secondary = (struct.unpack_from("<I", chunk, shape[key] + 4 * ordinal)[0]
                                  for key in ("cull1_offset", "cull2_offset"))
            bp = self.reg("bp")
            direction, winding = self.get(bp - 0x45C, "I")[0], self.get(bp - 0xA, "I")[0]
            current_rows().append(dict(ordinal=ordinal, flags=primitive["flags"],
                                       type=primitive["type"], primary=primary, secondary=secondary,
                                       direction_mask=direction, winding_mask=winding,
                                       source_points=len(primitive["vertex_indices"])))

        def queue():
            row = current_rows()[-1]
            pointer = self.get(0x575A, "HH")
            depth, material, count, kind, _ = struct.unpack("<h4B", self.read_far(pointer, 6))
            points = list(struct.iter_unpack("<2h", self.read_far((pointer[0] + 6, pointer[1]),
                                                                  4 * count)))
            row.update(queue_index=self.get("polygonnumber", "H")[0], depth_key=depth,
                       material=material, queue_type=kind, points=points)

        return [self.watch(0x15233, candidate), self.watch(0x15DF4, queue)]

    def draw(self):
        """Draw the captured ordered world queue on the original indexed raster."""
        self.uc.mem_write(0xA0000, bytes(65536))
        self.call("DRAW_OBJECTS")
        return self.read_far((0, 0xA000), 320 * 200)

    def install_sprite(self):
        """Set up the original 320x200 sprite window for standalone raster calls."""
        routine = self.symbols.resolve("drawpolyp")
        segment, _ = routine.far_at(self.machine.load)
        layout = json.loads((ROOT / "layout/data-symbols.json").read_text())["symbols"]
        offset = layout["_sprite1"]["load_address"] - routine.code_base
        sprite = [0, 0xA000, 0, 0, 0, 0xC000, 0, 320, 0, 200, 320, 0, 320, 0, 320]
        self.uc.mem_write((segment << 4) + offset, struct.pack("<15H", *sprite))
        self.uc.mem_write((segment << 4) + 0xC000,
                          struct.pack("<200H", *(row * 320 for row in range(200))))

    def submit_shape(self, descriptor, position, *, flags=0, radius=1024, paint=0,
                     projection=(35, 33, 320, 200), camera=(0, 0, 0), rotation=(0, 0, 0),
                     clip=(0, 320, 0, 200)):
        self.put(self.CLIP, "4h", *clip)
        self.call("setprojectp", projection)
        self.call("INIT_OBJECTS_BUFFER", (*camera, self.CLIP, 0))
        self.put(0xDF10, "3h2H3hH2B", *position, descriptor, 0, *rotation, radius, flags, paint)
        rows = []
        hooks = self.primitive_hooks(lambda: rows, lambda: descriptor)
        try:
            self.call("ADD_OBJECT_TO_BUFFER", (0xDF10,))
        finally:
            for hook in hooks:
                self.uc.hook_del(hook)
        order = self.link_order()
        for row in rows:
            if "queue_index" in row:
                row["emission_order"] = order[row["queue_index"]]
        return rows

    def link_order(self):
        links = self.get(0x5766, "401h")
        count = self.get("polygonnumber", "H")[0]
        index = 400
        chain = []
        for _ in range(count):
            index = links[index]
            if not 0 <= index < count or index in chain:
                raise ValueError("original polygon chain is invalid")
            chain.append(index)
        return {queue_index: order for order, queue_index in enumerate(chain)}

    def render(self, *, primitives=False, complete=False):
        if primitives and complete:
            raise ValueError("capture the queue before DRAW_OBJECTS resets its link chain")
        submissions, camera = [], {}
        descriptor = None

        def submission():
            nonlocal descriptor
            sp = self.reg("sp")
            ts, = self.get(sp, "H", 4)
            x, y, z, shape, _, a, b, c, size, flags, paint = self.get(ts, "3h2H3hH2B")
            descriptor = shape
            row = dict(order=len(submissions), mesh=self.models.get(shape),
                       position=tuple(word(v + eye) for v, eye in zip((x, y, z), camera["eye"])),
                       angles=(a, b, c), flags=flags, paint=paint, radius=size,
                       caller_ip=self.get(sp, "H")[0], primitive_records=[])
            if row["mesh"] in ("truk", "STCOUN.P3S:car1"):
                pointer = self.get(shape, "HH", 2)
                count = 4 if row["mesh"] == "truk" else 24
                row["anchors"] = list(struct.iter_unpack("<3h", self.read_far(
                    (pointer[0] + 8 * 6, pointer[1]), count * 6)))
            bp = self.reg("bp")
            row["tile"] = (self.get(bp - 0xF6, "b")[0], self.get(bp - 0x102, "b")[0])
            row["tile_lod"] = self.get(bp - 0xFC, "B")[0]
            if row["caller_ip"] == 0xBEF2 - self.symbols.resolve("drawworld").code_base:
                row["object_depth_key"] = self.get(0x9D6A + 2 * self.reg("di"), "h")[0]
            submissions.append(row)

        def eye():
            bp = self.reg("bp")
            camera["eye"] = self.get(bp - 0x58, "3h")
            camera["angles"] = tuple(self.get(bp - delta, "h")[0] for delta in (0x5C, 0xFA, 0xFE))
            camera["view_q14"] = self.get("wkmatx", "9h")

        hooks = [self.watch(0xA509, eye), self.watch("ADD_OBJECT_TO_BUFFER", submission)]
        hooks.append(self.watch(0xA314, lambda: camera.update(
            unclamped_eye=self.get(self.reg("bp") - 0x58, "3h"))))
        hooks.append(self.watch(0xA319, lambda: camera.update(
            plane_id=self.get("pl_i", "h")[0], terrain_height=self.get("hgthgt", "h")[0],
            plane_selected=bool(self.get("test_pln", "B")[0]))))
        hooks.append(self.watch(0xA340, lambda: camera.update(plane_distance=word(self.reg("ax")))))
        hooks.append(self.watch(0xA290, lambda: camera.update(
            forward_xz=self.get(self.reg("sp"), "2h"), intatan_entry_ax=self.reg("ax"))))
        hooks.append(self.watch(0xA295, lambda: camera.update(intatan_result_ax=self.reg("ax"))))
        if not complete:
            hooks.append(self.watch(0xB03C, self.stop))
        if primitives:
            hooks.extend(self.primitive_hooks(lambda: submissions[-1]["primitive_records"],
                                              lambda: descriptor))
        try:
            self.call("drawworld", (0, self.CLIP))
        finally:
            for hook in hooks:
                self.uc.hook_del(hook)
        if primitives:
            order = self.link_order()
            for submission in submissions:
                for row in submission["primitive_records"]:
                    if "queue_index" in row:
                        row["emission_order"] = order[row["queue_index"]]
        return camera, submissions
