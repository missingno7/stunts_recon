"""Hand-authored byte fixtures for portable Stunts resources."""

from pathlib import Path
import struct
import unittest

from tools.native_ready.formats.archive import decode_archive, encode_archive
from tools.native_ready.formats.audio import decode_audio_bank, decode_events, decode_mt32_plb
from tools.native_ready.formats.binary import FormatError
from tools.native_ready.formats.compression import decompress
from tools.native_ready.formats.graphics import decode_font, decode_shape2d, decode_shape3d
from tools.native_ready.formats.records import (
    Replay, decode_car, decode_highscores, decode_replay, decode_track,
    encode_highscores, encode_replay, encode_track, validate_terrain,
)


def directory(*entries):
    """Fixture writer with manually specified FourCCs and contiguous payloads."""
    offsets = []
    pos = 0
    for _, data in entries:
        offsets.append(pos)
        pos += len(data)
    return (struct.pack("<IH", 6 + 8 * len(entries) + pos, len(entries))
            + b"".join(name for name, _ in entries)
            + struct.pack(f"<{len(entries)}I", *offsets)
            + b"".join(data for _, data in entries))


def sprite(w, h, attributes, payload):
    return struct.pack("<HHhhhh", w, h, -1, 2, -3, 4) + bytes(attributes) + payload


def pvs_modes_fixture():
    return directory(
        (b"one ", sprite(2, 3, (0, 0, 0x10, 0), b"135246")),
        (b"two ", sprite(2, 3, (0, 0, 0x20, 0), b"153264")),
        (b"thre", sprite(2, 3, (0, 0, 0x30, 0), b"152634")),
        (b"stop", sprite(1, 1, (0, 0, 0x40, 0), b"z")),
        (b"late", sprite(2, 2, (0, 0, 0x10, 0), b"1324")),
    )


