# Validation coverage

This audit identifies the authority and observed scope of each existing port test family, then measures new original DOS and native replay comparisons for charter section 11.

## Authority and scope

A complete state comparison checks all 1,120 serialized DOS-sized GAMESTATE bytes in captured order. Indexed presentation checkpoints check 64,000 indices and 768 DAC6 components where enabled. Raw IRQ streams and ordered simulation streams answer different questions. Identical calls and bytes establish a finite observation, and linear/load offsets give attribution only when the arguments and written spans were observed.

| Authority | Evidence and limits |
| --- | --- |
| Original DOS versus native differential | **VERIFIED_DIFFERENTIAL.** Locked original MCGA and the original driver execute in the observed DOSBox-X process. A native run consumes the same declared inputs. A stepped comparison follows commits, while absolute ticks include platform clock admission. |
| Original machine routine versus translation | **VERIFIED_MACHINE** for the locked execution and **VERIFIED_DIFFERENTIAL** for the paired observed output. Unicorn executes explicit windows or calls at original load addresses. Fixtures specify input words, memory, aliases, registers and any service behavior. |
| Regression against independent fixtures | **VERIFIED_DIFFERENTIAL** where the reference is sealed original DOS or machine output. **VERIFIED_FORMAT** where the check decodes supplied asset records. Startup seeds are prescribed inputs. Published Port Forge traces provide historical measurements under their own execution model. |
| Native self-consistency | Native assertion or repeated-session evidence. Clock, driving, replay, file I/O, audio, configuration and package checks establish behavior under the specified host setup. |
| Metamorphic | Controlled native changes to renderer, viewport, buffer or sink should preserve the stated observable. Shared code defects can survive this comparison. |
| Property | Compiler/layout checks, finite domain and range checks, negative harness controls, checked parser identities or scoped invariants. These properties provide structural evidence. |

**VERIFIED_SOURCE.** The detailed [machine-readable inventory](data/validation-coverage.json) names all 63 SDL3 test modules and the related machine, capture, asset and audit modules. A family can combine authorities. `semantic_audit.py` inventories declarations, finite evidence links and 622 mappings. `port_layer_coverage.py` attributes host execution to mapped functions, overlays and macros. Neither process independently reruns every linked oracle. The historical exact executable gate certifies bytes and ordered fixups. Runtime branch or data coverage is a separate observation. See [semantic audit](../porting/semantic-audit.md), [port layer](../porting/port-layer.md) and [runtime oracle](../porting/runtime-oracle.md).

| Existing family | Observed simulation scope |
| --- | --- |
| Absolute ticks | **VERIFIED_DIFFERENTIAL.** Four input scenarios crossed with AD15/PC15. Per driver the driving capture contains 296 original and 310 native returns, with 84 agreeing active frame contents seen by frame label. Replay contains 310 and 318 returns. The test asserts 50 exact replay playback states and 25 seek states per driver, in addition to the stated input, raster and driver subsets. Whole IRQ-aligned scenarios remain red. |
| Semantic racing | **VERIFIED_DIFFERENTIAL.** 200 active states and 200 completed indexed frames per driver. Each driver also compares 400 ordered boundary groups, input and the declared sound projection. The same driving script exercises both drivers. |
| Scoped UI and results | **VERIFIED_DIFFERENTIAL.** Original archives cover startup, car/track/opponent selection, editor, file errors, manual crash and replay. Manual crash executes 434 steps and replay pause/rewind/save 201 per driver. The 434-step high-score case repeats the crash with its deliberate score fixture. The tests assert matching typed file/defined record fields and comparable call inputs. |
| Routine and asset checks | **VERIFIED_MACHINE** and **VERIFIED_FORMAT.** Machine cases include all 65,536 result byte pairs, 60 engine delta/mass inputs, 27 race horizon raster cases, sprite/warp/font/graphics windows, explicit alias contracts and both original audio drivers in narrow service scopes. The asset parser independently validates the 41 supplied tracks. These have zero additional paired simulation steps. |
| Earlier runtime measurements | **VERIFIED_MACHINE** within the historical execution environment. Timing captures observed original game behavior in Port Forge, and accepted-source PIT, keyboard and driver paths provide separate derivations. Per-video counter deltas give sampled timing only. |

The regression source scope comes from [tick divergences](../porting/tick-divergences.md), [step divergences](../porting/step-divergences.md), [runtime measurements](../porting/runtime-measurements.md) and the [routine harness](../../tools/porting/diffharness/README.md).

## Representative corpus

