"""Audio resource directories and serialized music, voice, and patch records."""

from dataclasses import dataclass

from .archive import Archive, decode_archive
from .binary import FormatError, take, unpack
from .compression import decompress


@dataclass(frozen=True)
class Voice:
    name: bytes
    size_word: int
    word_02: int
    record: bytes
    directory_tail: bytes


@dataclass(frozen=True)
class Event:
    offset: int
    delta: int
    command: int
    parameter: int | None
    value: int | None
    payload: bytes
    length: int


@dataclass(frozen=True)
class SongHeader:
    format_bytes: bytes
    instruments: tuple[bytes, ...]
    tracks: tuple[tuple[bytes, int], ...]
    tail: bytes


@dataclass(frozen=True)
class Song:
    name: bytes
    directory: Archive
    header: SongHeader | None
    events: dict[bytes, tuple[Event, ...]]


@dataclass(frozen=True)
class AudioBank:
    directory: Archive
    voices: tuple[Voice, ...] = ()
    songs: tuple[Song, ...] = ()


def _base128(data: bytes, pos: int) -> tuple[int, int]:
    value = 0
    for _ in range(5):
        digit = take(data, pos, 1)[0]
        pos += 1
        value = (value << 7) | (digit & 127)
        if digit < 128:
            if value > 0xFFFFFFFF:
                raise FormatError("audio base-128 value exceeds 32 bits")
            return value, pos
    raise FormatError("audio base-128 value exceeds five bytes")


def decode_events(data: bytes) -> tuple[Event, ...]:
    pos = 0
    events = []
    while pos < len(data):
        start = pos
        delta, pos = _base128(data, pos)
        command = take(data, pos, 1)[0]
        pos += 1
        parameter = value = None
        payload = b""
        if command < 0xD9:
            if command > 0x80:
                parameter = take(data, pos, 1)[0]
                pos += 1
            value, pos = _base128(data, pos)
        elif command in {0xDC, 0xDD, 0xDE, 0xE0, 0xE1, 0xE2, 0xE4, 0xE9, 0xEA}:
            parameter = take(data, pos, 1)[0]
            pos += 1
        elif command == 0xDF:
            parameter, value = take(data, pos, 2)
            pos += 2
        elif command == 0xE5:
            value = unpack("H", data, pos)[0]
            pos += 2
        elif command == 0xE6:
            parameter = take(data, pos, 1)[0]
            payload = take(data, pos + 1, 4)
            pos += 5
        elif command in {0xE7, 0xE8}:
            length = take(data, pos, 1)[0]
            payload = take(data, pos + 1, length)
            pos += 1 + length
        events.append(Event(start, delta, command, parameter, value, payload, pos - start))
    return tuple(events)


def _song_header(data: bytes) -> SongHeader:
    count = take(data, 2, 1)[0]
    instruments = tuple(take(data, 3 + 4 * index, 4) for index in range(count))
    pos = 3 + count * 4
    track_count = take(data, pos, 1)[0]
    pos += 1
    tracks = tuple(
        (row[:4], row[4])
        for row in (take(data, pos + 5 * index, 5) for index in range(track_count))
    )
    return SongHeader(data[:2], instruments, tracks, data[pos + 5 * track_count:])


def _song(name: bytes, data: bytes) -> Song:
    size = unpack("I", data)[0]
    directory = decode_archive(take(data, 0, size))
    header = None
    events = {}
    for entry in directory.entries:
        span = unpack("I", entry.data)[0]
        if span < 4:
            raise FormatError("audio chunk span is smaller than its size field")
        body = take(entry.data, 4, span - 4)
        if entry.name.lower() == b"hdr1":
            parsed = _song_header(body)
            if header is None:
                header = parsed
        else:
            events.setdefault(entry.name, decode_events(body))
    return Song(name, directory, header, events)


def decode_audio_bank(data: bytes, kind: str) -> AudioBank:
    kind = kind.upper().lstrip(".")
    packed = {"PKM": "KMS", "PSF": "SFX", "PDS": "DSF", "PVC": "VCE", "PDV": "DVC", "PSL": "SLB"}
    if kind in packed:
        data, _ = decompress(data)
        kind = packed[kind]
    if kind in {"KMS", "SFX", "DSF"}:
        directory = decode_archive(data)
        return AudioBank(directory, songs=tuple(_song(entry.name, entry.data) for entry in directory.entries))
    if kind == "VCE":
        directory = decode_archive(data, exact_size=False)
        voices = []
        for entry in directory.entries:
            size, word_02 = unpack("HH", entry.data)
            if size < 4:
                raise FormatError("voice record size is smaller than its header")
            voices.append(Voice(entry.name, size, word_02, take(entry.data, 0, size), entry.data[size:]))
        return AudioBank(directory, voices=tuple(voices))
    if kind in {"DVC", "SLB"}:
        return AudioBank(decode_archive(data, exact_size=False))
    raise FormatError(f"unknown audio bank {kind}")


@dataclass(frozen=True)
class Patch:
    definition: bytes
    timbre: bytes | None


@dataclass(frozen=True)
class PatchBank:
    patches: tuple[Patch, ...]
    tail: bytes


def decode_mt32_plb(data: bytes) -> PatchBank:
    """Parse the record walk in MT15.DRV's +0x42 entry."""
    count = take(data, 0, 1)[0]
    pos = 1
    patches = []
    for _ in range(count):
        definition = take(data, pos, 8)
        pos += 8
        timbre = None
        if definition[0] == 2:
            timbre = take(data, pos, 246)
            pos += 246
        patches.append(Patch(definition, timbre))
    return PatchBank(tuple(patches), data[pos:])


@dataclass(frozen=True)
class Driver:
    raw: bytes
    common_targets: tuple[int, ...]
    channel_targets: tuple[int, ...]


def decode_driver(data: bytes, *, channel_mode: bool = False) -> Driver:
    """Read the three-byte jump slots used by the bundled DRV binaries."""
    targets = []
    for offset in range(0, 0x45 if channel_mode else 0x3F, 3):
        opcode = take(data, offset, 1)[0]
        if opcode == 0xE9:
            target = offset + 3 + unpack("h", data, offset + 1)[0]
        elif opcode == 0xEB:
            target = offset + 2 + unpack("b", data, offset + 1)[0]
        else:
            raise FormatError(f"driver entry at {offset:#x} is not a jump")
        if not 0 <= target < len(data):
            raise FormatError(f"driver entry at {offset:#x} points outside the binary")
        targets.append(target)
    return Driver(data, tuple(targets[:21]), tuple(targets[21:]))

