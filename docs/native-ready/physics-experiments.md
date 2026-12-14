# Vehicle physics experiments

Measure whole-game vehicle behavior at simulation-step boundaries and provide reusable experiment inputs for the next native engine.

## Run the experiments

Run these commands from the repository root in PowerShell. Use a fresh directory under the worker's scratch directory for each run. The matrix reads the installed CAR*.RES files and includes every four-character car ID it finds. It uses both transmissions and both rates for the generated experiment families.

```powershell
python port/build.py build --build-dir build/workers/nr-experiments/sdl3
$lab = 'build/workers/nr-experiments'
$runner = 'tools.native_ready.physics_experiments.runner'
python -m $runner --out "$lab/example" --case 'longitudinal-*-p962-*-20'
python -m $runner --out "$lab/check-list" --list
```

The following regenerates the data deliverable. A sealed DOSBox-X observer already built under a different scratch directory can be passed directly to `--dosbox`. For a fresh observer, build it with the first command and use that output path. Each `--original` glob names a case to run on both engines. The command uses the locked executable and the repository assets for the original comparison.

```powershell
python tools/porting/dosbox_observer/build.py --out "$lab/observer"
$dos = "$lab/observer/dosbox-x.exe"
$defs = 'docs/native-ready/data/physics-experiments.json'
python -m $runner --definitions $defs --out "$lab/matrix-new" --jobs 7 --timeout 150 --dosbox $dos --case 'longitudinal-*' --case 'surface-*' --case 'steer-*' --case 'steer_surface-*' --case 'jump-*' --case 'powergear-*' --case 'loop-loop-*' --case 'impact-*' --case 'opponent-*' --case 'vmax-*' --case 'radius-*' --case 'pipe_impact-*' --case 'default-*' --original 'longitudinal-pavement-coun-manual-10' --original 'longitudinal-pavement-p962-automatic-20' --original 'opponent-pavement-coun-automatic-20' --original 'steer_surface-ice-p962-automatic-20' --original 'pipe_impact-pipe-p962-automatic-20' --original 'jump-ramp-17-pmin-automatic-10' --original 'powergear-ramp-6-pmin-automatic-10' --original 'loop-loop-23-pmin-automatic-10'
python -m $runner --definitions $defs --out "$lab/supplement-new" --jobs 4 --dosbox $dos --case 'loop-guided-*' --case 'long_brake-*' --case 'power_lift-*' --original 'loop-guided-p962-8350-250-450-20' --original 'loop-guided-p962-8300-300-500-10' --original 'power_lift-ramp-9-pmin-automatic-10' --timeout 120
python -m $runner --definitions $defs --out "$lab/recorded-loop-new" --case 'recorded-*' --dosbox $dos --original 'recorded-*' --timeout 230
python -m $runner --definitions $defs --out "$lab/thresholds-new" --case 'loop_threshold-*' --dosbox $dos --original 'loop_threshold-p962-3100-*' --original 'loop_threshold-p962-3400-*' --timeout 120 --jobs 4
python -m tools.native_ready.physics_experiments.report --run "$lab/matrix-new" --run "$lab/supplement-new" --run "$lab/recorded-loop-new" --run "$lab/thresholds-new" --out "$lab/physics-experiments.json"
python -m unittest tests.test_native_ready_physics_experiments_schema tests.test_native_ready_physics_experiments_metrics tests.test_native_ready_physics_experiments_smoke -v
```

Each case directory retains the experiment, the generated input, the menu script, the native raw trace and the normalized trajectory. Original cases also keep the observer logs and the sealed receipt. Engine subprocesses use the dummy SDL video and audio drivers, the port's manual clock and null audio sink, and bounded step counts and timeouts. The host timer only bounds startup and menu stalls. One requested step always means one committed simulation update. A capture with the wrong step count, a repeated frame, an unexpected native rate or an incorrect transmission fails the run. [Port input scripts](../../port/input_script.c), [trace implementation](../../port/trace.c), [replay corpus procedure](../porting/replay-corpus.md).

## Definitions and result schema

The published envelope is `stunts-vehicle-lab-v1`. Its `definitions` member is a `stunts-vehicle-experiments-v1` document. Use it directly with `--definitions`. Its independent parts are as follows.