**VERIFIED_DIFFERENTIAL.** The published corpus snapshot at `65fafb2` contains **212,520 compared steps** from **52 distinct workloads**, with **191,289 byte-exact** 1,120-byte GAMESTATE records. Each full workload covers paused reconstruction and playback after rewind. Both executions consume the same input positions, so two observed updates per position count as two steps and one workload. The sealed observer uses locked MCGA, AD15, and fixed 30,000 cycles. Native uses the faithful renderer, manual clock, dummy SDL drivers and the null audio sink. No raster payload is compared in this sweep.

| Complete cohort | Workloads | Compared steps | Byte-exact steps | Workloads exact throughout |
| --- | ---: | ---: | ---: | ---: |
| Integrated release recheck | 25 | 93,192 | 72,487 | 22 |
| Newly sampled community replays | 27 | 119,328 | 118,802 | 26 |
| Cumulative | 52 | 212,520 | 191,289 | 48 |

The `20a229a` release recheck replaces the original 55,921 exact-step result on the same 93,192 steps. The [corpus receipt](receipts/corpus.md) records that recheck and later scoped reruns. The added comparisons use an isolated build from `20a229a`, with SHA-256 `f4b96607d77468d01476a4c584bccdb042c98e440baaa04c5144b771822bfcea`. Input identities and per-workload comparison summaries are indexed in the [coverage data](data/validation-coverage.json). Prefix reductions, reruns, incomplete captures, scoped UI scripts and gcov repeats contribute no distinct-workload credit.

**VERIFIED_FORMAT.** The inventory enumerated 1,123 community files. 1,108 passed the 1.1 extent check with 1,983,086 input frames across 115 embedded track hashes. All fifteen extent failures have a word at offset 22 equal to the payload length after a proposed 1,826-byte prefix. With a candidate 24-byte header, 14 embedded track hashes match supported inputs. The data retains these witnesses and leaves the alternate rate unknown. Supported community files are all 20 Hz and include 873 manual and 235 automatic files. Opponent IDs 0, 1, 2, 4, 5 and 6 occur in the community inventory. The controlled DEFAULT replay supplies ID 3 and the 10 Hz observation. The isolated control rechecks compared 1,380 exact steps with existing originals at both rates and through sinking. They retain their existing workload credit. The sample prioritizes player car, opponent, rate, transmission pairings, track identity, embedded road-model variety and replay lengths. Original crash, sink, wall, jump, off-road, route and finish evidence comes from committed state observations.

**DERIVED.** The cumulative corpus covers 11 player cars, opponent IDs 0–6, both player transmissions, both rates and 40 distinct embedded tracks. The new cohort contributes comparisons on 22 tracks. Equal steps in the new cohort cover 34 named road families, with 34 cumulatively. The data records per-family wheel samples and per-car, opponent, transmission, rate and track totals. The saved wheel row lookup estimates geometry occupancy as described below. The longest newly compared replay, `ZCT064_264.44.45`, has 4,269 input frames (213.4 seconds per epoch).

| Newly compared community replay | Car | Opponent | Compared | Exact | First state difference in epoch 1 |
| --- | --- | ---: | ---: | ---: | --- |
| `ZCT012_11_3_PER` | FGTO M | 0 | 2,702 | 2,702 | None |
| `ZCT013_12_1_ROY` | LM02 M | 6 | 3,556 | 3,030 | 1,516, `game_chase_camera_pos[1].z` |
| `ZCT074_Z74DEMO` | PC04 M | 6 | 4,462 | 4,462 | None |
| `ZCT076_03MARKLRIVERS` | ANSX M | 1 | 5,390 | 5,390 | None |
| `ZCT076_04NAVRAS` | ANSX M | 4 | 5,412 | 5,412 | None |
| `ZCT076_05DOTTORE` | ANSX M | 2 | 5,454 | 5,454 | None |
| `ZCT080_14JTK` | PMIN A | 6 | 2,996 | 2,996 | None |
| `ZCT107_10PAVEKILLER` | ANSX A | 0 | 4,840 | 4,840 | None |
| `ZCT037_36_3AKOS` | P962 M | 0 | 3,740 | 3,740 | None |
| `ZCT072_Z72DEMO` | PMIN M | 6 | 4,102 | 4,102 | None |
| `ZCT076_07KRYSTOFF` | ANSX M | 5 | 6,236 | 6,236 | None |
| `ZCT076_10JTK` | ANSX A | 1 | 8,162 | 8,162 | None |
| `ZCT076_Z76-DEMO` | LM02 A | 6 | 3,344 | 3,344 | None |
| `ZCT090_01AYRTON` | VETT M | 0 | 2,852 | 2,852 | None |
| `ZCT091_12KRYSTOFF` | LANC A | 0 | 4,280 | 4,280 | None |
| `ZCT115_14PITMAN` | JAGU A | 0 | 2,872 | 2,872 | None |
| `ZCT116_09DSTIEN` | AUDI A | 0 | 4,586 | 4,586 | None |
| `ZCT016_15_3_ALA` | LANC M | 0 | 4,074 | 4,074 | None |
| `ZCT020_20_3_ZAK` | COUN M | 0 | 3,948 | 3,948 | None |
| `ZCT025_24_3ALAN` | AUDI M | 0 | 2,816 | 2,816 | None |
| `ZCT057_18LEORAMONE` | P962 A | 0 | 2,556 | 2,556 | None |
| `ZCT063_15SUPERBRIAN` | FGTO A | 0 | 4,706 | 4,706 | None |
| `ZCT068_12LEORAMONE` | PC04 A | 0 | 5,028 | 5,028 | None |
| `ZCT077_08SERGIOBARO` | LM02 M | 6 | 2,504 | 2,504 | None |
| `ZCT097_14FREDMEN67` | VETT A | 0 | 5,320 | 5,320 | None |
| `ZCT105_12SATANZIEGE` | JAGU M | 0 | 4,852 | 4,852 | None |
| `ZCT064_264.44.45` | COUN A | 0 | 8,538 | 8,538 | None |

