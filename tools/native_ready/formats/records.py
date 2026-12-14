"""Fixed-width simulation, track, replay, and leaderboard records."""

from dataclasses import dataclass
import struct

from .archive import Archive
from .binary import FormatError, unpack

TRACK_PLANE_SIZE = 901
REPLAY_HEADER = struct.Struct("<4sBBB4sBB9sHH")


@dataclass(frozen=True)
class Track:
    elements: bytes
    terrain: bytes

    @property
    def skybox(self) -> int:
        return self.elements[900]

    def cell(self, x: int, y: int) -> tuple[int, int]:
        """Return element and terrain bytes at the same gameplay coordinate."""
        if not (0 <= x < 30 and 0 <= y < 30):
            raise IndexError((x, y))
        return self.elements[30 * (29 - y) + x], self.terrain[30 * y + x]


def decode_track(data: bytes) -> Track:
    if len(data) != 2 * TRACK_PLANE_SIZE:
        raise FormatError("TRK needs two 901-byte planes")
    return Track(data[:TRACK_PLANE_SIZE], data[TRACK_PLANE_SIZE:])


def encode_track(track: Track) -> bytes:
    if len(track.elements) != TRACK_PLANE_SIZE or len(track.terrain) != TRACK_PLANE_SIZE:
        raise FormatError("TRK needs two 901-byte planes")
    return track.elements + track.terrain


TERRAIN_EDGES = (
    (0, 0, 0, 0, 0, 0, 1, 2, 1, 3, 0, 2, 3, 0, 0, 1, 1, 3, 2),
    (0, 0, 0, 0, 0, 0, 1, 2, 0, 3, 1, 0, 0, 3, 2, 2, 3, 1, 1),
    (0, 0, 0, 0, 0, 0, 1, 1, 5, 0, 4, 5, 0, 0, 4, 1, 5, 4, 1),
    (0, 0, 0, 0, 0, 0, 1, 0, 5, 1, 4, 0, 5, 4, 0, 5, 1, 1, 4),
)


def validate_terrain(track: Track) -> int:
    """Check internal adjacency for use by the legacy track editor."""
    east_to_west, west_to_east, north_to_south, south_to_north = TERRAIN_EDGES
    terrain = track.terrain[:900]
    if len(terrain) != 900 or any(tile >= len(east_to_west) for tile in terrain):
        raise FormatError("terrain code outside the edge tables")
    edges = 0
    for y in range(30):
        for x in range(30):
            index = y * 30 + x
            tile = terrain[index]
            if x < 29:
                edges += 1
                if west_to_east[tile] != east_to_west[terrain[index + 1]]:
                    raise FormatError(f"mismatched horizontal terrain edge at {x},{y}")
            if y < 29:
                edges += 1
                if south_to_north[tile] != north_to_south[terrain[index + 30]]:
                    raise FormatError(f"mismatched vertical terrain edge at {x},{y}")
    return edges


@dataclass(frozen=True)
class Replay:
    player_car: bytes
    player_material: int
    player_transmission: int
    opponent_type: int
    opponent_car: bytes
    opponent_material: int
    opponent_transmission: int
    track_name: bytes
    fps: int
    track: Track
    inputs: bytes


def decode_replay(data: bytes) -> Replay:
    fields = unpack("4sBBB4sBB9sHH", data)
    header_end = REPLAY_HEADER.size
    map_end = header_end + 2 * TRACK_PLANE_SIZE
    if len(data) != map_end + fields[-1]:
        raise FormatError("RPL frame count disagrees with file length")
    return Replay(*fields[:-1], decode_track(data[header_end:map_end]), data[map_end:])


def encode_replay(replay: Replay) -> bytes:
    if len(replay.player_car) != 4 or len(replay.opponent_car) != 4 or len(replay.track_name) != 9:
        raise FormatError("RPL identifiers need their exact serialized widths")
    try:
        header = REPLAY_HEADER.pack(
            replay.player_car, replay.player_material, replay.player_transmission,
            replay.opponent_type, replay.opponent_car, replay.opponent_material,
            replay.opponent_transmission, replay.track_name, replay.fps, len(replay.inputs),
        )
    except struct.error as exc:
        raise FormatError(str(exc)) from exc
    return header + encode_track(replay.track) + replay.inputs


