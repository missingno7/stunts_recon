"""Indexed sprites, mesh records, the VGA palette, and legacy bitmap fonts."""

from dataclasses import dataclass

from .archive import Archive
from .binary import FormatError, take, unpack

INDEX_COUNTS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 2, 6, 3, 0, 0)
PRIMITIVE_CLASSES = (0, 5, 1, 0, 0, 0, 0, 0, 0, 0, 0, 2, 3, 4, 0, 0)


@dataclass(frozen=True)
class Primitive:
    type: int
    flags: int
    materials: bytes
    indices: bytes


@dataclass(frozen=True)
class Shape3D:
    vertices: tuple[tuple[int, int, int], ...]
    front_cull: tuple[int, ...]
    back_cull: tuple[int, ...]
    paint_count: int
    header_byte_3: int
    primitives: tuple[Primitive, ...]
    tail: bytes


def decode_shape3d(data: bytes) -> Shape3D:
    vertex_count, primitive_count, paints, opaque = take(data, 0, 4)
    vertices = tuple(unpack("hhh", data, 4 + vertex * 6) for vertex in range(vertex_count))
    start = 4 + vertex_count * 6
    front = unpack(f"{primitive_count}I", data, start)
    back = unpack(f"{primitive_count}I", data, start + primitive_count * 4)
    pos = start + primitive_count * 8
    primitives = []
    for _ in range(primitive_count):
        kind, flags = take(data, pos, 2)
        if kind >= len(INDEX_COUNTS):
            raise FormatError(f"unknown Shape3D primitive type {kind}")
        materials = take(data, pos + 2, paints)
        pos += 2 + paints
        indices = take(data, pos, INDEX_COUNTS[kind])
        if any(index >= vertex_count for index in indices):
            raise FormatError("primitive references a missing vertex")
        primitives.append(Primitive(kind, flags, materials, indices))
        pos += len(indices)
    return Shape3D(vertices, front, back, paints, opaque, tuple(primitives), data[pos:])


@dataclass(frozen=True)
class Shape2DHeader:
    width: int
    height: int
    hotspot: tuple[int, int]
    position: tuple[int, int]
    attributes: bytes

    @property
    def area(self) -> int:
        return self.width * self.height


def decode_shape2d_header(data: bytes) -> Shape2DHeader:
    w, h, hx, hy, x, y = unpack("HHhhhh", data)
    return Shape2DHeader(w, h, (hx, hy), (x, y), take(data, 12, 4))


@dataclass(frozen=True)
class Sprite:
    name: bytes
    serialized_header: Shape2DHeader
    width: int
    pixels: bytes
    tail: bytes


def _unflip_plane(src: bytes, width: int, height: int, mode: int) -> bytes:
    even_rows = (height + 1) // 2
    odd_rows = height // 2
    dst = bytearray(len(src))
    for y in range(height):
        if mode == 1:
            start, step = y, height
        elif mode == 2:
            start, step = y // 2 + (even_rows if y & 1 else 0), height
        elif y & 1:
            start, step = width * even_rows + y // 2, odd_rows
        else:
            start, step = y // 2, even_rows
        if width:
            dst[y * width:(y + 1) * width] = src[start:start + width * step:step]
    return bytes(dst)


def unflip_archive(archive: Archive, kind: str) -> tuple[dict[int, bytes], int | None]:
    """Return records keyed by relative offset, plus any PVS early-stop index."""
    if kind not in {"PVS", "PES"}:
        raise FormatError("expected PVS or PES")
    transformed = {entry.relative_offset: entry.data for entry in archive.entries}
    for index, entry in enumerate(archive.entries):
        original = transformed[entry.relative_offset]
        h = decode_shape2d_header(original)
        flag = h.attributes[2] >> 4
        if h.attributes[3] & 0xF0 or not flag:
            continue
        if kind == "PVS":
            if flag >= 4:
                return transformed, index
            planes = [(0, flag)]
        else:
            planes = [(plane, 1) for plane in range(4) if flag & (1 << plane)]
        if not h.area:
            continue
        dst = bytearray(original)
        for plane, mode in planes:
            start = 16 + plane * h.area
            src = take(original, start, h.area)
            dst[start:start + h.area] = _unflip_plane(src, h.width, h.height, mode)
        transformed[entry.relative_offset] = bytes(dst)
    return transformed, None


