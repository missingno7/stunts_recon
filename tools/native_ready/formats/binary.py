"""Shared bounds checking for serialized records."""

import struct


class FormatError(ValueError):
    """Truncated, inconsistent, or unsupported serialized data."""


def take(data: bytes, offset: int, size: int) -> bytes:
    if offset < 0 or size < 0 or offset + size > len(data):
        raise FormatError(f"span {offset:#x}+{size:#x} exceeds {len(data):#x} bytes")
    return data[offset:offset + size]


def unpack(layout: str, data: bytes, offset: int = 0) -> tuple:
    record = struct.Struct("<" + layout)
    if offset < 0 or offset + record.size > len(data):
        raise FormatError(f"{layout} at {offset:#x} exceeds {len(data):#x} bytes")
    return record.unpack_from(data, offset)