| Field | Contract |
|---|---|
| `tracks` | Map from track ID to a generated rectangular fixture, a local `.TRK` or a local replay's embedded track. Generated tracks specify a rectangle, a start cell, the approach surface and optional named elements. |
| `experiments` | Each case specifies a stable `id`, `car`, `track`, `start`, transmission, optional opponent and personality, exact `step_hz` and `steps`, measurement names and any local measurement parameters. `starting_grid` uses the selected track marker and a stationary car. |
| `timeline` | Zero-based step offsets with a phase label and the complete active controls. An anchor persists until the next anchor. A phase describes the measurement window. An empty control list releases all controls. |
| `programs` | Shared timeline arrays. A packed case's `timeline_program` is the zero-based index of its timeline in this list. Unpacked cases carry `timeline` directly. |
| `timeline_source` | Optional external semantic control source. The published recorded loop reads the first 8,350 control steps of the SHA-256 identified local `DEFAULT.RPL`. The file stays local and supplies the track and controls. |
| `units`, `results` | Metric names map to units. Each result joins a case by ID and records the native values, track digest and engine identity. Selected cases also carry original values, the capture receipt identities and the differential verdict. Null values indicate an unobserved, censored or inapplicable quantity. An observed failed loop is `false`. |
| `engines`, `track_images` | The result's `engine` and `track_image` are indices into shared identity tables. The publication rounds floating measurements to six decimal places after comparison. |

The semantic controls are `throttle`, `brake`, `steer_left`, `steer_right`, `shift_up` and `shift_down`. For example, an anchor `{"step":20,"phase":"brake","controls":["brake"]}` applies braking at the 21st advance. The trajectory sample numbered 21 is the state after that advance, at `21 / step_hz` seconds. Step zero is the specified initial condition. Each normalized JSONL+gzip trajectory opens with a `stunts-vehicle-trajectory-v1` metadata row, followed by samples with simulation step, time, controls, position, speeds, pose, contact, steering, grip and suspension observations. The underlying player and opponent CARSTATE leaves retain every field from both 208-byte records, including signed words, array indices and vector components. The decoded diagnostic leaves are in `raw_carstate`. The report and metric extractors use the normalized projection. [Definitions and measured results](data/physics-experiments.json).

## Fixture and measurement contract