**DERIVED.** The added original captures took 27.2 ms per paired step at the median workload rate. At that rate the remaining million-step target would require about 6.0 additional DOSBox instance-hours plus native execution, packing and analysis. Finite measured coverage is reported above.

Incomplete original attempts are excluded even when their compared prefix is exact.

- `ZCT064_264.44.45` retained 7,757 paired prefix steps for diagnosis. The capture classification is platform timing. One longer retry completed, with 8,538 exact of 8,538 steps.

## Initial corpus and pre-integration observations

**VERIFIED_DIFFERENTIAL.** The sweep ran the pristine locked MCGA executable in the receipt-checked DOSBox-X observer and compared the native faithful executable on the manual clock with a dummy video/audio device and null audio sink. Source baseline `76b6bfc`, the isolated corpus binary was built before concurrent source changes. Each replay uses the same bytes and scripted menu, a paused reconstruction from input 1 to N, and rewind followed by playback of the same input 1 to N. Separate epochs exercise restore and playback scheduling. Each input frame therefore contributes two paired updates and one distinct input position of the recorded sequence. The helper requires both full frame ranges and fails a comparison with an incomplete or mismatched axis. It preserves mismatch reports with state, sound and bounded calls. All raster work still runs. Corpus capture suppresses raster payloads, so this matrix has no new indexed comparison.

Compared **47,922 new steps** across 23 complete workloads, including **28,647 byte-exact** states. Adding the two prior sealed pilot captures gives **93,192 compared steps**, of which **55,921** are byte-exact. Diagnostic repeats (4,636 steps), incomplete runs (10,119 paired prefix steps) and the 635 scoped UI steps are outside the complete-workload total.

