# Vehicle units and frames

Use these conventions to interpret a snapshot or implement the equations in [physics-model.md](physics-model.md). Addresses are decimal load-image offsets before relocation. Evidence labels apply to the following paragraph or table.

## Coordinates and clocks

VERIFIED_SOURCE — `include/{types,math3d,car}.h`, `game/carsim.c:initcar, movecar, findcar`, `game/trkscene.c:getpinfo`. One frame here is one simulation step at f = 10 or 20 Hz. A gravity substep is 1/20 s in both cases. Define W as one integer world coordinate and P as one fine position count.

| Quantity | Representation | Interpretation |
|---|---|---|
| World position, previous position, intermediate wheel positions | signed 32-bit triples | 64 P/W, sample with arithmetic shift six, including for negative Y |
| Tile | 1024 W = 65536 P | column = X >> 16, road map row = 29 − (Z >> 16) for fine coordinates. Terrain and road use different row lookup arrays |
| Wheel relative offsets, wheel motion | signed 16-bit triples | P, even though the same VECTOR type carries W elsewhere |
| Wheel contact history 1, body probe history 2, waypoints, plane origin, collision dimensions | signed 16-bit | W. Waypoint Y = −1 often suppresses the vertical difference |
| Wheel fall step | signed 16-bit | downward P per gravity substep. No independent persisted 3D velocity |
| Steering, slip, yaw, pitch, roll | signed 16-bit | 1024 counts/turn, 256/right angle, radians = counts × π/512. The stored steering input is scaled again before rotation |
| car_speed, car_speed2, car_lastspeed | unsigned 16-bit | Q8 mph. First is engine-coupled speed V, second is motion speed Wv. They can diverge. car_speeddiff is a signed word |
| car_currpm, car_lastrpm | signed 16-bit storage | whole rpm. Some comparisons and the RPM helper use unsigned words |
| game_speed_frame_sum | signed 32-bit | accumulated Q8 mph samples. game_frame and game_penalty are unsigned 16-bit step counts |
| Rotation coefficients, plane normal | signed 16-bit | 16384 per unity for matrix terms, 8192 divisor for plane dot products |

VERIFIED_FORMAT — all 11 local CAR*.RES simd records have wheel order (−X,+Z), (+X,+Z), (+X,−Z), (−X,−Z), consistent with front wheels 0 and 1 in `movecar`. Y is up, the unrotated car moves toward +Z and increasing X advances the map column. DERIVED — algebraically use the right-handed basis X × Y = Z and column vectors with the rotation signs below. With +Z viewed as forward and +X drawn to screen right this is also commonly described as a left-handed view convention. The equations specify the signs independently of graphics API nomenclature.

## Fixed point transforms

VERIFIED_SOURCE — `lib/mathres.ASM:_intsin,_intcos`, `lib/gfxres.ASM:_fixedmult,_intatan`, `lib/matrot.c:xformx,xformy,xformz`, `lib/fontmat.ASM:_mat_vec,_transmult,_mat_invert`, `game/polygon.c:INIT_MATRIX,makematrix`. For signed word reduction S and arithmetic shift >>, define

```text
sinQ(a) = sign by quadrant × round(16384 sin(i π/512))
i = a & 255 for quadrants 0,2, else 256 − (a & 255)
cosQ(a) = sinQ(a+256)
F(a,b) = S((S(a) S(b) + 8192) >> 14)         fixedmult, ties toward +infinity
M(a,b) = S(S(a) S(b) >> 14)                  matrix term, floor
(A v)i = S(Σj M(Aij,vj))                     likewise for each matrix product cell
```

VERIFIED_MACHINE — `test_tables_and_polar_origin` checks the two 257-entry tables against analytic samples in the locked image. `fixedmult` at 131140 uses the extra carry. `mat_vec` at 141550 drops each product's low bits before adding. The native counterparts are `port/sincos.c`, `port/matrix.c` and `port/polang.c`. Matrix storage order is 11,21,31,12,22,32,13,23,33. `transmult(R,L,out)` writes L R. The guest stores partial products immediately when inputs and outputs alias. `mat_invert` at 141938 transposes, including a special in-place case.

VERIFIED_SOURCE — writing c,s for cosQ,sinQ and 1 for 16384, the rotations and the exact grouping of matrix products are

```text
X(a) = [1 0 0 / 0 c −s / 0 s c]
Y(a) = [c 0 s / 0 1 0 / −s 0 c]
Z(a) = [c −s 0 / s c 0 / 0 0 1]
makematrix(z,x,y,0) = Y(y) (X(x) Z(z))
makematrix(z,x,y,1) = Z(z) (X(x) Y(y))
(yaw,pitch,roll) = car_rotate.(x,y,z)
B = makematrix(−roll,−pitch,−yaw,0)         body to world
L = makematrix( roll, pitch, yaw,1)         world to body
```

Zero axes modulo 1024 are elided. `INIT_MATRIX` populates four cardinal Y matrices. Returned pointers can designate mutable scratch, so copy B before another call. DERIVED — yaw +256 sends forward to −X. A positive stored pitch lifts the nose. A positive stored roll lowers the +X side. L and B invert one another only in ideal arithmetic. Applied as three individual rotations they give different quantization from a precomposed matrix.

VERIFIED_SOURCE — `lib/gfxres.ASM:_intatan` at 125518, `lib/timerint.ASM:_inthypot` at 131254 and `lib/polarrad.c:int3dhypot` at 125448. For ordinary nonzero pairs without −32768, A(a,b) approximates atan2(a,b) in turn counts.

