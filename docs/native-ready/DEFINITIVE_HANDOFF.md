# Starting stunts_definitive

Use this repository as a behavioral reference for a separate, 64-bit C++ engine. Start with an independently testable classic 20 Hz simulation. Keep the executable oracle, decoded data and replay inputs traceable to their sources. Add presentation and enhanced rules after the new core can explain its first disagreement with the original. [Architecture proposal](definitive-architecture.md), [native-ready index](README.md).

## What this repository establishes

- **VERIFIED_SOURCE.** The accepted C, assembly and pinned runtime reproduce the Stunts 1.1 MCGA executable and ordered relocations. The reconstruction reports 154,618 C code/data bytes, 36,552 assembly code/data bytes, 8,768 pinned runtime bytes and zero original bytes copied directly into sources. Filenames, many names and declaration layout are reconstruction choices. The locked executable is the behavioral authority. [Reconstruction statement](../reconstruction.md).
- **VERIFIED_SOURCE / VERIFIED_MACHINE.** **GAMESTATE** is the original 1,120-byte checkpoint aggregate. Each **CARSTATE** is a 208-byte car record with motion, wheel, engine and route data. **SIMD** is the legacy vehicle tuning and dashboard record. **rate_frame** selects the historical number of simulation steps per second, 20 or 10. The **replay tape** is one finalized control byte per step. The **checkpoint ring** is the in-memory rolling store of periodic state copies used to seek. The 1.1 replay file contains a 26-byte header, two 901-byte map planes and the tape. Its rate is one byte at 0x16, followed by padding. The file carries neither checkpoints nor the six live Kevin random generator bytes. [Canonical records](canonical-types.md), [replay model](replay-model.md).
- **VERIFIED_MACHINE.** **diffharness** is the repository's Unicorn-based runner for a locked original routine with controlled registers, memory and call context. A **DOSBox-X observer** is a locally built, instrumented emulator that records whole-program steps, call boundaries, audio requests and optional framebuffer observations. A sealed capture binds the original executable, input and observation configuration to its receipts. [Portability machine checks](portability.md#portable-arithmetic-and-bytes), [replay corpus procedure](../porting/replay-corpus.md).
- **VERIFIED_DIFFERENTIAL within the cited cases.** The **faithful renderer** is the indexed 320×200 reference with a 4:3 presentation. The current **modern renderer** produces native world polygons and extra horizontal visibility while reusing port adapters. Source and probes recover world placement, camera matrices, authored visibility, primitive ordering and composition. The fixed-tape forward comparisons support decoupling presentation cadence from gameplay under tested conditions. Audio has separate observations and can disagree on state-exact tapes. [Rendering semantics](rendering-semantics.md), [scene construction](scene-construction.md), [determinism](determinism.md), [coverage differences](validation-coverage.md#difference-classification).

## Transfer first

1. **Independent checks and identities.** Transfer the comparison schemas and harnesses from `tools/porting/diffharness/`, `tools/porting/replay_corpus.py`, `tools/porting/compare_step_streams.py`, `tools/porting/step_oracle.py`, `tools/native_ready/coverage/` and `tools/native_ready/determinism/`. Keep the corresponding tests and sealed evidence in this reference checkout. Port the observation interface to the new executable with the same semantics and version it. Copy fixture definitions, input manifests and hash-identified local replays, including DEFAULT and the community regressions named in the coverage data. Obtain original assets, community replay files and any pinned proprietary tools locally. [Coverage inventory](data/validation-coverage.json), [corpus receipts](../porting/replay-corpus.md), [headless harness](determinism.md#running-the-reference).
2. **Asset and state schemas.** Transfer `data/canonical-types.json`, `data/state-ownership.json`, `data/asset-formats.json`, `data/track-elements.json` and the format/track tests. The standard-library format modules are useful as reference decoders. Start with `formats/archive.py:decode_archive,encode_archive`, `compression.py:decompress,decode_rle,decode_vle`, `records.py:decode_car,decode_track,decode_replay,decode_opponent,decode_highscores`, and `track/model.py` for footprints and checked legacy import. Add `graphics.py:decode_shape3d,decode_shape2d,decode_font` and `audio.py:decode_events,decode_audio_bank,decode_mt32_plb` when binding presentation. Keep untouched bytes for round trips and use native runtime types beyond the decode boundary. [Asset loading](asset-formats.md), [track model](track-model.md), [reuse inventory](data/reuse-inventory.json).
3. **Reference models and experiment definitions.** Transfer `tools/native_ready/portability/include/word_arithmetic.h`, `tools/native_ready/physics/{model,contact,powergear}.py`, `data/physics-constants.json`, `data/timestep-inventory.json` and `data/physics-experiments.json`. The latter embeds definitions, timed controls, track recipes, measurement rules and distinct original/native result identities. Keep `physics_experiments/{schema,fixtures,trajectory,metrics,runner,report}.py` and their tests. Reuse models such as `model.engine`, `steer`, `shock`, `flight` and `contact.collision` for independent bounded tests. Treat measured results according to their authority and particular setup. [Physics equations](physics-model.md#validation-and-reproduction), [experiments](physics-experiments.md#definitions-and-result-schema), [word arithmetic](portability.md#portable-arithmetic-and-bytes).
4. **Scene and event contracts.** Transfer `data/render-snapshot-contract.json`, `data/interpolation.json`, `data/audio-events.json`, `data/input-controls.json`, the static scene exporter and their machine checks. Reuse identity, primitive and event contracts while moving platform I/O behind SDL services. [Scene exporter](scene-construction.md#executable-evidence), [camera channels](cameras-and-interpolation.md#interpolation-classification), [input and audio](audio-and-input.md).

## Source import order

Materialize the actual pre-GCC input before reading the port as a template. The export includes injected code, native providers, macros/flags, source origins and command operands. The published i686 verification recompiled 84/84 byte-identical COFF objects for its recorded profile. Go to the accepted source and machine window whenever a rewrite's semantics are unclear. Absolute sound observer includes described in the materializer report reflect its earlier snapshot. The port switched to build-path header lookup as of 2026-12-15 / `c2f18cb`. [Compiler inputs](native-source-handoff.md#the-compiler-input-boundary), [reuse data](data/reuse-inventory.json), [port parity](determinism.md#cross-object-reads-and-port-parity).

| Import or extract in this order | What to keep and how to prove it |
| --- | --- |
| 1. Fixed math and RNG. Start with the portable word header, `port/{matrix,polang,sincos,random}.c`, `lib/{fontmat,mathres,gfxres}.ASM` and `game/rpmrand.ASM`. | Reuse with explicit arithmetic. Recover exact trig tables, per-product shifts, ordered overlap and Kevin byte state. Test `mat_vec`, `intatan` and `myrandom` against original windows. Import `lib/heapsort.c:shellsort` directly where paired descending word sort and its equal-key behavior are needed. |
| 2. Data and world. Use `port/resource.c`, `lib/fileio.ASM`, `game/trkconst.c`, `game/trkscene.c:compiletrack,getpinfo,getwpinfo`, `lib/{wheel,whlhelp,whlhelp2,whlhelp3}.c` and the portable decoders. | Extract bounded directories and collision queries. Compare decoded extents and route products, including reversed paths, signs, speed classes, sentinels and asymmetric terrain. The route compiler and physics queries have distinct placement rules. |
| 3. Core. Start from `game/carsim.c:getsimdata,initcar,initsim,movesim,moveplayer,moveopponent,doengine,dosteering,dohandling,movecar,doshock,findcar,gettlistpoint,finishgame`, the native replacements in `port/vehicle.c` and the applied compatibility contracts in the generated source. | Reuse semantics with explicit arithmetic and owned state. Preserve both speeds, timer and gear state, contact/surface sampling, update order and terminating effects. Implement and measure each boundary before composing the step. |
| 4. Replay and live control. Extract `game/race.c:gameint,moveeverything,mousesteer,run_game,loadreplay,savereplay,doreplay` and `game/carsim.c:gotosim`. | Separate transport, scheduler, input sampling and persistence. Use `port/tick_clock.c`, `port/input.c`, `port/input_script.c` and trace/seed hooks as reference adapters or test tools. Test rewind semantics, compaction, live gating and staged resume separately. |
| 5. Presentation and sound. Extract instance placement from `game/render.c:drawworld` and chase/trackside state from `game/race.c:movehelicopters`. Use `port/render/{tile_expansion,triangulate2d,edge_chain_tessellator,modern_wheel,renderer_camera_scene,renderer_sky,renderer_ui}.c` as cleanup candidates. | Keep camera and renderer capture glue as reference. Carry named material contexts, palette, masks and ordering into native draw data. Extract engine-event and sequencer logic from `game/audioeng.c`, `lib/{audiochk,audiofn,audioply,audiores}.c`. Evaluate `port/{ad15_driver,pc_speaker,port_opl3,audio_sdl}.c` and pinned Nuked OPL3 after checking spans, lifetime and clocks. |
| 6. UI/editor. Recover track and score behavior from `game/{trackedt,frontend,uires}.c` and the validated track model. | Build native UI and checked legacy export from domain operations. Retain the proven setup and score adjudication functions as tests. |

This order follows the subsystem inventory. Its dependency lists include lexical and indexed leads with bounded evidence. [Reuse and discard inventory](native-source-handoff.md#reuse-and-discard-inventory), [canonical data](canonical-types.md), [architecture](definitive-architecture.md#modules-and-dependency-direction).

Replace DOS/BIOS, near/far storage, CRT call bridges, generated declaration views, startup calibration, VGA memory and page flips with native services. The generated inputs and reconstructing compiler/linker remain in the reference repository. Leave the indexed raster, legacy sprites and font paths as visual oracles. New presentation may use full redraw, larger GPU queues, arbitrary aspect/resolution and independent repaint cadence immediately, with classic framing available for comparisons. Legacy draw limits can influence the reference image. Keep the classic 24-slot debris lifetime, because occupancy affects events and RNG. Keep legacy file dimensions and code validation at export while allowing a separate editor format to grow. [Reuse and discard inventory](native-source-handoff.md#reuse-and-discard-inventory), [render limits](rendering-semantics.md#projection-selection-and-facing), [track recommendation](track-model.md#native-recommendation).

## Preserve these semantics through each transformation

- Use the exact operand width and signedness at each step. Explicitly narrow/wrap byte, word and long operations. Keep arithmetic shifts separate from signed division, which truncates toward zero. Keep signed and unsigned comparisons after the original truncation, explicit LE loads, MSC helper count/overflow behavior, and original alias/write order where observable. Preserve Q8 speeds, the 64:1 fine/coarse position scale and 0x400 angles, with Q14 trig/product rounding per call site. Examples include unsigned long division in `doengine`, unsigned word thresholds in `moveopponent`, and wrapped low-word tripling before `doshock` shifts. [Arithmetic](portability.md#portable-arithmetic-and-bytes), [physics units](physics-units.md), [first-difference regressions](../../tests/test_native_ready_divergence_gameplay.py).
- Keep distinct engine and movement speeds, old-speed synchronization, gear and RPM thresholds, steering reversal and quantization, six grip classes, ordered wheel queries, gravity/penetration retries, collision latch ordering, termination, penalties and finish timing. Preserve powergear and inversion behavior through their equations. Keep only independently established scratch/adjacency values in the compatibility layer and make unsupported cases visible. The [compatibility table](definitive-architecture.md#compatibility-policy) maps each known artifact to an explicit profile rule. [Physics model](physics-model.md), [collision model](collision-model.md), [track model](track-model.md).
- Match the original init variant, input latch, pre-increment checkpoint, player-before-opponent order, debris and RNG chronology, gate/elapsed/end state and replay cursor policy. A saved aggregate can contain old RNG bytes. Native whole-session persistence also needs phase, pending signal/analog controls, history and controller state, with cache pairs restored or invalidated. [Ordered execution](simulation-boundary.md#ordered-execution), [continuation](determinism.md#fresh-process-continuation).

## Stand up and validate the core

1. **Create an observation schema first.** A sample identifies profile/version, original asset/replay/track hashes, entry seed, mode, rate, absolute step/epoch, consumed byte, and typed post-step fields. Expose gameplay, continuation and diagnostic state streams. Pack full legacy records separately when claiming raw parity. Exclude host addresses and implicit padding from semantic hashes. Use a raw comparer with unchanged expectations for a raw claim. [Observation profiles](determinism.md#observation-profiles), [original capture files](../porting/replay-corpus.md#reference-and-diagnostic-files).
2. **Prove initialization and routine boundaries.** Decode an original track and both tuning records. Compile the route and place the cars. Match initial route results, track/vehicle identities and seed before stepping. Run fixed math, engine, contact and route machine cases. Begin with stationary/neutral and throttle on DEFAULT, then add manual shifts, analog finalization, an opponent, a crash and a finish. Include the raised unsigned AI limit and last 10 Hz steering bucket as routine discriminators. [Physics model](physics-model.md#initialization-and-precise-step-order), [track probes](track-model.md#validation-profiles), [coverage differences](validation-coverage.md#difference-classification).
3. **Compare at committed step boundaries.** First run the SDL port headlessly with known seed and steps as a native control. Use sealed DOSBox-X data for claims about the original. In the normal replay scenario compare initial paused reconstruction and replay playback separately. Align by observed epoch/frame, consumed byte and number of committed updates. A full N-byte tape gives two N-step epochs in that scenario. Abort a full-coverage claim if an epoch times out, is short or fails identity checks. Report sound, pixels and game state separately. The coverage snapshot at `8b036f4` reported 93,192 paired steps and 55,921 raw matches across 25 completed workloads including pilots. This predates the two isolated divergence repairs and the round 3 rerun. The repaired cases repeat earlier inputs and add no independent workload credit. [Coverage](validation-coverage.md#representative-corpus), [corpus](../porting/replay-corpus.md), [later receipts](../../build/workers/nr-divergence/REPORT.md).
4. **Explain the first difference.** Compare typed values and raw offsets at first divergence and nearby input steps. Compare ordered call operands for the preceding input. Equal operands with unequal outputs point toward the callee. Unequal operands require tracing producers. Re-execute a bounded original window with the same register/memory context and add a reduced regression on both the original and new implementation. Recompare the entire tape and both epochs. Do not repair a mismatch by discarding states, injecting a later pose or changing original expectations. [First-difference workflow](../porting/replay-corpus.md#original-grounded-port-fix), [checked divergence cases](../../tools/native_ready/divergence/probe.py).
5. **Validate each subsequent transformation.** Change one owner or arithmetic boundary at a time. Compare the same initialization, committed states, ordered events, and applicable raw, graphics or sound outputs on the unchanged reference. Exercise negative, overflow, singular and overlapping-span cases, and run independent compiler/64-bit/sanitizer checks as available. Compare uninterrupted and fresh-process restored execution after meaningful nonzero cuts. Add a new fixture for new semantics and keep original comparisons visible across any profile split. [Portability](portability.md), [restore evidence](determinism.md#fresh-process-continuation), [coverage scope](validation-coverage.md#authority-and-scope).

## Staged migration

| Milestone | Work and acceptance |
| --- | --- |
| M0. Reproducible reference | Provision local assets and dependencies. Materialize the source, verify export and asset decoding, identify all fixtures by hashes and obtain sealed DOS captures. Run locked-routine and corpus tool tests. Record which optional local fixtures are missing. |
| M1. Headless classic 20 Hz | Implement value-based step and data bindings. Compare initialization and arithmetic windows, DEFAULT and staged crash/finish/opponent controls, then the corpus. Accept a documented supported profile only after required tapes agree per step with the original. Report remaining counterexamples and compare raw diagnostics independently. |
| M2. Replay and live transport | Add legacy file round trip, rated 10 Hz ingestion, pause, multiple nonzero seeks, live analog finalization, staging and compaction. Test fresh-process restores and repeated continuations with live RNG, gate and elapsed history. Check long 10 Hz memory bounds separately from original overwrite behavior. Run same-tape tests with rendering disabled, repeated or changing and with active audio into a null sink. |
| M3. Scene and GPU | Export world-space scene IDs, origins, overlays, yaw and car/wheel states before projection. Compare static placement and dynamic snapshots. Introduce persistent meshes, explicit culling groups, palette materials and backdrop, ordinary depth, ordered/cutout and compositor passes. Check the DEFAULT hill/road/stripe tie at tile (7,16), pipe faces 4–5 at (22,11..13), wheels, near-clipped and concave contours and cockpit masks against the indexed reference. Require faithful reference images and unchanged gameplay, plus explicit GPU expectations for intentional presentation differences. [Ordering witnesses](rendering-semantics.md#stock-counterexamples-to-depth-only-drawing). |
| M4. Interpolation, audio and editor | Buffer immutable snapshots and sample one coherent time for car and camera. Slerp verified body rotations, interpolate translation, signed steering and suspension, and step gear/contact/UI events. Cut on seek, restart, camera sample/mode changes and affected identity generations. Check angle wrap, inverted roll, jumps, crash and seek at variable refresh. Verify null/dummy/real PCM timing independently and legacy editor round trips. [Camera contract](cameras-and-interpolation.md#interpolation-classification), [audio boundary](audio-and-input.md#native-recommendation). |
| M5. Enhanced research | Keep 20 Hz decisions and test fractional transport and gravity at 120 Hz, with 40/60/240 controls. Compare common endpoints and first differing event. Add sweep/contact entry, bounded iteration and stable tie tests. Measure suspension, slopes, long rests, landings, wall and simultaneous two-car impacts, RNG draws, penalties, finish order, replay portability and CPU cost. Keep enhanced replay and scoring versioned until calibration and design acceptance. [Feasibility](enhanced-physics-feasibility.md#native-recommendation). |

## Reproduce the reference evidence

Run these commands from the reconstruction root in PowerShell with fresh scratch output directories. Local prerequisites include original assets under `assets/`, the pinned Python dependencies, i686 compiler and SDL3 for native comparison, and the sealed observer's platform inputs for fresh whole-game captures. Additional community cases expect files under `build/replays/zak/`. The reconstruction README details setup and independent exactness checks. [Setup](../../README.md#setup).

**Compiler inputs and machine-checked contracts.**

```powershell
python tools/native_ready/source_handoff/materialize.py --out build/workers/nr-handoff/native-source
python port/build.py build --build-dir build/workers/nr-handoff/sdl3
python tools/native_ready/source_handoff/verify.py --source build/workers/nr-handoff/native-source --baseline build/workers/nr-handoff/sdl3 --out build/workers/nr-handoff/replay-objects
python -m unittest tests.test_native_ready_source_handoff_materialize tests.test_native_ready_source_handoff_inventory -v
python -m tools.native_ready.formats.audit
python -m tools.native_ready.formats.machine
python -m tools.native_ready.formats.native
python -m unittest tests.test_native_ready_formats_core tests.test_native_ready_formats_assets -v
python -m tools.native_ready.track assets --editor
python -m tools.native_ready.track.catalog --check
python -m tools.native_ready.track.machine --assets assets
python -m unittest tests.test_native_ready_track_model tests.test_native_ready_track_machine -v
python -m unittest tests.test_native_ready_datamodel_layouts tests.test_data_alias_bounds -v
python -m unittest tests.test_native_ready_portability_arithmetic tests.test_native_ready_portability_layout -v
python tools/context.py movecar --asm
python -m unittest tests.test_native_ready_physics_machine -v
python -m unittest tests.test_diffharness_anchor tests.test_sdl3_engine_arithmetic -v
python -m tools.native_ready.physics.powergear
```

These are the workstream commands for [source export](native-source-handoff.md#reproduce-the-handoff), [formats](asset-formats.md#reproduce), [track](track-model.md#validation-profiles), [state](state-ownership.md#reproduce), [portability](portability.md#scope-and-reproducibility) and [physics](physics-model.md#validation-and-reproduction).

**Headless continuation, then original-backed comparison.**

```powershell
$work = 'build/workers/nr-determinism'
python port/build.py build --build-dir "$work/sdl3"
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/example" --steps 620 --save-at 580
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/resume" --steps 620 --load "$work/example/snapshot.bin" --restore race
python -m tools.native_ready.determinism compare "$work/example/steps.jsonl" "$work/resume/steps.jsonl" --start 581 --profile continuation
python -m tools.native_ready.determinism hashes "$work/example/steps.jsonl"
python -m tools.native_ready.determinism batch assets/DEFAULT.RPL "$work/default-matrix" tools/native_ready/determinism/presentation-plan.json --steps 420
python -m tools.native_ready.determinism.experiments "$work/closure"
python -m unittest tests.test_native_ready_determinism_harness tests.test_native_ready_determinism_rng_machine -v
python tools/porting/replay_corpus.py --inventory --replay-dir build/replays/zak
python port/build.py build
python tools/porting/dosbox_observer/build.py --out build/workers/replaycorpus/observer
python tools/porting/replay_corpus.py assets/DEFAULT.RPL --out build/workers/replaycorpus/default-new --dosbox build/workers/replaycorpus/observer/dosbox-x.exe
python -m unittest tests.test_native_ready_coverage_tools tests.test_native_ready_coverage_opponent tests.test_sdl3_replay_corpus_tools -v
```

For the scoped long and community controls, use the full [coverage commands](validation-coverage.md#reproduction), which select exact replay IDs and output directories. Run the parity checks on the rebuilt port. The divergence module includes two locked-machine tests and native tests that require the executable selected below. Earlier isolated builds and boundary receipts remain useful for diagnosing changes. State and sound verdicts can differ on the same tape. [Headless procedure](determinism.md#running-the-reference), [paired corpus](../porting/replay-corpus.md#capture-and-compare-one-replay), [divergence reproduction](../../build/workers/nr-divergence/REPORT.md#reproduction).

```powershell
python port/build.py build --build-dir "$work/parity-sdl3-accept"
$env:STUNTS_TEST_EXECUTABLE = (Resolve-Path "$work/parity-sdl3-accept/stunts.exe").Path
python -m unittest tests.test_native_ready_determinism_parity tests.test_native_ready_determinism_resource_parity -v
python -m unittest tests.test_native_ready_divergence_gameplay -v
```

**Physics measurements and presentation.**

```powershell
python port/build.py build --build-dir build/workers/nr-experiments/sdl3
$lab = 'build/workers/nr-experiments'
$runner = 'tools.native_ready.physics_experiments.runner'
python -m $runner --out "$lab/example" --case 'longitudinal-*-p962-*-20'
python -m $runner --out "$lab/check-list" --list
python -m unittest tests.test_native_ready_physics_experiments_schema tests.test_native_ready_physics_experiments_metrics tests.test_native_ready_physics_experiments_smoke -v
python -B -m tools.native_ready.timestep.audit
python -B -m tools.native_ready.timestep.model --csv build/workers/nr-timestep/traces.csv
python -B -m tools.native_ready.timestep.quantization
python -B -m tools.native_ready.timestep.verify
python -B -m unittest tests.test_native_ready_timestep_models tests.test_diffharness_anchor -v
python -m tools.native_ready.render.scene_dump assets/DEFAULT.TRK --out build/workers/nr-render/default-scene.json
python -m unittest tests.test_native_ready_render_machine tests.test_native_ready_render_scene -v
python -m unittest tests.test_sdl3_shape_pipeline tests.test_sdl3_modern_wheel_oracle -v
python -m unittest tests.test_native_ready_audio_input_machine -v
```

The full experiment matrix includes original-backed selected cases and distinct native-only results. Use the exact definitions and selected original globs from the experiment doc. [Matrix commands](physics-experiments.md#run-the-experiments), [rate experiments](enhanced-physics-feasibility.md#reproduction), [render checks](rendering-semantics.md#executable-evidence), [audio checks](audio-and-input.md#reproducing-the-checks).

## Remaining unknowns

The immediate investigations are the zero-speed Countach stack history, remaining fifth-retry collision scratch producers, different arena histories for missing links and opponent costs, row-29 collision effects with live audio resource state, long original 10 Hz sessions and real multi-seek/live restore closure. Keep raw and semantic observations independently and resample the current port after the determinism and source rounds. Audio IRQ/foreground attribution, arbitrary camera clearance, GPU contour/order cases and high-rate coupled solver behavior each have their own acceptance. The [unknown register](remaining-unknowns.md) gives impact, evidence, safe representations and blocked claims.

## Native recommendation

Begin with M0 and M1, retain the classic profile as the default criterion across transformations, and report the first failing step and operand. Once initialization, routine checks and paired recordings are reproducible, changes to rendering and platform ownership can move independently of the 20 Hz rules.
