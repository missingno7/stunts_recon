# native-ready-v1 milestone tracker

Purpose: track the work that makes stunts_recon an authoritative, readable, experimentally validated
reference for a future, separate native engine (stunts_definitive). The [reference index](README.md) lists the workstream documents.

Started 2026-12-15 from `main` at `76b6bfc`.

## Baseline (2026-12-15, before any milestone change)

| Check | Command | Result |
|---|---|---|
| Exactness proof | `python tools/validate.py` | `PASS HYBRID_EXACT`, independent compiler PASS, raw bytes 0 |
| Ownership bytes | same | C 137,978 + C data 16,640; ASM 30,977 + ASM data 5,575; runtime 7,576 + 1,192; link fill 56; BSS in image 6; unresolved raw 0 |
| BSS real-link | same | all 12 BSS owners placed; raw BSS 0 |
| Tests | same | 851 passed, 0 failed, 0 skipped |
| Tags | `git tag` | `exact-v1`, `source-v1` |

## Audit of the starting state

- Source side: closed at `source-v1` with 38 C files and 40 MASM modules; open items listed in
  [docs/reconstruction.md](../reconstruction.md) (six per-file record views, 83 per-file declarations,
  ~90 unapplied FM Towns names, 158 gotos of unknown origin, INT 60h-62h routines).
- Port side: SDL3 port in `port/` built by `port/build.py` through textual transformation of the
  accepted sources plus native providers; faithful indexed renderer and a modern renderer
  (`--renderer=modern`); manual clock, input scripts, traces, DOSBox-X original-machine observers,
  routine-level Unicorn diffharness, replay corpus tooling (recent work: sealed single-replay captures,
  per-step comparison).
- Documentation: `docs/porting/` holds 24 documents from successive port milestones; several describe
  earlier states (e.g. HANDOFF.md opens with a 2026-10-01 date and the portable-sdl3 branch). The
  native-ready documents consolidate and supersede them where they overlap; `docs/porting/` remains the
  record of port implementation details.

## Workstreams

| ID | Worker or area | State and evidence |
|---|---|---|
| A | nr-source, nr-declare | Delivered. [Source quality](source-quality.md), [residual inventory](data/residual-steering.json). |
| B | nr-state | Delivered. [Types](canonical-types.md), [ownership](state-ownership.md). |
| C | nr-physics | Delivered. [Physics](physics-model.md), [unit ledger](physics-units.md). |
| C2 | nr-timestep and enhanced experiments | Delivered. [10/20 Hz mapping](timestep-analysis.md), [coupled contacts](data/enhanced-contacts.json). |
| C3 | nr-experiments | Delivered. [Experiment harness and data](physics-experiments.md). |
| D | nr-determinism and controller closure | Delivered. [Simulation](simulation-boundary.md), [controller closure](data/controller-closure.json). |
| E | nr-track, route heap and editor | Delivered. [Track and editor](track-model.md), [route history](route-heap.md). |
| F | nr-assets and dependency graph | Delivered. [Formats and asset bindings](asset-formats.md). |
| G | nr-render and dynamic scene | Delivered. [Scene](scene-construction.md), [primitive order](rendering-semantics.md), [cameras](cameras-and-interpolation.md). |
| H | nr-audioinput and sequencing | Delivered. [Audio and input](audio-and-input.md). |
| I | nr-portability | Delivered. [Portability](portability.md). |
| J | nr-coverage and expanded corpus | Delivered. [Coverage](validation-coverage.md). |
| J2 | nr-divergence and wheel scratch | Delivered with INT 8 limitation. [Gameplay receipts](receipts/corpus.md). |
| K | nr-handoff and include closure | Delivered. [Native source](native-source-handoff.md), [COFF replay](receipts/native-source.md). |
| L | nr-synthesis and nr-finaldocs | Delivered. [Entry point](DEFINITIVE_HANDOFF.md), [unknowns](remaining-unknowns.md), [receipts](receipts/README.md). |
| M | nr-docfix | Delivered in `17dbc8a` and `9cf0caf`. [Port documentation](../porting/HANDOFF.md). |
| S | Supervisor | Delivered. Integration, reviews and the final gate recorded above. |

