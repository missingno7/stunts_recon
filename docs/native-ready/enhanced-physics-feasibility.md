# Higher-frequency simulation feasibility

Assess an optional simulation clock for stunts_definitive using isolated tests of the recovered 10 and 20 Hz maps.

## Decision

**Design proposal.** Keep default gameplay at 20 Hz and original replays at their recorded profile. Prototype 120 Hz for enhanced continuous transport and contact queries, with authoritative decisions on a 20 Hz grid. Compare 40, 60 and 240 Hz as controls. The measurements support fractional transport and a calibrated gravity update. They do not establish that 120 Hz is the most faithful, that the full contact solver is stable at that rate or that the extra work fits a frame budget.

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

## Native recommendation

**Design proposals for a separate engine.**

1. Use a monotonic integer phase accumulator. Add elapsed time in integer clock units times f, consume a step per clock denominator and retain the remainder. Freeze on pause, cap presentation work independently, and record any explicit dropped-time policy. At 120 there are six substeps per reference tick and twelve per 10 Hz interval. Keep a separate callback clock for legacy audio and UI. Writing 120 or 240 into the old rate field would produce 100/r=0 and break byte counters and time conversion. Interpolate render snapshots at arbitrary refresh.
2. Keep legacy integer operations at the 20 Hz boundary for shift choice and engagement, limiter, analog encoding, steering reversal and snap, AI, route confirmation, surface-change decisions, scoring, camera cuts, RNG, debris occupancy, cooldowns and sound edges. Preserve player-before-opponent order in the compatibility core. Timestamp hardware events with stable tie-breaking. Use one immutable command per reference tick. A higher input cadence is a separate rule set requiring new replay metadata.
3. Start with held canonical forces, rational fractional travel and calibrated free fall. Keep shock and thresholded handling at 20 until an independent full-car experiment beats the measured approximations. Positive and negative shock inputs are depth samples, not proven rates. Repeating full compression on each contact or rounding a 1-count steering change divided by six to zero is unsafe. The 40 Hz control is closer on this drive. The 120 Hz preference buys smaller candidate contact intervals and an integer subdivision of 40 and 60, without evidence yet for doubling to 240.
4. For enhanced contacts sweep old-to-proposed wheel, roof and body paths. Sort hits by time, then stable car, wheel, surface and object identifiers. Advance to the first admissible hit, consume the remaining interval once, and bound zero-time iterations. Keep a contact manifold with entry, persistent constraint and separation states. Apply a normal correction as a constraint, the incident impulse and crash/audio event once per entry. Hold the legacy per-pair latch separately. Never replay a whole frame of gravity, shock, breakage or RNG during solver retries. Log ambiguous ties. A symmetric two-car solve or earlier finish detection changes gameplay and needs separate scoring.
5. For deterministic transport prefer checked wide integers, e.g. signed 64-bit state with 16 extra fractional bits beyond P and Q8, widened products and explicit signed division. Keep rational remainders for thirds and sixths, and define saturation or wrap per field. Serialize residuals, previous poses, control phase, contact latches, pending input, timebase, state version and RNG. Precompute and version rounded damping coefficients if used. Binary64 is useful for calibration and render interpolation. A float simulation would need a defined arithmetic and contraction policy, math library, rounding tests and cross-build replay comparisons. The rational experiments do not establish bit identity for either future implementation.
6. Validate first on isolated fixtures, then replay recorded commands against the exact 20 Hz implementation. Compare common endpoints and first differing event, counting extra or missed landings, contacts, gear and limiter transitions, penalties, RNG draws and finish order. Include high speed, slopes, alternating steering, a jump across a crest, banked recovery, grazing posts, simultaneous impacts and extended contact. Measure CPU time and iteration counts. Keep enhanced saves and scores versioned separately until policy is decided.

## Reproduction

From the repository root, with the original assets and build/python for the last two machine-dependent checks. The model and quantization controls use only the standard library. The CSV option is optional and its parent must exist.

~~~powershell
python -B -m tools.native_ready.timestep.model
python -B -m tools.native_ready.timestep.model --csv build/workers/nr-timestep/traces.csv
python -B -m tools.native_ready.timestep.quantization
python -B -m tools.native_ready.timestep.verify
$env:PYTHONPATH = "build/python"
python -B -m unittest tests.test_native_ready_timestep_models tests.test_diffharness_anchor -v
~~~

VERIFIED_MACHINE. The new suite skips its original check if assets or Unicorn are absent. With dependencies installed, ten new tests and two existing harness tests passed. `verify` intentionally fails on missing prerequisites or a lock mismatch.

## Remaining unknowns

* UNKNOWN. Coupled suspension, pitch, slope and penetration feedback at high rates could dominate the isolated errors. The shock stream and flat movement checks cover individual sections only. Record per-wheel histories and contact events from original ramp, loop and landing sequences, then compare full candidate trajectories and long rests. Keeping canonical updates is safe. This blocks recommending free-running enhanced suspension.
* UNKNOWN. Collision timing, simultaneous contacts and altered RNG consumption can change finish order. The slab control and original latch logic show the risk. Instrument repeated wall and two-car cases and compare event streams before selecting thresholds or hysteresis. Legacy ordered resolution and recorded inputs are conservative. Equivalent competitive results remain unproven.
* UNKNOWN. Optimal rate and arithmetic for production depend on performance, determinism and acceptable feel. The small synthetic drive measures fidelity, without platform benchmarks or user acceptance limits. Profile the full solver at all four candidates, compare cross-platform replays and obtain a design decision on input cadence and scoring. Fixed 20 Hz remains safe. This blocks choosing an enhanced default, with no impact on the faithful baseline.
