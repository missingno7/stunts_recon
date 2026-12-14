# Simulation time dependencies

Identify what changes between 10 and 20 Hz and where a new simulation clock would change the game.

## Scope and evidence

[Inventory](data/timestep-inventory.json) contains 262 dependencies. Each location is a source span, each symbol is a routine followed by the affected value or operation. Repeated reads in one operation share an entry. Use routine names when lines shift. The evidence class covers the original operation. Consequences include derived timing effects. Higher-frequency and discrete-boundary fields are proposals. See also the [replay model](replay-model.md). The [vehicle model](physics-model.md) and [units](physics-units.md) give the full equations and layouts. This analysis uses P for a fine position count, 64 P per world unit W, and speed in 256 counts/mph. Load offsets below are hexadecimal, before relocation. DS offsets use the 2B770 data frame.

| Section 8 class | Count | Primary reason |
|---|---:|---|
| A | 14 | Independent mapping or fixed profile |
| B | 1 | Linear slew |
| C | 10 | Integration, feedback or sample history |
| D | 6 | Multiplicative or affine relaxation |
| E | 88 | Discrete event, threshold or state transition |
| F | 37 | Explicit profile scaling |
| G | 6 | Repetition within an update |
| H | 40 | Historically unscaled per call |
| I | 58 | Callback, device or presentation clock |
| J | 2 | Path-dependent input validity unresolved |

VERIFIED_SOURCE. The scan covers game/ and lib/, including ASM. The explicit check below searches rate names, frame indices, replay counters, gameplay clocks and random draws. The implicit review followed the simulation call tree and retained state, shifts, divisors, lookup indices, increments, deadlines, callback dispatch and UI consumers. Local geometry loops, sorting, raster pixel counters and resource decoding have no elapsed gameplay meaning by themselves. A covered lexical reference does not prove semantic completeness. The two J rows concern paths into otherwise verified operations.

## Clocks and replay

VERIFIED_SOURCE. `lib/startup.c:initmodes` benchmarks the CPU, choosing 20 for timerdelta3 < 75, else 10. `game/uires.c:msetrender` changes the pending frm_rate2. `game/race.c:run_game` (11B7A), mainkey and doreplay copy that into rate_frame and GAMEINFO on fresh starts, skips and restarts. Demo and replay loads use the recorded byte. Continuing a recording truncates at the current frame. The graph in `game/frontend.c:selectcar` temporarily forces 20, initializes with -2, and runs up to 800 powered automatic steps. It restores the rate variable. A later initsim reselects tables and intervals.

VERIFIED_SOURCE. `lib/timerint.ASM:_timer_setup_interrupt,_timer_intr_callback` writes B6h to the control port and 2E9Ch to channel 0, with BIOS countdown 5. Divided elapsed ticks, optional sound countdown and chaining differ from the callback counter. Low input_pushed suppresses counting and dispatch. A busy nested callback can count without dispatch. `lib/timerhlp.ASM:_elapsedticks` measures against a shared previous read. gettick in mathres and getbiostick in gfxres read different counters. These instructions establish the clock relationships. They do not measure real hardware frequency.

VERIFIED_SOURCE. `game/carsim.c:initsim` (06B02) sets frmcs_time to 100/r and checkpoint spacing to 30r even for -3. `game/race.c:initworld,gameint` (12596) starts timeraud at 1, reloads at 10 or 5 eligible callbacks and advances g_clocks on expiry. Audio servicing precedes signal, replay, buffer and end gates. Mode 3 dispatches twice, mode 2 uses every second expiry despite the name slomodiv8. I found writes selecting 0 and 3 in race.c, no ordinary selector for 2. Nominal seconds here assume 100 eligible callbacks/s.

VERIFIED_SOURCE. `moveeverything` (12698) produces samples. Live digital input is read once per target step. Analog control stores a signed demand and pending bit at tmr2 & 63. `mousesteer` (13A98) tests the pre-engine speed band at game_frame & 63, ORs direction into the byte only if a full move fits and clears the pending bit. `dosteering` later uses post-engine speed. `run_game` drains movesim to tmr2 before drawing. Idle live loops reset frame, target and recorded count until input activates. Fast opponent completion after the player ends forces blank samples without waiting for wall time. Seek acceleration uses elapsed UI ticks, starting travel at 20, adding delta times min(100,travel/50+3), moving travel/20 **frames**. A fixed seek distance covers twice the time at 10.

