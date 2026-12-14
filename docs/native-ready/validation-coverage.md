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

**VERIFIED_DIFFERENTIAL.** The sweep ran the pristine locked MCGA executable in the receipt-checked DOSBox-X observer and compared the native faithful executable on the manual clock with a dummy video/audio device and null audio sink. Source baseline `76b6bfc`, the isolated corpus binary was built before concurrent source changes. Each replay uses the same bytes and scripted menu, a paused reconstruction from input 1 to N, and rewind followed by playback of the same input 1 to N. Separate epochs exercise restore and playback scheduling. Each input frame therefore contributes two paired updates and one distinct input position of the recorded sequence. The helper requires both full frame ranges and fails a comparison with an incomplete or mismatched axis. It preserves mismatch reports with state, sound and bounded calls. All raster work still runs. Corpus capture suppresses raster payloads, so this matrix has no new indexed comparison.

Compared **47,922 new steps** across 23 complete workloads, including **28,647 byte-exact** states. Adding the two prior sealed pilot captures gives **93,192 compared steps**, of which **55,921** are byte-exact. Diagnostic repeats (4,636 steps), incomplete runs (10,119 paired prefix steps) and the 635 scoped UI steps are outside the cumulative total.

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

**VERIFIED_DIFFERENTIAL.** PMIN ZCT069 first incurs a penalty at frame 155 and earns a finish at 185. LANC ZCT039 has a jump at 110 and earns a finish at 705. ANSX ZCT024 registers wall response at 587. AUDI ZCT014 touches water at 597 and finishes at 1245. The extended flooded DEFAULT reaches water at 233 and sets sinking flag 2 at 244, with all 840 steps agreeing. ZCT120 first places a committed road-surface wheel in pipe base code 69 at frame 410, with all 2,330 steps agreeing. The manual crash UI recapture compares 434 steps through the result, with the original crash first at 354. LM02 ZCT077 reaches car-contact processed and two crash flags at original step 1021. The opponent trajectory already differs, so car-contact parity remains open.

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

| Classification | Recorded evidence |
| --- | --- |
| Gameplay divergence | **VERIFIED_DIFFERENTIAL.** The high-bit opponent speed-limit cases diverge at epoch 1 frame 1. The original selects acceleration where native selects braking. In `ZCT077_01CTG`, offset 546 `opponentstate.car_posWorld1.x` is 1275647 vs 1275648, and speed is 203 vs 0. `ZCT074_03KRYSTOFF` first differs at `game_topSpeed`, offset 334, due to the same acceleration split. The eight-input prefix preserves the LM02 result across both epochs. `ZCT049_22CHULK` also diverges at epoch 1 frame 899, first at `game_chase_camera_pos[0].x` offset 288, then at player position after a high-speed wall/landing response. Both crash flags agree at that step. Its cause is still unresolved. ZCT076_02CHULK reproduces the opponent split at frame 2 and starts epoch 2 with differing inactive debris coordinates carried from the first pass. ZCT076_01CTG first differs at offset 410 `playerstate.car_route_bearing` (351 vs 511) at both epoch frame 1231 observations. The latter original finishes at 2605 and native does not. Its route choice cause remains unresolved. The JSON names each workload's first fields and the observed phases. |
| Gameplay divergence, historical resolved cases | **VERIFIED_DIFFERENTIAL.** DEFAULT's earlier frame-252 mismatch was an unsigned MSC divide in `doengine`, corrected in `d912f8c` with all 21,292 states agreeing. Step 8 removed an extra inactive update. Step 9 corrected byte comparison, character table ABI, save path/error behavior and text marker adjacency. Earlier tick mouse-reset differences were separately repaired in the later semantic-step path. |
| Presentation-only | **VERIFIED_DIFFERENTIAL.** Step 8's single-row horizon raster differed before its signed-branch fix. The open PC15 Lancia pose uses different rotation operands at the named checkpoint and differs by 137 indices with identical palette. The older tick intro transitions and animation cadence have different publication timing with finite agreeing image contents. |
| Platform timing | **VERIFIED_DIFFERENTIAL.** The older IRQ epoch startup/interleaving, race throttle-frame placement and replay resume tick differences come from observed clock/input phase offsets. The new corpus records different request timing even when all GAMESTATE bytes agree. First target elapsed values, continuous entry24h ramps and callback polling counts remain visible. Exact PIT/driver interleaving is outside the state comparison. |
| Uninitialized historical data | **VERIFIED_SOURCE.** `addhighs` copies partly written local string tails into the HIG record. **VERIFIED_DIFFERENTIAL.** The pilot ZCT053 first diverges at step 2992 with a zero-speed stale `wheelAngle` lead (locked load 20411 writer and 22691/22991/23421 readers). The controlling historical stack write history remains unknown, even though the read of stale automatic storage is grounded. |
| Unsupported scenario | **VERIFIED_FORMAT.** Fifteen community replay headers fail the 1.1 extent check. The alternative extent suggests a 24-byte prefix. The accepted version requires 26 bytes. Variant conversion remains open, and these files contribute zero paired steps. |
| Incorrect expectation | **DERIVED.** Byte equality of HIG tails, raw scheduling equality from a shared deterministic seed, and qualification based on the injected finish value would overstate what the respective tests assert. The current comparator rejects wrong script identity and incorrect step schedule. The repeated driver/corpus inputs are identified below and receive no independent workload credit. |
| Unresolved | **UNKNOWN.** Ordered or content-varying requests following gameplay divergence, the last target at the old replay UI boundary, later results music/poll counts and driver-private audio state remain partly unattributed. Each raw request group count and first observed difference is retained. The first focused tick/step invocation hit its freshness guard during concurrent edits. The isolated baseline checks use the unchanged test assertions and a selected executable. The two 220-second DOSBox timeouts remain incomplete captures. |