| Replay or control | Car | Opponent | Hz | Compared | Exact | First state difference |
| --- | --- | --- | ---: | ---: | ---: | --- |
| alljumps-20 | COUN M | None | 20 | 360 | 360 | None |
| default-10-opp3 | COUN M | 3, COUN | 10 | 180 | 180 | None |
| default-20-opp3 | COUN M | 3, COUN | 20 | 360 | 360 | None |
| default-flood-20 (repeat) | COUN M | None | 20 | 360 | 360 | None |
| default-flood-extended-20 | COUN M | None | 20 | 840 | 840 | None |
| ZCT120_01GUTIX | PMIN M | None | 20 | 2,330 | 2,330 | None |
| ZCT071_Z71DEMO | LANC A | 4, LANC | 20 | 5,262 | 0 | 1, `opponentstate.car_posWorld1.x` |
| ZCT074_03KRYSTOFF | FGTO M | 5, PMIN | 20 | 3,686 | 0 | 1, `game_topSpeed` |
| ZCT077_01CTG | LM02 M | 6, LM02 | 20 | 2,202 | 0 | 1, `opponentstate.car_posWorld1.x` |
| ZCT014_13_1_BON | AUDI M | None | 20 | 2,530 | 2,530 | None |
| ZCT024_23_1BONZ | ANSX M | None | 20 | 1,736 | 1,736 | None |
| ZCT030_29_1_ARGA | VETT M | None | 20 | 1,828 | 1,828 | None |
| ZCT039_38_1GUTI | LANC M | None | 20 | 1,450 | 1,450 | None |
| ZCT049_22CHULK | JAGU M | None | 20 | 1,824 | 1,796 | 899, `game_chase_camera_pos[0].x` |
| ZCT050_01CTG | PC04 M | None | 20 | 2,656 | 2,656 | None |
| ZCT069_18BONZAIJOE | PMIN A | None | 20 | 410 | 410 | None |
| ZCT108_01GUTIX | FGTO M | None | 20 | 1,762 | 1,762 | None |
| ZCT108_07PARADISIO | P962 M | None | 20 | 1,674 | 1,674 | None |
| ZCT118_10SATANZIEGE | COUN A | None | 20 | 490 | 490 | None |
| jaguar-prefix899 (repeat) | JAGU M | None | 20 | 1,798 | 1,796 | 899, `game_chase_camera_pos[0].x` |
| ZCT076_01CTG | ANSX M | 1, ANSX | 20 | 5,250 | 2,460 | 1231, `playerstate.car_route_bearing` |
| ZCT076_02CHULK | ANSX M | 2, ANSX | 20 | 5,308 | 1 | 2, `opponentstate.car_posWorld1.x` |
| ZCT022_22_1BONZ | LANC M | None | 20 | 2,380 | 2,380 | None |
| ZCT035_35_1ARGA | ANSX M | None | 20 | 2,114 | 2,114 | None |
| ZCT080_01AYRTON | PMIN M | None | 20 | 1,290 | 1,290 | None |
| opp6-prefix8 (repeat) | LM02 M | 6, LM02 | 20 | 16 | 0 | 1, `opponentstate.car_posWorld1.x` |
| route-prefix1231 (repeat) | ANSX M | 1, ANSX | 20 | 2,462 | 2,460 | 1231, `playerstate.car_route_bearing` |
| DEFAULT (pilot) | PMIN M | None | 20 | 21,292 | 21,292 | None |
| ZCT053_28ALANCHUYTRIX (pilot) | COUN A | None | 20 | 23,978 | 5,982 | 2992, `playerstate.car_posWorld1.x` |

The following original captures reached the host timeout before their second epoch completed. The prefix comparison is diagnostic.

- ZCT076_01CTG at 220.0 s yielded 5,001 paired prefix steps. A torn final raw log row is retained in the archive and ignored only for this failing receipt.

- ZCT076_02CHULK at 220.0 s yielded 5,118 paired prefix steps. A torn final raw log row is retained in the archive and ignored only for this failing receipt.

**VERIFIED_SOURCE.** `game/race.c:run_game` takes `rate_frame` from the replay header. The benchmark/control profile still selects 20 Hz for normal startup. The two DEFAULT opponent 3 controls use the same timed input durations on the same bundled track with independently encoded 10 and 20 Hz inputs. The extended flood control preserves the first 180 inputs of its short version and appends 240 throttle inputs. Its new observation is water and sinking, so the shared prefixes are marked as repetitions. The opponent and Jaguar reductions and gcov replays repeat inputs for diagnosis and execution evidence. Historical pilot runs are reported separately and included once in the cumulative count. The 635 UI scenario steps are separate from replay-file totals and repeat older fixture inputs. The tested scenarios establish bounded pause, rewind to zero, checkpoint restoration and saving. They exercise neither arbitrary seek targets across every saved checkpoint nor replay UI/PCM after every long capture.

## State and execution evidence

**VERIFIED_SOURCE.** `movecar` stores the observed per-wheel surface and the post-correction wheel position. `getpinfo` uses X and Z shifted by 10, with element offset `30*z+x` and terrain offset `901+30*(29-z)+x` in the embedded file. The analysis uses `frontend.main` row tables and follows the three continuation markers to the anchor in collision coordinates. `track_setup` normalizes internal-only element values `0xb6..0xfc` to 4. A wheel can move during collision response, so a saved position's cell is a coverage indicator for geometry occupancy. Exact query order, chosen subplane, contact tile and hill substitution require a dedicated observation. Road model candidates use the associated base descriptor when the state reports surface 1, 2 or 3. Raw model codes and terrain/element counts are in the data file. This row convention is for `getpinfo` collision positions and differs from the gameplay grid coordinates used in the format description.

**VERIFIED_DIFFERENTIAL.** The new matrix includes ANSX, AUDI, COUN, FGTO, JAGU, LANC, LM02, P962, PC04, PMIN, VETT and opponent IDs 1, 2, 3, 4, 5, 6, across 19 distinct embedded tracks. Player M/A denotes observed manual/automatic mode. The opponent replay header value and observed native/original state counters are both kept. `initsim` forces the original opponent transmission to 1. The 10-Hz steps are bounded to the controlled replay, with ordinary UI startup on the shared 20-Hz profile.