VERIFIED_SOURCE. `movesim` (07008) reads input, latches nonzero input mode, saves six RNG bytes and core at interval boundaries, then increments game_frame. It processes delay, player, optional opponent, camera, active debris and sound in that order on active steps. `gotosim` (06F3A) uses floor(frame/interval), remaps exactly 20 to 19, restores directly when going backward or searches valid forward checkpoints, restores seeds and target, then leaves replaying to the caller. A record is 0x724 prefix bytes plus one byte per frame. At 12000 bytes, moveeverything can prompt, then discard 30 seconds, subtract 300 or 600 from indices, rebase cached frame fields and add that amount to elaptm1. The 1500r limit is 15000 or 30000 ticks. Rolling preserves total elapsed time but can shift relative masks. For example 300 mod 16 is 12 and 600 mod 16 is 8.

**VERIFIED_MACHINE and DERIVED. Checkpoint capacity needs review.** In synthetic RAM at pre-step frame 6000, movesim wrote a frame stamp of 6000 at slot 20 for 10 Hz and slot 10 for 20 Hz. `game/frontend.c:main` requests 22400 bytes. `lib/startup.c:resmem` requests floor(bytes/16)+1 paragraphs, or 22416 bytes here. A 0x460-byte record starting at 22400 has just 16 bytes inside that request. initsim clears 20 validity flags. The 10 Hz window needs 40 records and the rolling loop copies 39. The seek remap does not bound writes or indices above 20. The probe allocated sufficient guest RAM and observed the copy, without simulating a particular neighboring allocation.

## What changes physically

VERIFIED_SOURCE. The following comparisons refer to `game/carsim.c` unless specified. DERIVED interpretations assume unchanged branch inputs and no word overflow. Continuous rates are local interpretations. Two profiles cannot uniquely identify a continuous vehicle model.

| Routine and load offset | 10 Hz | 20 Hz | Relationship and proposed treatment |
|---|---|---|---|
| doengine 07A78 | Double the already narrowed speed delta | Apply once | Same nominal force only if held. Resampling drag, torque and thresholds changes the next delta. Keep decisions at 20 and carry substep fractions. |
| doengine throttle during shift | -80 rpm | -40 rpm | 800 rpm/s while changing with throttle. Preserve idle floor and engagement event. |
| doengine shift | Knob step 12, display hold 15 | Step 6, hold 30 | 120 units/s per leg. Snap drops unused travel, ratio changes on a later equal-entry call. Keep sequencer discrete. |
| doengine limiter | 5, 10, 30 decrements | Same counts | Set-to-zero times 0.5/1/3 vs 0.25/0.5/1.5 s if uninterrupted. Decrement precedes use. Keep 20 Hz counters. |
| movecar 04DA2 | floor(speed2*1408/7680) | floor(speed2*1408/15360) | Same unfloored straight speed, up to 1 P difference per 100 ms at constant speed. Use a residual for enhanced transport. |
| movecar free fall | Two kicks, then sample | One kick, then sample | Same vertical grid without contact. Never assume two horizontal or contact solves at 10. |
| doshock 085F6 | One update | One update | Historically half as many per second at 10. Preserve 20 Hz map until contact calibration. |
| moveopponent 04712 | Slew 16, slip brake 1024 | Slew 8, brake 512 | 160 angle units/s and 40 mph/s, sampled target and strict stop differ. Hold AI choices. |
| dohandling 07FD6 | One loss and relaxation pass | One pass | Non-equivalent per second. Split smooth damping analytically only away from events. |
| update_crash_debris 09BA0 | Two vertical kicks, one planar and spin step | One of each | Vertical samples align before cull. Planar and spin rates at 10 are half. Keep pool on canonical steps. |
| race.c movehelicopters 1298C | Horizontal cap 240, vertical 30, select every 5 | 120, 30, every 10 | 2400 W/s horizontal, 300 vs 600 W/s vertical, 2 Hz cuts. Interpolate camera samples. |

VERIFIED_SOURCE. In doengine the previous slope term and bucketed resistance enter before input. Braking subtracts B or twice B for AI. Airborne throttle can add 768 to engine speed before rate scaling while motion speed stays separate. Loaded throttle uses integer torque bins, a low-word multiply, mass scaling and an arithmetic shift. The >296 limiter test precedes doubling. Recontact mismatch above 5120 takes the mean of the **old** speeds. `game/rpmrand.ASM:_calcrpm` (09DC6) uses the unsigned high product unless shifting and applies unsigned idle floor. The drop test uses signed words. In the outer old > new branch, a drop >2000 and signed idle torque product >12000 arms 30. The alternate reverse difference >2000 needs signed wrap, so ordinary positive RPM increases do not trigger the 10-count path. The shift hold decrements only on entry outside a shift and controls `race.c:dodash`. It does not impose a clutch delay.