def decode_palette(data: bytes) -> tuple[tuple[int, int, int], ...]:
    rgb = take(data, 16, 768)
    return tuple(zip(rgb[0::3], rgb[1::3], rgb[2::3]))


def decode_palette_map(data: bytes) -> bytes:
    return take(data, 16, 16)


@dataclass(frozen=True)
class Shape2D:
    sprites: tuple[Sprite, ...]
    palette: tuple[tuple[int, int, int], ...] | None
    palette_map: bytes
    stopped_at: int | None


def decode_shape2d(archive: Archive, kind: str, *, palette_map: bytes = bytes(range(16)),
                   pixel_limit: int = 32 * 1024 * 1024) -> Shape2D:
    """Decode typed sprite resources; retain the Archive for lossless edits.

    The return map carries the original loader's state across PES/ESH calls.
    """
    if kind not in {"PVS", "PES", "ESH", "XVS", "VSH"}:
        raise FormatError(f"unknown Shape2D family {kind}")
    if len(palette_map) != 16:
        raise FormatError("Shape2D remap must contain sixteen bytes")
    packed = kind in {"PES", "ESH"}
    transformed, stopped = (
        unflip_archive(archive, kind) if kind in {"PVS", "PES"}
        else ({entry.relative_offset: entry.data for entry in archive.entries}, None)
    )
    map_entry = archive.find(b"!MGA")
    if packed and map_entry is not None:
        palette_map = decode_palette_map(transformed[map_entry.relative_offset])
    palette_entry = archive.find(b"!pal")
    palette = decode_palette(transformed[palette_entry.relative_offset]) if palette_entry else None
    sprites = []
    total_pixels = 0
    for entry in archive.entries:
        data = transformed[entry.relative_offset]
        header = decode_shape2d_header(data)
        if entry.name in {b"!MGA", b"!pal"}:
            continue
        width = header.width * (8 if packed else 1)
        total_pixels += width * header.height
        if total_pixels > pixel_limit or width > 65535:
            raise FormatError("Shape2D dimensions exceed decode limits")
        if not packed:
            pixels = take(data, 16, header.area)
            end = 16 + header.area
        else:
            pixels = bytearray([header.attributes[1] >> 4]) * (8 * header.area)
            end = 16
            for attribute in header.attributes:
                color = attribute & 15
                if not color:
                    break
                plane = take(data, end, header.area)
                end += header.area
                for index, mask in enumerate(plane):
                    for bit in range(8):
                        if mask & (128 >> bit):
                            pixels[index * 8 + bit] |= color
            pixels = bytes(pixels).translate(palette_map + bytes(240))
        sprites.append(Sprite(entry.name, header, width, pixels, data[end:]))
    return Shape2D(tuple(sprites), palette, palette_map, stopped)


@dataclass(frozen=True)
class Glyph:
    code: int
    offset: int
    width: int
    height: int
    row_bytes: int
    bitmap: bytes


@dataclass(frozen=True)
class Font:
    header: bytes
    height: int
    fixed_width: int
    variable_width: bool
    glyphs: tuple[Glyph, ...]
    raw: bytes


def decode_font(data: bytes) -> Font:
    height, width = unpack("HH", data, 14)
    variable = bool(take(data, 20, 1)[0])
    offsets = unpack("256H", data, 22)
    fixed_stride = data[12]
    if not 1 <= height <= 32767 or (not variable and not 1 <= fixed_stride <= 127):
        raise FormatError("font height or fixed glyph row stride is outside draw-loop bounds")
    glyphs = []
    for code, offset in enumerate(offsets):
        if not offset:
            continue
        if offset < 0x216:
            raise FormatError("glyph offset points into font header or directory")
        glyph_width = take(data, offset, 1)[0] if variable else width
        if not glyph_width:
            raise FormatError("font glyph width is zero")
        stride = (glyph_width + 7) // 8 if variable else fixed_stride
        bitmap = take(data, offset + int(variable), stride * height)
        glyphs.append(Glyph(code, offset, glyph_width, height, stride, bitmap))
    return Font(data[:22], height, width, variable, tuple(glyphs), data)