- **VERIFIED_FORMAT / VERIFIED_SOURCE.** The fixture encoder writes two 901-byte track planes, each with a 30×30 row-major grid and its trailer. The generated track uses flat terrain and zero trailers. In track setup coordinates, element cell `(column,row)` maps to byte `30*(29-row)+column`. Its world-space tile occupies X from `column` to `column+1` and Z from `29-row` to `30-row`. The main lane runs toward decreasing setup row. Track pitches, generated corners, starts, road surfaces, ramp, gap, loop extension, slalom and pipe codes follow the accepted track catalog and setup code. The `.RPL` adapter places the 26-byte `GAMEINFO` header before the 1,802-byte track and writes one low-six-bit digital input byte per step. The ordinary Options menu loads the replay and its first reconstruction pass supplies the measurements. The original controller reads that byte through the player update. [Asset layouts](../porting/formats.md), [track catalog](../../game/trkconst.c), [track setup](../../game/trkscene.c), [replay reconstruction](../../game/race.c).
- **VERIFIED_SOURCE / DERIVED.** `car_speed2` is the movement speed in unsigned Q8 mph. `car_speed` is the engine-coupled speed in the same units. The locked `movecar` at load `0x04DA2` consumes `car_speed2`. One tile equals 1,024 map units or 65,536 long-coordinate units. Positions and distances are in tiles, angles use 1,024 counts per turn, and speed differences divided by step duration are in mph/s. The neutral format retains native engine rates, grip margins and suspension offsets in raw units where calibration is unknown. The output includes both X/Z path length and the native world coordinates needed to reproduce it. [State model](../porting/state-model.md), [vehicle simulation](../../game/carsim.c), [type declarations](../../include/car.h).
- **DERIVED.** The longitudinal trial uses 18 s of acceleration, 2 s of coasting and up to 6 s of braking. Extended Ferrari runs use 8.5 s of braking. The first step at or above 60 or 100 mph gives elapsed time from the grid. The first-second mean uses the specified stationary initial condition. Coasting is the signed speed decrease divided by the recorded interval. Braking starts at the state immediately before the first brake input. A complete stop yields elapsed time and planar path length. Shifts record the changed gear, preceding speed and steps until the knob transition clears. Automatic thresholds and shift timing come through `doengine` at load `0x07A78`.
- **DERIVED.** The top-speed run applies throttle for up to 34 s. The peak covers only the contiguous initial interval with all four wheels on the requested road. A settled maximum requires the last 3 s of that interval to span at most 0.5 mph with no shift in progress. This experiment supplies on-surface peaks and leaves terminal speed open where the criterion fails.
- **DERIVED.** Steering rises to 90% of the observed command peak and returns at the first neutral result after release. The radius uses a circumcircle in X/Z over a window of at least `ceil(0.6 * step_hz)` samples, with the same nonzero surface code at every wheel, a speed spread of at most 2 mph and at least 90% of the run's peak command. The sample reports median speed and maximum observed grounded yaw rate. A separate gripped yaw observation requires a nonnegative grip margin. Grip demand begins exceeding the available raw margin at the first negative sample with all wheels in contact and recovers at its first grounded nonnegative sample. These conditions can span a road-to-grass transition. The margin is from `dohandling` at load `0x07FD6`. It is a demand indicator for the player.
- **DERIVED.** Jump starts at the first zero-contact step after a grounded sample and lands at the first following wheel contact. Range is planar displacement from the prelaunch sample to first contact. Height is maximum body rise above prelaunch height. Landing rate is the vertical difference across the landing step. Settling requires five consecutive all-contact steps within four raw suspension counts of each wheel's prelaunch offset. The peak landing suspension excursion uses the first second after contact. Wheel surfaces and suspension are from `movecar` and `doshock` at loads `0x04DA2` and `0x085F6`.
- **DERIVED.** A loop samples the first entry into the two-cell approach/body span and requires a grounded-wheel cue at an elevated inverted pose, followed by an upright exit at least half a tile beyond the loop center. The center is at the primary cell’s lower Z boundary. The exit is `z_cell + 0.5` for the selected positive-Z loops. Its pitch magnitude is at most 15 degrees. The inversion uses the sign of the up vector from pitch and roll, because the game's Euler representation can express an inversion with a yaw flip and roll near 180 degrees. The course probe preserves fixed steering phases for each run and compares outcomes across approach lengths.
- **VERIFIED_SOURCE / DERIVED.** Wall impact uses the committed wall event bit set by `movecar`. Opponent contact uses the flag set by `calccoll` at load `0x08466`. Each reports the preceding and following player speeds. Opponent cases also report the other car's speeds. Game-recorded impact speed is separate from step speed.
- **DERIVED.** Powergear trials use an operational movement-speed threshold of 240 mph, then measure duration across the continuous high-speed interval, and the portions after landing and throttle release. The report includes the first release's movement-speed loss and the first map-clamped sample, when observed. This leaves the historical internal trigger open. A paved run is the control for the same car and rate.

## Results

The published runs completed 808 cases and 241,993 native simulation steps. The core matrix covers 11 cars, two transmissions and two rates across the generated families. Two cases use the local DEFAULT track and one uses a prefix of the original DEFAULT replay on HELL5. **VERIFIED_DIFFERENTIAL.** The 14 original captures compare all 1,120 GAMESTATE bytes in order for 11,964 steps. Every byte agrees in these windows. Other rows are native observations and derived metrics. [Machine-readable results](data/physics-experiments.json).

Representative paved longitudinal runs use automatic transmission. The peak is the maximum before coast in the 18 s launch. Brake path is measured from the post-coast speed. The two Ferrari brake distances use the extended trial.