@dataclass(frozen=True)
class Score:
    player: bytes
    opaque_byte: int
    vehicle: bytes
    style: int
    opponent: bytes
    marker: int

    @property
    def empty(self) -> bool:
        return self.marker == 0xFFFF


def decode_highscores(data: bytes) -> tuple[Score, ...]:
    if len(data) != 7 * 52:
        raise FormatError("HIG needs seven 52-byte rows")
    return tuple(Score(*unpack("16sB24sB8sH", data, index * 52)) for index in range(7))


def encode_highscores(scores: tuple[Score, ...]) -> bytes:
    if len(scores) != 7:
        raise FormatError("HIG needs seven rows")
    out = bytearray()
    for row in scores:
        if (len(row.player), len(row.vehicle), len(row.opponent)) != (16, 24, 8):
            raise FormatError("HIG text slots need their exact serialized widths")
        try:
            out.extend(struct.pack("<16sB24sB8sH", row.player, row.opaque_byte, row.vehicle,
                                   row.style, row.opponent, row.marker))
        except struct.error as exc:
            raise FormatError(str(exc)) from exc
    return bytes(out)


@dataclass(frozen=True)
class CarParameters:
    num_gears: int
    byte_01: int
    mass: int
    braking_eff: int
    idle_rpm: int
    downshift_rpm: int
    upshift_rpm: int
    max_rpm: int
    gear_ratios: tuple[int, ...]
    knob_points: tuple[tuple[int, int], ...]
    aero_resistance: int
    idle_torque: int
    torque_curve: bytes
    byte_a3: int
    grip: int
    words_a6: tuple[int, ...]
    surface_factors: tuple[int, ...]
    bytes_be: bytes
    collision_points: tuple[tuple[int, int], ...]
    height: int
    wheel_coords: tuple[tuple[int, int, int], ...]
    steering_dots: bytes
    speed_center: tuple[int, int]
    speed_count: int
    speed_points: bytes
    tach_center: tuple[int, int]
    tach_count: int
    tach_points: bytes
    pointer_slot: bytes


def decode_car(data: bytes) -> CarParameters:
    if len(data) != 0x308:
        raise FormatError("SIMD needs exactly 776 serialized bytes")
    return CarParameters(
        *unpack("BBHhhHHH", data),
        unpack("7H", data, 0x0E),
        tuple(unpack("hh", data, 0x1C + 4 * index) for index in range(7)),
        *unpack("hB", data, 0x38),
        data[0x3B:0xA3],
        data[0xA3],
        unpack("h", data, 0xA4)[0],
        unpack("7h", data, 0xA6),
        unpack("5h", data, 0xB4),
        data[0xBE:0xC8],
        tuple(unpack("hh", data, 0xC8 + 4 * index) for index in range(2)),
        unpack("h", data, 0xD0)[0],
        tuple(unpack("hhh", data, 0xD2 + 6 * index) for index in range(4)),
        data[0xEA:0x128],
        unpack("hh", data, 0x128),
        unpack("h", data, 0x12C)[0],
        data[0x12E:0x1FE],
        unpack("hh", data, 0x1FE),
        unpack("h", data, 0x202)[0],
        data[0x204:0x304],
        data[0x304:0x308],
    )


@dataclass(frozen=True)
class Opponent:
    text_and_selectors: tuple[tuple[bytes, bytes], ...]
    speed_table: bytes
    path: bytes


def decode_opponent(archive: Archive) -> Opponent:
    speed = archive.find(b"sped")
    path = archive.find(b"path")
    if speed is None or len(speed.data) < 16 or path is None:
        raise FormatError("opponent archive needs the speed table and path entry")
    return Opponent(tuple((entry.name, entry.data) for entry in archive.entries
                          if entry.name not in {b"path", b"sped"}), speed.data, path.data)

