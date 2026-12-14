"""Create a controlled replay on a supplied original track at 10 or 20 Hz."""
from __future__ import annotations

import argparse
from pathlib import Path
import struct

from tools.porting.format_reference import parse_track


def flood_offroad(track: bytes) -> bytes:
    """Change empty grass tiles to water while preserving roads and other terrain."""
    result = bytearray(track)
    for row in range(30):
        for col in range(30):
            terrain = 901 + 30 * (29 - row) + col
            if track[30 * row + col] == 0 and track[terrain] == 0:
                result[terrain] = 1
    return bytes(result)


def build(track: bytes, track_name: str, rate: int, opponent: int = 0, *, flood=False) -> bytes:
    parse_track(track)
    if flood:
        track = flood_offroad(track)
        parse_track(track)
    if rate not in (10, 20) or opponent not in range(7):
        raise ValueError('unsupported frame rate or opponent')
    name = track_name.upper().encode('ascii')
    if len(name) > 8:
        raise ValueError('track stem must fit a DOS filename')
    # Timed throttle, a left turn, then braking. Durations are in seconds.
    inputs = bytes([1]) * (rate * 5) + bytes([9]) * rate + bytes([2]) * (rate * 3)
    header = struct.pack('<4sBBB4sBB9sHH', b'COUN', 0, 0, opponent, b'COUN', 0, 0,
                         name, rate, len(inputs))
    return header + track + inputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('track', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--rate', type=int, choices=(10, 20), required=True)
    parser.add_argument('--opponent', type=int, choices=range(7), default=0)
    parser.add_argument('--flood-offroad', action='store_true')
    args = parser.parse_args()
    data = build(args.track.read_bytes(), args.track.stem, args.rate, args.opponent, flood=args.flood_offroad)
    with args.output.open('xb') as stream:
        stream.write(data)


if __name__ == '__main__':
    main()