| Car | Hz | 0–60 (s) | 0–100 (s) | Peak (mph) | Brake path to zero (tile) |
|---|---:|---:|---:|---:|---:|
| ANSX | 20 | 5.30 | 12.80 | 115.76 | 1.958 |
| AUDI | 20 | 5.50 | 14.40 | 110.18 | 1.756 |
| COUN | 20 | 4.75 | 11.20 | 125.30 | 2.314 |
| FGTO | 20 | 4.65 | 10.30 | 132.18 | 2.636 |
| JAGU | 20 | 3.40 | 6.45 | 165.86 | 2.497 |
| LANC | 20 | 5.55 | 14.70 | 108.88 | 1.692 |
| LM02 | 20 | 6.00 | 15.20 | 107.51 | 1.755 |
| P962 | 20 | 3.25 | 6.15 | 168.42 | 2.564 |
| PC04 | 20 | 5.50 | 13.65 | 112.18 | 1.878 |
| PMIN | 20 | 2.55 | 4.85 | 192.68 | 2.482 |
| VETT | 20 | 4.95 | 11.10 | 127.35 | 2.251 |
| FGTO | 10 | 4.60 | 10.30 | 132.19 | 2.612 |
| P962 | 10 | 3.10 | 6.00 | 169.00 | 2.549 |
| PMIN | 10 | 2.60 | 4.80 | 192.86 | 2.453 |

**DERIVED.** The 44 paved extended acceleration runs supplied finite-window peaks. None met the settling criterion. For example, the 10 Hz automatic Indy peaked at 197.34 mph on pavement. The 20 Hz P962 had 27.35 mph/s mean acceleration in its first second, 5.88 mph/s mean coasting deceleration from 168.42 mph, and stopped from 156.67 mph in 4.80 s. Its automatic upshifts began at steps 91, 128, 216 and 296, with 4, 6, 4 and 6 steps to engagement. The 10 Hz manual Countach reached 60 mph in 5.20 s and shifted at steps 41, 75, 117 and 152 on the specified commands. Both of these longitudinal cases have original comparisons.

| Experiment | Representative observed result |
|---|---|
| Dirt and ice | The 20 Hz P962's straight dirt and ice arms both reached 91.63 mph before coast and stopped in 0.885 tile. The input and wheel-contact counts were equal by surface duration. Their turn arms differed. Grip margin became negative at step 154 on dirt and step 146 on ice. Corresponding maximum grounded yaw rates were 42.19 and 35.16 deg/s. |
| Steering and radius | The 20 Hz P962 pavement-start turn reached 90% of its observed command peak in 2.30 s and returned to neutral in 0.90 s. Its long turn produced a 0.166-tile radius at median 32.74 mph on grass after leaving the road. Forty of 44 long turns supplied a speed-banded radius window. |
| Jump and landing | At 10 Hz the Indy crossed the first ramp gap in 2.479 tiles, rose 0.315 tile above prelaunch body height, and spent 2.10 s airborne. First wheel contact was at step 155 with a vertical rate of −0.792 tile/s. Suspension settled in 0.70 s. The main jump family recorded 36 landings in 44 runs. |
| Loop | Guided P962 runs succeeded at measured entries of 102.94 mph at 20 Hz and 103.20 mph at 10 Hz. At the same 102.94 mph entry, shortening the 20 Hz ascending correction from 0.45 s to 0.30 s prevented a completed exit. A 20 Hz guided speed sweep completed at 59.61, 64.43 and 69.55 mph and failed at 54.76 mph. Both endpoints of the lowest tested pass/fail interval were reproduced on DOS. The speed is sampled at entry into the two-cell span; the table in the JSON also gives speed at the loop foot. The result is specific to these steering schedules. The four unsteered approach lengths probed speed and geometry together. |
| Wall | The P962 pipe contact occurred at step 117 at 20 Hz. Player step speed changed from 93.95 to 94.18 mph, and the original recorded the crash at 94.18 mph. The slalom and pipe fixtures supplied complementary wall contacts across the matrix. |
| Opponent | The 20 Hz automatic Countach contacted the LM02 on step 28. The player's observed transition was 16.45 to 9.56 mph. Forty of the 44 approach runs observed contact. |
| Powergear | The 10 Hz automatic Indy on ramp-9 with the early lift first passed 240 mph at step 190, peaked at 245 mph and stayed above the threshold for 4.20 s. It retained the threshold for 0.50 s after full wheel contact and 0.30 s after throttle release. This arm stayed inside the map-clamp boundary during retention. |

### Original comparisons

