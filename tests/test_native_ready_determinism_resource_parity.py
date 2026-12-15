"""Verify the encoded span, repeat edge cases, and explicit opponent cost tail."""
from __future__ import annotations

from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from tools.native_ready.determinism.harness import ROOT
from tests.test_native_ready_determinism_parity import GCC, compiler_env

PROBE = r"""
#include <stdio.h>
#include <stdlib.h>
#include "resource.c"

static const uint8_t *s_archive;
static size_t s_extent;

int port_memory_extent(const void *p, size_t *remaining)
{
    size_t off = (uintptr_t)p - (uintptr_t)s_archive;
    if (off >= s_extent) return 0;
    *remaining = s_extent - off;
    return 1;
}

/* No host allocator here: the reload-history rule never qualifies. */
PortMemoryStats port_memory_stats(void)
{
    PortMemoryStats stats = {0};
    return stats;
}

int main(int argc, char **argv)
{
    uint8_t packed[65536], *decoded, costs[256];
    size_t size, length, largest = 0;
    if (argc < 3) return 3;
    FILE *source = fopen(argv[1], "rb");
    if (source == NULL) return 3;
    size = fread(packed, 1, sizeof(packed), source);
    fclose(source);
    if (!decompress_resource(packed, size, &decoded, &length, &largest)) return 2;
    FILE *destination = fopen(argv[2], "wb");
    if (destination == NULL) return 3;
    if (argc == 4) {
        size_t start = (size_t)strtoul(argv[3], NULL, 0);
        if (start >= length) return 3;
        s_archive = decoded;
        s_extent = length;
        /* Mirror the production loader's bookkeeping for this archive. */
        remember_classic_packed_tail(length, packed, size);
        s_classic_packed_bounded = largest <= paragraph_span(length) + 64u;
        s_classic_packed_archive = decoded;
        port_classic_opponent_costs(decoded, decoded + start, costs);
        if (fwrite(costs, 1, sizeof(costs), destination) != sizeof(costs)) return 3;
    } else if (fwrite(decoded, 1, length, destination) != length) return 3;
    free(decoded);
    return fclose(destination) == 0 ? 0 : 3;
}
"""


def rle(size, flags, escapes, data, *, encoded_count=None):
    if encoded_count is None:
        encoded_count = len(data)
    return bytes([1]) + size.to_bytes(3, "little") + struct.pack(
        "<IB", encoded_count, flags) + escapes + data


class SoundIncludeParityTests(unittest.TestCase):
    def test_sound_overlay_uses_a_stable_host_header(self):
        from port.sound_adapter import adapt_sound_observers

        for unit in ("game/audioeng.c", "lib/audiores.c", "lib/audioply.c"):
            with self.subTest(unit=unit):
                source = (ROOT / unit).read_text(encoding="latin-1")
                first = adapt_sound_observers(unit, source)
                second = adapt_sound_observers(unit, source, "elsewhere/port/sound_record.h")
                self.assertEqual(first, second)
                self.assertTrue(first.startswith("#include <sound_record.h>\n"))


class ResourceParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GCC.is_file():
            raise unittest.SkipTest("requires i686 MinGW")
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name)
        source = cls.folder / "probe.c"
        cls.exe = cls.folder / "probe.exe"
        source.write_text(PROBE, encoding="ascii")
        result = subprocess.run([str(GCC), "-std=c11", "-O2", "-DPORT_BUILD",
                                 "-ffunction-sections", "-fdata-sections", "-fwhole-program", "-I", str(ROOT / "port"),
                                 str(source), "-Wl,--gc-sections", "-o", str(cls.exe)],
                                env=compiler_env(), capture_output=True, timeout=30)
        if result.returncode:
            raise AssertionError(result.stderr.decode(errors="replace"))

    def decode(self, raw, tail_offset=None):
        source, target = self.folder / "encoded.bin", self.folder / "decoded.bin"
        source.write_bytes(raw)
        command = [str(self.exe), str(source), str(target)]
        if tail_offset is not None:
            command.append(str(tail_offset))
        result = subprocess.run(command, env=compiler_env(), timeout=10)
        if result.returncode == 2:
            return None
        self.assertEqual(result.returncode, 0)
        return target.read_bytes()

    def test_rle_consumes_the_four_byte_input_extent(self):
        # A surplus literal inside the encoded span exceeds the output span.
        self.assertIsNone(self.decode(rle(1, 0x81, b"\xfe", b"AB")))
        # The same literal outside the encoded extent is unused.
        self.assertEqual(self.decode(rle(1, 0x81, b"\xfe", b"AB", encoded_count=1)), b"A")
        # A trailing zero-length run is consumed even after output is full.
        self.assertEqual(self.decode(rle(1, 0x81, b"\xfe", b"A\xfe\0B")), b"A")
        self.assertIsNone(self.decode(rle(1, 0x81, b"\xfe", b"A", encoded_count=0x1000001)))
        # Retain native compatibility with uncounted direct streams.
        self.assertEqual(self.decode(rle(1, 0x81, b"\xfe", b"A", encoded_count=0)), b"A")

    def test_sequence_repeat_count_wraps_in_byte_width(self):
        for count, copies in ((0, 256), (1, 257), (2, 2)):
            with self.subTest(count=count):
                encoded = rle(copies, 2, b"\xfe\xff", b"\xffK\xff" + bytes([count]))
                self.assertEqual(self.decode(encoded), b"K" * copies)

    def test_route_costs_use_retained_packed_tail_and_explicit_fallback(self):
        from tools.native_ready.formats.archive import decode_archive
        from tools.native_ready.formats.compression import decompress

        assets = ROOT / "assets"
        if not all((assets / f"OPP{i}.PRE").is_file() for i in range(1, 7)):
            self.skipTest("local stock opponent archives are absent")
        for i in range(1, 7):
            with self.subTest(opponent=i):
                packed = (assets / f"OPP{i}.PRE").read_bytes()
                archive = decompress(packed)[0]
                layout = decode_archive(archive)
                speed = layout.data_offset + next(e.relative_offset for e in layout.entries
                                                  if e.name == b"sped")
                modeled = self.decode(packed, speed)
                # DOS _loadpacka places packed bytes at the top of the
                # paragraph-rounded decoded allocation plus four paragraphs.
                arena = ((len(archive) + 15) // 16 + 4) * 16
                packed_start = arena - ((len(packed) + 15) // 16) * 16
                tail = packed[len(archive) - packed_start:]
                reference = (archive[speed:] + tail).ljust(256, b"\x09")[:256]
                self.assertEqual(modeled, reference)
                self.assertEqual(modeled[186:198], b"\x09" * 12)
