# Collision model

Recover the DOS track-contact geometry, its numeric representation and its handoff to vehicle
simulation.

## Collision resources and spaces

**VERIFIED_SOURCE.** The collision query starts from a geometry-coordinate position, picks the world
cell, resolves the logical element and classifies an already translated local point.
`game/trkscene.c:getpinfo` uses current and comparison positions for surface bounds and wall
crossings, and updates the chosen plane index, height bias, origin, wall record and contact surface.
`game/carsim.c:movecar` supplies the old wheel position as the comparison point for its new wheel
position. Use [track-model.md](track-model.md) for editor/world row and footprint transforms. Wheel
simulation stores positions in 1/64 geometry-unit subunits. Geometry vectors, plane offsets and wall
records are signed words. Y points up. Yaw has 1024 units per turn.

**DERIVED.** The nominal movement rate and dashboard mph convention give a geometry unit of
0.06096 m and a tile of 62.42304 m. Faithful collision works directly in geometry units.
See [physics units](physics-units.md).

**VERIFIED_FORMAT.** The local `GAME.PRE` decodes to an archive with a `plan` chunk of 18,224 bytes
and a `wall` chunk of 1,146 bytes. That is 536 plane rows of 34 bytes and 191 wall rows of six
bytes. `game/race.c` binds the two chunks directly on race entry. `include/matrix.h:PLANE` and
`include/track.h:WALLREC` fix the little-endian layouts below. Decode these records from the user's
installed archive at startup. The table contents have their own physical-model identity and are
independent of vertices in GAME1/GAME2 meshes.

| Plane offset | Signed words | Meaning |
| --- | ---: | --- |
| 0 | 2 | Stored yz and xy tilt words, also used in a heading/rotation reuse check |
| 4 | 3 | Local origin as x, y, z |
| 10 | 3 | Normal components as x, y, z in Q13 |
| 16 | 9 | Q14 orientation matrix |
| Wall offset | Signed words | Meaning |
| 0 | 1 | Orientation used to compute facing angle |
| 2 | 2 | Local x/z anchor |

**VERIFIED_SOURCE.** The plane resource contains 134 families of four rows. Family 0 uses index 0.
For a selected positive family F use `4*F+q`, where `q=0,1,2,3` for element angles `0,768,512,256`
respectively. The rows already contain oriented normals, origins and matrices. Both the element and
terrain branches can select a family and the terrain branch can change the angle. A valid position
outside the grid takes the default ground family with no wall. The main race clamps the vehicle
center in x and z, with a lower limit of 60 geometry units and a threshold of 30,660 at the high
end. If above the threshold it stores one subunit below it. The render fence is a boundary visual
assembled in the scene pass. The center clamp enforces the vehicle boundary. Sources are
`game/trkscene.c:getpinfo`, `game/render.c:drawworld` and `game/carsim.c:movecar`.

## Fixed-point plane equation

**VERIFIED_SOURCE.** Let `O=(ox,oy,oz)` and `N=(nx,ny,nz)` be the selected stored row. Add the
element world origin x/z to O. Add `hgthgt` to its y. For a geometry point P, subtract that
translated origin using word-width arithmetic to obtain `(dx,dy,dz)`. Then:

~~~text
plane_index < 4: d = dy
otherwise:       d = trunc_toward_zero((nx*dx + ny*dy + nz*dz) / 8192)
~~~

Products and their sum use the DOS signed-long representation. The result is a signed word. Use
explicit conversions in a faithful implementation, especially where a signed short or long wraps. A
floating-point native representation is `N/8192 · (P - translated_O)` in geometry units. A positive
d is on the oriented normal side, which can point downward for an inverted contact. The actual
solver uses the stored matrix along with the normal. Its Q14 multiply/round rules differ from the
dot-product division. `plane_distance` uses `plncurrptr` if asked for the current index, and
otherwise fetches the row from `g_planlist` while keeping the same contact origin and height bias.
Sources are `game/carsim.c:plane_distance,vec_normalInnerProduct,move_on_plane` and
`lib/gfxres.ASM:_fixedmult`.

**VERIFIED_MACHINE.** Original `plane_distance` at load `0x09926` was called with the decoded local
`plan` rows, translated origin, both pointer lookup arms and both signs of projection. Seven cases
returned `239,34,26,-9,192,152,95` at indices `0,12,13,14,186,341,535` respectively. The negative
slope case distinguishes truncation toward zero from a bare arithmetic right shift.

## Contact selection

**VERIFIED_SOURCE.** `getpinfo` starts with family 0, contact class 4, wall ID -1 and zero hill
height. Terrain 1 selects water across its tile. Codes 2–5 test a rotated diagonal half; code 6 adds
450 to base height. Codes 7–10 select family 3 if the element did not pick a nonzero family. Outer
hill corners 11–14 select family 4 on one side of their diagonal. Inner hill corners 15–18 select
family 5 on one side and set the plateau height on the other. The start of the query reads terrain
at the physical cell even when that cell is a continuation. The finish of the query adds
`((z^x)>>8)&1` on grass and 2 otherwise. The machine world-row probe observes 452 for an asphalt
road on a hilltop.

