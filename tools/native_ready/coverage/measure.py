"""Summarize committed state coverage from sealed replay pairs."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
from itertools import zip_longest
import json
from pathlib import Path
import re

from tools.porting import replay_corpus as replay
from tools.porting.format_reference import parse_replay


def collision_cell(track: bytes, x: int, z: int) -> tuple[int, int, int] | None:
    """Return the terrain, file element, and resolved base element at a wheel.

    This is the getpinfo collision coordinate convention, using the row offsets
    initialized in frontend.main. Saved wheel geometry is post-correction.
    """
    def element(col, row):
        if not (0 <= col < 30 and 0 <= row < 30):
            return -1
        code = track[30 * row + col]
        return 4 if 0xb6 <= code < 0xfd else code

    col, row = x >> 10, z >> 10
    code = element(col, row)
    if code == -1:
        return None
    terrain = track[901 + 30 * (29 - row) + col]
    continuation = {0xfd: (-1, 1), 0xfe: (0, 1), 0xff: (-1, 0)}
    if code in continuation:
        dx, dz = continuation[code]
        base = element(col + dx, row + dz)
    else:
        base = code
    return terrain, track[30 * row + col], base


def catalog() -> list[int]:
    path = replay.ROOT / 'game/trkconst.c'
    match = re.search(r'\bstruct TRACKOBJECT objtypes\[215\]\s*=\s*\{(.*?)\};',
                      path.read_text(), re.DOTALL)
    if match is None:
        raise ValueError('missing TRACKOBJECT catalog initializer')
    table = match.group(1)
    models = [int(value) for value in re.findall(r',\s*(-?\d+)\s*,\s*-?\d+\s*}', table)]
    if len(models) != 215:
        raise ValueError('unexpected TRACKOBJECT table extent')
    return models


class StateCoverage:
    def __init__(self, track: bytes, opponent: bool):
        self.track = track
        self.cars = ('playerstate', 'opponentstate') if opponent else ('playerstate',)
        self.fields = {name: (offset, width) for name, offset, width in replay.state_fields()}
        self.models = catalog()
        self.frames = 0
        self.transmissions = {car: Counter() for car in self.cars}
        self.surfaces = Counter()
        self.terrain = Counter()
        self.element = Counter()
        self.road_base_elements = Counter()
        self.road_models = Counter()
        self.transitions = {}
        self.phases = Counter()

    def add(self, epoch: int, frame: int, raw: bytes) -> None:
        def read(name, signed=False):
            offset, width = self.fields[name]
            return int.from_bytes(raw[offset:offset + width], 'little', signed=signed)

        def observe(name, active):
            if active:
                self.transitions.setdefault(name, [epoch, frame])

        self.frames += 1
        self.phases[epoch] += 1
        for name in ('game_penalty', 'game_jumpCount', 'game_total_finish', 'game_opponent_finish_time'):
            observe(name, read(name) != 0)
        for car in self.cars:
            def field(name, signed=False):
                return read(f'{car}.car_{name}', signed)

            self.transmissions[car][field('transmission')] += 1
            flag = field('crashBmpFlag')
            if flag:
                observe(f'{car}:end_flag_{flag}', True)
            observe(f'{car}:car_contact_processed', field('contact_processed') == 1)
            observe(f'{car}:wall_impact', field('audio_flags') & 0x10)
            observe(f'{car}:gear_change', field('changing_gear') != 0)
            surfaces = [field(f'surfaceWhl[{index}]') for index in range(4)]
            observe(f'{car}:all_wheels_air', surfaces == [0] * 4)
            observe(f'{car}:wheel_off_road', 4 in surfaces)
            observe(f'{car}:wheel_water', 5 in surfaces)
            for index, surface in enumerate(surfaces):
                self.surfaces[surface] += 1
                wheel = f'whlWorldCrds1[{index}]'
                cell = collision_cell(self.track, field(wheel + '.x', True), field(wheel + '.z', True))
                if cell is None:
                    continue
                terrain, element, base = cell
                self.terrain[terrain] += 1
                self.element[element] += 1
                if 1 <= surface <= 3 and 0 < base < len(self.models):
                    self.road_base_elements[base] += 1
                    self.road_models[self.models[base]] += 1

    def report(self) -> dict:
        return {'steps': self.frames, 'by_epoch': dict(self.phases),
                'transmissions': {car: dict(counts) for car, counts in self.transmissions.items()},
                'wheel_surface_samples': dict(self.surfaces), 'terrain_cell_samples': dict(self.terrain),
                'element_cell_samples': dict(self.element), 'road_base_element_samples': dict(self.road_base_elements),
                'road_physical_model_candidates': dict(self.road_models), 'first_observation': self.transitions}


def measure(path: Path, original: Path, native: Path) -> dict:
    parsed = parse_replay(path.read_bytes())
    with gzip.open(original / 'reference.json.gz', 'rt', encoding='utf-8') as stream:
        reference = json.load(stream)
    if reference['replay']['sha256'] != replay.sha(path):
        raise ValueError('road and replay input identity differs from reference')
    a, b, same = (StateCoverage(parsed['map_bytes'], bool(parsed['opponent_type'])) for _ in range(3))
    compared = Counter()
    prefix = Counter()
    first_by_epoch = {}
    with gzip.open(original / 'states.bin.gz', 'rb') as states:
        native_states = replay.snapshots(replay.stream_path(native, 'trace.jsonl'))
        for expected, actual in zip_longest(reference['states'], native_states):
            if expected is not None:
                epoch, frame, sha256 = expected
                raw = states.read(1120)
                if len(raw) != 1120 or hashlib.sha256(raw).hexdigest() != sha256:
                    raise ValueError('original state payload differs from index')
                a.add(epoch, frame, raw)
            if actual is not None:
                b.add(*actual)
            if expected is None:
                continue
            if actual is None or list(actual[:2]) != expected[:2]:
                first_by_epoch.setdefault(epoch, frame)
                continue
            compared[epoch] += 1
            if raw != actual[2]:
                first_by_epoch.setdefault(epoch, frame)
            else:
                same.add(epoch, frame, raw)
                if epoch not in first_by_epoch:
                    prefix[epoch] += 1
        if states.read(1):
            raise ValueError('unindexed original state payload')
    return {'rate': parsed['fps'], 'player_car': parsed['player_car'].decode('ascii'),
            'player_transmission': parsed['player_transmission'], 'opponent': parsed['opponent_type'],
            'opponent_car': parsed['opponent_car'].decode('ascii') if parsed['opponent_type'] else None,
            'opponent_transmission': parsed['opponent_transmission'] if parsed['opponent_type'] else None,
            'compared_by_epoch': dict(compared), 'exact_prefix_by_epoch': dict(prefix),
            'first_state_difference_by_epoch': first_by_epoch, 'original': a.report(),
            'native': b.report(), 'equal': same.report()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replay', type=Path)
    parser.add_argument('original', type=Path)
    parser.add_argument('native', type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(args.replay, args.original, args.native), indent=2))


if __name__ == '__main__':
    main()
