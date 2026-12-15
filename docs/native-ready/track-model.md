# Track model

Recover the TRK grid, its logical pieces, the route compiler and the scene records a native importer
needs.

## File and coordinate spaces

**VERIFIED_FORMAT.** Each of the 42 local TRKs, including the one under `assets/saves`, is exactly
1,802 bytes. The two planes consist of 900 row-major unsigned byte cells plus one trailer each. The
element plane begins at file offset `0`, its scenery selector is at `0x384`, the terrain plane
begins at `0x385` and its trailer is at `0x709`. The latter was zero in every sample. The decoder
preserves both trailers and every raw element byte. The originals exercise 166 distinct element
bytes and all 19 terrain values. All 73,080 internal terrain edges matched, and all 9,797 element
anchors had valid footprints. Sources are `game/frontend.c:main`, `game/trackedt.c:trackedit` and
the corpus runs below.

**VERIFIED_SOURCE.** Use editor coordinates `(x,r)`, with x increasing east and r increasing south.
The element file index is `30*(29-r)+x`. The terrain file index is `30*r+x`. Both width and height
are 30 in this file format. World geometry uses length 1024 per cell, x increasing east, y
increasing up and z increasing north. In geometry units the center of the editor cell is
`(1024*x+512, y, 1024*(29-r)+512)`. Signed world Z cell index is `z >> 10`, so editor row is `29-(z
>> 10)`. Car positions use 64 subunits per geometry unit. The initialization in
`game/frontend.c:main` binds `td14tb` to the first plane and `td15p_9` to the second, and builds
`lnoffsets[i]=30*(29-i)` plus `gterrtrk[i]=30*i`.

**VERIFIED_MACHINE.** The `build_obj` discrepancy in the older handoff is a coordinate convention.
`game/trkscene.c:getpinfo` is `build_track_object` at load `0x0E1A0` (`seg004:0000`). It shifts
world z by 10 and uses `td14tb[gterrtrk[z_cell]+x]` and `td15p_9[lnoffsets[z_cell]+x]`.
`compiletrack` at load `0x106D4` (`seg004:2534`) takes the opposite pairing because its row argument
increases south. The continuation lookup in `getpinfo` increments world-Z row to reach the northern
parent. The asymmetric machine fixture places asphalt and hilltop in the queried cell and dirt and
water in its mirror. The returned center was `(7680,4608)`, plane index 0, height 452 and surface 1.
Reusing the editor-row pairing inside this world-row routine changes both the surface and height.

## From cell to piece

**VERIFIED_SOURCE.** Interpret terrain and element independently. Element 0 has no piece. For a real
anchor, the footprint bit 0 adds another editor row and bit 1 adds another column. An `FF` cell
refers west, `FE` refers north and `FD` refers northwest. Each child has its own terrain byte. An
anchor owns the rectangle `(x,r)..(x+w-1,r+h-1)`, with current widths and heights of one or two. The
common visual and route origin is `(1024*x+512*w, elevation, 1024*(30-r)-512*h)`, where a hilltop
parent adds 450 to y. Collision derives the same horizontal origin through its world-row tables for
valid footprints. Body collision auxiliary points have a distinct child-row behavior documented in
[collision-model.md](collision-model.md). Sources are
`game/trkscene.c:getpinfo,getwpinfo,compiletrack`, `game/render.c:drawworld` and
`game/trackedt.c:trackoverlapcheck`.

**VERIFIED_SOURCE.** Rotation is stored in each descriptor, with one turn equal to 1024. The element
local-to-world horizontal transforms at angles 0, 256, 512 and 768 are `(u,v)`, `(v,-u)`, `(-u,-v)`
and `(-v,u)` respectively, after which the origin is added. Collision subtracts the origin and uses
the inverse. The route path has an independent descriptor yaw and start heading comes from a code
switch. A blanket rotation of route entry/exit numbers by visual yaw changes the graph. The
[catalog](data/track-elements.json) gives yaw, dimensions, shape slots, overlay references, surface,
collision-model key and route rows for each code, including runtime substitutions and continuations.
English labels follow resource mnemonics and source behavior.