**VERIFIED_SOURCE.** Physical model numbers select procedural footprints and record families. The
table below describes the dispatch of `game/trkscene.c:getpinfo`. The catalog links each descriptor
to its exact model and gives plane-family and wall-ID ranges. Intermediate switch values and default
branches matter for faithful behavior.

| Model | Geometry and selection |
| --- | --- |
| 0 | Start/finish straight, with special gate families 131 and 132 at the positive-x side in input mode 0. |
| 1–9, 12 | Surface masks on the ground plane. Straight uses `abs(x)<120`, crossing uses either axis, and corners use integer radial bands. The small corner radius test is strictly between 392 and 632 around the local corner center. The large corner band is 1416–1656. Splits combine straight and arc branches. |
| 10–11 | Elevated approaches with interpolated lateral bounds or a fixed 360-wide half extent. Model 10 switches between flared, flat-contact and raised-contact regions. Family 1 models a raised road contact of local y 24, and wall records `BA..BD` model approach edges. |
| 16–17 | Ramps, family 3. Depending on current and next positions, use side-wall IDs `64/65` or edge IDs `66/67`. Model 16 disables the ordinary below-plane test on one side of local z zero. |
| 18–22 | Elevated decks, crossing and arcs. Family 2 has local y 450. Several cases enter deck logic only above `y-hgthgt > 390`. Model 22 can select the low transverse road surface beneath the deck. Model 20 enters deck logic directly. Model 21 uses an annulus and selects inner/outer wall segments by angular bucket. |
| 23–26 | Banked entry wedges, banked straight and banked curve. Entry pieces select among ten plane families using z bands and a local diagonal test. The curve has 18 angular segments with an outer wall test. |
| 27 | Loop. Two six-family arcs, reversed in the high region. The selector checks z bands, interpolated x bounds and height gates. A low/base region can return an ordinary road surface on the flat plane. |
| 28 | Tunnel. Ordinary road under the roof, with side/end walls. At height 144 or above, inside the x envelope, selects roof family 133. |
| 29–31, 35 | Pipe obstacle, pipe, half-pipe and horizontal corkscrew. X bands, elevation and local z choose pipe planes or walls. The half-pipe adds a central cutout region and the horizontal corkscrew enables a selected plane only within that arc's z interval. |
| 32–33 | Opposite-handed up/down corkscrews. Each uses 26 plane families, a mirror convention and classified walls. An angular bucket selects the rising section. Ground approach and elevated exit can select their own end families. |
| 34 | Barrier on a straight road. Two local rectangles around diagonal-offset posts choose wall IDs `8D..94`. |
| 64–74 | 64 falls through with ordinary terrain contact. Scenery models 65–70 use oriented box-like wall envelopes with individual height limits. Models 71–74 contribute auxiliary body-contact points through `getwpinfo`. |

**VERIFIED_SOURCE.** A chosen wall ID describes an oriented vertical constraint, with the upper and
lower height tests tracked separately. `getpinfo` rotates and translates the stored wall anchor like
an element point and computes `(-wall.orientation+element_angle+wall_orientation_state)&1023`.
`movecar` tests the selected plane distance against the wall interval, transforms old and current
x/z through `-facing-256`, and uses the segment's crossing of local z=0. It splits the intended
travel at the wall and updates direction or crash state. Contact height, which side of the wall the
wheel approached and recent speed affect the outcome. Sources are `game/trkscene.c:getpinfo` and
`game/carsim.c:movecar`.

**VERIFIED_SOURCE.** Wheel travel starts from the previous car orientation or the applicable plane
orientation. Unsupported wheels accumulate fall step. Normal distance over 12 along the gravity path
can clear a wheel's contact class to 0. Distances below zero lead to a plane-local segment test and
projection. The solver transforms back using the stored matrix. Near an underside, `test_pln==0`
makes crossing and near/fully-below cases take different paths, including a return to the flat plane
for a wheel already well below. Impact fall step can trigger audio and a crash. Four wheels reaching
water crash the car. A separate body check projects four points at car body height, looks for floor
penetration or signed crossings on the same nonflat plane, and then tests body obstacles. After
contact, the four supported or falling wheel positions and suspension offsets determine the new
vehicle center, heading, pitch and roll. See `movecar` and `doshock` in `game/carsim.c`, plus the
[vehicle physics model](physics-model.md).

## Body, auxiliary geometry and car–car contact

**VERIFIED_SOURCE.** Visual mesh triangles have no direct wheel-contact role. `getwpinfo` returns
separately authored short triples for models 11, 18, 32–35 and 71–74. The templates in
`game/trkconst.c` are represented by a six-byte object or by two-word pairs read in groups of three
words. The byte extents are 6, 48, 12, 12, 12 and 24, giving 1, 8, 2, 2, 2 and 4 points. The routine
applies the footprint origin and descriptor yaw and adds hill height for terrain 6 at the queried
cell. `movecar` compares the car volume with these auxiliary points, with breakable guide signs from
`td19hdl` and with two start-post volumes at ±126 from the start center. The post contact uses the
start heading and hill height. The gate can also affect wheel planes independently.

