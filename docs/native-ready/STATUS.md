# native-ready-v1 milestone tracker

Purpose: track the work that makes stunts_recon an authoritative, readable, experimentally validated
reference for a future, separate native engine (stunts_definitive). This file is maintained by the
supervising session; workstream documents are listed in [README.md](README.md).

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

| ID | Worker | Model | Charter sections | Deliverables | State |
|---|---|---|---|---|---|
| A | nr-source | gpt-6.2-sol xhigh | 4, 5 (source application) | source-quality.md, residual-steering.md, data/residual-steering.json, published source changes | round 2-3 running |
| B | nr-state | gpt-6.2-sol high | 5, 6 | canonical-types.md, state-ownership.md, data/canonical-types.json, data/state-ownership.json, data/original-names.json | delivered |
| C | nr-physics | gpt-6.3-astra high | 7 | physics-model.md, physics-units.md, data/physics-constants.json, reference models | delivered |
| C2 | nr-timestep | gpt-6.3-astra high | 8 | timestep-analysis.md, enhanced-physics-feasibility.md, data/timestep-inventory.json, research models | delivered |
| C3 | nr-experiments | gpt-6.2-sol xhigh | 9 | physics-experiments.md, data/physics-experiments.json, measurement harness | delivered |
| D | nr-determinism | gpt-6.2-sol xhigh | 10, 6 (closure) | simulation-boundary.md, replay-model.md, determinism.md, headless harness | round 2-3 running |
| E | nr-track | gpt-6.2-sol high | 12 | track-model.md, collision-model.md, data/track-elements.json, TRK decoder | delivered |
| F | nr-assets | gpt-6.2-sol high | 13 | asset-formats.md, data/asset-formats.json, portable decoders | delivered |
| G | nr-render | gpt-6.2-sol xhigh | 14, 15 | scene-construction.md, rendering-semantics.md, cameras-and-interpolation.md | delivered |
| H | nr-audioinput | gpt-6.2-sol high | 16 | audio-and-input.md, data/audio-events.json, data/input-controls.json | delivered |
| I | nr-portability | gpt-6.2-sol high | 17 | portability.md, data/portability-findings.json, portable arithmetic header | delivered |
| K | nr-handoff | gpt-6.2-sol high | 18 | native-source-handoff.md, data/reuse-inventory.json, materializer | delivered |
| J2 | nr-divergence | gpt-6.3-astra xhigh | 10, 11 | root causes of the two unexplained gameplay divergences | delivered |
| L | nr-synthesis | gpt-6.2-sol xhigh | 19, 20 | remaining-unknowns.md, definitive-architecture.md, DEFINITIVE_HANDOFF.md drafts | running |
| M | nr-docfix | gpt-6-luna xhigh | 3 | corrections of stale statements in docs/porting/ | running |
| J | nr-coverage | gpt-6.2-sol high | 11 | validation-coverage.md, data/validation-coverage.json, corpus | delivered |
| S | supervisor | Claude | 3, 19, 21 | STATUS.md, README.md, remaining-unknowns.md, definitive-architecture.md, DEFINITIVE_HANDOFF.md | running |

Ownership boundaries: only A publishes reconstruction source (through the proof tools); only D edits
`port/`; J edits the replay/step comparison tools in `tools/porting/`; every other worker adds new
files only (`tools/native_ready/<area>/`, `tests/test_native_ready_<area>_*.py`, its documents).

## Acceptance criteria (charter section 21)

| # | Criterion | Evidence | State |
|---|---|---|---|
| 1 | Executable reconstruction remains exact | final `tools/validate.py`, `tools/histbuild.py` | baseline PASS |
| 2 | Existing validation guarantees intact | final gate, no test removed or weakened | baseline 851/851 |
| 3 | Cleanup and de-steering systematically investigated | A | open |
| 4 | Matching-only constructs identified and classified | A | open |
| 5 | Canonical representations of important structures | B | open |
| 6 | Simulation-relevant global state has ownership | B, D | open |
| 7 | Deterministic simulation boundary understood and tested | D | open |
| 8 | Physics documented for native implementation | C | open |
| 9 | 10/20 Hz differences mapped | C2 | open |
| 10 | Higher-frequency feasibility analysis | C2 | open |
| 11 | Reusable physics experiments and data | C3 | open |
| 12 | Replay and checkpoint behaviour understood | D | open |
| 13 | Track and asset formats documented for native loading | E, F | open |
| 14 | World-space scene separable from rasterization | G | open |
| 15 | Camera and interpolation requirements | G | open |
| 16 | Portability risks inventoried, high-value cases tested | I | open |
| 17 | Effective native source inspectable reproducibly | K | open |
| 18 | Reuse and discard inventory | K | open |
| 19 | Remaining unknowns classified by impact | S | open |
| 20 | Actionable stunts_definitive handoff | S | open |

## Log

- 2026-12-15: baseline gate recorded; charter and work orders written (`build/workers/nr-briefs/`,
  ignored); 13 workers launched.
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
  compared steps byte-exact (was 55,921); remaining first gameplay divergences trace to retained DOS
  wheel-angle words.
- 2026-12-15: complete gate on the integrated tree: `HYBRID_EXACT`, independent compiler PASS,
  997 passed / 0 failed / 0 skipped; histbuild `BUILT_EXACT`.