**VERIFIED_SOURCE.** Terrain 0 is flat, 1 is full water and 2–5 split water from land diagonally.
Code 6 is flat at height 450. Codes 7–10 rotate the single slope through four orientations, 11–14
are inclined outer corners and 15–18 are inclined inner corners. Each terrain code has west, east,
north and south edge signatures. `compiletrack` compares each axis independently, using 19-element
arrays of edge values and skipping the first edge in each scan. Historical symbols
`terrConnDataEtoW/WtoE/NtoS/StoN` correspond to west, east, north and south signatures respectively.
The arrays have 19 entries and a 20-byte stride. Earlier documentation called them 20-entry
connection tables. Terrain 19 reads zero padding after the west, east and north arrays and the first
byte of the next string after the south array. It indexes `scene3[0]` if passed to the renderer's
terrain lookup. That byte has no defined terrain type. Sources are
`game/trkscene.c:compiletrack,getpinfo` and `game/trkconst.c:scene2,scene3`. The four edge arrays
begin at load offsets `0x2E72A, 0x2E73E, 0x2E752, 0x2E766`.

**VERIFIED_MACHINE.** A synthetic loop with identical road bytes returns compile statuses 0, 11 and
11 on uniform terrain codes 0, 19 and 20. With terrain 19 confined to the bottom-right grid cell, it
returns 0. The west and north signatures there read zero padding, and no cell consumes the outgoing
south or east signature. The importer reports terrain 19 in either position before consulting
descriptors.

**VERIFIED_SOURCE.** On slopes 7–10 the effective element comes from the explicit `roadupcheck`
substitution. Supported straight variants become `B6..C1`. Compatible elevated approaches and spans
at those headings converge on `C2..C5`. The map retains its base code. Unsupported pairs yield 0 for
route/render purposes. `getpinfo` resolves a footprint child to its parent before applying the
terrain substitution. `compiletrack` and `drawworld` apply the substitution to the queried cell
before resolving continuations. The editor's valid combinations keep these orderings compatible. The
machine route comparison covers the original corpus.

## Descriptor spaces and aliases

**VERIFIED_SOURCE.** The 14-byte DOS `TRACKOBJECT` contains a near route-info pointer at offset 0,
yaw at 2, high and low shape pointers at 4 and 6, overlay index at 8, signed surface/paint selector
at 9, draw/Z-bias flag at 10, footprint flags at 11, physical model at 12 and a trailing byte at 13.
`scene_shape` uses that layout with a zero first word. The 14-byte `TRKOBJINFO` stores block count,
entry port, exit port, the two end types, waypoint-pair count, path yaw, forward path pointer,
reverse path pointer/overlay, sign trigger and opponent speed class. The reverse pointer is a 16-bit
DGROUP offset in the movement and sampling readers. A zero count on the second row of a two-block
piece is valid. The count belongs to the base descriptor. Sources are `include/trkobj.h`,
`include/trkinfo.h`, `include/track.h`, `game/trkconst.c`, `game/trkscene.c:compiletrack` and
`game/carsim.c:gettlistpoint`.

| ID space | Verified meaning |
| --- | --- |
| File element `00..B5` | `00` empty, `02/03` reserved car bodies, remaining codes ordinary anchor descriptors. No local TRK used the car slots. |
| File bytes `B6..FC` | `compiletrack` overwrites these cells with code 4. File import can retain the original bytes with a diagnostic. |
| File bytes `FD..FF` | Continuations checked by the footprint validator. They are read as 0 only during the start scan. The bytes remain in the map for later lookups. |
| `objtypes[182..197]` | Runtime slope variants. These index routes, visuals and collision model dispatch after substitution. |
| `objtypes[198..211]` | Corkscrew sections, loop top, tunnel top and pipe top overlays. Several share the primary element's model ID. Overlay collision still comes from the primary model dispatch. |
| `objtypes[212..213]` | Left/right guide sign descriptors. The runtime index is 212 plus sign kind. |
| Composite index 214 | Straight fence, `objtypes[214]`, shapes `fenc/zfen`. |
| Composite index 215 | Corner fence, declared `scene2[0]`, shapes `cfen/zcfe`. In terrain space 0 normally suppresses the terrain draw. |
| Composite indices 222–225 | `scene2[7..10]`, slope overlays on the internal `C2..C5` road substitutions. |
| Terrain index `0..18` | Direct `scene2` lookup with the terrain conventions above. |
| Debris index `0..12` | Direct `scene3` lookup of per-car fragments, explosions and sign/flag debris. |