**VERIFIED_DIFFERENTIAL.** These cases use the same local track, car setup, input and step rate for both engines. State comparison is by ordered game frame in the first reconstruction epoch. The observer stops at the original state-update return. The port stops at the corresponding committed snapshot. Presentation and sound streams are outside this comparison. The report lists equal observed metric names and seals the original with its executable, oracle-lock, observer, script, replay and capture digests. [Observer hooks and write controls](../../tools/porting/dosbox_observer/README.md).

| Case | Hz | Exact GAMESTATE steps | Confirmed measurements |
|---|---:|---:|---|
| Countach paved, manual | 10 | 260 | Launch, thresholds, peak, shift timing, coast and brake |
| P962 paved, automatic | 20 | 520 | Launch, thresholds, peak, automatic shift timing, coast and brake |
| P962 ice turn | 20 | 210 | Steering rise and return, grip margin transition and recovery, grounded yaw |
| Indy ramp-17 | 10 | 220 | Takeoff, range, rise, airtime, landing rate and suspension settling |
| Indy ramp-6 | 10 | 272 | Acceleration past 240 mph, high-speed duration, landing retention and map clamp |
| Indy ramp-9, early lift | 10 | 263 | High-speed activation, landing and release retention |
| Indy short unsteered loop | 10 | 280 | Entry speed and unsuccessful completion |
| P962 guided loop | 10 | 163 | Entry, inversion and successful exit |
| P962 guided loop | 20 | 326 | Entry, inversion and successful exit |
| P962 lower-speed guided loop pair | 20 | 840 | Failed at 54.76 mph and cleared at 59.61 mph with the specified controls |
| Indy recorded HELL5 loop | 20 | 8,350 | Original recorded speed, inversion and exit on its embedded track |
| P962 pipe | 20 | 160 | Wall event and impact speed |
| Countach versus LM02 | 20 | 100 | Opponent contact and before/after speeds |

## Native recommendation

Use the input timeline and named quantities as the comparison contract. Start the classic implementation at 20 Hz and preserve the original frame-bound rules first, including the movement/engine speed split, discrete gear transitions, tire contact and grip observations. For an enhanced simulation, schedule control changes at their reference times using the case rate and emit comparison samples at those times in addition to internal substeps. Use the independent DOS captures for historical expectations and the native sweep to select further original experiments. Keep the replay prefix and generated course metadata available for targeted runs.

## Remaining unknowns

- **UNKNOWN — terminal speed outside the tested runway.** The long-window trials measure useful on-road peaks. The last three-second windows still changed speed, shifted, or ended when the car left the requested surface. A longer homogeneous test area or a verified high-speed initial checkpoint would resolve terminal speed and separate automatic gear hunting from true steady operation. The native model can retain the original arithmetic and publish bounded peaks. General classic work can proceed, while historical top-speed claims need the additional measurement.
- **UNKNOWN — loop envelope and isolated grip limit.** The guided successes establish clearance at specific entry states and controls, and the short correction failure at the same speed demonstrates dependence on steering. The low-speed sweep located a successful 59.61 mph approach and an unsuccessful 54.76 mph approach using different correction timings. A fixed entry pose and lateral position, then a sweep over entry speeds and corrections, would resolve the loop envelope. The turning experiments find a relative grip indicator and near-constant-speed windows. A broad homogeneous surface and a matched speed sweep would resolve maximum cornering by surface. Preserve contact and grip arithmetic in classic mode. Enhanced handling calibration needs the fuller envelope.
- **UNKNOWN — universal powergear activation and retention.** The original confirms an Indy speed rise on the ramp before complete airborne contact, and continued high speed on landing and briefly after lift. Multiple cars and two distances were tried. A routine test around the transition to locate the first changing arithmetic branch, plus a matched ramp/flat control and earlier throttle cuts for other cars, would establish the trigger and persistence conditions. Preserve raw Q8 speed, engine parameters and contact histories. Avoid adopting 240 mph as an engine rule. A general historical powergear model still needs evidence.
- **UNKNOWN — replay-to-live coverage.** The replay path fixes the clock and starting conditions. `run_game` has an additional initial live position adjustment and selects graphics and sound modes differently. The shared physics measurements establish behavior for the replay initial condition. A live menu-and-input run on the generated courses would establish the additional start/UI and audio coverage. Keeping the replay-grid convention explicit is safe for classic comparison. Live and enhanced start behavior need their own checks.
