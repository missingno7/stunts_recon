"""Ordered names and physical resource spans."""

from dataclasses import dataclass
import struct

from .binary import FormatError, unpack


@dataclass(frozen=True)
class Entry:
    name: bytes
    relative_offset: int
    data: bytes


@dataclass(frozen=True)
class Archive:
    declared_size: int
    entries: tuple[Entry, ...]
    prefix: bytes = b""

    def find(self, name: bytes) -> Entry | None:
        return next((entry for entry in self.entries if entry.name == name), None)

    @property
    def data_offset(self) -> int:
        return 6 + 8 * len(self.entries)


def decode_archive(data: bytes, *, exact_size: bool = True) -> Archive:
    declared, count = unpack("IH", data)
    base = 6 + count * 8
    if base > len(data):
        raise FormatError("short archive directory")
    if exact_size and declared != len(data):
        raise FormatError(f"archive declares {declared} bytes, supplied {len(data)}")
    offsets = unpack(f"{count}I", data, 6 + count * 4)
    payload_size = len(data) - base
    if any(offset > payload_size for offset in offsets):
        raise FormatError("archive entry offset outside payload")
    ordered = sorted(set(offsets))
    ends = dict(zip(ordered, ordered[1:] + [payload_size]))
    spans = {offset: data[base + offset:base + ends[offset]] for offset in ordered}
    entries = tuple(
        Entry(data[6 + 4 * index:10 + 4 * index], offset, spans[offset])
        for index, offset in enumerate(offsets)
    )
    return Archive(declared, entries, data[base:base + (ordered[0] if ordered else payload_size)])


def encode_archive(archive: Archive, *, preserve_declared_size: bool = False) -> bytes:
    """Rebuild offsets after edits, preserving directory order and alias groups."""
    entries = archive.entries
    if len(entries) > 65535 or any(len(entry.name) != 4 for entry in entries):
        raise FormatError("archive needs at most 65535 four-byte names")
    chunks: dict[int, bytes] = {}
    for entry in entries:
        prior = chunks.setdefault(entry.relative_offset, entry.data)
        if entry.relative_offset < 0 or prior != entry.data:
            raise FormatError("invalid or inconsistent aliased offset")
    parts = [archive.prefix]
    offsets = {}
    pos = len(archive.prefix)
    for index, key in enumerate(sorted(chunks)):
        payload = chunks[key]
        if not payload and index + 1 < len(chunks):
            raise FormatError("empty extent can only occupy the final offset")
        offsets[key] = pos
        parts.append(payload)
        pos += len(payload)
    size = archive.declared_size if preserve_declared_size else archive.data_offset + pos
    if not 0 <= size <= 0xFFFFFFFF or pos > 0xFFFFFFFF:
        raise FormatError("archive exceeds 32-bit size/offset fields")
    return b"".join((
        struct.pack("<IH", size, len(entries)),
        b"".join(entry.name for entry in entries),
        struct.pack(f"<{len(entries)}I", *(offsets[entry.relative_offset] for entry in entries)),
        *parts,
    ))