```text
m = min(|a|,|b|), n = max(|a|,|b|)
i = floor((floor(65536 m/n)+128)/256)
t = round(512 atan(i/256)/π)                  equal magnitudes use t=128
t ← 256−t if |a|>|b|, then t ← 512−t if b<0
A = −t if a<0 else t
h = min(|A|,512−|A|)
R(a,b) = floor(16384 |b| / cosQ(h)) if h≤128, else floor(16384 |a| / sinQ(h))
R3(x,y,z) = R(S(R(x,y)),z)
```

VERIFIED_MACHINE — the zero pair returns incoming AX in `intatan` for both tested seeds. VERIFIED_SOURCE — `port/polang.c` chooses zero. NEG of −32768 remains negative in the signed compare, then DIV is unsigned and may fault. For radius the actual numerator is the unsigned interpretation of the signed doubleword (absolute word shifted left 16 then arithmetically right two). Preserve guest faults separately from normal geometry.

## Speed, distance and physical interpretation

VERIFIED_SOURCE — `game/carsim.c:movecar,moveplayer,doengine`, `game/frontend.c:evaluation` (mph label), `game/rpmrand.ASM:_calcrpm` at 40390. Each moving wheel gets the following nominal path length before steering, quantization and collisions. There is no division remainder carried to the next tick.

```text
D = floor(Wv × 1408 / (768 f)) P per step
sum' = sum + Wv_after_movement
displayed mean mph = (sum / U16(game_pEndFrame+elaptm1)) >> 8, or 0 on zero denominator
rpm = max(idle, floor(V ratio / 65536)) when engaged
```

Use the stored race snapshot for display. A crash inside movement can snapshot before this step's addition. The top-speed comparison runs for either engine before grip and collision losses. The sum is a speed integral proxy. Actual travel is the sequence of committed centers, with clamping, wheels, shifts and early returns all contributing.

DERIVED — at 1 nominal mph, the unrounded displacement rate is 256 × 1408 / (768 × 64) = 22/3 W/s. Using 1 mph = 0.44704 m/s yields 0.06096 m/W, 0.0009525 m/P and 62.42304 m/tile. Ideal integrated distance is 0.44704 × sum / (256 f) metres at constant f. One speed count per step corresponds to 0.44704 f / 256 m/s². Free fall adds 21 front or 15 rear P/substep², equivalent to 8.001 or 5.715 m/s² in isolation. Body reconstruction and pitch feedback change the world trajectory. The numerical gear factor is ratio/256 rpm per mph, not a pure mechanical gear ratio. The torque bin is 128 rpm. Steering counts convert to actual front-wheel rotation only through handling and the signed shift by two.

## Record decoding

VERIFIED_FORMAT — `tools/native_ready/physics/powergear.py:records` and `model.py:Setup.from_simd` decode all 11 local records. In a little-endian CAR*.RES read n = u16 at 4, find the zero-based four-byte ID simd in the array at 6, and add its u32 offset at 6+4n+4i to 6+8n. VERIFIED_SOURCE — `include/carstate.h:SIMD`, `game/carsim.c:getsimdata` at 40098, and consumers in [the step model](physics-model.md). Hex offsets relative to that resource follow.

| Offset | Meaning |
|---|---|
| 00,01 | gear count byte, opaque byte |
| 02,04,06 | u16 mass divisor, s16 brake in delta counts, s16 idle rpm |
| 08,0A,0C | u16 downshift, upshift, maximum rpm |
| 0E,1C | seven u16 factors and seven pairs of s16 knob coordinates. Index zero provides the neutral row |
| 38,3A,3B | s16 aero coefficient, u8 idle torque, 104 u8 torque samples |
| A3,A4,A6 | opaque byte, s16 base grip, seven opaque words |
| B4,C0 | six s16 grip factors for surface classes 0-5 (B4..BF; factor 5 at BE is the water grip that mixed surface 5 reads), then eight raw bytes C0..C7 to preserve. VERIFIED_MACHINE: original `update_grip` at load offset 0x07FD6 returned 749 for the mixed-water fixture in `tests/test_native_ready_formats_dependencies.py` / `tools/native_ready/formats/records.py` |
| C8,D0,D2 | four s16 box parameters (half X, height, half Z, reach) in W, separate car height, four s16 XYZ wheel vectors in P. Movement replaces wheel Y |
| EA,128,1FE | steering dots, speed and tachometer display geometry. Each instrument has a center, count and point bytes |
| 304 | runtime far pointer slot, replaced with the generated drag table. Never interpret as an asset address |

## Reproduce

From the repository root with the local assets and build/python installed, run

```powershell
python -m tools.native_ready.physics.powergear
python -m unittest tests.test_native_ready_physics_machine -v
python tools/context.py movecar --asm
```

## Native recommendation

Keep distinct types for W, P, Q8 speed, angles and RPM. Use explicit word arithmetic and separate rounded and floored products. Convert to floating point at telemetry or display boundaries. Initialize the cardinal cache before the first vehicle step.

## Remaining unknowns

UNKNOWN — SI calibration of mass, torque, brake, grip and resistance. Record decoding and the verified update equations give products and ratios, with no independent measurement of force, tire radius or rotational inertia. This matters for tuning a dimensioned replacement. Original authoring notes or independently measured physical constraints would be needed. Raw integer parameters are safe for classic simulation and do not block it. A unique SI drivetrain model remains underdetermined.