class FormatsTests(unittest.TestCase):
    def test_archive_reverse_order_and_aliases(self):
        data = (struct.pack("<IH", 37, 3) + b"tailheadcopy"
                + struct.pack("<3I", 4, 1, 1) + b"!abc123")
        archive = decode_archive(data)
        self.assertEqual(archive.prefix, b"!")
        self.assertEqual([entry.data for entry in archive.entries], [b"123", b"abc", b"abc"])
        self.assertEqual(encode_archive(archive), data)
        with self.assertRaises(FormatError):
            decode_archive(data[:-1])
        self.assertEqual(encode_archive(decode_archive(data[:-1], exact_size=False),
                                        preserve_declared_size=True), data[:-1])

    def test_rle_counts_and_sequence(self):
        stream = bytes.fromhex("01 08 00 00 0A 00 00 00 84 F0 F1 F2 F3"
                               " 41 F0 02 42 F2 02 00 43 F3 44")
        expanded, details = decompress(stream)
        self.assertEqual(expanded, b"ABBCCDDD")
        self.assertEqual(details[0].trailing_bits, 0)
        sequence = bytes.fromhex("01 06 00 00 05 00 00 00 02 F0 FF FF 51 52 FF 03")
        self.assertEqual(decompress(sequence)[0], b"QRQRQR")
        one = bytes.fromhex("01 01 01 00 04 00 00 00 02 FE FF FF 41 FF 01")
        self.assertEqual(decompress(one)[0], b"A" * 257)
        # One encoded byte remains after the output is full.
        overflow = bytes.fromhex("01 01 00 00 02 00 00 00 81 FF 41 42")
        with self.assertRaises(FormatError):
            decompress(overflow)
        with self.assertRaises(FormatError):
            decompress(sequence[:-1])

    def test_vle_and_multiple_passes(self):
        stream = bytes.fromhex("02 04 00 00 81 01 03 00 00")
        self.assertEqual(decompress(stream)[0], bytes((3, 6, 9, 12)))
        long_code = bytes.fromhex("02 02 00 00 09 01 00 00 00 00 00 00 00 01 41 42 80 00")
        self.assertEqual(decompress(long_code)[0], b"BA")
        inner = bytes.fromhex("01 01 00 00 01 00 00 00 81 FF 50")
        outer = bytes((0x82, 1, 0, 0, 1, len(inner), 0, 0, len(inner), 0, 0, 0, 0x81, 0xFE))
        self.assertEqual(decompress(outer + inner)[0], b"P")
        with self.assertRaises(FormatError):
            decompress(bytes.fromhex("02 01 00 00 01 03 01 02 03 00 00"))

    def test_shape2d_modes_and_early_stop(self):
        data = pvs_modes_fixture()
        result = decode_shape2d(decode_archive(data), "PVS")
        self.assertEqual([p.pixels for p in result.sprites], [b"123456"] * 3 + [b"z", b"1324"])
        self.assertEqual(result.stopped_at, 3)
        self.assertEqual(result.sprites[0].serialized_header.hotspot, (-1, 2))

    def test_planar_palette_state_and_palette(self):
        mapping = bytes(range(20, 36))
        data = directory(
            (b"!MGA", sprite(0, 0, (0, 0, 0, 0), mapping)),
            (b"spri", sprite(1, 1, (1, 0x22, 0, 0), bytes((0xA0, 0xC0)) + b"tail")),
        )
        art = decode_shape2d(decode_archive(data), "ESH")
        self.assertEqual(art.palette_map, mapping)
        item = art.sprites[0]
        self.assertEqual((item.width, item.pixels, item.tail), (8, bytes((23, 22, 23, 22, 22, 22, 22, 22)), b"tail"))
        palette = directory((b"!pal", sprite(0, 0, (0, 0, 0, 0), bytes((1, 2, 3)) * 256)))
        self.assertEqual(decode_shape2d(decode_archive(palette), "PVS").palette, ((1, 2, 3),) * 256)

    def test_pes_selected_plane(self):
        data = directory((b"plan", sprite(2, 2, (1, 2, 0x20, 0),
                                         bytes.fromhex("80 40 20 10 80 20 40 10"))))
        art = decode_shape2d(decode_archive(data), "PES")
        expected = bytearray(32)
        for offset in (0, 9, 18, 27):
            expected[offset] = 3
        self.assertEqual(art.sprites[0].pixels, expected)

    def test_mesh_cull_and_opaque_tail(self):
        obj = (b"\x03\x01\x02\xa5" + struct.pack("<9h", -1, 0, 1, 4, 5, 6, 7, 8, 9)
               + struct.pack("<2I", 0xFE123456, 0x01234567) + bytes((3, 3, 6, 8, 2, 0, 1))
               + b"\0\0\xA5")
        mesh = decode_shape3d(obj)
        self.assertEqual(mesh.vertices[0], (-1, 0, 1))
        self.assertEqual((mesh.front_cull, mesh.back_cull), ((0xFE123456,), (0x01234567,)))
        self.assertEqual(mesh.primitives[0].indices, bytes((2, 0, 1)))
        self.assertEqual(mesh.tail, b"\0\0\xA5")
        with self.assertRaises(FormatError):
            decode_shape3d(obj[:-4] + b"\x03")

    def test_font_fixed_stride(self):
        font = bytearray(0x216)
        font[0x0C] = 2
        struct.pack_into("<2H", font, 0x0E, 1, 7)
        struct.pack_into("<H", font, 0x16 + 2 * 65, 0x216)
        glyph = decode_font(bytes(font) + b"\x80\x01").glyphs[0]
        self.assertEqual((glyph.code, glyph.width, glyph.row_bytes, glyph.bitmap), (65, 7, 2, b"\x80\x01"))
        with self.assertRaises(FormatError):
            decode_font(bytes(font) + b"\x80")

    def test_track_replay_and_scores_preserve_raw_fields(self):
        track_data = (bytes(870) + b"\xFC" + bytes(29) + b"\x03"
                      + bytes(900) + b"\xA5")
        track = decode_track(track_data)
        self.assertEqual(track.cell(0, 0), (0xFC, 0))
        self.assertEqual(track.skybox, 3)
        self.assertEqual(validate_terrain(track), 1740)
        self.assertEqual(encode_track(track), track_data)
        replay = Replay(b"TEST", 2, 1, 0, b"NEXT", 3, 0, b"MAP\0KEEP!", 20, track, b"\xC1\x20")
        encoded = encode_replay(replay)
        self.assertEqual(encoded[24:26], b"\x02\0")
        self.assertEqual(decode_replay(encoded), replay)
        with self.assertRaises(FormatError):
            decode_replay(encoded[:-1])
        row = b"A" * 16 + b"\xA5" + bytes(24) + b"\x01" + bytes(8) + b"\xFF\xFF"
        scores = decode_highscores(row * 7)
        self.assertTrue(scores[0].empty)
        self.assertEqual(scores[0].opaque_byte, 0xA5)
        self.assertEqual(encode_highscores(scores), row * 7)

    def test_car_widths_and_legacy_pointer(self):
        data = bytearray(776)
        data[0] = 5
        struct.pack_into("<Hh", data, 2, 0xF123, -300)
        struct.pack_into("<3h", data, 0xD2, -256, 200, -1)
        struct.pack_into("<2h", data, 0x128, 12, -1)
        data[-4:] = b"\xEF\xBE\x00\x90"
        car = decode_car(bytes(data))
        self.assertEqual((car.num_gears, car.mass, car.braking_eff), (5, 0xF123, -300))
        self.assertEqual(car.wheel_coords[0], (-256, 200, -1))
        self.assertEqual(car.speed_center, (12, -1))
        self.assertEqual(car.pointer_slot, data[-4:])

    def test_audio_event_and_patch_spans(self):
        payload = b"\x81\x01\xE6\x2APART\0\xDA"
        events = decode_events(payload)
        self.assertEqual([(e.delta, e.command, e.length) for e in events], [(129, 0xE6, 8), (0, 0xDA, 2)])
        self.assertEqual(events[0].payload, b"PART")
        header = b"\0\0\x01INST\x01PART\x01"
        song = directory((b"HDR1", struct.pack("<I", len(header) + 4) + header),
                         (b"PART", struct.pack("<I", len(payload) + 4) + payload))
        bank = decode_audio_bank(directory((b"TEST", song)), "KMS")
        self.assertEqual(bank.songs[0].header.tracks, ((b"PART", 1),))
        self.assertEqual(bank.songs[0].events[b"PART"], events)
        plb = b"\x02" + bytes(8) + b"\x02" + bytes(7) + bytes(246) + b"tail"
        patches = decode_mt32_plb(plb)
        self.assertIsNone(patches.patches[0].timbre)
        self.assertEqual(len(patches.patches[1].timbre), 246)
        self.assertEqual(patches.tail, b"tail")
        with self.assertRaises(FormatError):
            decode_mt32_plb(plb[:-5])

    def test_synthetic_machine_variants(self):
        assets = Path(__file__).resolve().parents[1] / "assets"
        if not (assets / "MCGA.HDR").is_file():
            self.skipTest("locked executable assets are absent")
        from tools.native_ready.formats.machine import (
            compare_palette_apply, compare_pass, compare_unflip, oracle_runner,
        )

        try:
            runner = oracle_runner(assets)
        except (ImportError, FileNotFoundError) as exc:
            self.skipTest(f"locked machine dependency unavailable: {exc}")
        rle_one = bytes.fromhex("01 01 01 00 04 00 00 00 02 FE FF FF 41 FF 01")
        compare_pass(runner, rle_one, b"A" * 257)
        vle_short_add = bytes.fromhex("02 04 00 00 81 01 03 00 00")
        compare_pass(runner, vle_short_add, bytes((3, 6, 9, 12)))
        vle_long_add = bytes.fromhex("02 02 00 00 89 01 00 00 00 00 00 00 00 01 03 09 80 00 00 00")
        compare_pass(runner, vle_long_add, b"\x09\x0C")
        compare_unflip(runner, pvs_modes_fixture(), "PVS")
        mapping = bytes(range(20, 36))
        raw = directory((b"test", sprite(3, 1, (0, 0, 0, 0), bytes((0, 9, 15)))))
        expected = directory((b"test", sprite(3, 1, (0, 0, 0, 0), bytes((20, 29, 35)))))
        compare_palette_apply(runner, raw, mapping, expected)


    def test_synthetic_additive_stack_overlap(self):
        assets = Path(__file__).resolve().parents[1] / "assets"
        if not (assets / "MCGA.HDR").is_file():
            self.skipTest("locked executable assets are absent")
        from tools.native_ready.formats.machine import compare_pass, oracle_runner

        try:
            runner = oracle_runner(assets)
        except (ImportError, FileNotFoundError) as exc:
            self.skipTest(f"locked machine dependency unavailable: {exc}")
        from tools.porting.diffharness.model import HarnessError

        stream = bytes.fromhex("02 04 00 00 81 02 03 FC 60 00")
        expected = bytes((3, 255, 251, 254))
        self.assertEqual(decompress(stream)[0], expected)
        with self.assertRaises(HarnessError):
            compare_pass(runner, stream, expected)
