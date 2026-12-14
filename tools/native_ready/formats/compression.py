"""Bounded type-1 RLE and type-2 variable-length decoders."""

from dataclasses import dataclass

from .binary import FormatError, take

DEFAULT_LIMIT = 32 * 1024 * 1024


@dataclass(frozen=True)
class Pass:
    codec: int
    output_size: int
    input_size: int
    trailing_bits: int
    trailing_set_bits: int
    encoded_length: int | None = None
    rle_escapes: int | None = None
    rle_sequence: bool | None = None
    vle_widths: int | None = None
    vle_alphabet: int | None = None
    vle_additive: bool | None = None


def _size(data: bytes, codec: int) -> int:
    if take(data, 0, 1)[0] != codec:
        raise FormatError(f"expected compression type {codec}")
    size = int.from_bytes(take(data, 1, 3), "little")
    if not size:
        raise FormatError("zero-length compression pass")
    return size


def _expand_sequences(encoded: bytes, marker: int, limit: int) -> bytes:
    delimiter = bytes((marker,))
    pos = 0
    expanded = bytearray()
    while pos < len(encoded):
        start = encoded.find(delimiter, pos)
        if start < 0:
            if len(expanded) + len(encoded) - pos > limit:
                raise FormatError("RLE intermediate exceeds limit")
            expanded.extend(encoded[pos:])
            break
        end = encoded.find(delimiter, start + 1)
        if end < 0 or end + 1 >= len(encoded):
            raise FormatError("incomplete RLE sequence")
        literal = encoded[start + 1:end]
        # The original loop decrements the byte before its first iteration.
        copies = 2 + ((encoded[end + 1] - 2) & 255)
        if len(expanded) + start - pos + copies * len(literal) > limit:
            raise FormatError("RLE intermediate exceeds limit")
        expanded.extend(encoded[pos:start])
        expanded.extend(literal * copies)
        pos = end + 2
    return bytes(expanded)


def decode_rle(data: bytes, *, limit: int = DEFAULT_LIMIT) -> tuple[bytes, Pass]:
    size = _size(data, 1)
    encoded_size = int.from_bytes(take(data, 4, 4), "little")
    flag = take(data, 8, 1)[0]
    count = flag & 127
    if size > limit or not encoded_size or not 1 <= count <= 11 or flag == 1:
        raise FormatError("unsupported RLE size or escape table")
    escapes = take(data, 9, count)
    source = take(data, 9 + count, encoded_size)
    if not flag & 128:
        source = _expand_sequences(source, escapes[1], limit)
    lookup = {value: index for index, value in enumerate(escapes, 1)}
    out = bytearray()
    pos = 0
    while pos < len(source):
        symbol = source[pos]
        pos += 1
        kind = lookup.get(symbol, 0)
        if not kind:
            if len(out) == size:
                raise FormatError("RLE literal exceeds declared output")
            out.append(symbol)
            continue
        count_width = {1: 1, 3: 2}.get(kind, 0)
        run = int.from_bytes(take(source, pos, count_width), "little") if count_width else kind - 1
        pos += count_width
        value = take(source, pos, 1)
        pos += 1
        if run > size - len(out):
            raise FormatError("RLE run exceeds declared output")
        out.extend(value * run)
    if len(out) != size:
        raise FormatError(f"RLE produced {len(out)} bytes, expected {size}")
    consumed = 9 + count + encoded_size
    return bytes(out), Pass(
        1, size, len(data), 8 * (len(data) - consumed),
        sum(value.bit_count() for value in data[consumed:]),
        encoded_length=encoded_size, rle_escapes=count, rle_sequence=not (flag & 128),
    )


def decode_vle(data: bytes, *, limit: int = DEFAULT_LIMIT) -> tuple[bytes, Pass]:
    size = _size(data, 2)
    flags = take(data, 4, 1)[0]
    widths = flags & 127
    if size > limit or not 1 <= widths <= 16:
        raise FormatError("unsupported VLE size or width table")
    counts = take(data, 5, widths)
    total = sum(counts)
    if not 1 <= total <= 256:
        raise FormatError("invalid VLE alphabet length")
    alphabet = take(data, 5 + widths, total)
    stream = data[5 + widths + total:]
    if len(stream) < 2:
        raise FormatError("VLE requires a two-byte lookahead")
    ranges = []
    start = alphabet_base = 0
    for width, count in enumerate(counts, 1):
        end = start + count
        if end > 1 << width:
            raise FormatError("oversubscribed VLE code space")
        ranges.append((start, end, alphabet_base))
        start = end << 1
        alphabet_base += count

    out = bytearray()
    bit = current = 0
    available = len(stream) * 8
    for _ in range(size):
        code = 0
        for start, end, base in ranges:
            if bit == available:
                raise FormatError("truncated VLE bitstream")
            code = (code << 1) | ((stream[bit // 8] >> (7 - bit % 8)) & 1)
            bit += 1
            if start <= code < end:
                symbol = alphabet[base + code - start]
                current = (current + symbol) & 255 if flags & 128 else symbol
                out.append(current)
                break
        else:
            raise FormatError("VLE bitstream uses an unassigned code")
    trailing_set = sum(value.bit_count() for value in stream[(bit + 7) // 8:])
    if bit % 8:
        trailing_set += (stream[bit // 8] & ((1 << (8 - bit % 8)) - 1)).bit_count()
    return bytes(out), Pass(
        2, size, len(data), available - bit, trailing_set,
        vle_widths=widths, vle_alphabet=total, vle_additive=bool(flags & 128),
    )


def decompress(data: bytes, *, limit: int = DEFAULT_LIMIT) -> tuple[bytes, tuple[Pass, ...]]:
    first = take(data, 0, 1)[0]
    final = None
    passes = 1
    if first & 128:
        passes = first & 127
        final = int.from_bytes(take(data, 1, 3), "little")
        data = data[4:]
        if not passes or not final or final > limit:
            raise FormatError("invalid compressed wrapper")
    details = []
    for _ in range(passes):
        codec = take(data, 0, 1)[0]
        if codec == 1:
            data, detail = decode_rle(data, limit=limit)
        elif codec == 2:
            data, detail = decode_vle(data, limit=limit)
        else:
            raise FormatError(f"unknown compression type {codec}")
        details.append(detail)
    if final is not None and len(data) != final:
        raise FormatError(f"wrapper declares {final} bytes, produced {len(data)}")
    return data, tuple(details)

