# Higher-frequency simulation feasibility

Assess an optional simulation clock for stunts_definitive using isolated timing tests and coupled landing and impact trials against the 10 and 20 Hz originals.

## Decision

**Design proposal.** Keep default gameplay at 20 Hz and original replays at their recorded profile. Start enhanced queries at **40 Hz** with authoritative decisions at 20 Hz. In the [coupled landing](#coupled-contact-fixtures), 40 Hz reduced body-height RMS error to 19.76 P from 27.58 P at 120 Hz. The parked-car sweep found the same impact times at either rate. Keep 120 Hz for further testing on fast, curved paths. The choice of a production rate remains open.

The [timing audit](timestep-analysis.md) and [inventory](data/timestep-inventory.json) give source evidence and discrete boundaries. Refer to the [vehicle equations](physics-model.md), [units](physics-units.md) and [collision model](collision-model.md) for the general solver.

## Evidence and experiment

VERIFIED_SOURCE. `game/carsim.c:doengine,dosteering,dohandling,movecar,doshock` and `game/rpmrand.ASM:_calcrpm` define the tested sections. In particular speed normally updates before motion, gear selection precedes travel of the knob, the ratio changes only on a later call, and fall is added before displacement. In the 10 Hz profile only selected sections repeat. Once-per-step grip losses and shock corrections make it unsuitable as a simple half-rate reference.

VERIFIED_MACHINE. `tools/native_ready/timestep/verify.py` calls the locked DOS routines with Unicorn via tools/porting/diffharness. All 972 calls passed, including comparing both full synthetic engine/steering sample streams and the shock stream against original steps. Checks compare speed, speed2, RPM, gear, ratio, knob position, shifting, hold, limiter, steering, offset, target and returned shock height as applicable. Additional vectors exercise individual mechanisms. The flat airborne probe uses the original xformy to initialize the zero-turn matrix, an important prerequisite from polygon.c:INIT_MATRIX. The audit lists offsets and bounds. The comparison covers isolated routine state. End-to-end replay behavior requires separate testing.

**Test design.** Run each rate for 8 seconds with identical initial conditions and piecewise constant inputs. In model.py the synthetic automatic car starts in first at rest, idle 900, up/down thresholds 4400/1600, maximum 7600, ratios 24576/16384/12288, mass 30, brake 320, resistance 24, idle torque 60 and curve max(28,72-index). Knob neutral is (0,0), gears at (-12,-14), (-12,14), (12,-14). Use six seconds throttle then two braking. Grounded engine tests exclude slope, spin, airborne torque, collisions and overrev. The positive powered-delta assertion bounds division semantics. Steering uses this speed with repeating commands 1,2,0,1,0 lasting 400 ms each. Distance is a straight longitudinal integral independent of steering.

Three independent tests run alongside. The shock starts at offset 0 and synthetic target 32 with heights 90,0,-117,-60,0 cycling every 1.5 s, each held 300 ms. Flight starts at Y=0, downward fall=-420, g=21 and lasts two seconds without ground. This probes the vertical component in isolation. The independent coast begins at 120 mph with four type-4 wheels and only handling loss applied. No track, vehicle asset or recording is embedded.

**Candidate approximations.** For f > 20 use n=f/20 and h=1/n. Call the shift and limiter countdown logic at phase 0 every n substeps. Re-evaluate quantized drag, torque bins, RPM and steering decisions every substep. Keep speed and angle fractions, distribute the rounded force by h, and use updated speed for fractional travel. Recompute the shock branch on held height, scaling its additive changes by h. Apply a real-valued root to coasting loss. Flight uses the calibrated map below. Rational arithmetic isolates integration error in most channels. The exponential test uses binary64. The more conservative proposal later keeps additional branches at 20 Hz.

## Measured trajectories

DERIVED from the experiment. Compare signed errors at common interval ends, 80 samples for 10 vs 20, 160 for higher rates vs 20. Flight compares 20 or 40 endpoints. No interpolation across events. Each cell gives RMS / maximum absolute error. Values are rounded for display.

| Hz | Speed mph | RPM | Steering counts | Travel W |
|---:|---:|---:|---:|---:|
| 10 | 0.18759 / 0.30859 | 139.230 / 1229 | 0.698 / 2 | 6.538 / 10.234 |
| 20 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 40 | 0.05008 / 0.08594 | 4.308 / 8 | 0.148 / 1 | 3.514 / 5.724 |
| 60 | 0.06242 / 0.10547 | 5.425 / 10 | 0.179 / 1.333 | 4.827 / 7.802 |
| 120 | 0.06580 / 0.11589 | 5.811 / 11 | 0.667 / 3 | 5.936 / 9.558 |
| 240 | 0.06784 / 0.12077 | 5.997 / 12 | 0.645 / 2.917 | 6.489 / 10.434 |

| Hz | Free Y W | Shock offset counts | Type-4 coast mph |
|---:|---:|---:|---:|
| 10 | 0 / 0 | 93.182 / 180 | 25.503 / 29.977 |
| 20 | 0 / 0 | 0 / 0 | 0 / 0 |
| 40 | 0 / 0 | 3.625 / 14.500 | 0.08530 / 0.11965 |
| 60 | 0 / 0 | 2.417 / 9.667 | 0.08530 / 0.11965 |
| 120 | 0 / 0 | 3.625 / 14.500 | 0.08530 / 0.11965 |
| 240 | 0 / 0 | 3.625 / 14.500 | 0.08530 / 0.11965 |

DERIVED. The gear sequence is 1,2,1. To compare the decisions, timestamp the **start** of the update that changes the field. The model CSV timestamps the **end**. Subtract 1/f from the printed endpoint time.

| Hz | Gear select up / down, seconds | Ratio engage up / down, seconds |
|---:|---:|---:|
| 10 | 4.50 / 7.20 | 4.80 / 7.50 |
| 20 | 4.50 / 7.15 | 4.75 / 7.40 |
| 40, 60, 120, 240 | 4.50 / 7.15 | 4.75 / 7.40 |

DERIVED. A 28-unit leg needs ceil(28/12)=3 advances or ceil(28/6)=5. The next call changes ratio. Thus identical upshift selection still gives a 50 ms difference. The 10 Hz RPM peak error occurs in a comparison that includes different shift phases. In this experiment all enhanced candidates agree on canonical gear and ratio samples. Faster force evaluation can change a future threshold crossing, so agreement is conditional. At eight seconds the type-4 coast ends at 34.13281 mph at 10 Hz, 9.77734 at 20 and 9.65769 for the root candidates. The 120 Hz drive ends at 1771.722 W vs 1774.109 W at 20. Endpoint error alone hides the larger intermediate excursion.

## Exact relationships and where they fail

**DERIVED, constant inputs.** Express all velocities in reference units. For a held speed V in Q8 mph the unrounded displacement per interval is V*1408/(768*f) P. Store the integer numerator remainder after division and add it next time. Use signed, explicitly defined quotient and remainder rules for rotated axes. Keeping the remainder recovers average velocity but removes the original per-frame floor. For exact legacy travel distribute the already floored reference total instead. Reset or transform world-space residuals on a positional discontinuity. Never release old penetration fractions after a teleport.

**DERIVED, integration order.** Let d be a constant speed change per reference step and k=1408/15360. Legacy straight travel before flooring is k(V+d). Explicit Euler using old speed differs by -kd. n equal kick-then-drift substeps travel k[V+d(n+1)/(2n)]. The difference is -kd(n-1)/(2n) even with perfect arithmetic. The legacy speed change is sampled explicitly from old state, but travel uses the new velocity, a semi-implicit order. With frozen forcing a fractional interval from current V can use k[hV+d*h*(h+1)/2] and V'=V+hd to reproduce the unrounded reference endpoint. This is a possible calibration. The measured powered drive uses ordinary substep transport and resamples force, so its reported errors include that change.

**DERIVED, free fall.** Let v be stored downward fall in P per reference tick. For g=21 or 15 and Y positive upward, the unique quadratic through the constant-kick samples under constant acceleration is

~~~text
v' = v + g*h
Y' = Y - v*h - g*h*(h+1)/2
~~~

Composition adds interval lengths since the cross term is g*h1*h2. One interval gives the 20 Hz map, two give the 10 Hz pair. The implied continuous downward velocity at a sample is 20(v+g/2) P/s and acceleration 400g P/s^2. The half-kick shift accounts for the semi-implicit bias. This is a chosen continuous interpolation of known samples. It does not identify a real gravity constant for the chassis. Apply the same sign-adjusted law to upward debris velocity with g=19. At k=19 and 20 reference steps the probe reaches 3990 P. It returns to Y=0 at k=39 and reaches -420 P at k=40. A contact query after each fractional step would change the arc near landing.

**DERIVED, smooth damping.** For a held affine map x'=a*x+b with 0<a<1 use x*=b/(1-a), then x' = x* + a^h (x-x*). For a near one a stable change is (x-x*) times expm1(h log(a)), using log1p(-1/d) for surface loss. For a=1 distribute the addition. Player tilt has a=1/2 and equilibrium equal to the held truncated forcing before division. With constant equilibrium T and nonzero tilt, the sum of updated tilts over h ticks extends to h*T+(x-T)*a*(1-a^h)/(1-a). Subtract this from slip only within that branch. At zero switch back to the original event map. Fractional roots cannot reproduce signed floor, zero snaps, the small-value dead zone of integer speed loss or the switch to a different surface. Applying the full decay six times at 120 would turn 15/16 into about 0.679 per reference tick.

### Quantization and contact controls

DERIVED from quantization.py. One second at 60 mph covers 28160 P. The flight control separately compares ordinary kick-then-drift to the calibrated map after one second, first with exact arithmetic, then truncating each change of fall while retaining fractional Y. The 10 Hz control deliberately tries a single double kick to show why the historical pair matters. The last column samples an artificial stationary slab spanning [10,14] W along straight travel, starting at zero. This counterexample tests endpoint sampling in isolation. It omits boxcheck geometry.

| Hz | Travel P lost by per-step floor | Ordinary Euler Y error P | Integer kick Y error P | Endpoint sees slab |
|---:|---:|---:|---:|---|
| 10 | 0 | -210 | -210 | no |
| 20 | 0 | 0 | 0 | no |
| 40 | 0 | 105 | 310 | yes |
| 60 | 20 | 140 | 140 | no |
| 120 | 80 | 175 | 780 | yes |
| 240 | 80 | 192.5 | 2000 | yes |

DERIVED. A higher endpoint frequency can still miss a feature seen by a slower phase. A straight sweep would see the slab in all six runs. At 245 mph unrounded travel is about 89.83 W per 20 Hz step, 14.97 W at 120 and 7.49 W at 240. Even 240 cannot guarantee small-object contact. In `movecar` some tests use crossings, others only endpoints. Increasing every query and reapplying every response conflates detection with repeated impulses.

## Coupled contact fixtures

The [contact results](data/enhanced-contacts.json) separate original observations from research models. The measurements address PH-05 in the [unknowns register](remaining-unknowns.md). The prescribed speeds and synthetic geometry cannot determine terminal speed, loop limits, grip limits (PH-03) or SI parameters (PH-04).

### Original execution and scope

VERIFIED_MACHINE. [machine.py](../../tools/native_ready/enhanced/machine.py) uses the diffharness lock check, relocations and symbol map with Unicorn. Each trial starts a fresh image, builds four cardinal caches with the guest's `makematrix` and `xformy` and binds the local GAME.PRE plane and wall chunks. The track adapter supplies the ordinary row and column tables. The observer retains guest RAM and stack between far calls, SS = DS, entry SP F000h, with 200,000 instructions and one second allowed per call. No native trace supplies an expectation.

VERIFIED_SOURCE / VERIFIED_MACHINE. These are isolated calls to `game/carsim.c:movecar` (load 04DA2) with real `game/trkscene.c:getpinfo` (0E1A0), `plane_distance` (09926), `boxcheck` (09074) and all nested responses. Step player first, then the parked opponent when enabled. Advance frame, reset audio flags to 1 per call, suppress device dispatch with `inrepflg` and keep invoking the mover through rest. There is no engine, AI, route, end-delay exit or debris animation. Crashes can allocate debris. This protocol exercises motion after a full race might already have stopped updating a car.

| Original load offset | Measurement |
|---|---|
| 051A2, 0525A | Begin a wheel pass, then record wheel index, selected plane, base height, initial signed distance and wall ID for each query, including abandoned passes |
| 054E5, 056F9, 05CE8 | Wall threshold, height after optional fall before repair, incident fall word before clearing on support |
| 05E6A, 05E6D | Check height and index before `doshock` (085F6), then read signed AX. The routine can overwrite its argument |
| 06531, 08466, 095E6, 09A2C | Pair overlap, `calccoll` entry, `finishgame` requests and `init_explode` owner with draw cursor |
| 09E7B, 1E64E | Count `game/rpmrand.ASM:_myrandom` calls and reject unexpected MSC `rand`. Record the six-byte seed after each mover |

**Fixture definition.** One marked cell at world indices (10,10), center (10752,10752) W, otherwise empty flat terrain. Local X,Z are relative to that center. Wheels in index order use (−16,32), (16,32), (16,−32), (−16,−32) W. The collision record is (22,24,40,48) W for half width, height, half length and broad-phase reach. Seed bytes are 3,5,7,11,13,17 decimal. Each run lasts eight seconds. Controls at 20 Hz are hold current speed and direction, then force both speeds to zero from the stated tick. A hit can change the held state. The 10 Hz guest samples every second command, with both stop times exactly representable. Neither fixture applies steering.

### Four-wheel landing

**Fixture definition.** Start airborne over straight pavement (code 4), local position (0,4800,−12800) P, yaw/pitch/roll (0,22,75) counts, 12 mph, four falls of −90 P per 20 Hz tick, offsets and targets zero. Stop at 2 s. The initial rise and unequal gravity produce a pitched descent. Use two event definitions. The [vehicle lab](physics-experiments.md) registers the first nonzero surface. Here *support* means a wheel reaches signed height ≤0 and the guest clears fall. Times label the ends of steps, with no interpolation.

VERIFIED_MACHINE. All four wheels query plane 0 with base 2 W. A wheel can carry surface 1 up to 12 W above that plane. Support order is 1,0,2,3, with distinct steps in both profiles. No RNG calls occur. Each first support produces audio bit 32, a shock return of 512 P and new offset 256 P. For example, on step 24 at 20 Hz the four heights are [9,−5,13,27] W and returns [384,512,384,384] P. Wheel 1 arrives at fall 414. Its offset 384 exceeds the depth 5, so `doshock` takes its zero-height branch.

| Hz | First surface steps by wheel | First support steps by wheel | Incident falls by wheel | Heights at each wheel's own strike, W | First support Y, pitch, roll |
|---:|---|---|---|---|---|
| 10 | 12,11,13,14 | 13,12,14,15 | 456,414,330,360 | −5,−5,−6,−10 | 1681,−38,55 |
| 20 | 24,22,25,26 | 26,24,27,28 | 456,414,315,330 | −4,−5,0,0 | 1641,−38,57 |

VERIFIED_MACHINE. Both rates first show a surface at 1.100 s and support at 1.200 s. In the final (6,8] s, X,Y,Z ranges are (19,0,19) P at 10 and (78,36,78) P at 20. Final poses are (29,528,−1356) P with (1021,0,0) angles and (−183,543,−1825) P with (1021,0,−2) respectively. All final fall and offset words are zero. Zero speed does not guarantee a stationary refit. At the stationary plane corrections the reader probes at 058A3/059CF/05B7D observe seven angle reads at 10 and fourteen at 20, all zero in this stack history. This does not resolve other callers' stack residue.

**HYPOTHESIS, landing model.** [landing.py](../../tools/native_ready/enhanced/landing.py) advances all four wheels from the same previous basis and offsets. For n=f/20 it uses 294912 subdivisions per P, Q30 axes, the calibrated fall law above when initial clearance reaches 1 W, and a single upward projection for negative clearance. Each substep samples whole W before repair and resets fall on support. Add each shock return plus 384 P along body up. Average the four lifted points, normalize front minus rear, use its cross product with right minus left for up, then rebuild right. This couples the next wheel heights to heave, pitch and roll. The orthogonal fit, projection and fractional travel replace the guest's angle snaps, clipped penetration path and matrix floors. Errors include all these changes. Display angles use rounded atan2 and never feed back.

| Shock policy | Experimental treatment |
|---|---|
| `clocked` | Keep old lift between boundaries. Pass the minimum sampled height per wheel in each 50 ms interval to the integer map once at its end |
| `scaled` | Divide extension min(192,h), recovery limit 128 and each compression increment by n. Preserve the −288 branch test, three-quarter floor and ±384 bounds |
| `entry` | Same extension and recovery. Apply the full negative compression branch only on entry, keep projecting persistent penetration |
| `repeat` | Apply the entire original shock map after every substep, including persistent depths |

DERIVED. Compare with the original 20 Hz run at common endpoints in (1,2] s. Offset RMS pools all four wheels. Each row uses `clocked` except the last three Y columns, which show the competing policies' RMS. Y and offset units are P, angles are turn counts. The first two times are milliseconds from launch.

| Hz | Surface / support ms | Support steps 0–3 | Y RMS / peak | Pitch / roll RMS | Offset RMS | Y scaled | Y entry | Y repeat |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 40 | 1075 / 1175 | 51,47,54,56 | 19.76 / 38 | 1.52 / 3.24 | 20.63 | 34.33 | 34.33 | 28.02 |
| 60 | 1083.33 / 1166.67 | 77,70,81,84 | 22.65 / 47 | 1.94 / 4.09 | 29.11 | 41.03 | 41.28 | 31.82 |
| 120 | 1075 / 1158.33 | 154,139,162,168 | 27.58 / 56 | 1.95 / 5.04 | 29.13 | 48.33 | 48.33 | 34.13 |
| 240 | 1070.83 / 1158.33 | 307,278,324,336 | 33.76 / 62 | 1.99 / 5.14 | 29.14 | 50.34 | 50.34 | 61.56 |

DERIVED. The clocked first support occurs between boundaries with lift 384 P. At 1.200 s all four rates return 512 P on wheel 1, with Y 1622,1625,1638,1646 P respectively. The 120 Hz sample is closest at this instant. Over the full landing window 40 Hz is closer in all four RMS measures. Each clocked run ends with zero offsets and fall, no whole-P position range over (6,8] s and Y 552,553,555,557 P respectively. These runs miss the guest's late drift. At 240 Hz `repeat` makes 192 wheel reentries in that tail, Y spans 2 P and final rear falls are both 4 P/tick. Matching the first 512 P return alone is a poor test of recovery. The scaled and entry policies have similar errors here because high positive offsets initially suppress the negative branch.

### Simultaneous wall and parked car

**Fixture definition.** Start at (146,−196) W in XZ, Y 480 P, zero angles, 40 mph, zero falls. Park the second car at (174,−115) W at the same height and attitude. Stop at 100 ms. Wheel 0 is 14 W short of the near barn wall (element 159, model 65, wall 161 at Z −150 W), while the boxes have 1 W of longitudinal clearance. Both are reachable in the same original step. In the `tie` control move only the parked car to Z −102 W, giving equal 14 W gaps. This distinguishes simultaneous processing in a discrete step from equal continuous times of impact.

VERIFIED_MACHINE. On step 1 (100/50 ms at 10/20), wheel 0 selects wall 161 at height 0 on plane 0 with base 1 W and exceeds the 30 mph threshold. Both cases restart the wheel pass once. All four final heights, falls, offsets and returns are zero for both cars. Player audio flags become 17. The original response depends on the proposal *after* the wall push.

| Case | Hz | Proposed X,Z P on step 1 | Contact order | Player mph after | Draws / final seed hex | Final X,Z P |
|---|---:|---|---|---:|---|---|
| impact | 10 | 8384,−12395 | wall, pair | 10 | 72 / d5b9ed2bd159 | 9344,−12544 |
| impact | 20 | 9344,−12374 | wall, pair | 10 | 72 / d5b9ed2bd159 | 9344,−12544 |
| tie | 10 | 8384,−12395 | wall | 40 | 54 / e0fa44e13a47 | 8384,−12395 |
| tie | 20 | 9344,−12374 | wall | 40 | 54 / e0fa44e13a47 | 9344,−13312 |

VERIFIED_MACHINE / VERIFIED_SOURCE. In `impact`, `calccoll` sets both latches. The player returns before storing the proposal. The parked opponent's own call sees the old player center and clears its latch. At 20 Hz the next player overlap returns on the latch without a second speed penalty. The wall creates 18 debris slots, the repeated player finish request creates none, and the opponent uses the remaining six. Three draws per slot explain 54+18. In `tie` the pushed proposal misses the opponent, so the player stores it with slip 512 and only 54 draws occur. All impact cases end at zero speed with zero position range in the last two seconds.

**HYPOTHESIS, impact model.** [impact.py](../../tools/native_ready/enhanced/impact.py) solves the aligned parked-car limit. Both admissible normals oppose +Z. Sweep each eligible wheel and the moving box against the fixed geometry. For a crossing use the exact rational fraction (boundary−start)/(end−start). Batch equal earliest hits, wall before pair then wheel and object ID, using the same incident speed. Register damage once per car, allocate from 24 slots and use the six-byte generator. Project remaining forward motion to zero and retain contact while blocked. The speed scalar still receives the `calccoll` loss. No separating motion, angled rebound or exchange of momentum is modeled. `first` keeps only the first tied hit. `endpoint` keeps the same batch but delays its timestamp to the substep end.

DERIVED. At 40 mph travel is 880/3 W/s. At **all four rates**, `impact` reaches the car at 3/880 s (3.409 ms), blocks before the wall and uses 72 draws. Endpoint times are 25,16.667,8.333,4.167 ms. The candidate ends at local Z −12480 P, 64 P ahead of the stored original. In `tie` both arrive at 21/440 s (47.727 ms), or 50 ms by endpoint timestamp. Batching uses 72 draws and crashes both cars. First-only uses 54 and crashes only the player. Both end at Z −11648 P. Reversing enumeration gives the same sorted result. The ordinary impact shows that the final seed alone can hide a lost wall event. The tie shows how one additional event changes the seed.

### Work and repeatability

DERIVED. Count one iteration per original player wheel pass, one per four-wheel projection and fit, or one per impact sweep or constraint pass. Landing costs 8f passes, each impact costs 8f+1, peak two in the hit step. Original opponent calls add 8f passes. The impact candidate holds a fixed obstacle. These counts compare work within a formulation. For scale, local median wall times over five eight-second Python trials (CPython 3.11.9, Windows x64, trace projection included, I/O excluded) were 6.04,8.77,17.20,33.31 ms for `clocked` and 1.66,2.52,4.86,9.50 ms for `batch` at 40,60,120,240. Timings depend on the machine and load.

VERIFIED_MACHINE / DERIVED. All six original and 40 candidate streams matched byte for byte on repeat. A second Python process with a different hash seed reproduced all 46. SHA-256 covers sorted compact ASCII JSON per step plus LF, including original core digest and observed seed, or candidate fractional state and contact history. These are within-workload repeat checks. They do not prove cross-platform determinism, full replay identity or agreement across frequencies. In the JSON, `original_keyframes` includes both actors when present and every pass around onset. The last field of each completed wheel query is the pre-repair height. The file also records the full-run hashes, individual strikes, common-time errors and final states. Recreate complete histories locally with the commands below.

## Native recommendation

**Design proposals for a separate engine.** These decisions remain open for production. The defaults below preserve a path to compare each change with the original.

1. Keep the 20 Hz classic simulation and each replay's recorded profile. Start the optional experiment at **40 Hz** with two transport and query substeps per reference tick. Retain 120 Hz as a comparison for fast curved motion or a tighter event latency target. The measured landing and powered drive favor 40 Hz, and the aligned sweep gives identical collision times for three times as many passes at 120 Hz. Require evidence on new geometry or a measured latency requirement before increasing the rate.
2. Use a monotonic integer phase accumulator. Add elapsed time in integer clock units times f, consume a step per clock denominator and retain the remainder. Freeze on pause, cap presentation work independently and record any explicit dropped-time policy. Keep a separate callback clock for legacy audio and UI. Writing 120 or 240 into the old rate field would produce 100/r=0 and break byte counters and time conversion. Interpolate render snapshots at arbitrary refresh.
3. Hold one immutable command per reference tick. Keep shift choice and engagement, limiter, analog encoding, steering reversal and snap, AI, route confirmation, surface-change decisions, scoring, camera cuts, RNG, debris occupancy, cooldowns and sound edges at 20 Hz. Preserve player-before-opponent order in classic. Give faster input a separate replay version.
4. Use held canonical forces, rational fractional travel and calibrated free fall. For experiments start with the clocked height minimum and the original 20 Hz shock constants (target slew 4, return toward target 128, extension cap 192, compression transition −288, floor three quarters, limits ±384). Keep the original sample in classic. A full substep spring or damper coefficient cannot be identified from these trials. Continue normal projection while supported. Charge impact impulse, damage and sound once per entry. Keep the pair latch separate. The tail reentries argue against repeating full depth responses. These fixtures provide no basis for a universal separation tolerance.
5. For independent enhanced contacts, sweep wheel, roof and body paths. Retain each wheel's support separately. Choose the earliest admissible time and retain distinct participants at that time, even if they share a normal. Reduce redundant geometric constraints without dropping their incident events. Order exact ties by active car, wall before pair, wheel, surface and object ID. Solve from the common incoming state. Advance the remainder once with a bounded zero-time retry budget. The parked case needs only two passes. Determine the general cap from multi-normal cases. Log any exhaustion.
6. For comparison or shared scores, run speculative contacts without side effects. If a collision, actor order or draw schedule differs, discard the speculative interval and commit the saved 20 Hz path including its RNG, latches and debris occupancy. Replay from the last identical state if prior intervals diverged. Record the first difference. Do not edit the seed to hide it. An opt-in ruleset may instead commit its own ordered event list once, with separate replay, save and score versions. Choosing earlier collisions or a symmetric two-car solve is a gameplay decision.
7. For deterministic transport prefer checked wide integers, for example signed 64-bit state with 16 extra fractional bits beyond P and Q8, widened products and explicit signed division. Keep rational remainders for thirds and sixths and define saturation or wrap per field. Serialize residuals, previous poses, control phase, contact latches, pending input, timebase, state version and RNG. Version rounded damping coefficients. A float simulation needs an arithmetic and contraction policy, math library, rounding tests and cross-build replay comparisons. These Python experiments use unbounded integers.

## Reproduction

Run from the repository root with Python 3.10+. Install the README dependencies into build/python. Machine checks require the locked MCGA files, plus local GAME.PRE for coupled contacts. The model tests and benchmark use the standard library. The output directory is local scratch.

~~~powershell
$lab = "build/workers/nr-enhanced"
New-Item -ItemType Directory -Force $lab | Out-Null
$env:PYTHONPATH = "build/python"
python -B -m tools.native_ready.timestep.model --csv "$lab/traces.csv"
python -B -m tools.native_ready.timestep.quantization
python -B -m tools.native_ready.timestep.verify
python -B tools/context.py update_player_state --asm
python -B -m tools.native_ready.enhanced.report --out "$lab/runs"
python -B -m tools.native_ready.enhanced.report --benchmark
python -B -m unittest tests.test_native_ready_enhanced_contacts tests.test_native_ready_enhanced_machine -v
python -B -m unittest tests.test_native_ready_timestep_models tests.test_native_ready_physics_machine tests.test_native_ready_track_machine tests.test_diffharness_anchor tests.test_native_ready_physics_experiments_metrics -v
~~~

Compare `$lab/runs/enhanced-contacts.json` with [the reviewed summary](data/enhanced-contacts.json) as parsed JSON. To repeat across processes, run the report again and compare the individual streams.

~~~powershell
$env:PYTHONHASHSEED = "7389"
python -B -m tools.native_ready.enhanced.report --out "$lab/check"
python -B -c "from pathlib import Path; w=Path('build/workers/nr-enhanced'); a=sorted((w/'runs').glob('*.jsonl')); assert len(a)==46 and all((w/'check'/v.name).read_bytes()==v.read_bytes() for v in a)"
~~~

VERIFIED_MACHINE / DERIVED. Eleven contact tests and 37 focused existing tests passed locally. The new original tests skip without the assets or emulator. The complete report requires the original and fails on a lock mismatch. No tool writes a tracked expectation.

## Remaining unknowns

* UNKNOWN. How do high-rate coefficients and manifold selection behave across slopes, banked recovery, crest takeoff, loops and deep compression? The pitched landing couples pitch and roll but all wheels see plane 0. Most initial strikes select the same return branch, and the model misses stationary drift. Repeat the per-wheel captures on changing normals, compare signed depths, support times, recoil and long rest, and vary suspension travel and landing phase. Keep raw samples and classic integer shock updates. This blocks recommending free-running enhanced suspension.
* UNKNOWN. Which differences in crash order, separation and RNG are acceptable for gameplay? The parked pair, exact tie and earlier slab probe expose missed or extra contacts. Moving opponents, grazing posts, simultaneous nonparallel normals and slot reuse can change finish order. Trace both cars and debris through separation and reentry, then compare event logs, finish and penalty decisions on complete races. Legacy ordering and recorded-rate simulation remain safe. Shared competitive results require an explicit policy.
* UNKNOWN. What production rate and numeric implementation fit a frame budget across platforms? The drive, landing, aligned collision and local Python timings support a 40 Hz trial. They cannot establish an optimal production rate. Profile complete vehicle and scene queries across all four candidates, compare cross-build replay hashes including checkpoints and collect input latency and handling targets. Fixed 20 Hz remains safe. Enhanced defaults and portable replay guarantees remain open.
