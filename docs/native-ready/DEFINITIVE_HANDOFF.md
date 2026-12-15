# native-ready-v1 handoff

## Supported behavior and acceptance

Start stunts_definitive with the classic **20 Hz** step and explicit initial state, asset bindings and compatibility inputs. Support **10 Hz legacy** where the rate-specific fixtures establish behavior. Preserve the measured rate-specific floors, tables and event cadence in both profiles. For any claimed classic profile, compare the consumed byte, frame and typed state on every committed step, with a separate comparison of all 1,120 GAMESTATE bytes. Seal original expectations independently of the native executable. Historical reconstruction acceptance is the locked image and its 2,588 ordered relocations, with separate accounting for C, ASM, pinned runtime and zero raw bytes. The wave-4 validation verdict is tracked separately. [Time-step evidence](timestep-analysis.md), [comparison profiles](determinism.md#observation-profiles), [gate status](STATUS.md).

| Evidence axis | Measured result and scope |
|---|---|
| Classic simulation, VERIFIED_DIFFERENTIAL | At `65fafb2`, 191,289 of 212,520 committed states matched byte for byte across 52 distinct workloads, 48 exact throughout. The earlier cohort went from 55,921 to 72,487 exact out of 93,192 across the same 25 workloads, 22 exact throughout in the recheck. Pause-load reconstruction and playback are separate observation epochs of each workload. [Corpus](validation-coverage.md#representative-corpus). |
| Later classic reruns, VERIFIED_DIFFERENTIAL | Wheel scratch at `3ae73b7` gives ZCT053 23,978/23,978, ZCT077 2,202/2,202 and ZCT074 2,766/3,686 at 30,000 cycles. ZCT074 playback first differs at 924 after INT 8 leaves ES in the wheel scratch. ZCT013 has the same zero-step signature in the corpus and lacks a documented complete post-fix rerun. Route history at `d66c931` gives 650/650 on the AD15 JAGU replacement drive. PMIN in-place reload still differs on 157 costs in each measured capture despite matching routes and short drives. These are scoped reruns with their own denominators. [Wheel evidence](determinism.md#wheel-stack-history), [route history](route-heap.md), [corpus receipt](receipts/corpus.md). |
| Transport, VERIFIED_DIFFERENTIAL | `c14f3c3` compares 678 live/seek commits with two nonzero seeks, a byte-identical save and all 637 fresh-process reconstructed commits. Arbitrary historical entry RNG, broader live histories and downstream long-10-Hz seek behavior remain open. [Controller receipt](data/controller-closure.json), [checkpoint window](data/checkpoint-window.json). |
| Sound, VERIFIED_DIFFERENTIAL | In the Round 3 29-run diagnostic population, the combined sound verdict differs on all runs. The ninth word is elapsed eligible callbacks and the first raw request difference is often a poll. Scoped start, cursor, return and completion fixtures establish event behavior. PCM, full driver state and physical timing have independent limits. [Audio evidence](audio-and-input.md), [sequence receipt](data/audio-sequence-agreement.json). |
| Rendering, VERIFIED_MACHINE and DERIVED | Keep the faithful indexed 320×200 path for pixel assertions. Independent world export, integer camera samples, primitive order and indexed coverage witnesses constrain a new GPU backend. The corpus compares core records only. [Scene](scene-construction.md), [ordering](rendering-semantics.md), [camera samples](data/camera-machine-samples.json). |

Port **`longitudinal-pavement-p962-automatic-20`** first. Its 0–60 time is 3.25 s, peak before coast is 168.42 mph and stop after brake is 4.80 s. Then port **`longitudinal-pavement-coun-manual-10`**. Expect 0–60 in 5.20 s and shifts at steps 41, 75, 117 and 152 on the recorded controls. Require raw equality throughout each original window. The metrics are DERIVED and the paired windows are VERIFIED_DIFFERENTIAL. The 14 independently compared experiment windows total 11,964 exact steps and have their own population. [Experiment procedures and results](physics-experiments.md), [case data](data/physics-experiments.json).

## Clean-checkout quick start

From the repository root on Windows, use Python 3.10+ and local original assets under `assets/`. The asset-only checks need the game resources and replay. Locked windows also need the locked executable inputs and Capstone 5.0.3 and Unicorn 2.1.4 in `build/python`. For the SDL comparison, the recorded i686 export used MinGW GCC 16.2.0, SDL3 3.4.16 and hash-pinned Nuked OPL3. Use a fresh scratch root per run. [Repository setup](../../README.md#setup), [dependency lock](../../requirements-build.txt), [native source receipt](receipts/native-source.md).

```powershell
$work = Join-Path 'build' ('handoff-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
python -B tools/porting/replay_corpus.py --inventory
python -B -m tools.native_ready.formats.dependencies --assets assets --skip-machine --report "$work/assets.json"
python -B tools/context.py movecar --asm --callers
python -B -m tools.native_ready.physics_experiments.runner --list --case 'longitudinal-pavement-*-*-20'
python -B port/build.py build --build-dir "$work/sdl3"
$exe = Join-Path $work 'sdl3/stunts.exe'
python -B tools/native_ready/source_handoff/materialize.py --out "$work/source"
python -B tools/native_ready/source_handoff/verify.py --source "$work/source" --baseline "$work/sdl3" --out "$work/objects"
python -B -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/native" --exe "$exe" --steps 4
```

Check for an asset dependency report, the locked `load_04da2` window, a list of matching experiment IDs, four direct native commits and complete COFF equality against the isolated build. The 84/84 receipt includes `classic_song_tracks.inc` and is bound to its fingerprint. A fresh export records its own fingerprint. The native direct run is a smoke test of the boundary. [Export commands](native-source-handoff.md#reproduce-the-handoff), [direct harness](determinism.md#running-the-reference).

## Step order

**VERIFIED_SOURCE**, with observed transitions in the controller receipt. A display refresh can present the last committed sample at any time.

```text
Raw / eligible callback lane   INT 8 → guards → callback slots; separate divide-by-five BIOS chain
                                               │ gameint: service queued audio first
Frame opportunity lane         stop / pause / buffer / end-delay gates; frmcs_time = 100 / rate_frame
                                               │ eligible expiry; replay requests ½, 1 or 2 steps
Replay deadline lane           moveeverything → tmr2 (demand)
                               live: latch pending ring slot and tape byte; advance recorded extent
                               replay: advance within tape; seek restores core + Kevin via gotosim
                                               │ run_game catches up until game_frame == tmr2
Committed step lane            old game_frame → finalize live analog using pre-engine speed2
                               → read tape[old frame] → latch game_inputmode → checkpoint + Kevin
                               → increment game_frame → update end-delay (game_end_reason)
                                       ├─ waiting: staged audio → gate motion → approach if needed
                                       └─ active: player → opponent → chase → debris → staged audio
                                                  │          │                    │
                                                  └─ contact/finish events + RNG  └─ later callback
                               stage-to-live → initsim(-1), clear recorded extent and restart cursor
                               continue-driving → truncate tape at selected frame
```

`gm_playmode` is outer transport (1 stage, 0 live, 2 replay), with `inrepflg` holding replay pause. Core +0x3F5 `game_inputmode` gates stepping (0 waiting, 1 latched on nonzero input, 2 set by `initlogo`). Core +0x3F6 `game_end_reason` is also spelled `game_3F6autoLoadEvalFlag` in the shared race view. Crash and finish enter end branches, and Escape can call `finishgame(4,0)` from the outer loop. Replay seek restores the saved latch and rewind state before replaying to demand. Player contacts see the old opponent and the opponent sees the updated player. Contact can emit audio and initialize debris using Kevin before the later debris integration. [Ordered calls](simulation-boundary.md#ordered-execution), [shared fields](../../include/gamestat.h), [transport](replay-model.md).

## Module ownership and value flow

**HYPOTHESIS** for the clean-engine boundaries. The linked source and evidence define the current producers. Publish immutable values after a committed step and identify simulation, view and entity generations independently.

| Owner and current path | Outgoing interface | Smallest useful check |
|---|---|---|
| Decode and bind, [formats/dependencies.py](../../tools/native_ready/formats/dependencies.py), [race.c](../../game/race.c) | Raw header, map and tape byte spans plus typed mesh, SIMD tuning and plane/wall handles → track, session, scene and audio | [Dependency graph](data/asset-dependency-graph.json), [binding tests](../../tests/test_native_ready_formats_dependencies.py). |
| Track and routes, [trkscene.c](../../game/trkscene.c), [track/model.py](../../tools/native_ready/track/model.py) | Cell owners, plane/wall records, route node and camera IDs → sim and scene. Explicit arena inputs include wrapped predecessor, `td3` sentinels, prior archive cost bytes and CHHT offset. | [Route heap data](data/route-heap.json), [production route tests](../../tests/test_native_ready_routeheap_production.py). |
| Classic step, [carsim.c](../../game/carsim.c), [classic_wheel.h](../../port/classic_wheel.h) | Typed poses, wheel contacts, route and RNG state, effect events → camera, scene and audio. Raw 0x460-byte core and frame/input → oracle comparator. Keep the compatibility scratch state explicit. | [Physics windows](../../tests/test_native_ready_physics_machine.py), [wheel tests](../../tests/test_native_ready_stack_wheel.py). |
| Transport, [race.c](../../game/race.c), [determinism/controller.py](../../tools/native_ready/determinism/controller.py) | Final command u8 and committed demand → sim. Checkpoint bytes, tape, elapsed offset, RNG and pending ring → restore. Epoch/frame/input and raw digest → comparator. | [Controller test](../../tests/test_native_ready_determinism_controller.py). |
| Input, [input.c](../../port/input.c), [race.c](../../game/race.c) | Held controls, signed target and validity bits → transport ring. UI keys and focus transitions → menu controller. | [Live input script](data/live-input-script.json). |
| Camera, [render.c](../../game/render.c), [camera_experiment.py](../../tools/native_ready/render/camera_experiment.py) | Eye and Q14 view matrix → scene. Current/previous listener vectors → logical audio. Sample ID and camera epoch → interpolation. | [Machine samples](data/camera-machine-samples.json), [camera tests](../../tests/test_native_ready_render_camera_samples.py). |
| Scene, [scene_dump.py](../../tools/native_ready/render/scene_dump.py), [renderer_modern.c](../../port/render/renderer_modern.c) | Mesh, pose, paint, identity, mask and layer → GPU. Indexed frame and ordered primitive IDs → visual comparator. | [Dynamic witnesses](data/world-scene-witnesses.json), [ordering witnesses](data/render-order-witnesses.json). |
| Audio, [audioply.c](../../lib/audioply.c), [audio.c](../../port/audio.c) | Target words, logical events and driver requests → audio comparator. Queued PCM → host sink. | [Sequence agreement](data/audio-sequence-agreement.json). |
| Editor, [trackedt.c](../../game/trackedt.c), [editor_trace.py](../../tools/native_ready/track/editor_trace.py) | Typed edit/check transactions and diagnostics → UI, raw TRK planes → legacy export, new track generation → compiler. | [Editor trace](data/track-editor-trace.json). |
| Host, [sdl_host.c](../../port/sdl_host.c), [tick_clock.c](../../port/tick_clock.c) | Monotonic time, sampled input and device status → adapters. Presentation and PCM consumption use published buffers. | [Presentation controls](determinism.md#presentation-matrix). |

### Units and names at the classic boundary

**VERIFIED_SOURCE and DERIVED.** Q8 speed divides by 256 for mph. One W is an integer world unit and one P is a Q6 position count (64 P = 1 W). Q14 matrix coefficients have unity 16,384. Angles wrap at 1,024 counts per turn. `spd` is the integer mover displacement after rate-specific truncation. Kevin is the six-byte deterministic race stream and is copied into checkpoints. FAR is a DOS segment:offset pair and DGROUP is near data/stack storage. CHHT is the audio sample named by `chhtsample` whose FAR low word aliases the row-29 auxiliary lookup. `td3` is the opponent route sequence word span with sentinel positions. Route costs are a separate byte input. The −1 pseudo-node uses observed wrapped/predecessor data. An observer epoch names a traversal of the tape, while the old frame indexes its byte and post-commit frame identifies the resulting state. [Unit ledger](physics-units.md), [route extents](track-model.md#route-data-across-storage-extents), [projection types](canonical-types.md).

Use either the current name or the stable load ID with `python -B tools/context.py NAME --asm --callers`. The output can still display the evidence alias. The signed 16-bit `isPlayer` argument to `dohandling` is 1 for the player and 0 for the opponent. [Public names](../../layout/names-registry.json), [machine windows](native-source-handoff.md#original-machine-lookups).

| Source | Current name | Stable ID | Evidence alias |
|---|---|---|---|
| [game/carsim.c](../../game/carsim.c) | movecar | load_04da2 | update_player_state |
| game/carsim.c | movesim | load_07008 | update_gamestate |
| game/carsim.c | moveopponent | load_04712 | opponent_op |
| game/carsim.c | dosteering | load_087b2 | upd_statef20_from_steer_input |
| game/carsim.c | getsimdata | load_09ca2 | setup_aero_trackdata |
| game/carsim.c | move_explode | load_09ba0 | sub_19BA0, formerly update_crash_debris in source |
| [game/race.c](../../game/race.c) | moveeverything | load_12698 | replay_unk2 |

## Worked fixture on DEFAULT

1. **VERIFIED_FORMAT and VERIFIED_SOURCE.** Parse DEFAULT.RPL as a 26-byte header, 1,802-byte embedded track and byte tape. Use the replay's car and transmission settings. Resolve `CAR{id}.RES` then PRE fallback and the exact `simd` entry. Bind all six signed grip words, including water at 0xBE, and preserve 0xC0..0xC7. Resolve `GAME.PRE` plane and wall records, compile cell owners, route, sign and camera products from the embedded track, and resolve ST-car meshes and dashboard sprites by their archive order. DEFAULT.TRK is a separate live fixture with different start geometry. [Asset binding](asset-formats.md), [initialization](simulation-boundary.md#worked-first-commits-on-default).
2. **VERIFIED_MACHINE.** For the four-byte tape `[0,0,1,1]`, playback starts at cell (29,25), heading 512. The frame-zero core has player position (1931008,512,308352) in P, 2,000 rpm and zero Q8 mph. The 20 Hz checkpoint interval is 600, and slot zero copies Kevin `522fa92b974f` before advancing the frame. The first neutral commits leave the latch clear. At old frame 2, byte 1 sets the latch. From commit 2 to 3, Q8 speed goes 0→429, Z goes 308352→308313 P, and chase Y/Z goes (960,8192)→(930,8072). The typed view exposes those changes. The raw comparison includes route/camera history and opaque spans. The separate SDL direct bootstrap matches all four full raw images. [Worked commits](simulation-boundary.md#worked-first-commits-on-default), [recorded witnesses](data/controller-closure.json).
3. **VERIFIED_DIFFERENTIAL.** For a full replay comparison, capture paused reconstruction and replay playback after rewind from the locked original. Seal the executable, observer, script, replay and capture identities before matching native output by epoch, frame and consumed byte. One N-byte replay yields N commits per completed epoch. Report incomplete epochs and sound separately. The live DEFAULT.TRK controller fixture verifies stage-to-live first input 5, recorded extent 1 and Q8 speed 156, followed by two nonzero seeks. [Sealing procedure](../porting/replay-corpus.md), [live boundaries and hashes](data/controller-closure.json).

## Scene transfer

The producers and witnesses are **VERIFIED_SOURCE** or **VERIFIED_MACHINE** as linked. GPU pass choices are **HYPOTHESIS** constrained by the measured order and coverage.

| Producer | Instance and space | Pass and exceptional rule | Smallest witness |
|---|---|---|---|
| Track compiler and `drawworld` | Owner tile, model/LOD, paint, integer world origin and yaw | Opaque depth for volumes. Apply explicit authored tie order for pavement and terrain. Keep alias IDs and footprint. | DEFAULT static dump and hill at (7,16). [Scene](scene-construction.md). |
| Tile overlays and route signs | Parent tile/route ID, mesh and paint, world pose | Markings depend on ordered support visibility. Cutouts write only covered samples. Continuation masks can suppress faces. | (7,16) stripe and pipe faces 4–5. [Order data](data/render-order-witnesses.json). |
| `settires` / `solidtire` | Wheel index, six car-local anchors, steering and signed suspension | Keep ordered edge coverage for exact fallback, including collapsed subfaces. Legacy zero-steer anchors depend on cache history. | Six indexed wheel fixtures. [Wheel order](rendering-semantics.md). |
| Staging in `movesim` / gate in `drawworld` | Start pose and phase, local arm vertices and paint | Update the phase-derived mesh before projection, remove on input latch. | Gate before/after. [World witnesses](data/world-scene-witnesses.json). |
| Contact / `init_explode` and scene emitter | Broken sign flag, debris slot/generation, parent and mesh, Q6 offset | Car-relative and sign-relative debris shift at different points. Cut interpolation on slot reuse. | Broken sign and active debris. [World witnesses](data/world-scene-witnesses.json). |
| F1–F4 in `drawworld` | Target, sample ID, integer world eye and Q14 matrix, previous/current listener | Apply clearance before projection. Cut on target/view/sample switches. F3 vertical bearing uses measured AX and F4 audio can use the unclamped eye. | Bank/ramp, vertical F3, cadence runs. [Camera samples](data/camera-machine-samples.json). |
| Race UI and dashboard | Indexed sprites, masks and screen rectangles | Composite after world with viewport/dashboard bands. Roof mask is distinct from optical center. | [Presentation golden](data/render-presentation-golden.json), [modern renderer tests](../../tests/test_sdl3_modern_renderer.py). |

**VERIFIED_MACHINE.** For DEFAULT (7,16), the recorded eye is (7680,620,13000). Subtract the eye from the posed signed-word vertex and apply the captured Q14 view matrix using original signed-word transform rules. Its Y row is (0,16369,−704) and its Z row is (0,704,16369). The integer pipeline emits hill, pavement and stripe in that order. The first two share queue depth 829 and the stripe has key 360. At pixel (159,159) strict depth keeps index 99 and original order gives 14. **HYPOTHESIS.** Keep that order in equal-depth layers and evaluate pattern holes before depth/color writes. Use the indexed reference for exact edge coverage. [Transform and primitives](data/render-order-witnesses.json), [projection and pass contract](rendering-semantics.md).

## stunts_definitive milestones

| Milestone | Acceptance and blockers |
|---|---|
| M0. Reproducible reference | Run the smoke steps and verify export-only complete objects; record local asset and sealed observer identities. The project include closure is fixed in `40a0a76`. Final reconstruction proof remains the separate [gate entry](STATUS.md). [Export receipt](receipts/native-source.md). |
| M1. Classic headless | Pass DEFAULT initialization and both starter experiments, then compare the required corpus per step. Keep ZCT074, unverified post-fix ZCT013 and unfamiliar route/arena histories outside any unqualified parity claim. [Contact and arena blockers](remaining-unknowns.md#simulation-correctness), [physics blockers](remaining-unknowns.md#physics). |
| M2. Replay and live | Reproduce multi-seek, the saved tape and fresh-process closure. Exercise 10 Hz checkpoint bounds and compaction separately. Support wider historical sessions when entry RNG and downstream restore evidence permit. [Determinism blockers](remaining-unknowns.md#determinism). |
| M3. Scene and GPU | Compare dynamic world identities, transforms and authored order before projection. Require the fixed-camera indexed witnesses and stable classic gameplay across presentation settings. Wider visibility, masks and tyre geometry need their own evidence. [Rendering blockers](remaining-unknowns.md#rendering). |
| M4. Presentation, audio and editor | Verify camera cuts and immutable interpolation at variable refresh, logical audio separately from device PCM, and typed editor transactions with legacy export. Run independent dynamic, audio and UI fixtures. [Camera blockers](remaining-unknowns.md#cameras), [audio/asset blockers](remaining-unknowns.md#asset-interpretation), [editor blockers](remaining-unknowns.md#content-creation). |
| M5. Enhanced physics experiment | Keep 20 Hz control/event cadence and compare original-rate anchors and candidate solver invariants. Begin with the measured 40 Hz candidate and 20 Hz shock/event decisions. Require repeatable landing, rest, collision order and RNG traces before choosing a production policy or rate. Give changed behavior its own replay/scoring profile. [Coupled fixtures](data/enhanced-contacts.json), [solver blockers](remaining-unknowns.md#physics). |

## Evidence appendix

- **Asset-only and locked windows.** The dependency report can also run the original collision bind. The timestep verifier exercises ten original routine families with 972 cases. [Asset reproduction](asset-formats.md), [timestep verifier](../../tools/native_ready/timestep/verify.py).
- **SDL build and source replay.** Use an isolated executable for the harness and experiment runner. The manifest-driven verifier checks all project includes and full COFF bytes. [Source export](native-source-handoff.md#reproduce-the-handoff), [experiment commands](physics-experiments.md).
- **Sealed observer.** Build or provision the locked observer described in the corpus procedure. Use `python -B tools/porting/replay_corpus.py assets/DEFAULT.RPL --out "$work/paired" --dosbox "$dosbox" --port-exe "$exe"` with its explicit sealed executable. Batch recovery and original comparison retain their separate state and sound verdicts. [Observer prerequisites](../porting/replay-corpus.md), [batch reproduction](validation-coverage.md#reproduction).
- **Receipts.** The index ties historical run scope to commands and available fingerprints. [Receipt index](receipts/README.md).
