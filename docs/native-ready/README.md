# Native-ready reference

This directory is the reference set for building a clean native engine from stunts_recon. It records
what the original game does, how sure we are, what the existing code can contribute, and how to check
a new implementation against the original. Start with [DEFINITIVE_HANDOFF.md](DEFINITIVE_HANDOFF.md);
progress and acceptance are tracked in [STATUS.md](STATUS.md).

## Evidence classes

Every important claim carries one tag:

| Tag | Meaning |
|---|---|
| VERIFIED_MACHINE | Checked by executing original machine code (Unicorn diffharness or instrumented DOSBox-X). |
| VERIFIED_DIFFERENTIAL | Original and native runs compared on identical inputs. |
| VERIFIED_SOURCE | Follows from the byte-exact reconstructed source (`game/`, `lib/`). |
| VERIFIED_FORMAT | Checked by decoding every available original asset. |
| DERIVED | Follows mathematically from verified facts. |
| INFERRED | Reasoned from evidence, not checked directly. |
| HYPOTHESIS | A proposal awaiting evidence. |
| UNKNOWN | Not established. |

## Documents

| Area | Documents | Data |
|---|---|---|
| Entry point and plan | [DEFINITIVE_HANDOFF.md](DEFINITIVE_HANDOFF.md), [definitive-architecture.md](definitive-architecture.md), [remaining-unknowns.md](remaining-unknowns.md), [receipts](receipts/README.md) | [Unknown register](data/remaining-unknowns.json) |
| Source quality | [source-quality.md](source-quality.md), [residual-steering.md](residual-steering.md) | [residual-steering.json](data/residual-steering.json) |
| Types and state | [canonical-types.md](canonical-types.md), [state-ownership.md](state-ownership.md) | [canonical-types.json](data/canonical-types.json), [state-ownership.json](data/state-ownership.json), [original-names.json](data/original-names.json) |
| Simulation | [simulation-boundary.md](simulation-boundary.md), [determinism.md](determinism.md), [replay-model.md](replay-model.md) | [determinism-observations.json](data/determinism-observations.json), [controller closure](data/controller-closure.json), [checkpoint window](data/checkpoint-window.json) |
| Physics | [physics-model.md](physics-model.md), [physics-units.md](physics-units.md), [timestep-analysis.md](timestep-analysis.md), [enhanced-physics-feasibility.md](enhanced-physics-feasibility.md), [physics-experiments.md](physics-experiments.md) | [physics-constants.json](data/physics-constants.json), [timestep-inventory.json](data/timestep-inventory.json), [physics-experiments.json](data/physics-experiments.json), [enhanced contacts](data/enhanced-contacts.json) |
| World | [track-model.md](track-model.md), [collision-model.md](collision-model.md), [route-heap.md](route-heap.md) | [track-elements.json](data/track-elements.json), [route heap](data/route-heap.json), [editor trace](data/track-editor-trace.json) |
| Assets | [asset-formats.md](asset-formats.md) | [asset-formats.json](data/asset-formats.json), [asset dependency graph](data/asset-dependency-graph.json) |
| Presentation | [scene-construction.md](scene-construction.md), [rendering-semantics.md](rendering-semantics.md), [cameras-and-interpolation.md](cameras-and-interpolation.md) | [render-snapshot-contract.json](data/render-snapshot-contract.json), [interpolation.json](data/interpolation.json), [world scene](data/world-scene-witnesses.json), [render order](data/render-order-witnesses.json), [camera samples](data/camera-machine-samples.json), [presentation golden](data/render-presentation-golden.json) |
| Audio and input | [audio-and-input.md](audio-and-input.md) | [audio-events.json](data/audio-events.json), [input-controls.json](data/input-controls.json), [sequence agreement](data/audio-sequence-agreement.json), [live input script](data/live-input-script.json) |
| Portability | [portability.md](portability.md) | [portability-findings.json](data/portability-findings.json) |
| Native source | [native-source-handoff.md](native-source-handoff.md) | [reuse-inventory.json](data/reuse-inventory.json) |
| Validation | [validation-coverage.md](validation-coverage.md) | [validation-coverage.json](data/validation-coverage.json) |

## Tools

Each area has its tools under `tools/native_ready/<area>/` and tests named
`tests/test_native_ready_<area>_*.py`. Tests that need the original assets, DOSBox-X or the native
toolchain skip when those are absent. Original game files are never stored in the repository; place
them in the ignored `assets/` directory.

## Relation to older documents

`docs/reconstruction.md` remains the statement of the byte-exact reconstruction. `docs/porting/` records
how the SDL3 port was built and measured; where it and this directory disagree, this directory is newer
and cites its evidence. `docs/unresolved.md` is superseded by [remaining-unknowns.md](remaining-unknowns.md).