**DERIVED.** Equal committed states touched wheel surface codes 0, 1, 2, 3, 4, 5, terrain cell codes 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, and base-model candidates 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35. Shape families grounded in those codes include Banked large corner, Banked straight, Barrier, Bridge ramp, Chicane variant 1, Chicane variant 2, Crossroads, Elevated crossing, Elevated deck variant, Elevated large corner, Elevated ramp, Elevated ramp variant, Elevated span, Elevation transition, Half-pipe, Highway straight, Highway transition, Horizontal corkscrew, Large corner, Large left split, Large right split, Left banking transition, Left up/down corkscrew, Loop, Pipe, Pipe obstacle, Right banking transition, Right up/down corkscrew, Small corner, Small left split, Small right split, Start/finish, Straight, Tunnel. All 34 cataloged road family names were observed on equal wheel samples. The JSON stores observed and equal sample counts separately and retains file codes even when there is no corresponding equal-state result.

**VERIFIED_DIFFERENTIAL.** PMIN ZCT069 first incurs a penalty at frame 155 and earns a finish at 185. LANC ZCT039 has a jump at 110 and earns a finish at 705. ANSX ZCT024 registers wall response at 587. AUDI ZCT014 touches water at 597 and finishes at 1245. The extended flooded DEFAULT reaches water at 233 and sets sinking flag 2 at 244, with all 840 steps agreeing. ZCT120 first places a committed road-surface wheel in pipe base code 69 at frame 410, with all 2,330 steps agreeing. The manual crash UI recapture compares 434 steps through the result, with the original crash first at 354. LM02 ZCT077 reaches car-contact processed and two crash flags at original step 1021. In the integrated release recheck, the full state now agrees at the collision and both crash flags. The subsequent first differences at 1053 and 1054 are historical wheel angle reads. The exact `ZCT076_03MARKLRIVERS` replay adds an opponent wall crash at 1021 and an earned player finish at 2675. In `ZCT013_12_1_ROY`, the original and native states still agree when the opponent sets sinking flag 2 at 1515.

**VERIFIED_DIFFERENTIAL.** DEFAULT.RPL provides 10,646 recorded input frames (532.3 seconds of 20 Hz replay time). The ZCT053 pilot provides 11,989 (599.45 seconds). Its first state divergence is at 2,992 in both passes. These are long recorded playback paths. Unrestricted live play, OS suspend/resume, and input-device capture across restarts remain open.

**VERIFIED_SOURCE.** `finishgame` sets end flags 1 for crash, 2 for sinking, and 3 for finish. `movecar` raises bit 0x10 of `car_audio_flags` on a wall response, and the car-contact response sets `car_contact_processed`. `game_penalty` accrues in the route update. A penalty observation establishes adjudication. Route-directed scenarios would identify individual shortcuts and characterize the route graph. A finished race here is an earned simulation finish in GAMESTATE. The qualification UI still uses its separate explicit fixture.

**DERIVED.** GCC gcov was collected for a 4,242-step subset with 2,040 state matches using a fresh instrumented baseline. This repeated an exact 10 Hz control, a penalty/finish replay, a jump/finish replay and the diverging LM02 opponent case. The profile includes startup and exploratory execution, and the diverging case contributes coverage. The complete profile has 80 matched object pairs, 89 source paths, 738 entered of 1,146 reported functions, and zero collector errors after shortening the scratch object paths. Zero-call/untaken counts apply to the instrumented binary. GCC edges include compiler lowering and describe native execution.

| Native routine | Calls | Taken / emitted edges |
| --- | ---: | ---: |
| `moveplayer` | 4,242 | 92 / 113 |
| `moveopponent` | 2,382 | 52 / 90 |
| `movecar` | 6,624 | 149 / 224 |
| `doengine` | 6,624 | 103 / 109 |
| `dohandling` | 6,624 | 67 / 78 |
| `gotosim` | 12 | 8 / 12 |
| `finishgame` | 84 | 10 / 39 |
| `gameint` | 13,367 | 19 / 33 |
| `getpinfo` | 57,812 | 289 / 629 |

## Difference classification

**VERIFIED_DIFFERENTIAL.** State-first counts are per distinct workload and cover both epochs. Where the first differing field changes on rewind, the data records each epoch. Engine targets and raw driver requests are separate observations. A single workload can contribute a first difference in each stream.

| Class | New state workloads | Cumulative state workloads | Cumulative first engine targets | Cumulative first raw sound requests |
| --- | ---: | ---: | ---: | ---: |
| gameplay divergence | 0 | 0 | 0 | 0 |
| presentation-only/sound | 0 | 0 | 0 | 2 |
| platform timing | 0 | 0 | 52 | 49 |
| uninitialized historical data: wheelAngle residue | 1 | 4 | 0 | 0 |
| unsupported scenario | 0 | 0 | 0 | 0 |
| incorrect expectation | 0 | 0 | 0 | 0 |
| unresolved | 0 | 0 | 0 | 0 |