VERIFIED_SOURCE and VERIFIED_MACHINE. `dosteering` (087B2) selects [0,b,-b,0] in 16 mph bands. Effective positive magnitudes follow.

~~~text
10    16 14 12 10 8 8 6 6 4 4 4 2 2 1 1 1
20     8  7  6  5 4 4 3 3 2 2 2 1 1 1 1 1
~~~

DERIVED. At 208 mph and above the 10 Hz rate is half the 20 Hz slew per second. In the top band the 62-byte source object ends before keys 2 and 3. The next recovery divisor 255 supplies signed -1 and 0 at DS:0688 and 0689. The original calls exercise both. Supply a bounded 64-entry table. Reversal beyond +/-1 quadruples the response. Neutral while moving returns by twice b toward zero. Caps of 160/80 exceed the largest normal responses 64/32. Final clamp is +/-240 and neutral snaps below magnitude 8 even at rest. Rechecking reversal on substeps changes the angle despite equal nominal slew.

VERIFIED_SOURCE. `moveplayer` (071E8) calls handling with 1 and moveopponent with 0. Player straightening moves one heading unit per qualifying step. Type 4 contact subtracts floor(speed2/d) for d = 256,192,128,64 according to wheel count. Grip-limited slip costs twice the absolute excess each tick. Non-slide excess decay is followed by a clear. Player tilt adds truncated forcing then divides by two toward zero. Opponent tilt and zero-tilt slip use signed 15/16 shifts. Negative one can persist under the shift. Nonzero new tilt changes slip immediately. Zero can trigger a cosine speed projection. These branches defeat a single exponential fit.

VERIFIED_SOURCE. `movecar` uses updated speed and steering with prior pose and suspension. It saves the previous center, derives slope for the next engine call, moves wheels, tests contacts, applies suspension, averages and refits orientation with small-angle snaps. Gravity adds 21 front or 15 rear to fall before subtracting fall from Y. The height query follows the repeated pair at 10. A wall retry can revisit earlier wheels. Surface loss above 12, impact sound above 250 and crash above 23275 depend on that sample. Penetration repair can mix final fall and whole-step forward distance. The four-wheel water test, roof history, jump edge, pair overlap, point objects, breakable signs and posts occur at different phases. `calccoll` (08466) marks both cars. An overlap can return before storing the pose. Successful fallthrough clears the latch. This is path-dependent suppression, with no fixed cooldown duration.

VERIFIED_SOURCE. `doshock` moves target toward zero by 4, approaches it by 128 at zero height, extends by at most 192 and compresses by height or signed three-quarters at the -288 transition. Bounds reach +/-384. Its return uses the old offset plus a branch correction. Consequently repeating the function on unchanged penetration changes both pose and next offset. The target starts at zero and the only writes found after initialization move it toward zero. The nonzero synthetic probe tests the branch without asserting normal gameplay reaches it.

## Events, effects and separate clocks

VERIFIED_SOURCE. AI waypoint distance <200, passing bounds, one skip retry, +/-65 target, no-front zero and speed band -1/+3 mph are sampled decisions. The player route can require three confirmations, with a special wrap and recovery cases. Penalties add 3r per positive unit and set a 4r display timer. Staging advances the gate by 8 below 450 and enters approach above 384 on step 49, nominally 4.9 vs 2.45 s. The unchecked protection path tests frame >4r. Finish projection is strictly negative after route passage. `finishgame` (095E6) stamps frames including elaptm1 for totals, adds player penalty and sets one second after finish or four after crash/sink. A moving type 1 crash can extend by single ticks. Mode 4 uses elapsed=limit=1. The stats copy can precede the current speed addition. `frontend.c:evaluation` divides by pEndFrame+elaptm1 and checks qualification against raw finish before addhighs doubles 10 Hz scores. `genhline` formats stored scores at 20. Keep both comparisons for compatibility.

VERIFIED_SOURCE. `init_explode` (09A2C) takes up to 18 or 8 free slots from 24 and uses three draws per particle. Sign launch always uses the 20 Hz travel divisor. Vertical kick is -19. XZ motion and +16 rotation run once per surviving tick, and culling uses player Y even for opponent debris. Slot lifetime affects subsequent draw count. `rpmrand.ASM:_myrandom` updates six bytes by cumulative sums then an increment carry chain. Startup video polling, run entry, intro clouds (300 draws), evaluation and drnd also touch randomness. drnd mixes callback time, two generators and frame. No unconditional random draw per normal engine step was found.