**VERIFIED_MACHINE.** In the locked image `objtypes`, `scene2` and `scene3` start at load offsets
`0x2D808`, `0x2E3CA` and `0x2E4D4`. The probe verifies the first four record words for each of the
five used cross-table visual indices, including the shape pointers and yaw. Neither the 216–221
interval nor a flat extension into `scene3` has an observed composite visual consumer on valid
inputs. The faithful renderer's `port/render/scene_table_adapter.py` already adapts the retained C
access. The catalog resolves the five used aliases explicitly. Within the ordinary catalog,
duplicated row values are recorded as `descriptor_alias_of`. Shared shape, route and collision IDs
alone do not make two descriptors identical. A shared `aBarn` resource mnemonic can also name two
shape slots, such as the two `cact` entries. Slots 116–129 are filled dynamically by
`game/trkscene.c:init_3dcars`. The `aCar0` table contains multiple sets of names for that loading.

**VERIFIED_SOURCE.** For a playable element the renderer can emit a primary shape, one overlay,
raised substrate over its footprint, and separate nearby terrain and fence instances. The slope
substitution removes the primary terrain draw and may supply it as an overlay. `69..6C` can emit
individual terrain shapes below the elevated corner. Hilltop is added once as a y translation. The
race path can use overlay yaw and different level-of-detail shapes. The blimp preview uses low
detail and uses the primary yaw for the overlay. Material selection uses the signed descriptor
surface byte, with -1 asking for current paint. Wall and wheel queries dispatch by physical model
and use separate plane and wall resources. See `game/render.c:drawworld,drawblimpworld` and
[collision-model.md](collision-model.md).

## Route graph, guide signs and laps

**VERIFIED_SOURCE.** `compiletrack` first checks terrain adjacency and finds one start. `01,86,93`
start at heading 0, `87,94,B3` at 512, `88,95,B4` at 256 and `89,96,B5` at 768. The program stores
the start anchor and hilltop flag. Traversal is an ordered depth-first walk over `(anchor,
subroute)`. The first matching subroute proceeds immediately and further matches are pushed and
visited in last-in-first-out order. A match can enter either end as long as port and endpoint type
agree. The original source tables use five occupied types in addition to the ordinary type 0. Type 1
permits searching for a jump continuation. Types 2/3 are banked interfaces, type 4 is pipe, and type
5 is highway.

**VERIFIED_SOURCE.** Entry port depends on both arriving heading and child marker. Here the headings
are in world quarter-turn units and the row deltas are in editor coordinates.

| Entry cell | 0 | 256 | 512 | 768 |
| --- | --- | --- | --- | --- |
| Anchor | 2 | 4 | 1 | 3 |
| `FD` | 12 | 0 | 0 | 9 |
| `FE` | 11 | 6 | 0 | 7 |
| `FF` | 10 | 0 | 5 | 8 |

| Exit port | `Δx, Δr` | Heading | Exit port | `Δx, Δr` | Heading |
| --- | --- | --- | --- | --- | --- |
| 1 | 0, -1 | 0 | 7 | 1, 1 | 256 |
| 2 | 0, 1 | 512 | 8 | 2, 0 | 256 |
| 3 | 1, 0 | 256 | 9 | 2, 1 | 256 |
| 4 | -1, 0 | 768 | 10 | 1, 1 | 512 |
| 5 | 1, -1 | 0 | 11 | 0, 2 | 512 |
| 6 | -1, 1 | 768 | 12 | 1, 2 | 512 |

**VERIFIED_SOURCE.** The compiler links a previously visited block if approached in the same
orientation. The first and second links are `g_td01_track_filecpy` and `trackdata_penalty_related`,
with `FFFF` for missing. Returning to node 0 is required for success. A secondary branch can end
without closing. The route caches store anchor column and editor row, effective code and a packed
block/orientation byte, with the block in bits 0–3 and reverse in bit 4. A single cell can therefore
hold multiple route nodes, and a route can leave intervening jump cells without nodes. Jump search
permits a missed cell on a type-1 exit after the required run. Two missed-cell retries can occur,
but accepting a match with `runway > 1` returns error 10. Run length is an 8-bit counter. The
original pending stack holds 64 records, and reaching 901 visited route nodes returns error 6.

**VERIFIED_MACHINE.** The traversal, signs and cameras matched all 42 local TRKs, including
junction-heavy HELL tracks and hill substitutions. The two complete 901-word successor arrays
agreed, as did used extents of the effective element, position, block/orientation, guide sign and
camera arrays. The run covered 7,084 nodes, 26 nodes with a secondary successor, 218 guide signs and
1,832 camera samples. Fifteen nodes in four accepted tracks have no primary successor. A
disconnected road decoration or incomplete alternate branch does not by itself invalidate an
otherwise closed TRK.