**VERIFIED_DIFFERENTIAL.** The integrated release recheck resolves the prior high-bit opponent speed comparison, Jaguar fourth wall retry and ZCT076 missing route link failures on their original tapes. The two epochs of `ZCT049_22CHULK` and `ZCT076_01CTG` now match throughout and the latter earns the finish at 2605. The earlier reports and reproductions below retain the pre-integration measurements. Three inherited workloads still read historical zero-speed `wheelAngle` stack words. Newly sampled state differences occurred in 1 workloads. Operands and fields for each mismatching epoch are recorded in the coverage data or the detailed handoff.

**VERIFIED_MACHINE.** `movecar` writes `wheelAngle` only for nonzero speed at original load 20411 (decimal). The plane-crossing calls at loads 22691, 22991 and 23421 can read these slots when speed is zero. In `ZCT013_12_1_ROY` at input 1515 the sinking opponent has both speed words zero. Both executions compute `intatan(21,-253) = 499`. The next cosine consumes 65037 original and 62273 native on reconstruction, with opponent X 1600651 vs 1600597 in the resulting state. On playback the original cosine operand is 47905, and the same state transition diverges. A first chase-camera field follows the changed opponent position in reconstruction.

**VERIFIED_DIFFERENTIAL.** The first target's elapsed callback count can differ with the other target arguments equal. `game/race.c:gameint` passes `snd_tick_clock` through `game/carsim.c:myupdatesfx1`. An extra `0x27` voice poll at the end of one callback group is classified as platform timing. Different typed request operands are scoped to presentation/sound where only those request streams supply evidence. The first target and raw group records preserve the operands and observed frame. Driver-private state and PCM equivalence remain open.

**VERIFIED_FORMAT.** The fifteen unsupported scenarios are inventory extent failures before capture. The observed safety exits belong to platform timing and are excluded from the complete state counts. **DERIVED.** No incorrect expectation was identified in the complete replay comparator. Prior notes about uninitialized HIG tails and phase-dependent raster checkpoints apply to the separate regression families above.

The later wheel, route and controller checks have separate denominators. [Scoped reruns](receipts/corpus.md).

## Reproduction

### Expanded corpus

Use the isolated binary and fresh output directories. `select_replays.py` consumes the existing inventory output and adds transmissions, embedded model summaries and effective input identities. The stock sweep returns 1 for state or sound differences and emits the same report files. The batch wrapper preserves those verdicts and only orchestrates retry and output directories. It recognizes both a Python timeout and the observer's logged safety `exit`.

```powershell
$w = 'build/workers/nr-corpus2'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = (Get-Location).Path
python port/build.py build --build-dir "$w/sdl3"
python tools/porting/dosbox_observer/build.py --out "$w/observer"
$d = "$w/observer/dosbox-x.exe"
$p = "$w/sdl3/stunts.exe"
python -m tools.native_ready.coverage.control assets/DEFAULT.TRK "$w/control.rpl" --rate 10 --opponent 3
python -m tools.native_ready.coverage.batch run "$w/control.rpl" --out "$w/wave1" --dosbox $d --port-exe $p --timeout 180
python -m tools.native_ready.coverage.batch recover "$w/wave1/control/first" --out "$w/recovered/control" --port-exe $p
$env:STUNTS_TEST_EXECUTABLE = (Resolve-Path $p).Path
python -m unittest tests.test_native_ready_coverage_batch tests.test_native_ready_coverage_tools tests.test_native_ready_coverage_opponent tests.test_sdl3_replay_corpus_tools tests.test_native_ready_divergence_gameplay -v
```

Use the earlier files from `20a229a` to reproduce the original selection, and the [tracked corpus receipt](receipts/corpus.md) for run scope and later checks. Complete original references and raw native projections stay in scratch. The median throughput and completion counts come from the individual receipts.

### Initial corpus and prior scoped regressions

Run from the repository root with original assets and a current sealed observer. Reuse an existing observer only when its `observer-build.json` matches the binary and tracked inputs. The examples create fresh output directories. A nonzero sweep exit records a capture error or disagreement and keeps its artifacts. Full per-step bytes and large traces stay in ignored `build/`.