## Acceptance criteria (charter section 21)

Final gate: PASS on 2026-12-15 at the tree of commit e5b6a61 plus these documents. `python tools/validate.py`: Proof PASS HYBRID_EXACT, all 78 independent compiler obligations, tests 1059 passed / 0 failed / 0 skipped. `python tools/histbuild.py`: BUILT_EXACT, load image and packed EXE exact, 2,588 / 2,588 relocation positions. Ownership: 154,618 C bytes, 36,552 ASM bytes, 8,768 pinned runtime bytes, 0 raw.

Assessment uses published evidence through `aecd148`. The available charter copy omits the text of sections 19 and 21. The numbered criteria are the existing section 21 tracker rubric used by the independent review. Met criteria refer to the bounded deliverable named in the row.

| # | Criterion | State | Evidence |
|---|---|---|---|
| 1 | Executable reconstruction remains exact | Met | Final gate: Proof PASS HYBRID_EXACT and histbuild BUILT_EXACT with load image, packed EXE and 2,588/2,588 ordered relocations; raw bytes 0. [Integration receipt](receipts/integration.md). |
| 2 | Existing validation guarantees intact | Met | Final complete gate: 1059 passed, 0 failed, 0 skipped (baseline 851), all 78 independent compiler obligations, BSS real-link placement unchanged. [Integration receipt](receipts/integration.md). |
| 3 | Cleanup and de-steering systematically investigated | Met | Lexical census, directed trials and publication proofs. [Source quality](source-quality.md). |
| 4 | Matching-only constructs identified and classified | Met | Six categories, trial outcomes and retained unresolved idioms. [Residual steering](residual-steering.md). |
| 5 | Canonical representations of important structures | Met | Checked record spans, operational views, six grip coefficients and raw storage for opaque fields. [Types](canonical-types.md), [asset graph](data/asset-dependency-graph.json). |
| 6 | Simulation-relevant global state has ownership | Partially met | Owner inventory and measured closure exist. Minimal sufficient state and unseen arena histories remain open. [Ownership](state-ownership.md), [simulation blockers](remaining-unknowns.md#simulation-correctness). |
| 7 | Deterministic simulation boundary understood and tested | Partially met | Step oracle, corpus and controller tests establish a bounded profile. INT 8 residue and other histories remain open. [Determinism](determinism.md), [corpus receipt](receipts/corpus.md). |
| 8 | Physics documented for native implementation | Partially met | Width-sensitive equations and machine fixtures cover core paths. Full selector and exceptional contact coverage remain open. [Physics](physics-model.md), [contact blockers](remaining-unknowns.md#physics). |
| 9 | 10/20 Hz differences mapped | Met | Rate inventory and locked windows exist, with named scope limits. [Time-step evidence](timestep-analysis.md). |
| 10 | Higher-frequency feasibility analysis | Met | Original-rate anchors and reproducible coupled trials bound candidate solvers. [Feasibility](enhanced-physics-feasibility.md). |
| 11 | Reusable physics experiments and data | Met | Explicit definitions, observer windows, executable and output selectors. [Experiments](physics-experiments.md). |
| 12 | Replay and checkpoint behaviour understood | Partially met | Live continuation, seeks and a fresh load compare exactly in the measured case. Long-10-Hz subsequent seeks and arbitrary entry RNG remain open. [Replay model](replay-model.md), [controller data](data/controller-closure.json). |
| 13 | Track and asset formats documented for native loading | Met | Bounded decoders, typed binding graph and editor/export transactions, with alternate variants tracked. [Assets](asset-formats.md), [track model](track-model.md). |
| 14 | World-space scene separable from rasterization | Met | Independent preprojection exporter covers scoped static and dynamic scenes, with original ordering witnesses. [Scene construction](scene-construction.md), [world data](data/world-scene-witnesses.json). |
| 15 | Camera and interpolation requirements | Met | Original view/listener samples plus proposed cut and interpolation contract. [Cameras](cameras-and-interpolation.md). |
| 16 | Portability risks inventoried, high-value cases tested | Met | Word arithmetic and original alias/layout controls, with broader platform limits. [Portability](portability.md). |
| 17 | Effective native source inspectable reproducibly | Met | Complete preprocessor include closure and 84/84 COFF equality in the recorded profile. [Export receipt](receipts/native-source.md). |
| 18 | Reuse and discard inventory | Met | 1,895 routine rows and 21 subsystem policies on the recorded fingerprint. [Reuse inventory](native-source-handoff.md#reuse-and-discard-inventory). |
| 19 | Remaining unknowns classified by impact | Met | Synchronized register with evidence, closure checks, safe representations and milestone effects. [Unknowns](remaining-unknowns.md). |
| 20 | Actionable stunts_definitive handoff | Met | Clean-checkout steps, ownership, DEFAULT fixture, scene transfer and scoped M0–M5 acceptance. [Handoff](DEFINITIVE_HANDOFF.md). |

**Assessment totals** 16 met, 4 partially met, 0 not met.

## Log

- 2026-12-15. Baseline gate recorded at `76b6bfc` and initial work orders issued.
- 2026-12-15: workstreams B, C, C2, C3, E, F, G, H, I, J, K delivered and committed (947f38b..65c580f).
- 2026-12-15: source round 1 published (7499d7d): 9 labels, 13 register qualifiers, a local rename, a
  route branch simplification, the checkpoint interval constant; `--proof-only` HYBRID_EXACT.
- 2026-12-15: port parity round 2 (c2f18cb): the port now reproduces seven original cross-object reads
  explicitly (10 Hz steering tail, SIMD water word, intatan(0,0) residue, opponent route costs, row-29
  CHHT offset, 10 Hz checkpoints beyond 20 slots, dead-end route search); port tests 200/200.
- 2026-12-15: coverage found three gameplay divergences; nr-divergence root-caused the two unexplained
  ones (stack-scratch wheel heights plus 16-bit wrap in doshock; aliased temporary in findcar). Round 3
  integrates the fixes, the unsigned opponent speed comparison and the audio track bound, then reruns the
  corpus.
- 2026-12-15: source round 2 (fc7b280): shared record views, original names (objtypes, move_explode,
  scarname, ...), dohandling `isPlayer`; local views 83 -> 61; unresolved residual sites 69 -> 31.
- 2026-12-15: port round 3 (20a229a): stack-scratch wheel heights and 16-bit doshock wrap, findcar
  aliased route link, unsigned opponent speed limits, original audio track bound. Corpus 72,487 / 93,192
  compared steps byte-exact (was 55,921); the three first divergences in that recheck trace to retained DOS
  wheel-angle words.
- 2026-12-15. Earlier round-three integration gate: `HYBRID_EXACT`, independent compiler PASS,
  997 passed / 0 failed / 0 skipped; histbuild `BUILT_EXACT`.

- 2026-12-15. `65fafb2` publishes 52 workloads and 191,289/212,520 exact states. `3ae73b7` closes ZCT053 and ZCT077 in the scoped reruns and identifies the ZCT074 interrupt limit. [Corpus receipt](receipts/corpus.md).
- 2026-12-15. `33c4d91` and `6425164` complete the control-flow and shared-resource declarations work. Current census has 137 gotos, 55 local views, 31 block externs and 382 casts. [Source trials](receipts/source-trials.md).
- 2026-12-15. Wave 4 lands coupled solver fixtures, audio and input witnesses, editor transactions, corpus batch recovery, route-heap correction, include-closure replay, dynamic scenes and camera samples, replay/live closure and six-grip asset binding. [Reference index](README.md).
- 2026-12-15. `e5b6a61` updates the route reload test to the current port API and production build.
- 2026-12-15. Final handoff, receipts and milestone assessments refreshed.

- 2026-12-15. Final complete gate PASS (HYBRID_EXACT, 1059/0/0) and histbuild BUILT_EXACT (2,588/2,588); criteria 1 and 2 met.