**VERIFIED_MACHINE.** `getwpinfo` at load `0x0FAE4` (`seg004:1944`) resolves an `FE` child via
editor row `r-1` but uses `r_zp[r+1]` for a two-row piece's z origin. This places its points 2,048
units south of the same piece's parent-origin points. A yaw-zero `55` at (7,10) produced z
coordinates 18,944 and 19,968. Querying the `FE` child at (7,11) produced 16,896 and 17,920 with
identical x/y. `FD` uses the same center-row expression in the accepted routine. Valid
parent-at-row-28 footprints reaching row 29 read the low word of the adjacent `chhtsample` far
pointer as `r_zp[30]`. That word is at DGROUP offset `0x81B8`. In a second fixture, changing the
pointer offset from 128 to 640 changed both child z coordinates by 512, with the track and code
fixed. The ordinary wheel origin logic uses the parent coordinate. Preserve this distinction in a
compatibility model and bound the read at the native interface.

**VERIFIED_SOURCE.** `boxcheck` does a reach gate on all three axes and a 3D integer radius test. It
builds four test corners from the x/z half-extents at each body's local y=0, rotates them and
transforms them into the other body's local space. It checks inclusive x/z bounds and the other's y
interval. It repeats with the bodies exchanged. There is no general separating-axis pass. The same
test supports both car bodies and the point/sign/start-post obstacles with their own extents.
`calccoll` marks both cars as contact-processed, computes the planar difference of their forward
speed vectors, floors its integer magnitude at 10, subtracts a speed penalty from the active car,
sets both wheel displacement headings from the relative heading and reports a hard impact above 30.
The caller crashes both vehicles after a hard impact. Its operand ordering and mutable flags matter
to simulation. Sources are `game/carsim.c:boxcheck,calccoll,movecar,finishgame`.

## Surface classes and grip

**VERIFIED_SOURCE.** `TRACKOBJECT.ss_surfaceType` is an overloaded signed byte. The renderer uses it
as a paint selector. `getpinfo` maps it to a contact class by adding one and flooring the signed
result at one when a road mask succeeds. The model's geometric test, including wall, elevation and
water rules, controls when this value is assigned. A classification belongs to a wheel query, not to
the render material or the whole map tile.

| Class | Contact |
| --- | --- |
| 0 | Airborne or cleared wheel contact |
| 1 | Base road contact |
| 2 | Second road surface, commonly called dirt |
| 3 | Third road surface, commonly called ice |
| 4 | Grass or default ground |
| 5 | Water |

**VERIFIED_FORMAT.** The exercised SIMD grip view has six little-endian words at `0xB4..0xBF`. Ten
local car resources contain `[0,256,192,64,128,0]`. LM02 contains `[0,256,192,160,192,0]`.
**VERIFIED_SOURCE.** The reconstruction declares `sliding[5]`, and the water class 5 reads the first
word of the adjacent `simd_unk3` field. Name that sixth contact slot in the operational
representation. `game/carsim.c:dohandling` sums each wheel's table entry, combines it with the car
grip and compares the scaled sum against demanded grip. Grass wheels also incur a separate speed
deduction scaled by how many wheels are on grass. See [physics-units.md](physics-units.md) for the
other vehicle units and response.
The physics workstream's mixed-water machine probe changed the word at SIMD +0xBE and
observed the corresponding change in grip supply. See [physics model](physics-model.md).

Run the collision and route machine probes from the repository root.

~~~powershell
python -m tools.native_ready.track.machine --assets assets
python -m unittest tests.test_native_ready_track_machine -v
python tools/context.py build_track_object --asm --symbols
python tools/context.py bto_auxiliary1 --asm --symbols
python tools/context.py plane_origin_op --asm --symbols
~~~

## Native recommendation

Use a typed contact result containing chosen surface, family/orientation, translated plane, wall
candidate and underside flag. Decode collision geometry from resource chunks into explicit plane and
wall records. Retain the old integer selection and ordered projections in faithful simulation.
Author visual extensions without changing the collision model IDs for legacy pieces. Use independent
detailed collision geometry for new content when the simulation profile supports it.

## Remaining unknowns

- **UNKNOWN — full selector reachability.** The source dispatch and local resource spans locate
  wheel planes and walls, and the locked-machine probes exercise both plane-distance readers and the
  asymmetric cell lookup. They do not quantify every angular and height boundary, especially
  compound pipe and loop contacts. Sweep mismatches across current and comparison points, recording
  selected family, wall, flags and distance for each model and quadrant. The raw planes and walls
  with source dispatch are safe compatibility inputs. Broad numerical parity across new geometry or
  time-step profiles needs these sweeps.
- **UNKNOWN — physics impact of auxiliary child placement at the last map row.** The machine
  demonstrated the interior displacement and the boundary audio-pointer read. The corpus validation
  does not exercise body motion there. A machine replay of a legal row-29 child across loaded audio
  resource states would determine the effect on driving. A native bounds check can reject the
  out-of-range auxiliary query. High-fidelity treatment of every legal boundary layout depends on
  deciding how to preserve that behavior.