VERIFIED_SOURCE. `render.c:drawworld` masks frame or fallback g_clocks by 15 and chooses crash pictures by (frame>>2)%3. Periods are 1.6/0.8 s and 1.2/0.6 s. crack uses age/(r/7), giving 10 phases/s in both profiles. sink spans 4r, replay text blinks half of each second and live time uses elaptm1+tmr2. `trkscene.c:settires` updates cached vertices by steering and suspension. No wheel-spin integrator was found. `render.c:logo` drains elapsed ticks with strict >frmcs_time, calls movelogo, switches at 6/11/23 seconds and after 11 seconds changes camera Y by 20, Z by -5, X toward center by 10 and goal XZ by 1 per step. Keep intro motion on its authored profile.

VERIFIED_SOURCE. `carsim.c:myupdatesfx` records old/current listener-relative vectors and RPM, changes engine/skid states and advances modulo 40. Transport suppression can flush the reader to writer. Immediate wall and landing events use bits 16 and 32. The callback consumes at most one queued record when snd_tick_clock reaches 10/5 and passes the actual count to myupdatesfx1. `audioeng.c:audio_op_unk2` uses integer 100/count before multiplying distance change. `audio_driver_timer` smooths pitch and rate with 7/8 history and four fractional bits, every eligible callback or every second in channel mode. `lib/audioply.c:audiodriver_timer` has its own locks, phase accumulator, voice envelopes and chunk delays. See [audio and input](audio-and-input.md). UI repeats, cursor and editor blinks, fades and deadlines are inventoried separately.

## Reproduction

Run at repository root with Python 3.10+ and local assets plus build/python for the original checks. The harness verifies the lock in memory. No port build is needed.

~~~powershell
python -B -m tools.native_ready.timestep.audit
python -B -m tools.native_ready.timestep.verify
python -B -m unittest tests.test_native_ready_timestep_models -v
~~~

VERIFIED_SOURCE. Audit found 198 matching lines in 78 files and zero outside cited spans at review. Line edits may require rechecking locations. VERIFIED_MACHINE. verify completed 972 bounded real-mode calls. Counts were 2 initsim, 244 doengine, 368 dosteering, 240 doshock, 8 dohandling, 2 xformy, 8 movecar, 2 update_crash_debris, 96 gameint and 2 movesim. Each call starts a fresh image. Car results feed subsequent engine and steering calls. Checks cover both synthetic drives, limiter product 12000 vs 12096, all steering bands and keys, shock output and state, one type-4 loss per wheel count, zero-turn flat logo-mode movement with four speeds, free debris and the checkpoint stamp. The gameint checks feed back callback state through three expiries in each profile and replay mode 0, 2 and 3. They compare tmr2, g_clocks, timeraud and the empty-ring audio clock. The machine comparison covers selected fields and branches. It does not establish whole-race equivalence.

## Native recommendation

Keep the recorded 10 or 20 Hz profile for original replays and use 20 for default gameplay. Treat the clock, sample order, cached histories, latches, RNG, score units and replay metadata as part of the compatibility contract. See [enhanced feasibility](enhanced-physics-feasibility.md) for experiments and alternatives.

## Remaining unknowns

* UNKNOWN. The live neighbor of checkpoint slot 20 at 10 Hz and resulting behavior are unmeasured. Source allocation and synthetic copy establish the mismatch. Trace the allocator and long original race past frame 6000 including seeks. Bounded separate records are safe for native memory, raw overrun is unsafe. This blocks an exact long-10-Hz compatibility claim.
* UNKNOWN. On retry exhaustion or zero forward step, readings of wheel heights or wheelAngle may lack an assignment on that path. Source inspection and free-flight probes establish the gates, without proving a reachable harmful read. Trace prior writes on repeated wall and stationary penetration fixtures. Preserve raw guest state for comparison, never read uninitialized host memory. This limits claims about those edge cases.
* UNKNOWN. Actual callback rate under load and ordinary reachability of replay mode 2 are unmeasured here. The timer code and mode assignments establish the divider and branch. Capture callback and transport traces across slow and fast machines to measure drift and selection. A nominal virtual clock and explicit dormant branch are safe for sample-based simulation. Real-time historical pacing remains unproven.