**VERIFIED_SOURCE.** The renderer calls the signs “checkpoints” locally, and `td19hdl` is their
editor-cell-to-slot lookup with `FF` for none. `compiletrack` places up to 48 guide signs. A
nonzero, nonnegative sign trigger after more than three uninterrupted blocks puts a sign at a point
on the *preceding* path. Its kind comes from the trigger table indexed by the current traversal
direction. Its yaw comes from the preceding path and is flipped if that path was traversed in
reverse. The car can hit and break the sign. Lap and penalty decisions use the graph separately. The
camera cache samples at indices `floor(n*i/k)` for `k=min(n//3,64)`, drops duplicate cells and
transforms the descriptor's sample vector to world coordinates. Earlier and later vectors serve as
driving waypoint edges or sign placement points according to their reader. Sources are
`game/trkscene.c:compiletrack`, `game/render.c:drawworld`,
`game/carsim.c:movecar,gettlistpoint,findcar,moveplayer`.

**VERIFIED_SOURCE.** `findcar` identifies the player's cell from world position and searches the
primary and secondary successor graph from its current anchor, using the full footprint. The most
recent footprint is cached. Near-forward progress is accepted promptly. Far-forward or behind
recognition requires repeated adjacent observations before changing the anchor, and the direction
test can produce wrong-way guidance. A confirmed penalty adds three seconds per positive distance
count at the active tick rate. Crossing into route node 0 from another node increments the player's
finish-route count. A missing match triggers recovery mode. `gettlistpoint` supplies midpoint and
edge vectors for guidance and opponents. A path y value of -1 suppresses height in its movement
reader. The compiler's sign and camera routines add hill height without this sentinel check. Sources
are `game/carsim.c:findcar,moveplayer,moveopponent,gettlistpoint`.

## Route data across storage extents

**VERIFIED_SOURCE.** Forward and reverse driving waypoint pairs have six-byte vectors. Forward pair
`side` starts at vector `2*side`. Reverse pair starts at `2*(count-side)-2`. The default path is
reversed by swapping the two points in that pair. An explicit reverse pointer supplies a dedicated
path with its own order. Six info rows use explicit reverse pointers. The words `191E` and `1972`
are `shapedata42_10+1002` and `shapedata42_10+1086` at the locked DGROUP base. They cover
highway/transition paths, while shared route rows can also describe appearances with different
shapes. For camera samples and forward/reverse sign vectors the compiler reads vector `2*count`,
`2*count+1` or `2*count+2` respectively. The catalog publishes both declared references and actual
spans for those three vector slots.

**VERIFIED_SOURCE.** Across C array extents the sign slots of info rows 8–9 continue from
`shapedata42_2+42` into `SPIPE_LIST`, rows 68 and 71 continue from `shapedata42_6+462` into
`shapedata42_7`, and rows 97, 99, 101 and 103 continue from `shapedata42_4+492` into `HSTR_LIST`.
The camera slot for each is the final vector within its declared array. The compiler only asks for
these sign slots after a qualifying run. Every crossing case here has a nonzero trigger and resets
the run on the preceding block. None of the 218 emitted signs read these crossing spans. The
waypoint reader's ordinary pair range stays inside the declared path span in these rows. The
recovered alias spans are explicit in the catalog. See `game/trkconst.c:shapeinfos` and
`game/trkscene.c:compiletrack`. The route compiler's original cached output is independently
verified on the corpus. Coverage of unobserved pathological arrangements remains separate.

