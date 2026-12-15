# Remaining unknowns

Wave-4 source snapshot at `aecd148`. The corpus baseline is `65fafb2` and subsequent targeted comparisons have their own scopes. Keep original evidence, safe compatibility representations and proposed native behavior distinct. [Machine-readable register](data/remaining-unknowns.json).

## Remaining unknowns

| Impact class | Open items |
| --- | ---: |
| Simulation correctness | 6 |
| Physics | 5 |
| Determinism | 6 |
| Portability | 4 |
| Asset interpretation | 9 |
| Rendering | 4 |
| Cameras | 3 |
| Content creation | 2 |
| Historical-only | 5 |
| Total | 44 |

### Simulation correctness

#### SC-01

**UNKNOWN.** Wheel scratch beyond measured synchronous writers and the observed INT 8 overwrite.

Caller residue can change shock response, pose and a later crash trajectory.

- **Evidence and investigation.** ZCT049 isolates the fifth-retry wheel-height path. The explicit synchronous wheel path matches ZCT053 23,978/23,978 and ZCT077 2,202/2,202. ZCT074 at 30,000 cycles matches 2,766/3,686 and first differs at playback 924 after INT 8 saves ES. The 31,000-cycle control matches throughout. The corpus ZCT013 has the same zero-step signature, with no documented full post-fix rerun. [determinism.md](determinism.md#wheel-stack-history), [validation-coverage.md](validation-coverage.md#representative-corpus), [corpus.md](receipts/corpus.md).
- **Resolution.** Compare full ZCT013 epochs on the integrated adapter and trace remaining SS:BP writers and incoming SI across stationary/repeated wall and checkpoint callers. Define profile-specific interrupt residue only with an independent trace.
- **Native impact.** Needed for exceptional classic crash and replay equivalence.
- **Conservative representation.** Represent validated numeric scratch values explicitly and declare unmeasured contexts unsupported for strict parity.
- **Milestone effect.** M1 broad exceptional-contact parity.

#### SC-02

**UNKNOWN.** Missing successors with other predecessor and tail values, and maximum route extent.

The -1 pseudo-node can change penalty recovery and race completion. A full 900-node sequence can write sentinels beyond td3.

- **Evidence and investigation.** ZCT076 establishes the wrapped zero successor in the measured AD15 case. Wave 4 checked two searches per session and perturbed the wrapped word alone. The producer of a prior marker and live 899/900-node aero consumers remain open. [route-heap.md](route-heap.md#missing-successor), [route-heap.md](route-heap.md#sequence-guards).
- **Resolution.** Watch prior marker writes across pause/reload and try a full tape with a nonzero trailing byte plus guarded maximum-node course.
- **Native impact.** A blanket terminal edge changes a measured finish. Capacity must include explicit sentinels.
- **Conservative representation.** Safe to model a bounded classic pseudo-node and recorded words or use a named clean terminal-edge policy. Keep host indices checked.
- **Milestone effect.** M1 arbitrary layout and M4 broader authoring parity.

#### SC-03

**UNKNOWN.** Route costs for unmeasured allocation histories and the PMIN in-place discrepancy.

A few incidental bytes choose different forks before car motion begins.

- **Evidence and investigation.** The JAGU replacement matches 256 costs and 650/650 drive states after projecting the prior car archive. PMIN in-place reload differs at 157 costs in both driver captures although measured routes and drives agree. [route-heap.md](route-heap.md#one-track-two-opponent-routes), [route-heap.json](data/route-heap.json).
- **Resolution.** Trace high-arena last writers and test different car pairs, cache hits and repeated menu cycles.
- **Native impact.** Run a versioned classic profile. Keep route costs distinct from the 16 speed-class entries.
- **Conservative representation.** Persist measured resolved costs or use the named bounded compatibility profile.
- **Milestone effect.** M1 arbitrary historical layout parity.

#### SC-04

**UNKNOWN.** Live row-29 child collision with a nonzero CHHT FAR offset.

An audio-resource offset can change body/obstacle collision geometry without changing wheel-plane geometry.

- **Evidence and investigation.** Wave 4 exercised last-row child lookup and owned offset controls. No tested live race kept a nonzero CHHT offset through contact. [route-heap.md](route-heap.md#last-row-child), [route-heap.json](data/route-heap.json).
- **Resolution.** Trace alternate mappings through first contact, including an FD child, and compare the selected obstacle and crash result.
- **Native impact.** A deterministic classic session may need the CHHT offset as compatibility data.
- **Conservative representation.** Safe to pass the word explicitly or reject the unsupported case. Reading an unrelated pointer is unsafe.
- **Milestone effect.** M1 arbitrary-layout collision parity.

#### SC-05

**UNKNOWN.** Gameplay meaning and read-before-write use of opaque checkpoint spans, other names and numeric sites.

Deleting dormant bytes or guessing arithmetic from a name can break restart or incidental reads.

- **Evidence and investigation.** Full copies and resets anchor GAMESTATE+0x45F, CARSTATE+0xB8/+0xBA and rc3/rc4. The source census locates other candidates and direct searches leave pointer accesses open. [canonical-types.md](canonical-types.md#remaining-unknowns), [residual-steering.md](residual-steering.md#remaining-unknowns), [source-quality.md](source-quality.md#remaining-unknowns), [unresolved.md](../unresolved.md).
- **Resolution.** Use machine range hooks across crash, stage, restore and vehicle changes. Inspect operand width and branch use before naming each consequential constant.
- **Native impact.** Keep typed raw slots on the compatibility boundary and simplify only after observed-state checks.
- **Conservative representation.** Safe to preserve full initialized byte extents and their established copy rules.
- **Milestone effect.** Blocks deletion of relevant spans from a fully faithful checkpoint, and features depending on still-unclassified sites.

#### SC-07

**UNKNOWN.** Degenerate polar or DIV cases and malformed collision or route inputs outside tested machine contexts.

Machine results can depend on entry registers, faults or bytes beyond declared extents.

- **Evidence and investigation.** Clip and route operands were reviewed. The polar origin probe isolated incoming AX and known callers. Invalid geometry remains outside normal fixtures. [physics-model.md](physics-model.md#remaining-unknowns), [determinism.md](determinism.md#cross-object-reads-and-port-parity), [track-model.md](track-model.md#remaining-unknowns).
- **Resolution.** Minimize a reachable input, then capture registers, exceptions and owning arena spans. Classify no-result cases explicitly.
- **Native impact.** The abstract API needs distinct error and compatibility-context results.
- **Conservative representation.** Safe to retain raw inputs and pass bounded captured context. Undefined native operations are unsafe.
- **Milestone effect.** Blocks universal equivalence for malformed or unobserved exceptional inputs.

### Physics

#### PH-01

**UNKNOWN.** Full collision selector boundaries and road, terrain and matchup coverage.

Compound pipes, loops, bank edges and car contact can change the selected wall, plane or event order.

- **Evidence and investigation.** Original sweeps cover several plane readers and asymmetric cell pairing. Corpus has observed surface/element families and a sink, plus native branch instrumentation. Complete wheel and car-pair contact coverage remains open. [collision-model.md](collision-model.md#remaining-unknowns), [validation-coverage.md](validation-coverage.md#remaining-unknowns), [native-source-handoff.md](native-source-handoff.md#remaining-unknowns).
- **Resolution.** Sweep both query points over angle, height and quadrant. Add route-directed tapes, reaches of remaining edges and original paired two-car impacts.
- **Native impact.** Keep original tables and ordered dispatch until a replacement is checked per boundary.
- **Conservative representation.** Safe to retain source dispatch and complete plane/wall spans.
- **Milestone effect.** Blocks exhaustive geometry/matchup parity and broad enhanced-contact validation.

#### PH-02

**UNKNOWN.** Universal powergear trigger, reachability and retention across cars, slopes and courses.

A numerical effect can look like a driving rule or a fixed speed cutoff in sparse measurements.

- **Evidence and investigation.** Controlled engine steps prove cases, and Indy ramps show a pre-airborne rise and retained high speed. Multiple cars, launch lengths and lift observations remain a partial envelope. [physics-model.md](physics-model.md#powergear), [physics-experiments.md](physics-experiments.md#remaining-unknowns).
- **Resolution.** Run matched ramp/flat and early throttle-cut experiments. Trace both Q8 speeds, RPM, contact, gear and first arithmetic split.
- **Native impact.** Preserve the classic drivetrain. Treat enhanced reproduction as a measured design target.
- **Conservative representation.** Safe to carry raw coefficients, contacts and speed histories.
- **Milestone effect.** Blocks a general powergear model for enhanced tuning.

#### PH-03

**UNKNOWN.** True terminal speed, loop clearance envelope and isolated surface grip limits.

Peak speed on a finite runway and one guided success are insufficient for calibration.

- **Evidence and investigation.** Long trials still accelerate, shift or lose the surface. Guided loop and turning runs vary correction timing and identify conditional success and grip indicators. [physics-experiments.md](physics-experiments.md#remaining-unknowns).
- **Resolution.** Use longer flat homogeneous runs or verified high-speed initial states, then sweep fixed loop pose/lateral offset and homogeneous turning speed by surface.
- **Native impact.** Publish bounded peaks and exact input trajectories. Keep original traction and contact calculations.
- **Conservative representation.** Safe to retain the measured trajectories and report censored outcomes.
- **Milestone effect.** Blocks quantified handling envelope and terminal-speed claims.

#### PH-04

**UNKNOWN.** SI calibration of mass, torque, brake, grip and resistance.

Original constants identify ratios and products, leaving physical parameter identification underdetermined.

- **Evidence and investigation.** Decoded car data and machine-tested scales establish integer update laws and observable speed/position units. [physics-units.md](physics-units.md#remaining-unknowns), [canonical-types.md](canonical-types.md#remaining-unknowns).
- **Resolution.** Find original authoring evidence or independent measurements of force, inertia and tire radius. Quantify uncertainty in a fitted model.
- **Native impact.** A dimensioned enhanced model needs separately chosen parameters.
- **Conservative representation.** Safe to keep raw classic integer coefficients.
- **Milestone effect.** Blocks a uniquely calibrated SI model.

#### PH-05

**UNKNOWN.** Enhanced contact/suspension policy and production frequency.

More solves can repeat impulses, shift finish order and alter RNG draws even if free flight agrees.

- **Evidence and investigation.** Wave 4 measures original 10/20 Hz coupled landing and simultaneous impact, and compares 40/60/120/240 Hz candidate policies with 20 Hz control cadence. The fixtures expose order and RNG changes at a tie. [enhanced-physics-feasibility.md](enhanced-physics-feasibility.md), [enhanced-contacts.json](data/enhanced-contacts.json).
- **Resolution.** Compare a wider suspension/rest/contact corpus and cross-platform runs with the selected event and iteration policies before choosing a frequency.
- **Native impact.** Keep enhanced solver opt-in and version its arithmetic, input cadence, replay and scoring.
- **Conservative representation.** Safe to retain canonical tick and contact decisions while testing fractional travel.
- **Milestone effect.** M5 production solver/rate choice.

### Determinism

#### DE-01

**UNKNOWN.** Minimal checkpoint state and restore closure beyond the measured DEFAULT controller history.

A snapshot can match vehicle motion while losing RNG, stage, score, modal controls or presentation continuity.

- **Evidence and investigation.** The paired controller closes 678 live/seek commits including two nonzero seeks, a byte-identical save and all 637 fresh-process reconstructed steps. Stage counts and input sampling still differ at a measured transition. Earlier omission probes identify live Kevin and gate state. [determinism.md](determinism.md#live-controller-and-fresh-process-replay-reconstruction), [controller-closure.json](data/controller-closure.json), [state-ownership.md](state-ownership.md).
- **Resolution.** Repeat several saved checkpoints, rates, histories and stage-to-live cadence in fresh processes. Remove candidate fields one at a time against the sealed comparison.
- **Native impact.** Persist a conservative upper-bound state and rebuild bindings with verified invalidation. Do not equate forward continuation with whole-session restoration.
- **Conservative representation.** Safe to preserve full raw legacy checkpoint plus explicit live state, tape and ring.
- **Milestone effect.** M2 general live/replay closure. The measured DEFAULT history is available.

#### DE-02

**UNKNOWN.** Downstream long-10-Hz restore and repeated tape compaction.

Slot 20 can overwrite arena resources and later slots reach other allocations.

- **Evidence and investigation.** Locked machine guards measure the historical overwrite past the original checkpoint allocation and one compaction through frame 12,001. Their bounded writes do not establish later seek outcomes. [replay-model.md](replay-model.md), [checkpoint-window.json](data/checkpoint-window.json).
- **Resolution.** Capture a long original under write guards, seek after overwritten slots, and compare repeated compaction with explicit elapsed and RNG state.
- **Native impact.** An explicit extended ring protects playback without speculating about corrupted guest state.
- **Conservative representation.** Safe to preserve the tape and size owned storage. Replaying a raw write into host objects is unsafe.
- **Milestone effect.** M2 full long legacy session equivalence.

#### DE-03

**UNKNOWN.** Entry RNG for a historical replay with unknown prehistory.

The replay omits the six live Kevin bytes and preceding UI work can consume that stream.

- **Evidence and investigation.** Initialization and consumers were inspected. Sealed captures can preserve a particular race entry. Fixed-seed harness runs test a different, explicit boundary. [replay-model.md](replay-model.md#remaining-unknowns), [simulation-boundary.md](simulation-boundary.md#random-generators).
- **Resolution.** Capture six bytes at race entry or reconstruct the complete earlier RNG-consuming sequence for the session.
- **Native impact.** Use a versioned default or external entry seed with provenance.
- **Conservative representation.** Safe to keep the raw tape and record seed separately.
- **Milestone effect.** Blocks reproducing an unspecified historical session from the file alone.

#### DE-04

**UNKNOWN.** Physical controller/wheel calibration, multi-source sampling and original hardware clocks.

A fixed tape avoids physical PIT/IRQ cadence, sampled controls and the live starting adjustment.

- **Evidence and investigation.** Device-neutral fixtures compare pedal/key priority, reversal, ring wrap and pause/focus behavior. DEFAULT closes a real mouse script. Eligible callback opportunities and BIOS chaining were separated. [audio-and-input.md](audio-and-input.md#device-neutral-live-script), [live-input-script.json](data/live-input-script.json), [controller-closure.json](data/controller-closure.json).
- **Resolution.** Measure physical calibration and mixed-input timing while checking finalized bytes and pending flags in original and host. Measure original PIT/IRQ on hardware for that profile.
- **Native impact.** Use a logical clock and finalized input contract. Treat live setup as its own test milestone.
- **Conservative representation.** Safe to keep recorded inputs and explicit mode/start policy.
- **Milestone effect.** M2 broader input profiles and M4 hardware clock claims.

#### DE-05

**UNKNOWN.** Audio request interleaving, full driver state, PCM and physical device scheduling.

Response timing differs even on state-exact tapes. Real host tune and callback order can change audio/UI observations.

- **Evidence and investigation.** The ninth target word is sampled elapsed callback time. On the short opponent fixture measured counts explain the first difference and callbacks can interleave with foreground engine binding. The wrapped E6 and PC15 crash checks expose selected start, return and completion boundaries. [audio-and-input.md](audio-and-input.md#callback-timing-on-the-shortest-opponent-tape), [audio-sequence-agreement.json](data/audio-sequence-agreement.json).
- **Resolution.** Compare interrupt/foreground order and logical driver state across wider UI, opponent and crash fixtures. Capture chip state/PCM and real output separately.
- **Native impact.** Separate audio, display, raw schedule and gameplay verdicts. Include callbacks and RNG effects if migrating the original UI controller.
- **Conservative representation.** Safe to keep ordered raw events and run active driver logic into a null sink.
- **Milestone effect.** M4 complete logical/driver/PCM equivalence.

#### DE-06

**UNKNOWN.** Broader independent evidence and comparison budget.

More repetitions of the same inputs do not establish coverage of unexplored states.

- **Evidence and investigation.** Curated controls, stock and community tapes, scoped UI and original routine cases cover a finite subset. Timeouts and repeat evidence are recorded separately. [validation-coverage.md](validation-coverage.md#representative-corpus), [physics-experiments.md](physics-experiments.md#original-comparisons).
- **Resolution.** Collect and seal richer long/live and route-directed workloads. Allocate independent capture time and measure unique coverage with matching receipts.
- **Native impact.** Report denominators, observation streams, known differences and fixture identities.
- **Conservative representation.** Safe to transfer case definitions and hash-identified local inputs.
- **Milestone effect.** Blocks an exhaustive claim. No particular step count is required for an initial classic kernel.

### Portability

#### PO-01

**UNKNOWN.** Reachable native width, alias, local declaration, pointer, lifetime and initialization hazards.

A source expression or cross-TU declaration can change original word arithmetic, signed extension or accessed extent under x64.

- **Evidence and investigation.** Compiler warnings, 32/64-bit probes, arithmetic experiments and absolute DS references classify selected sites. Register-dependent interior aliases and reset paths remain incomplete. [portability.md](portability.md#remaining-unknowns), [residual-steering.md](residual-steering.md#remaining-unknowns), [state-ownership.md](state-ownership.md#aliases-sharing-and-storage).
- **Resolution.** Audit actual caller/callee instructions and accessed spans. Add perturbation and alternate compiler cases, stressing pointer escapes and unreviewed init/reset lifetimes.
- **Native impact.** Extract typed semantic operations per subsystem using fixed-width math and exact buffer ownership.
- **Conservative representation.** Safe to retain bounded byte spans and verified overlaps. Native type punning or incompatible calls are unsafe.
- **Milestone effect.** Blocks affected reuse and parallel ownership or 64-bit signoff until the relevant contracts are proven.

#### PO-02

**UNKNOWN.** Resource cursor validity and full audio event bound/relocation meaning.

A host pointer representation caused an intro ASan read past guest memory. An earlier UBSan stop has an unclear alignment/null/span predicate.

- **Evidence and investigation.** Machine tests prove non-normalized FAR offset doubling in the window. Native first-fault/smoke runs reproduce the bounds issue and identify typed loads. [portability.md](portability.md#remaining-unknowns), [portability.md](portability.md#portable-arithmetic-and-bytes).
- **Resolution.** Validate authentic resource extents and event spans independently, check both first faults with explicit byte readers and guarded typed cursor cases.
- **Native impact.** Keep the numeric original FAR operation in the oracle, and give decoded event walks resource-owned bounds.
- **Conservative representation.** Safe to retain immutable raw bytes. Unchecked casts and speculative cursor scanning are unsafe.
- **Milestone effect.** Blocks sanitizer-clean intro/audio and unconditional reuse of the historical event walk.

#### PO-03

**UNKNOWN.** Full memory, race-detector and alternate build/profile coverage.

Silent dummy runs and lexical export cannot prove device/shutdown thread safety or cross-profile equivalence.

- **Evidence and investigation.** Standard i686 recompile receipts, native x64 layout checks, sanitizer smoke builds and some ASan/UBSan observations are available. Toolchain instrumentation gaps remain. [portability.md](portability.md#remaining-unknowns), [native-source-handoff.md](native-source-handoff.md#remaining-unknowns).
- **Resolution.** Fix first observed faults, recheck with sanitizer-capable GCC/Clang or MSVC and a supported race detector. Record preprocessor flags and SDK for each new profile, and stress devices and teardown.
- **Native impact.** Use single-owner state, immutable PCM exchange and tested SDK/compiler profiles.
- **Conservative representation.** Safe to retain exact build inputs and conservative synchronization.
- **Milestone effect.** Blocks global sanitizer/race-free and alternate-profile equivalence claims.

#### PO-04

**UNKNOWN.** Dirty-region publication storage dependency.

A relocation of host objects changed pixels or publication despite equal simulation states.

- **Evidence and investigation.** Perturbation and repeats isolate dirty rectangles. Full redraw matched on the measured run. Rectclip append instrumentation excluded one candidate at tick 996. [portability.md](portability.md#controlled-storage-layout-experiment), [portability.md](portability.md#remaining-unknowns).
- **Resolution.** Trace dirty lists, cache and sprite state around tick 996 and narrow the placement perturbation.
- **Native impact.** Use full independent redraw and maintain faithful indexed reference comparisons.
- **Conservative representation.** Safe to use measured full redraw on the scoped path.
- **Milestone effect.** Blocks storage-order independence of the faithful dirty path.

### Asset interpretation

#### AS-01

**UNKNOWN.** VLE producer grammar, additive edge cases and padding conventions.

Existing blobs decode, but symmetric recompression could silently change a producer-specific suffix or invalid-table interpretation.

- **Evidence and investigation.** Original decoding matched tested passes. A local unused suffix has set bits and an additive synthetic case traps in the original. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md).
- **Resolution.** Obtain an independent compressor or producer examples and add adversarial additive-table tests.
- **Native impact.** Known import and uncompressed editing can proceed.
- **Conservative representation.** Safe to retain original compressed data and bounded decoded records.
- **Milestone effect.** Blocks verified legacy compressed export.

#### AS-02

**UNKNOWN.** Shape2D attribute residue, missing fallback families and palette variant behavior.

Round-trip and variant drawing depend on bytes that may be left unchanged or interpreted only by a fallback.

- **Evidence and investigation.** Original and native checks cover raster outputs, signed hotspots, PES attribute non-writes, PVS modes and synthetic !MGA state. VSH/XVS/ESH lack real samples. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md).
- **Resolution.** Obtain authentic variants, exercise original loader/draw dispatch and perturb attributes and palette state.
- **Native impact.** Use established bitmap and palette behavior for known files.
- **Conservative representation.** Safe to retain all attributes, tails and palette inputs.
- **Milestone effect.** Blocks universal fallback and authored-variant claims.

#### AS-03

**UNKNOWN.** Unclassified mesh/shape fields, descriptor byte 9 and SPRITE extent details.

Rare cull metadata, reserved header bytes or sprite state might affect an exact renderer or editor.

- **Evidence and investigation.** Corpus mesh extents/flags were audited. Poisoned runtime SHAPE3D byte 9 survived makeobjdef. Full sprite copies establish extents while roles remain open. [canonical-types.md](canonical-types.md#remaining-unknowns), [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md).
- **Resolution.** Probe variant primitive and window paths with access hooks and independent assets.
- **Native impact.** Known assets can render. Track runtime layout separately from serialized mesh layouts.
- **Conservative representation.** Safe to carry raw masks, attributes, tails and extra words.
- **Milestone effect.** Blocks complete semantic interpretation and editing of unclassified variants.

#### AS-04

**UNKNOWN.** Unconsumed SIMD fields and broad opponent path/resource semantics.

New vehicle or AI asset authoring needs meanings that stock decode alone cannot establish.

- **Evidence and investigation.** The decoder exposes six signed grip words with water at 0xBE, and original update_grip yields 749 on mixed water. The dependency graph establishes bindings for DEFAULT and two cars, including original plane/wall selection. [asset-formats.md](asset-formats.md), [asset-dependency-graph.json](data/asset-dependency-graph.json), [canonical-types.md](canonical-types.md#remaining-unknowns).
- **Resolution.** Trace remaining opaque fields and variant collision/resource binds on additional cars and alternate asset banks.
- **Native impact.** Load known parameters and keep opaque data available for future tooling.
- **Conservative representation.** Keep 0xC0..0xC7 and remaining opaque bytes as raw fields alongside typed tuning.
- **Milestone effect.** M1 broad asset extension or alternate bindings.

#### AS-05

**UNKNOWN.** Replay bits 6–7 and alternate replay extent.

Unsupported community files and unexercised bits can cause false input interpretation.

- **Evidence and investigation.** Stock samples use low six bits. Fifteen local community files failed 1.1 extent checks, suggesting a 24-byte prefix instead of 26. [asset-formats.md](asset-formats.md#remaining-unknowns), [validation-coverage.md](validation-coverage.md#remaining-unknowns), [unresolved.md](../unresolved.md).
- **Resolution.** Identify an independent version-specific loader, verify field offsets and test high-bit fixtures on the original.
- **Native impact.** Version readers and preserve opaque input bits through import and save.
- **Conservative representation.** Safe to store raw files and reject unknown versions for executable playback.
- **Milestone effect.** Blocks validated playback of the alternate extent.

#### AS-06

**UNKNOWN.** Font, editor and dialog text encoding, HIG byte 0x10 and string tails.

Guessing Unicode mappings or normalizing untouched record suffixes loses round-trip fidelity.

- **Evidence and investigation.** Glyph indexes, score writer and histogram were reviewed. Untouched score string tails can retain partially initialized local data. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md), [validation-coverage.md](validation-coverage.md#difference-classification).
- **Resolution.** Find contemporaneous producer text or trace use of byte 0x10. Verify glyph and codepage mapping separately from advance widths.
- **Native impact.** Use reversible raw text plus explicit display mapping, preserve unedited bytes and compare defined score fields in semantic tests.
- **Conservative representation.** Safe to preserve complete records.
- **Milestone effect.** Blocks broad text/score editing fidelity for unknown values.

#### AS-07

**UNKNOWN.** Driver-specific VCE tails, length conventions, patch/timbre semantics and alternate banks.

Directory sizes and VCE length words do not always agree. Unknown bytes matter for new bank content.

- **Evidence and investigation.** Physical extents, song events, bounded MT15 patch envelope and named resource offsets were checked. DSF/DVC/SLB samples were absent. [asset-formats.md](asset-formats.md#remaining-unknowns), [audio-and-input.md](audio-and-input.md#remaining-unknowns), [unresolved.md](../unresolved.md).
- **Resolution.** Acquire authentic banks and trace device/driver reads for timbre and suffix bytes.
- **Native impact.** Known bank loading can use physical bounds. General patch and VCE authoring waits.
- **Conservative representation.** Safe to retain advisory sizes and opaque tails verbatim.
- **Milestone effect.** Blocks alternate bank interchange and complete audio authoring.

#### AS-08

**UNKNOWN.** CKM, TD and auxiliary formats with no tied reader.

An invented schema would risk discarding unknown local inputs.

- **Evidence and investigation.** Recursive inventory found no CKM or TD sample and no tied gameplay reader. Setup and distribution have independent entry points. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md).
- **Resolution.** Obtain independently identified files and their consumers.
- **Native impact.** Inventory as opaque local assets.
- **Conservative representation.** Safe to preserve raw files.
- **Milestone effect.** Blocks only schema-dependent tools for these formats.

#### AS-09

**UNKNOWN.** PC15 sample resolution, AD15 sample path, MT15/TD15 backends, unused driver entries and runtime ABI details.

Unknown descriptor resolution or timing changes optional sound, including PC crash sample output.

- **Evidence and investigation.** Synthetic PC15 original probe starts from a resolved descriptor. PCENG1/CRA2 has literal cras. AD15's nonzero-kind branch is known. MT15 patch sends and static driver vectors are mapped; dormant wrappers and slots lack demonstrated callers. [audio-and-input.md](audio-and-input.md#remaining-unknowns), [unresolved.md](../unresolved.md), [audio-drivers.md](../porting/audio-drivers.md).
- **Resolution.** Capture the original PC15 crash descriptor chain, exercise AD15 nonzero-kind fixtures, and trace backend hardware calls, driver selection, cleanup and completion/unused slots.
- **Native impact.** Keep optional backends separate from sample-clock-independent gameplay.
- **Conservative representation.** Safe to preserve raw records and leave unsupported playback as explicit capability status.
- **Milestone effect.** Blocks full device and driver fidelity, including the unresolved sample path.

### Rendering

#### RE-01

**UNKNOWN.** Ordering beyond measured layer witnesses, especially widened tile visibility.

Simple depth tests can reverse the legacy winner at a seam, road, pipe or overlay.

- **Evidence and investigation.** Original primitive IDs, direction masks, queue keys and emission order establish DEFAULT hill/pavement/stripe, pipe and wheel witnesses. Pattern and concavity cases quantify coverage. [rendering-semantics.md](rendering-semantics.md#locked-ordering-and-coverage-samples), [render-order-witnesses.json](data/render-order-witnesses.json).
- **Resolution.** Collect seam/overlap order over a widened-view corpus and compare prospective passes by pixel and primitive IDs.
- **Native impact.** Use explicit layers, authored order and ordered compatibility composition.
- **Conservative representation.** Safe to retain authored sequence and original view reference.
- **Milestone effect.** M3 arbitrary-view GPU parity.

#### RE-02

**UNKNOWN.** Direction masks and continuation group semantics across all views.

Independent cameras may reach regions where geometric backface culling changes original intent.

- **Evidence and investigation.** Source and machine tests pin decisions. Stock audit classifies face geometry without explaining all masks. [rendering-semantics.md](rendering-semantics.md#remaining-unknowns), [canonical-types.md](canonical-types.md#remaining-unknowns).
- **Resolution.** Sweep original view directions and compare mask decisions and visible groups with geometric candidates.
- **Native impact.** Carry raw masks and group structure.
- **Conservative representation.** Safe to use original masks for the classic view.
- **Milestone effect.** Blocks deleting directional rules globally.

#### RE-03

**UNKNOWN.** Warped, touching, collapsed and clipped polygon coverage, and a native tyre volume.

Tessellation and near-plane changes can erase original pixels or reorder coincident wheel faces.

- **Evidence and investigation.** Integer raster and six-anchor wheel probes cover specific cases. Modern tessellation approximates some unusual shapes. [rendering-semantics.md](rendering-semantics.md#remaining-unknowns), [scene-construction.md](scene-construction.md#remaining-unknowns).
- **Resolution.** Compare projected contours, masks and seam winners per face and tyre at near/side clipping and extreme poses.
- **Native impact.** Retain projected wheel primitive and compatibility contours while validating replacements.
- **Conservative representation.** Safe to keep original anchor expansion and indexed fallback.
- **Milestone effect.** Blocks GPU pixel-equivalence and an exact replacement for the tyre primitive.

#### RE-04

**UNKNOWN.** Tentative sprite/pixel labels, indirect entries and less common render/menu transitions.

Replacing a primitive without complete caller and write spans can change clipping or UI composition.

- **Evidence and investigation.** Known byte writes and raster tests cover common paths. Several entry extents and roles remain tentative. [native-source-handoff.md](native-source-handoff.md#remaining-unknowns), [unresolved.md](../unresolved.md), [asm-migration.md](../porting/asm-migration.md).
- **Resolution.** Trace actual indirect entries, compositor layers and pixel writes for the suspect routines and modal transitions.
- **Native impact.** Retain reference implementation and compare per-layer coverage masks.
- **Conservative representation.** Safe to keep verified entry spans and full reference rendering.
- **Milestone effect.** Blocks removal of affected entry points under indexed parity.

### Cameras

#### CA-01

**UNKNOWN.** Camera clearance across extreme terrain and unmeasured singular caller residues.

Cockpit, chase and external cameras can choose a different eye or orientation at jumps, banks and inverted/vertical poses.

- **Evidence and investigation.** Wave 4 captures original DEFAULT ramp/bank F2 and exactly vertical F3, including plane, unclamped/clamped eye, matrix and listener. The sampled vertical case has AX zero, and separate machine calls demonstrate preservation of distinct incoming AX. [cameras-and-interpolation.md](cameras-and-interpolation.md), [camera-machine-samples.json](data/camera-machine-samples.json).
- **Resolution.** Capture alternate banks, inverted poses and real caller histories around the singularity.
- **Native impact.** Carry exact endpoint poses and use a read-only query interface.
- **Conservative representation.** Safe to keep raw endpoints and explicit cut epochs.
- **Milestone effect.** M4 broader classic camera parity.

#### CA-02

**UNKNOWN.** Camera scratch and listener effects outside sampled publication schedules.

Shared plane scratch and audio listener state can affect observables even where the next normal physics step overwrites scratch.

- **Evidence and investigation.** Zero, one and three full draws give identical next original core hashes in each measured case. Separate listener samples and a proposed variable-refresh golden cover view cuts and identity reuse. [cameras-and-interpolation.md](cameras-and-interpolation.md), [camera-machine-samples.json](data/camera-machine-samples.json), [render-presentation-golden.json](data/render-presentation-golden.json).
- **Resolution.** Vary draw cadence across collision, interrupt, replay and camera transitions with original machine watches and logical audio comparisons.
- **Native impact.** Keep private camera query workspace and an explicit listener policy.
- **Conservative representation.** Safe to keep independent query outputs and the legacy tick history.
- **Milestone effect.** M4 broad cadence independence.

#### CA-03

**UNKNOWN.** Rolling phase for a textured enhanced tyre.

Stock geometry provides steering, suspension and anchors without a measured rolling-phase contract.

- **Evidence and investigation.** Wheel publication and geometry were inspected. Travel/contact-derived phase has not been validated. [cameras-and-interpolation.md](cameras-and-interpolation.md#remaining-unknowns), [scene-construction.md](scene-construction.md#remaining-unknowns).
- **Resolution.** Derive and test rolling distance and resets over travel, wheel slip, jumps and landings.
- **Native impact.** Treat spin as a cosmetic enhanced state.
- **Conservative representation.** Safe to keep the stock primitive or optional cosmetic phase.
- **Milestone effect.** Blocks only a calibrated textured tyre animation.

### Content creation

#### CO-01

**UNKNOWN.** Malformed and extended maps, and editor export outside the measured legacy operations.

A new editor needs a defined feature boundary and safe import/export behavior.

- **Evidence and investigation.** The original traces establish edit/check/save transactions, score file success/failure, overlap cleanup and syntax refusal. The measured terrain-19 compatibility alias and trailer retention are documented. [track-model.md](track-model.md), [track-editor-trace.json](data/track-editor-trace.json).
- **Resolution.** Exercise structurally valid but adversarial footprints and rare corrupted layouts in a disposable original session. Compare raw planes, errors, score mutations and render outcomes.
- **Native impact.** Preserve unchanged legacy bytes and reject unsupported extensions at legacy export.
- **Conservative representation.** Safe to retain raw maps and use a checked typed grid.
- **Milestone effect.** M4 full legacy editor behavior over unsupported content.

#### CO-02

**UNKNOWN.** Independent track compiler parity for broader maps and remaining union/record selectors.

New tracks need explicit reverse paths, guide signs and correctly placed checkpoints and gates.

- **Evidence and investigation.** Wave 4 expands typed edit and scene observations, route arena cases and the DEFAULT dynamic scene. The world witness consumes original route products, so it leaves independent route compiler parity across user maps open. [track-model.md](track-model.md), [route-heap.md](route-heap.md), [world-scene-witnesses.json](data/world-scene-witnesses.json).
- **Resolution.** Compare route, camera, sign, owner and shape products from independent compilation on broader authored maps, including reverse paths and unusual selectors.
- **Native impact.** Use verified catalog predicates and immutable compiled products during the migration.
- **Conservative representation.** Safe to retain raw unions and known contextual decoding.
- **Milestone effect.** M3/M4 independent compiler and broad authoring parity.

### Historical-only

#### HI-01

**UNKNOWN.** Original compiler/assembler attribution, audio debug rationale and source/build procedure.

It determines provenance for the historical tree.

- **Evidence and investigation.** Matching compiler recipes and ordinary LINK/EXEPACK reproduce the image and relocations. They leave MSC 5.00/5.10 attribution, original TU/header/file boundaries, library order and original flags open. Evidence for hand-written ASM and the audio debug build rationale is absent. [reconstruction.md](../reconstruction.md), [unresolved.md](../unresolved.md), [README.md](../../README.md), [toolchain-hypotheses.json](../../evidence/toolchain-hypotheses.json).
- **Resolution.** Find original makefiles, object/library artifacts, independent debug records or author testimony.
- **Native impact.** No practical native consequence. The pinned reproduction remains usable.
- **Conservative representation.** Safe to retain current provenance qualifiers and immutable evidence.
- **Milestone effect.** None.

#### HI-02

**UNKNOWN.** Scope of original main-file definitions, merged declaration ordering and original control-flow provenance.

These constrain historical source editing and attribution.

- **Evidence and investigation.** Object and LINK trials isolate COMDEF order, code-width changes and compiler budget behavior. Five individual shared-view substitutions have staged proofs reported as of 2026-12-15 / 7499d7d. Current census and historical goto estimate have different provenance. [reconstruction.md](../reconstruction.md), [source-quality.md](source-quality.md#shared-record-diagnostics), [residual-steering.md](residual-steering.md#remaining-unknowns).
- **Resolution.** Find independent source evidence to settle authorship or use staged acceptance on stable inputs if publishing cleanup.
- **Native impact.** No practical native consequence once per-consumer widths/spans are encoded.
- **Conservative representation.** Safe to keep the accepted source and canonical semantic records.
- **Milestone effect.** None for the native engine.

#### HI-03

**UNKNOWN.** Complete FM Towns naming crosswalk and earlier rejected-name receipts.

A name match is useful for provenance and comparisons, with no change to executed semantics.

- **Evidence and investigation.** Export tables, fixed operands and tracked renames establish a subset. Surviving artifacts do not reconstruct every old pair or failed trial. [canonical-types.md](canonical-types.md#remaining-unknowns), [reconstruction.md](../reconstruction.md), [original-names.json](data/original-names.json).
- **Resolution.** Recover missing receipts or compare additional independent operand correspondences.
- **Native impact.** Use grounded alias mappings and maintain identifiers with unknown provenance.
- **Conservative representation.** Safe to leave unresolved mappings unapplied.
- **Milestone effect.** None.

#### HI-04

**UNKNOWN.** INT 60h–62h provider/reachability, dormant service and mixed CRT/no-op entries without demonstrated behavior.

A future historical attribution or removal could require indirect call evidence.

- **Evidence and investigation.** Static source, accepted OMF entries and available caller/vector indexes were checked. No indexed normal caller or provider for the three interrupts was found. [unresolved.md](../unresolved.md), [reconstruction.md](../reconstruction.md), [native-source-handoff.md](native-source-handoff.md#remaining-unknowns), [audio-and-input.md](audio-and-input.md#remaining-unknowns).
- **Resolution.** Identify saved vectors, interior entry or callback execution in an original run or independent artifacts.
- **Native impact.** No demonstrated practical native consequence. Keep entries in the oracle and reopen if a live effect is found.
- **Conservative representation.** Safe to retain original code and optional raw resource data.
- **Milestone effect.** None for known gameplay. Removal from the reference would require proof.

#### HI-05

**UNKNOWN.** Historical retrace, VGA/palette traffic and BIOS mouse/vector lifecycle on real DOS.

It matters for hardware archaeology where semantic frame and input fixtures already exist.

- **Evidence and investigation.** PortForge sampled FrameStart and confirmed pause freezes guest frame progress while timer/audio/video publications continue. It did not sample VerticalRetraceStart or full before/live/after vectors. Software mouse conversion is separately checked. [unresolved.md](../unresolved.md), [CAPTURE.md](../porting/CAPTURE.md), [platform-boundary.md](../porting/platform-boundary.md), [audio-and-input.md](audio-and-input.md).
- **Resolution.** Capture retrace events, per-frame ports and BIOS INT 15h C201h and IVT states under a defined DOS setup.
- **Native impact.** No practical consequence for snapshot presentation or normalized input. Hardware-authentic device timing remains a separate claim.
- **Conservative representation.** Safe to preserve emulator receipts and logical event contracts.
- **Milestone effect.** None for stunts_definitive.

## Resolved within evidence scope

- **NR-01 Jaguar wall-retry divergence at frame 899.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The four shock inputs inherit specific engine/handling scratch on the measured airborne player path. Signed low-word tripling is required before the shock shift. Both replay epochs matched in the isolated repaired build. SC-01 tracks remaining producers. [validation-coverage.md](validation-coverage.md#difference-classification), [corpus.md](receipts/corpus.md), [test_native_ready_divergence_gameplay.py](../../tests/test_native_ready_divergence_gameplay.py).
- **NR-02 Route finish divergence at frame 1231.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The measured first missing-edge visit reads the prior marker byte and a wrapped word at FFFE, reaching node 0 in the AD15 layout. Both replay epochs matched with explicit compatibility inputs, including finish at 2605. See SC-02 for the remaining layouts. [track-model.md](track-model.md#route-data-across-storage-extents), [corpus.md](receipts/corpus.md), [test_native_ready_divergence_gameplay.py](../../tests/test_native_ready_divergence_gameplay.py).
- **NR-03 Opponent high-bit speed-limit cause.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. Original thresholds are unsigned 16-bit values after wrap. The initial arithmetic discrepancy is isolated by original-machine vectors and an eight-input prefix. Record source integration and corpus rerun separately from the established cause. [validation-coverage.md](validation-coverage.md#difference-classification), [test_native_ready_coverage_opponent.py](../../tests/test_native_ready_coverage_opponent.py), [corpus.md](receipts/corpus.md).
- **NR-04 Track plane pairing in build_obj/getpinfo.** VERIFIED_MACHINE. Editor and world-Z rows are reversed relative to each other. The asymmetric machine fixture identifies the same physical cell and gave asphalt at height 452. [unresolved.md](../unresolved.md), [track-model.md](track-model.md#file-and-coordinate-spaces), [model-and-portability.md](receipts/model-and-portability.md).
- **NR-05 State layout doubts settled for known fields.** VERIFIED_SOURCE and VERIFIED_MACHINE. The six named records have canonical native views with operational variants. GAMESTATE 0x3BE..0x3ED holds 24 signed vertical debris step words. GAMEINFO +0x16 is rate and +0x17 padding. The shared historical headers landed at fc7b280. Residual fields retain separate unknowns. [canonical-types.md](canonical-types.md), [state-ownership.md](state-ownership.md), [replay-model.md](replay-model.md#file-encoding), [model-and-portability.md](receipts/model-and-portability.md).
- **NR-06 10 Hz steering, water grip, polar origin and normal camera scratch.** VERIFIED_MACHINE and VERIFIED_SOURCE with bounded native checks. Explicit final steering row [0,+1,-1,0], signed water slot at SIMD+0xBE, and caller AX residue for the zero vector replace accidental adjacency or generic zero handling. Normal car updates overwrite relevant camera scratch before use. Broader camera/audio schedules remain CA-02. [determinism.md](determinism.md#cross-object-reads-and-port-parity), [physics-model.md](physics-model.md#characteristic-behaviours).
- **NR-07 Stock opponent spill and observed last-row geometry mechanics.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The stock route table reconstructs the decoded suffix and in-place packed overlap, followed by observed fill. The row-29 auxiliary query uses the CHHT resource offset as a Z origin. Other histories and the driving consequences remain SC-03 and SC-04. [determinism.md](determinism.md#cross-object-reads-and-port-parity), [collision-model.md](collision-model.md#remaining-unknowns).
- **NR-08 Native 10 Hz checkpoint span and silent-driver startup.** VERIFIED_SOURCE and native replay checks. The bounded port adds a second 20-slot bank at 10 Hz and steps across slot 20, as of 2026-12-15 / c2f18cb. The inactive driver loads AD resource names and reaches gameplay without aliases. Neither observation establishes original overwrite outcomes or audio event timing. [determinism.md](determinism.md#cross-object-reads-and-port-parity), [replay-model.md](replay-model.md#initialization-and-the-checkpoint-ring).
- **NR-09 RLE boundaries, Shape2D dispatch and known palette/font behavior.** VERIFIED_MACHINE with native codec checks. The original reads a four-byte RLE encoded count, terminates on consumed input and expands sequence repeat 0 and 1 to 256 and 257. PVS mode 3 and the 4–15 early return are verified. Known signed hotspots, PES attribute non-writes, !MGA synthetic mapping and separate fixed-font stride/advance are established. [asset-formats.md](asset-formats.md), [determinism.md](determinism.md#cross-object-reads-and-port-parity), [model-and-portability.md](receipts/model-and-portability.md).
- **NR-10 Timer callback divider interpretation.** VERIFIED_SOURCE. Eligible raw callbacks have their own scan/counter. The divide-by-five path applies to elapsed ticks and BIOS chaining. Physical pacing and session audio interleaving remain DE-04 and DE-05. [audio-and-input.md](audio-and-input.md#sequencer-instruments-and-completion), [platform-boundary.md](../porting/platform-boundary.md), [timerint.ASM](../../lib/timerint.ASM).
- **NR-11 Audio FAR offset arithmetic and relocated sound observer include.** VERIFIED_MACHINE and VERIFIED_SOURCE. The original load reads the bytes of cur itself and doubles its offset modulo 65536, preserving its segment. Full event extents remain PO-02. The port sound observer include uses stable header lookup as of 2026-12-15 / c2f18cb with complete object equality on the affected units. [portability.md](portability.md#portable-arithmetic-and-bytes), [native-source-handoff.md](native-source-handoff.md#reproduce-the-handoff), [determinism.md](determinism.md#cross-object-reads-and-port-parity).
- **NR-12 Track visual table aliases.** VERIFIED_SOURCE and VERIFIED_MACHINE. Used composite IDs 215 and 222–225 are explicit scene2 references. Terrain 19 uses padding/string bytes in the original checker and scene3[0] in drawing, with probes identifying the accepted corner case. Malformed map policy remains CO-01. [track-model.md](track-model.md#descriptor-spaces-and-aliases), [model-and-portability.md](receipts/model-and-portability.md).
- **NR-13 Original-compiler cleanup for tested sites.** VERIFIED_SOURCE. Nine unused labels, thirteen register qualifiers in the audio unit and selected proven-neutral changes have published exact-object receipts as of 2026-12-15 / 7499d7d. Isolated shared-header and rename trials have individual scope. Original source authorship remains HI-01 through HI-03. [source-quality.md](source-quality.md#published-changes), [residual-steering.md](residual-steering.md).
- **NR-14 Default replay engine division and scoped transport fixes.** VERIFIED_DIFFERENTIAL. The DEFAULT frame-252 disagreement was corrected by explicit unsigned division. Other earlier mismatches were fixed in input, inactive-update and save/character marker paths. Keep these cases as regressions across any rewrite. [validation-coverage.md](validation-coverage.md#difference-classification), [step-divergences.md](../porting/step-divergences.md).
- **NR-15 Logo input latch.** VERIFIED_MACHINE. initlogo sets game_inputmode to 2 before the logo mover. Attract and racing fixtures exercise latches 0 and 1. [controller-closure.json](data/controller-closure.json).
- **NR-16 Default replay and race initialization.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The four-byte DEFAULT replay and real DEFAULT.TRK staging establish pre-copy seed, start poses and first active commits. The native direct bootstrap matches the four replay core images. [simulation-boundary.md](simulation-boundary.md#worked-first-commits-on-default), [controller-closure.json](data/controller-closure.json).
- **NR-17 Wheel scratch repair and interrupt limit.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. Measured synchronous writers reproduce full ZCT053 and ZCT077 gameplay states. ZCT074 identifies an asynchronous INT 8 ES write that limits the standard comparison. SC-01 tracks further cases. [determinism.md](determinism.md#wheel-stack-history).
- **NR-18 Route heap correction and owned arena.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The measured full replacement JAGU history chooses successor 59 and matches 650/650 states. COUN load-dialog and one wrapped predecessor path and last-row auxiliary reads have bounded receipts. SC-02 through SC-04 retain unmeasured histories. [route-heap.json](data/route-heap.json), [route-heap.md](route-heap.md).
- **NR-19 Coupled landing and simultaneous impact experiments.** VERIFIED_MACHINE and DERIVED. Locked 10/20 Hz wheel and RNG samples anchor tested 40/60/120/240 Hz policies. PH-05 retains production selection and broader determinism. [enhanced-contacts.json](data/enhanced-contacts.json).
- **NR-20 Ninth audio target word and sequence fixtures.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. Elapsed eligible callbacks explain the ninth word. A short opponent and PC15 crash trace plus wrapped E6 fixture distinguish initial scan, event start, return and completion. DE-05 retains broader scheduling and output. [audio-sequence-agreement.json](data/audio-sequence-agreement.json), [audio-and-input.md](audio-and-input.md).
- **NR-21 Device-neutral classic input script.** VERIFIED_DIFFERENTIAL. Original and SDL finalize the same scoped bytes for conflicting buttons, reversal, ring wrap and pause/focus transitions. DE-04 retains real controller calibration and physical sample timing. [live-input-script.json](data/live-input-script.json).
- **NR-22 Editor transactions and legacy export.** VERIFIED_MACHINE and DERIVED. Paired original trace and named policy cover same-cell swap, destructive overlap/check cleanup, status and save/score success and failure. CO-01/02 retain unsupported maps and broader compiler equivalence. [track-editor-trace.json](data/track-editor-trace.json), [track-model.md](track-model.md).
- **NR-23 Replay/live controller and checkpoint window.** VERIFIED_DIFFERENTIAL and VERIFIED_MACHINE. Two nonzero seeks, truncation and identical save are included in 678 matching live/seek commits. Fresh-load reconstructs all 637 commits. Separate guarded machine probes cover the 10 Hz overwrite and one compaction. [controller-closure.json](data/controller-closure.json), [checkpoint-window.json](data/checkpoint-window.json).
- **NR-24 Six grip words and typed asset dependency graph.** VERIFIED_MACHINE and VERIFIED_FORMAT. The water coefficient at 0xBE is operational, with eight trailing raw bytes. The graph binds DEFAULT and two cars, and the original collision bind selects plane row 0 and wall row 0x92. [asset-dependency-graph.json](data/asset-dependency-graph.json), [asset-formats.md](asset-formats.md).
- **NR-25 Dynamic world scene export.** VERIFIED_MACHINE and DERIVED. Independent preprojection snapshots cover measured car/wheel, gate, signs and breakage/debris draws. CO-02 retains independent route compilation coverage. [world-scene-witnesses.json](data/world-scene-witnesses.json), [scene-construction.md](scene-construction.md).
- **NR-26 Primitive order witnesses.** VERIFIED_MACHINE and DERIVED. Locked order, masks, indexed pattern holes and contour cases constrain explicit draw layers. RE-01 through RE-03 retain wider views and rare contours. [render-order-witnesses.json](data/render-order-witnesses.json).
- **NR-27 Camera, listener and presentation samples.** VERIFIED_MACHINE and DERIVED. Locked DEFAULT ramp/bank/vertical samples and next-commit cadence checks bound the classic camera. A proposed refresh sequence covers seek, camera cut, wrap and debris reuse. CA-01/02 retain wider evidence needs. [camera-machine-samples.json](data/camera-machine-samples.json), [render-presentation-golden.json](data/render-presentation-golden.json).