```powershell
$w = 'build/workers/nr-coverage'
python port/build.py build --build-dir "$w/sdl3"
python tools/porting/dosbox_observer/build.py --out "$w/observer"
$d = "$w/observer/dosbox-x.exe"
$p = "$w/sdl3/stunts.exe"
New-Item -ItemType Directory -Force "$w/inputs"
python -m tools.native_ready.coverage.control assets/DEFAULT.TRK "$w/inputs/default-10-opp3.rpl" --rate 10 --opponent 3
python -m tools.native_ready.coverage.control assets/DEFAULT.TRK "$w/inputs/default-20-opp3.rpl" --rate 20 --opponent 3
python -m tools.native_ready.coverage.control assets/ALLJUMPS.TRK "$w/inputs/alljumps-20.rpl" --rate 20
python -m tools.native_ready.coverage.control assets/DEFAULT.TRK "$w/inputs/default-flood-20.rpl" --rate 20 --flood-offroad
python -c "from pathlib import Path; import struct; r=Path('$w/inputs'); p=bytearray((r/'default-flood-20.rpl').read_bytes()); p.extend(bytes([1])*240); struct.pack_into('<H',p,24,len(p)-1828); (r/'default-flood-extended-20.rpl').write_bytes(p)"
python -c "from pathlib import Path; from tools.native_ready.coverage.control import build; t=bytearray(Path('assets/DEFAULT.TRK').read_bytes()); assert t[217]==4; t[217]=68; p=bytearray(build(bytes(t),'DEFAULT',20)); p[1828:]=bytes([1])*180; Path('$w/inputs/default-pipe-20.rpl').write_bytes(p)"
python -m tools.native_ready.coverage.sweep --out "$w/repro-controls" --dosbox $d --port-exe $p --jobs 2 --timeout 120 (Get-ChildItem "$w/inputs/default*.rpl","$w/inputs/alljumps-20.rpl" | Where-Object Name -ne "default-pipe-20.rpl").FullName
$replays = (Get-Content docs/native-ready/data/validation-coverage.json -Raw | ConvertFrom-Json).workloads | Where-Object { $_.replay -like 'ZCT*' -and $_.cohort -notin @('pilot', 'nr-corpus2') } | ForEach-Object { "build/replays/zak/$($_.replay).RPL" }
if ($replays.Count -gt 0) { python -m tools.native_ready.coverage.sweep --out "$w/repro-stock" --dosbox $d --port-exe $p --jobs 3 --timeout 450 @replays }
python -m tools.native_ready.coverage.measure "$w/inputs/default-10-opp3.rpl" "$w/repro-controls/default-10-opp3/original" "$w/repro-controls/default-10-opp3/port"
python -m unittest tests.test_native_ready_coverage_tools tests.test_native_ready_coverage_opponent tests.test_sdl3_replay_corpus_tools -v
```

To regenerate the isolated gcov evidence, build the same baseline with `python port/build.py build --coverage --build-dir "$w/sdl3-gcov"`. Call `replay_corpus.run_port` with that executable using the four listed inputs and each sealed original's `input.json`. Use `2 * metadata(replay)['frames']` and `max(10000, 12 * steps + 10000)` ticks. Run the four native processes sequentially. Run `python -m tools.porting.port_layer_coverage collect --build-dir "$w/sdl3-gcov" --out "$w/gcov-profile.json"` immediately after those runs. On Windows, copy paired `.gcno`/`.gcda` files into short per-object scratch subdirectories if the collector exceeds the path limit. To extract the branch counts, run `gcov.exe --json-format --branch-probabilities` on the `*_carsim.gcno`, `*_race.gcno`, and `*_trkscene.gcno` files with coverage data and count positive `branches[].count` values per `function_name`. `doreplay` is reported without edges by this particular GCC JSON output, so its call count is evidence of execution only.

The paired UI runs use library entry points because `scenario_oracle.main` currently reads an undeclared audio argument. This compares the five replay checkpoints and saved bytes plus 201 state/frame pairs, then the manual crash path with 434 pairs. Set `STUNTS_TEST_EXECUTABLE` to the isolated executable and save the following as `build/workers/nr-coverage/repro_ui.py`.

```python
import argparse
import sys
from pathlib import Path
from tools.porting.scenario_oracle import capture, run_port, script
for name in ('replay', 'manual-crash'):
    out = Path('build/workers/nr-coverage/repro-ui-' + name).resolve()
    out.mkdir()
    inputs = out / 'input.json'
    script(name, inputs)
    capture(argparse.Namespace(output=out/'original', script=inputs,
        dosbox=Path(sys.argv[1]), ticks=4000, audio='ad15', cycles=30000,
        timeout=120, frames=0, boundaries=True, graphics=False))
    run_port(out/'port', inputs, 'ad15')
```

```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:STUNTS_TEST_EXECUTABLE = (Resolve-Path $p).Path
python "$w/repro_ui.py" $d
foreach ($name in @('replay','manual-crash')) {
    python -m tools.porting.compare_scenarios "$w/repro-ui-$name" --out "$w/repro-ui-$name/comparison.json"
}
```