**VERIFIED_MACHINE.** `python tools/context.py opponent_op --asm` identifies `moveopponent` at load 18194. The original takes the speed-limit byte into AH at 19406, clears AL at 19410, applies a word subtract at 19418, and compares the resulting word to DS:8F70. JBE at 19425 and JAE at 19444 show unsigned comparisons after word wrap. The Unicorn test executes this locked window in thirteen cases, including threshold and wrap boundaries. The native source expression widens the operands before the comparison, so the high-bit limit's signed value changes the decision. Fix and rerun the port under its owning worker. Detailed first differing values and reproduction are in `build/workers/nr-coverage/HANDOFF-NOTES.md`.

## Reproduction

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
$replays = (Get-Content docs/native-ready/data/validation-coverage.json -Raw | ConvertFrom-Json).workloads | Where-Object { $_.replay -like 'ZCT*' -and $_.cohort -ne 'pilot' } | ForEach-Object { "build/replays/zak/$($_.replay).RPL" }
python -m tools.native_ready.coverage.sweep --out "$w/repro-stock" --dosbox $d --port-exe $p --jobs 3 --timeout 450 @replays
python -m tools.native_ready.coverage.measure assets/DEFAULT.RPL build/workers/replaycorpus/default/original build/workers/replaycorpus/default/port-fixed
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

The generated `default-pipe-20.rpl` is a negative setup case. Reproduce separately with `python -m tools.native_ready.coverage.sweep --out "$w/repro-pipe-setup" --dosbox $d --port-exe $p --timeout 100 "$w/inputs/default-pipe-20.rpl"`. The edited map produced zero simulation states on each side under the bounded runs. The observed failure occurred before vehicle physics ran. To select a valid stock pipe route, run the three scouting inputs named in the JSON via `python tools/porting/replay_corpus.py INPUT --port-only --frames N --port-exe $p --out OUT` with `N=metadata(INPUT)['frames']`. Evaluate `StateCoverage.add` over `snapshots(OUT/'port/trace.jsonl')` and inspect road base codes 68 and 69. These previews have no independent paired-state credit.

The divergent reductions and exact field reproductions are in `build/workers/nr-coverage/HANDOFF-NOTES.md`.

## Native recommendation

Preserve original-word operand policy and make the speed-limit branch explicit before growing the opponent corpus. Preserve routine and whole-state comparisons as distinct tests. Keep the 10/20-Hz replay controls, a true penalty, a wall contact, a sinking, a full original finish and the open failures as separately identified reference inputs. Compare exact ordered state and bounded driver request streams with distinct verdicts. Use replay seek and saved checkpoint tests when designing simulation ownership and restoration.

## Remaining unknowns

- **UNKNOWN. Original stack lifetime and wall response.** Historical `wheelAngle` input and the Jaguar's high-speed wall response can change subsequent trajectory. The replay pilot identifies the zero-speed loads, while Jaguar math agrees on comparable inputs and diverges first after different movement operands at input 898. The comparison covers both epochs. Original call-site locals and Jaguar collision-path arithmetic require further instrumentation. Trace original SS:BP writers and wall/plane intermediates at the first differing call, then test a bounded machine window. Preserve raw state/captured operands as evidence. Guessing persistence or patching the expected pose would block faithful outcome claims.
- **UNKNOWN. Complete road, terrain and matchup matrix.** Surface and element samples identify reached geometry. Gcov records the observed native edges. The first stock samples were selected for short local coverage of car IDs and opponent types. Embedded track inventory supplied an additional targeted geometry cohort. The pilot data extends session duration, and the extended water control supplied a confirmed sink. Route-directed input and original physics boundary probes are needed to exercise remaining element paths and establish car-contact parity. Keep catalog codes and stage equivalent original fixtures. This blocks an exhaustive gameplay compatibility claim, including every car/transmission/opponent pairing and every contact path within each element.
- **UNKNOWN. Nonzero restore targets and long live sessions.** Existing scoped playback compares pause, rewind and saved output, and stock files exercise deterministic reconstruction of long trajectories. Restoration of several nonzero checkpoints across native process sessions remains open. A fresh semantic script with the same targets, independent state snapshots before and after each seek, and resume through completion would resolve this. Preserve the format and conservative rewind behavior. This limits a full replay/restore claim, especially for new simulation rates.
- **UNKNOWN. Audio schedule equivalence.** Every new replay retains audio differences even in byte-exact gameplay runs. Typed target and group comparisons identify the first request, while earlier pilot and result fixtures identify prehistory and terminal boundary offsets. An original callback-counter/foreground timeline rooted at playback start, followed by driver voice-state observation, would distinguish timing from content changes. Raw ordered capture and null sink are safe evidence representations. This blocks whole-audio agreement claims and leaves the state comparison usable.
- **UNKNOWN. Alternate replay extent support and larger evidence budget.** Fifteen locally supplied community recordings use a different extent. Header and record boundaries were inventoried, and the 1.1 loader was exercised on compatible inputs. Resolve the variant with an independently grounded original loader and versioned parser before including it. Keep raw supplied files intact. The pilot estimates roughly 6.6 CPU-hours of original capture alone for one million paired steps at 23.7 ms/step, plus native comparisons and storage. Broader sampling is feasible off the shared interactive machine with matched per-run receipts. This milestone records the actual finite sample and leaves the million-step target open.