**VERIFIED_MACHINE.** `opponentcompile` (`seg004:362A`, load `0x117CA\)) requests both opponent
`path` and `sped`. It copies the 16 `sped` bytes for `gettlistpoint`, then weighs route nodes as
`sped[effective_element]+1`. The original has no chunk extent check on those reads. In all six local
opponent archives, `path` is 186 bytes immediately before the 16-byte `sped` chunk. Following `sped`
are `winn` and `lose` strings, then allocation padding and other arena memory. The machine probe
executes actual cache copy and resource lookup with the decoded OPP1 archive, holds its bytes and
route graph fixed, and swaps the two bytes at `sped+64` and `sped+65`, past the allocation. The
winning branch flips from node 2 to node 1. Using `path` as a replacement base is an inference about
intent, and would also need a defined value for runtime codes 186–197. All valid catalog `surface +
speed class` values used by the distinct `gettlistpoint` speed lookup fit in 0–15.

**VERIFIED_SOURCE.** Other boundary accesses emerge with invalid or extreme routes. `findcar`
indexes `mark` by the primary successor before checking a missing `FFFF`. Valid input tracks with
dead-end branches therefore warrant a runtime reachability test. The opponent sequence cache `td3`
has room for 901 words. If a candidate lap consumes all 900 route nodes, appending its closing 0
fits, and the two further sentinel stores can reach the following aerodynamic cache in the startup
arena. Malformed input can also exceed child row/column lookup arrays before the 900-cell footprint
is considered. These are storage dependencies to bound in the native design.

**VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL.** [Replay preparation and route heap](route-heap.md) shows a real DEFAULT fork change after FAST with matching JAGU cars. The player and opponent can switch to PMIN with OPP3 and diverge from the port at state 321. The previous model copy supplies the final 157 costs. The same study measures the driver-specific wrapped successors, the first row-29 child contact queries and the player aero overwrites at 899 and 900 nodes.

## Validation profiles

**VERIFIED_SOURCE.** File framing fixes the 30 by 30 planes, the per-cell byte width, stored row
conventions and trailer positions. Footprint encoding, known terrain range, cell edge compatibility
and one valid starting lap characterize the original playable catalog. Original editor restrictions
are implementation policy. It rejects footprints beyond the last row/column, strips broken or
conflicting continuations, permits water overlap only for `22,23,67..6C,AB..AE`, permits slopes with
a valid `roadupcheck` result and rejects elements on hill corners 11–18. It changes the map during
these checks. The independent validator reports errors and preserves the input. The original finite
branch, cache and draw buffers are also implementation limits. Sources are
`game/trackedt.c:trackedit,checktracksyntax,trackoverlapcheck` and `game/trkscene.c:compiletrack`.

Run from the repository root.

~~~powershell
python -m tools.native_ready.track assets --editor
python -m tools.native_ready.track assets/DEFAULT.TRK --json
python -m tools.native_ready.track.catalog --check
python -m tools.native_ready.track.machine --assets assets
python -m unittest tests.test_native_ready_track_model tests.test_native_ready_track_machine -v
python tools/context.py build_track_object --asm --symbols
python tools/context.py track_setup --asm --symbols
~~~

## Native recommendation

Keep packed TRK I/O at the boundary. Import editor-cell coordinates into a shared terrain grid and
resolve every participating tile to an explicit element anchor. Give visual shapes, footprint, local
collision model, path blocks and guide signs typed IDs. Give path records explicit geometry for both
traversal directions and explicit sign vectors. Preserve cache ordering and start/finish semantics
in the faithful profile. A native editor can support richer anchors, larger maps and different
placement policies through its own format, with legacy export validation before packing. Provide a
deterministic, explicitly versioned opponent branch-weight policy. The DOS memory-spill behavior can
be measured with replay or loader state when a particular historical result needs reproduction.

## Remaining unknowns

- **UNKNOWN — opponent branch weights in complete normal starts.** The live read and its sensitivity
  to bytes outside the allocator extent are proven. The local probe controls those bytes, so it
  leaves the distribution of incidental weights in actual DOS races open. Capture the allocated OPP
  archive segment and chosen `td3` on forking tracks across opponent profiles and cache states. Raw
  resource spans are safe for static analysis and an explicitly versioned deterministic policy is
  safe for independent native modes. Faithful reproduction of historical opponent choices on every
  fork needs the live evidence.
- **UNKNOWN — dead-end penalty search and extreme cache limits.** The successor arrays expose 15
  actual dead ends and the source can index through `FFFF`, but runtime exposure and the selected
  recovery state were outside the compile probe. Run `findcar` with realistic anchors near each dead
  branch and instrument the original main loop. Explicit missing successors are safe for analysis
  and an editor. The unresolved effect can matter to original replay fidelity on a subset of routes.
- **UNKNOWN — malformed and extended TRKs.** All local assets have defined terrain and valid
  continuation bounds. Original editor/renderer accesses after malformed footprints and arbitrary
  byte values can reach unrelated memory. The checked model reports these inputs and the raw bytes
  remain safe to preserve. Defining extensions before native export is still possible. Exact replay
  of unsupported malformed files would need bounded machine cases for each intended extension.
- **UNKNOWN — terrain trailer provenance.** The placement and all-zero local values are established.
  The editor save path includes the byte, while inspected runtime readers of terrain address only
  the grid. A deliberate trailer mutation compared through load, edit, save and replay would
  distinguish preservation from use. Round-tripping the byte is safe and this does not block the
  next milestone.