The generated `default-pipe-20.rpl` is a negative setup case. Reproduce separately with `python -m tools.native_ready.coverage.sweep --out "$w/repro-pipe-setup" --dosbox $d --port-exe $p --timeout 100 "$w/inputs/default-pipe-20.rpl"`. The edited map produced zero simulation states on each side under the bounded runs. The observed failure occurred before vehicle physics ran. To inspect the three optional stock scouting replays listed in `native_geometry_scouts`, use this bounded native-only preview; missing community files are skipped:

```powershell
$scouts = @('ZCT064_01RENATOBIKER', 'ZCT120_01GUTIX', 'ZCT063_01BONZAIJOE')
foreach ($name in $scouts) {
    $input = "build/replays/zak/$name.RPL"
    if (Test-Path $input) {
        $frames = python -c "from tools.porting.replay_corpus import metadata; import sys; print(metadata(sys.argv[1])['frames'])" $input
        python tools/porting/replay_corpus.py $input --port-only --frames $frames --port-exe $p --out "$w/scout-$name"
    }
}
```

Evaluate `StateCoverage.add` over each output's `port/trace.jsonl` and inspect road base codes 68 and 69. These previews have no independent paired-state credit.

See the tracked [divergence probes](../../tools/native_ready/divergence/probe.py) and [corpus receipt](receipts/corpus.md) for first-field reductions.

## Native recommendation

Use the measured original word widths and unsigned speed-limit branches in classic simulation. Include the same opponent tapes and the zero-speed crossing tapes in the executable regression corpus. Preserve routine and whole-state comparisons as distinct tests. Keep the 10/20-Hz replay controls, a true penalty, a wall contact, a sinking, a full original finish and the open failures as separately identified reference inputs. Compare exact ordered state and bounded driver request streams with distinct verdicts. Use replay seek and saved checkpoint tests when designing simulation ownership and restoration.

## Remaining unknowns

- **UNKNOWN. Original stack lifetime across callers.** Original zero-speed plane crossings can consume retained `wheelAngle` words and change vehicle trajectories. The corpus and later wheel-scratch probes establish several specific operands including the INT 8 overwrite on ZCT074. [Wheel reruns](determinism.md#wheel-stack-history). Additional SS:BP producer observations and replay rechecks would establish which stack histories must carry across calls and epochs. Preserve the observed words and original call context as evidence. This limits a general classic trajectory parity claim.
- **UNKNOWN. Complete road, terrain and matchup matrix.** Surface and element samples identify reached geometry. Gcov records the observed native edges. The first stock samples were selected for short local coverage of car IDs and opponent types. Embedded track inventory supplied an additional targeted geometry cohort. The pilot data extends session duration, and the extended water control supplied a confirmed sink. Route-directed input and original physics boundary probes are needed to exercise more element paths and car-contact conditions beyond the verified LM02 crash at step 1021. Keep catalog codes and stage equivalent original fixtures. This blocks an exhaustive gameplay compatibility claim, including every car/transmission/opponent pairing and every contact path within each element.
- **UNKNOWN. General restore closure and long live sessions.** Existing scoped playback compares pause, rewind and saved output, and stock files exercise deterministic reconstruction of long trajectories. The later DEFAULT controller fixture covers two nonzero seeks, live continuation and fresh-process reconstruction. Wider histories and restore closure across several saved checkpoints remain open. [Controller result](determinism.md#live-controller-and-fresh-process-replay-reconstruction). Use independent snapshots across several checkpoint targets, long compaction histories and both legacy rates to extend this claim. Preserve the format and conservative rewind behavior. This limits a full replay/restore claim, especially for new simulation rates.
- **UNKNOWN. Audio schedule equivalence.** Every new replay retains audio differences even in byte-exact gameplay runs. Typed target and group comparisons identify the first request, while earlier pilot and result fixtures identify prehistory and terminal boundary offsets. An original callback-counter/foreground timeline rooted at playback start, followed by driver voice-state observation, would distinguish timing from content changes. Raw ordered capture and null sink are safe evidence representations. This blocks whole-audio agreement claims and leaves the state comparison usable.
- **UNKNOWN. Alternate replay extent support and larger evidence budget.** Fifteen locally supplied community recordings use a different extent. Header and record boundaries were inventoried, and the 1.1 loader was exercised on compatible inputs. Resolve the variant with an independently grounded original loader and versioned parser before including it. Keep raw supplied files intact. The bounded observer is the throughput limit for enlarging the corpus. The new median and recorded attempt outcomes quantify that cost. Broader sampling is feasible off the shared interactive machine with matched per-run receipts. This milestone records the actual finite sample and leaves the million-step target open.
