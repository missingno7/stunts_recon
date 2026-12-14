"""Decode TRK and reconstruct the logical elements and compiled route graph."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from .catalog import CATALOG, CONTINUATIONS, START, hill_variant

SIDE = 30
CELLS = SIDE * SIDE
PLANE = CELLS + 1
SIZE = PLANE * 2
PITCH = 1024
BASE_TERRAIN_HEIGHT = 450
Coord = tuple[int, int]

# Entries are indexed by arriving heading in quarter turns, in the original order.
ENTRY = {
    0: (2, 4, 1, 3), 0xFD: (12, 0, 0, 9),
    0xFE: (11, 6, 0, 7), 0xFF: (10, 0, 5, 8),
}
# Exit port to (column delta, editor-row delta, world yaw in quarter turns).
EXIT = {
    1: (0, -1, 0), 2: (0, 1, 2), 3: (1, 0, 1), 4: (-1, 0, 3),
    5: (1, -1, 0), 6: (-1, 1, 3), 7: (1, 1, 1), 8: (2, 0, 1),
    9: (2, 1, 1), 10: (1, 1, 2), 11: (0, 2, 2), 12: (1, 2, 2),
}
SIGN_KIND = ((0, 0, 1, 0, 1, 0), (0, 1, 0, 0, 1, 0))


class TrackError(ValueError):
    def __init__(self, message, cell=None, code=None):
        self.cell = cell
        self.code = code
        super().__init__(f"{message} at {cell}" if cell is not None else message)


@dataclass(frozen=True)
class Track:
    """Raw planes including their last byte. Public grid coordinates use editor rows."""
    element_plane: bytes
    terrain_plane: bytes

    @classmethod
    def from_bytes(cls, data: bytes) -> Track:
        if len(data) != SIZE:
            raise TrackError(f"TRK length must be {SIZE}, got {len(data)}")
        return cls(bytes(data[:PLANE]), bytes(data[PLANE:]))

    def to_bytes(self) -> bytes:
        return self.element_plane + self.terrain_plane

    @property
    def scenery(self) -> int:
        return self.element_plane[CELLS]

    @property
    def terrain_trailer(self) -> int:
        return self.terrain_plane[CELLS]

    def cell(self, x: int, row: int) -> tuple[int, int]:
        if not in_map(x, row):
            raise IndexError((x, row))
        return (self.element_plane[(SIDE - 1 - row) * SIDE + x],
                self.terrain_plane[row * SIDE + x])


@dataclass(frozen=True)
class Element:
    parent: Coord
    tiles: tuple[Coord, ...]
    file_code: int
    effective_code: int
    yaw: int
    origin: tuple[int, int, int]


@dataclass
class Node:
    cell: Coord
    code: int
    block: int
    reversed: bool
    following: int | None = None
    secondary: int | None = None


@dataclass(frozen=True)
class Sign:
    node: int
    cell: Coord
    kind: int
    yaw: int
    position: tuple[int, int, int]


@dataclass(frozen=True)
class Sample:
    node: int
    terrain_height: int
    position: tuple[int, int, int]


@dataclass(frozen=True)
class Route:
    start: Coord
    start_heading: int
    nodes: tuple[Node, ...]
    signs: tuple[Sign, ...]
    samples: tuple[Sample, ...]


@lru_cache(maxsize=1)
def catalog():
    """Semantic records keyed by their declared ID spaces."""
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def in_map(x, row):
    return 0 <= x < SIDE and 0 <= row < SIDE


def world_cell(x, z):
    """Return an editor-coordinate cell for integer world geometry coordinates."""
    return x // PITCH, SIDE - 1 - z // PITCH


def _normalized(code):
    return 4 if 0xB6 <= code < 0xFD else code


def _effective(code, terrain):
    code = _normalized(code)
    return hill_variant(terrain, code) if code and 7 <= terrain <= 10 else code


def _origin(cell, descriptor, terrain):
    x, row = cell
    cols, rows = descriptor["footprint"]
    return (PITCH * x + 512 * cols, BASE_TERRAIN_HEIGHT if terrain == 6 else 0,
            PITCH * (SIDE - row) - 512 * rows)


def terrain_errors(track):
    table = catalog()["terrain"]
    invalid = [(x, row) for row in range(SIDE) for x in range(SIDE)
               if track.cell(x, row)[1] >= len(table)]
    if invalid:
        return [TrackError("unknown terrain code", p) for p in invalid]
    errors = []
    for row in range(SIDE):
        for x in range(SIDE):
            edges = table[track.cell(x, row)[1]]["edges"]
            if x and table[track.cell(x - 1, row)[1]]["edges"]["east"] != edges["west"]:
                errors.append(TrackError("terrain west/east edge disagreement", (x, row), 11))
            if row and table[track.cell(x, row - 1)[1]]["edges"]["south"] != edges["north"]:
                errors.append(TrackError("terrain north/south edge disagreement", (x, row), 11))
    return errors


def logical_elements(track):
    """Return parent-keyed logical elements, a tile-to-parent map and footprint issues."""
    table = catalog()["elements_and_internal_descriptors"]
    elements, owners, issues = {}, {}, []
    for row in range(SIDE):
        for x in range(SIDE):
            code, terrain = track.cell(x, row)
            if code == 0 or code in CONTINUATIONS:
                continue
            parent = (x, row)
            base = table[_normalized(code)]
            cols, rows = base["footprint"]
            effective = _effective(code, terrain)
            descriptor = table[effective]
            tiles = tuple((x + dx, row + dy) for dy in range(rows) for dx in range(cols))
            elements[parent] = Element(parent, tiles, code, effective, descriptor["yaw"],
                                       _origin(parent, base, terrain))
            for tile in tiles:
                if not in_map(*tile):
                    issues.append(TrackError(f"footprint at {parent} leaves the grid", tile))
                    continue
                if tile in owners:
                    issues.append(TrackError(f"footprints at {parent} and {owners[tile]} overlap", tile))
                    continue
                if tile != parent:
                    continuation = {(1, 1): 0xFD, (0, 1): 0xFE, (1, 0): 0xFF}[tile[0]-x, tile[1]-row]
                    if track.cell(*tile)[0] != continuation:
                        issues.append(TrackError(f"expected continuation {continuation:#04x} for {parent}", tile))
                        continue
                owners[tile] = parent
    for row in range(SIDE):
        for x in range(SIDE):
            if track.cell(x, row)[0] in CONTINUATIONS and (x, row) not in owners:
                issues.append(TrackError("orphaned continuation", (x, row)))
    return elements, owners, issues


def placement_errors(track, owners):
    """Report editor syntax limitations without deleting or changing imported cells."""
    water_allowed = {0x22, 0x23, *range(0x67, 0x6D), *range(0xAB, 0xAF)}
    errors = []
    for tile, parent in owners.items():
        raw, terrain = track.cell(*tile)
        if terrain in (0, 6):
            continue
        if 1 <= terrain <= 5 and track.cell(*parent)[0] not in water_allowed:
            errors.append(TrackError("editor rejects this element on water", tile, 12))
        elif 7 <= terrain <= 10 and not hill_variant(terrain, raw):
            errors.append(TrackError("editor rejects this element on a slope", tile, 13))
        elif 11 <= terrain <= 18:
            errors.append(TrackError("editor rejects elements on hill corners", tile, 14))
    return errors


def _path_position(node, block, offset, track, descriptors):
    # Offset 0: camera sample, 1/2: sign after forward/reverse path traversal.
    vector_key = "reverse_sample_and_sign_vectors" if node.reversed else "sample_and_sign_vectors"
    x, y, z = block.get(vector_key, block["sample_and_sign_vectors"])[offset]
    x, z = {0: (x, z), 256: (z, -x), 512: (-x, -z), 768: (-z, x)}[block["path_angle"]]
    a, b, c = _origin(node.cell, descriptors[node.code], track.cell(*node.cell)[1])
    return a + x, b + y, c + z


def compile_route(track: Track) -> Route:
    """Reconstruct compiletrack's ordered nodes, outgoing links, signs and camera samples."""
    invalid_terrain = terrain_errors(track)
    if invalid_terrain:
        raise invalid_terrain[0]
    starts = [(x, row, START[code]) for row in range(SIDE) for x in range(SIDE)
              if (code := track.cell(x, row)[0]) in START]
    if not starts:
        raise TrackError("missing start", code=1)
    if len(starts) > 1:
        raise TrackError("second start", starts[1][:2], 3)
    x, row, start_heading = starts[0]
    start = (x, row)
    x0, row0 = start
    heading = start_heading // 256
    descriptors = catalog()["elements_and_internal_descriptors"]
    blocks = catalog()["route_rows"]
    nodes, signs, pending, visited = [], [], [], {}
    prior, exit_type, run, runway = None, 0, 0, 0
    closed = False

    def link(source, target):
        node = nodes[source]
        if node.following is None:
            node.following = target
        else:
            node.secondary = target

    # Valid tracks consume a bounded number of route records. The additional
    # iteration bound also protects against malformed zero-displacement loops.
    for _ in range(CELLS * 8):
        choices = []
        if in_map(x, row):
            raw, terrain = track.cell(x, row)
            code = _effective(raw, terrain)
            if code in CONTINUATIONS:
                dx, dy = CONTINUATIONS[code]
                x, row = x + dx, row + dy
                if not in_map(x, row):
                    raise TrackError("continuation parent outside the map", (x, row))
                port = ENTRY[code][heading]
                code = _normalized(track.cell(x, row)[0])
                if code in CONTINUATIONS:
                    raise TrackError("continuation links to a continuation", (x, row))
            else:
                port = ENTRY[0][heading]
            if not port and not runway:
                raise TrackError("cannot enter this footprint port", (x, row), 2)
            for block_number, block_id in enumerate(descriptors[code]["route_rows"]):
                block = blocks[block_id]
                if port == block["entry"][0]:
                    reverse, required = False, block["entry"][1]
                elif port == block["exit"][0]:
                    reverse, required = True, block["exit"][1]
                else:
                    continue
                if required != exit_type:
                    raise TrackError("incompatible route end types", (x, row), 4)
                key = (x, row, block_number)
                if key in visited:
                    target = visited[key]
                    if reverse != nodes[target].reversed:
                        raise TrackError("route revisits a block from its other end", (x, row), 5)
                    link(prior, target)
                    closed |= target == 0
                else:
                    choices.append((block_number, reverse))

            if not choices and exit_type == 1 and runway < 2:
                if run < 2:
                    raise TrackError("insufficient jump approach", (x, row), 9)
                run = (run + 1) & 255
                runway += 1
                dx, dy = ((0, -1), (1, 0), (0, 1), (-1, 0))[heading]
                ax, ay = nodes[prior].cell
                x, row = ax + dx * (runway + 1), ay + dy * (runway + 1)
                continue

        if choices:
            choice, *forks = choices
            for fork in forks:
                if len(pending) == 64:
                    raise TrackError("too many pending route branches", (x, row), 8)
                pending.append((x, row, code, fork, prior, run))
        elif pending:
            x, row, code, choice, prior, run = pending.pop()
        else:
            break

        if runway > 1:
            raise TrackError("more than one missed cell within a jump", (x, row), 10)
        runway = 0
        block_number, reverse = choice
        if prior is not None:
            link(prior, len(nodes))
        node = Node((x, row), code, block_number, reverse)
        visited[x, row, block_number] = len(nodes)
        nodes.append(node)
        block = blocks[descriptors[code]["route_rows"][block_number]]
        trigger = block["sign_trigger"]
        if trigger == 0:
            run = (run + 1) & 255
        else:
            if trigger != -1 and run > 3 and len(signs) < 48:
                previous = nodes[prior]
                prev_block = blocks[descriptors[previous.code]["route_rows"][previous.block]]
                yaw = prev_block["path_angle"] ^ (512 if previous.reversed else 0)
                sign_position = _path_position(previous, prev_block, 2 if previous.reversed else 1,
                                               track, descriptors)
                signs.append(Sign(prior, previous.cell, SIGN_KIND[reverse][trigger], yaw, sign_position))
            run = 0
        if len(nodes) == PLANE:
            raise TrackError("route exceeds 900 blocks", (x, row), 6)
        prior = len(nodes) - 1
        port, exit_type = block["entry" if reverse else "exit"]
        if port in EXIT:
            dx, dy, heading = EXIT[port]
            x, row = x + dx, row + dy
    else:
        raise TrackError("route did not settle within the traversal budget", (x, row))
    if not closed:
        raise TrackError("route does not return to its start", (x, row), 7)

    samples, sampled_cells = [], set()
    count = min(len(nodes) // 3, 64)
    for i in range(count):
        node_id = len(nodes) * i // count
        node = nodes[node_id]
        if node.cell in sampled_cells:
            continue
        sampled_cells.add(node.cell)
        block = blocks[descriptors[node.code]["route_rows"][node.block]]
        height = BASE_TERRAIN_HEIGHT if track.cell(*node.cell)[1] == 6 else 0
        samples.append(Sample(node_id, height, _path_position(node, block, 0, track, descriptors)))
    return Route((x0, row0), start_heading, tuple(nodes), tuple(signs), tuple(samples))
