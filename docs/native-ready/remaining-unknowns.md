# Remaining unknowns

This register supersedes [unresolved.md](../unresolved.md) for native development and carries forward the open items in [reconstruction.md](../reconstruction.md). The [machine-readable register](data/remaining-unknowns.json) uses the same IDs and evidence paths relative to this directory.

Evidence snapshot as of 2026-12-15 / `c0ef9cc`. Determinism figures are as of 2026-12-15 / `c2f18cb`, and source-quality and residual-steering figures are as of 2026-12-15 / `7499d7d`. The later divergence work has separate isolated receipts. Scratch links point to local evidence under ignored `build/workers`; tracked probes and regressions are linked when available. Scope corrections and policy differences are recorded in the [conflict log](../../build/workers/nr-synthesis/CONFLICTS.md).

A blocker below applies to the named claim or feature. The initial milestone is a bounded 20 Hz classic core with per-step evidence. Preserve raw bytes at file and comparison boundaries while exposing verified fields as typed data. Treat observed guest register or adjacent-memory values as explicit compatibility inputs.

## Remaining unknowns

| Impact class | Open items |
| --- | ---: |
| Simulation correctness | 7 |
| Physics | 5 |
| Determinism | 6 |
| Portability | 4 |
| Asset interpretation | 9 |
| Rendering | 4 |
| Cameras | 3 |
| Content creation | 2 |
| Historical-only | 5 |
| Total | 45 |

### Simulation correctness

#### SC-01 Other stale wheelAngle and wheel-height producers at zero advance or fifth wall retry

Caller residue can change shock response, pose and a later crash trajectory.

- **Evidence and investigation.** ZCT053 reaches stale angle reads at step 2992. ZCT049's airborne player retry was reduced and verified, including old height words and low-word tripling. Grounded, AI and checkpoint callers are only partly bounded. [physics-model.md](physics-model.md#remaining-unknowns), [validation-coverage.md](validation-coverage.md#difference-classification), [REPORT.md](../../build/workers/nr-divergence/REPORT.md)
- **To resolve.** Trace original SS:BP writers and incoming SI for stationary penetration, repeated walls and grounded, opponent and checkpoint callers. Compare first unequal shock/angle operands.
- **Native impact.** Needed for exceptional classic crash and replay equivalence.
- **Conservative representation.** Safe to carry captured or explicitly derived scratch values. Host uninitialized reads and universal zero-fill lack a contract.
- **Milestone effect.** Blocks broad exceptional-contact parity. The two measured repairs can be used now.

#### SC-02 Missing-successor behavior in other arena layouts and extreme route cache capacity

The -1 pseudo-node can change penalty recovery and race completion. A full 900-node sequence can write sentinels beyond td3.

- **Evidence and investigation.** 15 primary dead ends were found. Machine probes observed the mark[-1] alias. ZCT076 demonstrates the wrapped word at trakdata:FFFE is 0 for one AD15 layout. A synthetic counterexample changes the outcome. The 901-word td3 bound was audited. [track-model.md](track-model.md#route-data-across-storage-extents), [determinism.md](determinism.md#cross-object-reads-and-port-parity), [REPORT.md](../../build/workers/nr-divergence/REPORT.md)
- **To resolve.** Capture predecessor bytes, the wrapped word and first recovery state near the other dead ends, with different drivers and heap histories. Exercise a maximum-size route with guarded cache spans.
- **Native impact.** A blanket terminal edge changes a measured finish. Capacity must include explicit sentinels.
- **Conservative representation.** Safe to model a bounded classic pseudo-node and recorded words or use a named clean terminal-edge policy. Keep host indices checked.
- **Milestone effect.** Blocks general dead-end and extreme-route equivalence.

#### SC-03 Opponent branch spill bytes outside captured allocation histories

A few incidental bytes choose different forks before car motion begins.

- **Evidence and investigation.** Machine perturbation flipped a fork. The follow-up matched observed 256-entry route-cost tables by reconstructing archive suffix and surviving packed input, with observed fill 9. [track-model.md](track-model.md#route-data-across-storage-extents), [determinism.md](determinism.md#opponent-capture-bounds)
- **To resolve.** Capture archive allocation and selected td3 across alternate resource sets, cache histories and heap states.
- **Native impact.** Run a versioned classic profile. Keep route costs distinct from the 16 speed-class entries.
- **Conservative representation.** Safe to retain the archive with explicit captured tail values. Fill 9 is scoped to the observed starts.
- **Milestone effect.** Blocks exact fork choice for arbitrary DOS histories.

#### SC-04 Driving effect of two-row auxiliary geometry on row 29

An audio-resource offset can change body/obstacle collision geometry without changing wheel-plane geometry.

- **Evidence and investigation.** Original machine offset perturbation moved both Z points. Stock race and title audio states were sampled, and a native isolated check exercised the explicit offset. [collision-model.md](collision-model.md#remaining-unknowns), [determinism.md](determinism.md#cross-object-reads-and-port-parity)
- **To resolve.** Drive a legal row-29 child in original replays with different audio-loading histories. Compare auxiliary transforms and collision events.
- **Native impact.** A deterministic classic session may need the CHHT offset as compatibility data.
- **Conservative representation.** Safe to pass the word explicitly or reject the unsupported case. Reading an unrelated pointer is unsafe.
- **Milestone effect.** Blocks exact parity on affected boundary layouts.

#### SC-05 Gameplay meaning and read-before-write use of opaque checkpoint spans, other names and numeric sites

Deleting dormant bytes or guessing arithmetic from a name can break restart or incidental reads.

- **Evidence and investigation.** Full copies and resets anchor GAMESTATE+0x45F, CARSTATE+0xB8/+0xBA and rc3/rc4. The source census locates other candidates and direct searches leave pointer accesses open. [canonical-types.md](canonical-types.md#remaining-unknowns), [residual-steering.md](residual-steering.md#remaining-unknowns), [source-quality.md](source-quality.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Use machine range hooks across crash, stage, restore and vehicle changes. Inspect operand width and branch use before naming each consequential constant.
- **Native impact.** Keep typed raw slots on the compatibility boundary and simplify only after observed-state checks.
- **Conservative representation.** Safe to preserve full initialized byte extents and their established copy rules.
- **Milestone effect.** Blocks deletion of relevant spans from a fully faithful checkpoint, and features depending on still-unclassified sites.

#### SC-06 Producer and reachability of game_inputmode 2

Its special branches can alter handling. This is separate from outer replay play mode 2.

- **Evidence and investigation.** Source and ordinary fixtures reveal readers and only 0/1 assignments for the inner mode. Transport demand tests establish a different replay clock path. [simulation-boundary.md](simulation-boundary.md#remaining-unknowns), [timestep-analysis.md](timestep-analysis.md#remaining-unknowns)
- **To resolve.** Watch writes to the original field across less common modes and exercise special transport settings with a timeout.
- **Native impact.** Retain the typed raw state and known conditional branches in legacy mode.
- **Conservative representation.** Safe to round-trip the raw value with explicit dispatch.
- **Milestone effect.** Blocks claims covering the special inner mode.

#### SC-07 Degenerate polar or DIV cases and malformed collision or route inputs outside tested machine contexts

Machine results can depend on entry registers, faults or bytes beyond declared extents.

- **Evidence and investigation.** Clip and route operands were reviewed. The polar origin probe isolated incoming AX and known callers. Invalid geometry remains outside normal fixtures. [physics-model.md](physics-model.md#remaining-unknowns), [determinism.md](determinism.md#cross-object-reads-and-port-parity), [track-model.md](track-model.md#remaining-unknowns)
- **To resolve.** Minimize a reachable input, then capture registers, exceptions and owning arena spans. Classify no-result cases explicitly.
- **Native impact.** The abstract API needs distinct error and compatibility-context results.
- **Conservative representation.** Safe to retain raw inputs and pass bounded captured context. Undefined native operations are unsafe.
- **Milestone effect.** Blocks universal equivalence for malformed or unobserved exceptional inputs.

### Physics

#### PH-01 Full collision selector boundaries and road, terrain and matchup coverage

Compound pipes, loops, bank edges and car contact can change the selected wall, plane or event order.

- **Evidence and investigation.** Original sweeps cover several plane readers and asymmetric cell pairing. Corpus has observed surface/element families and a sink, plus native branch instrumentation. Complete wheel and car-pair contact coverage remains open. [collision-model.md](collision-model.md#remaining-unknowns), [validation-coverage.md](validation-coverage.md#remaining-unknowns), [native-source-handoff.md](native-source-handoff.md#remaining-unknowns)
- **To resolve.** Sweep both query points over angle, height and quadrant. Add route-directed tapes, reaches of remaining edges and original paired two-car impacts.
- **Native impact.** Keep original tables and ordered dispatch until a replacement is checked per boundary.
- **Conservative representation.** Safe to retain source dispatch and complete plane/wall spans.
- **Milestone effect.** Blocks exhaustive geometry/matchup parity and broad enhanced-contact validation.

#### PH-02 Universal powergear trigger, reachability and retention across cars, slopes and courses

A numerical effect can look like a driving rule or a fixed speed cutoff in sparse measurements.

- **Evidence and investigation.** Controlled engine steps prove cases, and Indy ramps show a pre-airborne rise and retained high speed. Multiple cars, launch lengths and lift observations remain a partial envelope. [physics-model.md](physics-model.md#powergear), [physics-experiments.md](physics-experiments.md#remaining-unknowns)
- **To resolve.** Run matched ramp/flat and early throttle-cut experiments. Trace both Q8 speeds, RPM, contact, gear and first arithmetic split.
- **Native impact.** Preserve the classic drivetrain. Treat enhanced reproduction as a measured design target.
- **Conservative representation.** Safe to carry raw coefficients, contacts and speed histories.
- **Milestone effect.** Blocks a general powergear model for enhanced tuning.

#### PH-03 True terminal speed, loop clearance envelope and isolated surface grip limits

Peak speed on a finite runway and one guided success are insufficient for calibration.

- **Evidence and investigation.** Long trials still accelerate, shift or lose the surface. Guided loop and turning runs vary correction timing and identify conditional success and grip indicators. [physics-experiments.md](physics-experiments.md#remaining-unknowns)
- **To resolve.** Use longer flat homogeneous runs or verified high-speed initial states, then sweep fixed loop pose/lateral offset and homogeneous turning speed by surface.
- **Native impact.** Publish bounded peaks and exact input trajectories. Keep original traction and contact calculations.
- **Conservative representation.** Safe to retain the measured trajectories and report censored outcomes.
- **Milestone effect.** Blocks quantified handling envelope and terminal-speed claims.

#### PH-04 SI calibration of mass, torque, brake, grip and resistance

Original constants identify ratios and products, leaving physical parameter identification underdetermined.

- **Evidence and investigation.** Decoded car data and machine-tested scales establish integer update laws and observable speed/position units. [physics-units.md](physics-units.md#remaining-unknowns), [canonical-types.md](canonical-types.md#remaining-unknowns)
- **To resolve.** Find original authoring evidence or independent measurements of force, inertia and tire radius. Quantify uncertainty in a fitted model.
- **Native impact.** A dimensioned enhanced model needs separately chosen parameters.
- **Conservative representation.** Safe to keep raw classic integer coefficients.
- **Milestone effect.** Blocks a uniquely calibrated SI model.

#### PH-05 Higher-rate coupled suspension, penetration, contact timing and feasible production rate

More solves can repeat impulses, shift finish order and alter RNG draws even if free flight agrees.

- **Evidence and investigation.** Isolated shock, steering, quantization, flight and slab controls bracket some errors. Full-car coupled response, hardware cost and competitive equivalence are unvalidated. [enhanced-physics-feasibility.md](enhanced-physics-feasibility.md), [timestep-analysis.md](timestep-analysis.md)
- **To resolve.** Collect per-wheel ramp, loop, landing, simultaneous contact and long-rest trajectories. Compare events and CPU across candidate rates and builds, then decide acceptable feel and scoring rules.
- **Native impact.** Keep enhanced solver opt-in and version its arithmetic, input cadence, replay and scoring.
- **Conservative representation.** Safe to retain canonical tick and contact decisions while testing fractional travel.
- **Milestone effect.** Blocks free-running enhanced suspension and enhanced default selection.

### Determinism

#### DE-01 Minimal checkpoint state, nonzero multi-seek restore and full live-session closure

A snapshot can match vehicle motion while losing RNG, stage, score, modal controls or presentation continuity.

- **Evidence and investigation.** Omission trials isolate live RNG, gate angle and elapsed history. Original pause/rewind and paired playback establish limited controls. Compaction, pending analog input, dynamic settings and fresh-process nonzero seeking remain. [state-ownership.md](state-ownership.md#continuation-candidate), [determinism.md](determinism.md#fresh-process-continuation), [replay-model.md](replay-model.md#remaining-unknowns), [validation-coverage.md](validation-coverage.md#remaining-unknowns)
- **To resolve.** Compare uninterrupted and independently reinitialized runs at multiple nonzero checkpoints across a crash, staging, compaction, pause and terminal callbacks. Perturb controller, cache and indirect reads independently.
- **Native impact.** Persist a conservative upper-bound state and rebuild bindings with verified invalidation. Do not equate forward continuation with whole-session restoration.
- **Conservative representation.** Safe to preserve full raw legacy checkpoint plus explicit live state, tape and ring.
- **Milestone effect.** Blocks minimal-state deletion and arbitrary full-session restore claims.

#### DE-02 Real long-10-Hz DOS overwrite effects and follow-on seeks

Slot 20 can overwrite arena resources and later slots reach other allocations.

- **Evidence and investigation.** Source and synthetic slot-20 probes show the extent. Native allocation addresses were read before stepping and the bounded extension passed a long replay. The actual original overwrite consequences are unobserved. [replay-model.md](replay-model.md#remaining-unknowns), [timestep-analysis.md](timestep-analysis.md#remaining-unknowns), [determinism.md](determinism.md#cross-object-reads-and-port-parity)
- **To resolve.** Watch original allocations and writes beyond frame 6000, including seeks/compaction and different drivers.
- **Native impact.** An explicit extended ring protects playback without speculating about corrupted guest state.
- **Conservative representation.** Safe to preserve the tape and size owned storage. Replaying a raw write into host objects is unsafe.
- **Milestone effect.** Blocks exact long 10 Hz original-session equivalence.

#### DE-03 Entry RNG for a historical replay with unknown prehistory

The replay omits the six live Kevin bytes and preceding UI work can consume that stream.

- **Evidence and investigation.** Initialization and consumers were inspected. Sealed captures can preserve a particular race entry. Fixed-seed harness runs test a different, explicit boundary. [replay-model.md](replay-model.md#remaining-unknowns), [simulation-boundary.md](simulation-boundary.md#random-generators)
- **To resolve.** Capture six bytes at race entry or reconstruct the complete earlier RNG-consuming sequence for the session.
- **Native impact.** Use a versioned default or external entry seed with provenance.
- **Conservative representation.** Safe to keep the raw tape and record seed separately.
- **Milestone effect.** Blocks reproducing an unspecified historical session from the file alone.

#### DE-04 Original physical clocks, live transition ordering and device-sampling behavior

A fixed tape avoids physical PIT/IRQ cadence, sampled controls and the live starting adjustment.

- **Evidence and investigation.** Source pins callback order and timer divider. DOSBox-X measures bounded deadlines and 20 Hz in legacy runs. Analog conversion is machine-tested. Manual-clock replay matrices and legacy live/IRQ probes leave inherited PIT state, INT 8 chaining, IVT lifecycle/counts, physical joystick and overlapping producers open. [determinism.md](determinism.md#remaining-unknowns), [audio-and-input.md](audio-and-input.md#remaining-unknowns), [physics-experiments.md](physics-experiments.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Capture original live starts on generated courses with real PIT/divider and keyboard/mouse/joystick traces, including slow machines, input-mode changes and inactive-to-active controls. Compare latched bytes and first commits.
- **Native impact.** Use a logical clock and finalized input contract. Treat live setup as its own test milestone.
- **Conservative representation.** Safe to keep recorded inputs and explicit mode/start policy.
- **Milestone effect.** Blocks historical real-time and physical device fidelity, and general replay-to-live equivalence.

#### DE-05 Audio request interleaving and real-device scheduling independence beyond the tested cases

Response timing differs even on state-exact tapes. Real host tune and callback order can change audio/UI observations.

- **Evidence and investigation.** Null, dummy, disabled and scoped device runs separate gameplay from sound. Target elapsed words, raw request groups and driver sequences still differ. Later captures isolate snd_tick_clock on two tapes. Finite tests leave real display refresh and load open. [validation-coverage.md](validation-coverage.md#remaining-unknowns), [audio-and-input.md](audio-and-input.md#input), [determinism.md](determinism.md#remaining-unknowns), [REPORT.md](../../build/workers/nr-divergence/REPORT.md)
- **To resolve.** Capture original callback and foreground timeline from entry, including voice states and completion. Pair controlled tapes with real refresh, device/buffer stress and UI boundary runs.
- **Native impact.** Separate audio, display, raw schedule and gameplay verdicts. Include callbacks and RNG effects if migrating the original UI controller.
- **Conservative representation.** Safe to keep ordered raw events and run active driver logic into a null sink.
- **Milestone effect.** Blocks full sound parity and broad live async isolation signoff.

#### DE-06 Broader independent evidence and comparison budget

More repetitions of the same inputs do not establish coverage of unexplored states.

- **Evidence and investigation.** Curated controls, stock and community tapes, scoped UI and original routine cases cover a finite subset. Timeouts and repeat evidence are recorded separately. [validation-coverage.md](validation-coverage.md#representative-corpus), [physics-experiments.md](physics-experiments.md#original-comparisons)
- **To resolve.** Collect and seal richer long/live and route-directed workloads. Allocate independent capture time and measure unique coverage with matching receipts.
- **Native impact.** Report denominators, observation streams, known differences and fixture identities.
- **Conservative representation.** Safe to transfer case definitions and hash-identified local inputs.
- **Milestone effect.** Blocks an exhaustive claim. No particular step count is required for an initial classic kernel.

### Portability

#### PO-01 Reachable native width, alias, local declaration, pointer, lifetime and initialization hazards

A source expression or cross-TU declaration can change original word arithmetic, signed extension or accessed extent under x64.

- **Evidence and investigation.** Compiler warnings, 32/64-bit probes, arithmetic experiments and absolute DS references classify selected sites. Register-dependent interior aliases and reset paths remain incomplete. [portability.md](portability.md#remaining-unknowns), [residual-steering.md](residual-steering.md#remaining-unknowns), [state-ownership.md](state-ownership.md#aliases-sharing-and-storage)
- **To resolve.** Audit actual caller/callee instructions and accessed spans. Add perturbation and alternate compiler cases, stressing pointer escapes and unreviewed init/reset lifetimes.
- **Native impact.** Extract typed semantic operations per subsystem using fixed-width math and exact buffer ownership.
- **Conservative representation.** Safe to retain bounded byte spans and verified overlaps. Native type punning or incompatible calls are unsafe.
- **Milestone effect.** Blocks affected reuse and parallel ownership or 64-bit signoff until the relevant contracts are proven.

#### PO-02 Resource cursor validity and full audio event bound/relocation meaning

A host pointer representation caused an intro ASan read past guest memory. An earlier UBSan stop has an unclear alignment/null/span predicate.

- **Evidence and investigation.** Machine tests prove non-normalized FAR offset doubling in the window. Native first-fault/smoke runs reproduce the bounds issue and identify typed loads. [portability.md](portability.md#remaining-unknowns), [portability.md](portability.md#portable-arithmetic-and-bytes)
- **To resolve.** Validate authentic resource extents and event spans independently, check both first faults with explicit byte readers and guarded typed cursor cases.
- **Native impact.** Keep the numeric original FAR operation in the oracle, and give decoded event walks resource-owned bounds.
- **Conservative representation.** Safe to retain immutable raw bytes. Unchecked casts and speculative cursor scanning are unsafe.
- **Milestone effect.** Blocks sanitizer-clean intro/audio and unconditional reuse of the historical event walk.

#### PO-03 Full memory, race-detector and alternate build/profile coverage

Silent dummy runs and lexical export cannot prove device/shutdown thread safety or cross-profile equivalence.

- **Evidence and investigation.** Standard i686 recompile receipts, native x64 layout checks, sanitizer smoke builds and some ASan/UBSan observations are available. Toolchain instrumentation gaps remain. [portability.md](portability.md#remaining-unknowns), [native-source-handoff.md](native-source-handoff.md#remaining-unknowns)
- **To resolve.** Fix first observed faults, recheck with sanitizer-capable GCC/Clang or MSVC and a supported race detector. Record preprocessor flags and SDK for each new profile, and stress devices and teardown.
- **Native impact.** Use single-owner state, immutable PCM exchange and tested SDK/compiler profiles.
- **Conservative representation.** Safe to retain exact build inputs and conservative synchronization.
- **Milestone effect.** Blocks global sanitizer/race-free and alternate-profile equivalence claims.

#### PO-04 Dirty-region publication storage dependency

A relocation of host objects changed pixels or publication despite equal simulation states.

- **Evidence and investigation.** Perturbation and repeats isolate dirty rectangles. Full redraw matched on the measured run. Rectclip append instrumentation excluded one candidate at tick 996. [portability.md](portability.md#controlled-storage-layout-experiment), [portability.md](portability.md#remaining-unknowns)
- **To resolve.** Trace dirty lists, cache and sprite state around tick 996 and narrow the placement perturbation.
- **Native impact.** Use full independent redraw and maintain faithful indexed reference comparisons.
- **Conservative representation.** Safe to use measured full redraw on the scoped path.
- **Milestone effect.** Blocks storage-order independence of the faithful dirty path.

### Asset interpretation

#### AS-01 VLE producer grammar, additive edge cases and padding conventions

Existing blobs decode, but symmetric recompression could silently change a producer-specific suffix or invalid-table interpretation.

- **Evidence and investigation.** Original decoding matched tested passes. A local unused suffix has set bits and an additive synthetic case traps in the original. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Obtain an independent compressor or producer examples and add adversarial additive-table tests.
- **Native impact.** Known import and uncompressed editing can proceed.
- **Conservative representation.** Safe to retain original compressed data and bounded decoded records.
- **Milestone effect.** Blocks verified legacy compressed export.

#### AS-02 Shape2D attribute residue, missing fallback families and palette variant behavior

Round-trip and variant drawing depend on bytes that may be left unchanged or interpreted only by a fallback.

- **Evidence and investigation.** Original and native checks cover raster outputs, signed hotspots, PES attribute non-writes, PVS modes and synthetic !MGA state. VSH/XVS/ESH lack real samples. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Obtain authentic variants, exercise original loader/draw dispatch and perturb attributes and palette state.
- **Native impact.** Use established bitmap and palette behavior for known files.
- **Conservative representation.** Safe to retain all attributes, tails and palette inputs.
- **Milestone effect.** Blocks universal fallback and authored-variant claims.

#### AS-03 Unclassified mesh/shape fields, descriptor byte 9 and SPRITE extent details

Rare cull metadata, reserved header bytes or sprite state might affect an exact renderer or editor.

- **Evidence and investigation.** Corpus mesh extents/flags were audited. Poisoned runtime SHAPE3D byte 9 survived makeobjdef. Full sprite copies establish extents while roles remain open. [canonical-types.md](canonical-types.md#remaining-unknowns), [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Probe variant primitive and window paths with access hooks and independent assets.
- **Native impact.** Known assets can render. Track runtime layout separately from serialized mesh layouts.
- **Conservative representation.** Safe to carry raw masks, attributes, tails and extra words.
- **Milestone effect.** Blocks complete semantic interpretation and editing of unclassified variants.

#### AS-04 Unused or partially typed SIMD data and opponent path semantics

New vehicle or AI asset authoring needs meanings that stock decode alone cannot establish.

- **Evidence and investigation.** Complete tuning copies and variant extents are established. SIMD bytes 1, A3, A6..B3 and residual BE..C7 remain partly opaque, with BE..BF proven water grip. Opponent path span is known and audited route weighting uses sped. [canonical-types.md](canonical-types.md#remaining-unknowns), [asset-formats.md](asset-formats.md#remaining-unknowns), [track-model.md](track-model.md#route-data-across-storage-extents)
- **To resolve.** Trace remaining SIMD fields and path consumers with controlled asset perturbations or independent producers.
- **Native impact.** Load known parameters and keep opaque data available for future tooling.
- **Conservative representation.** Safe to preserve every original byte, with six typed grip slots.
- **Milestone effect.** Blocks full custom vehicle and opponent authoring semantics.

#### AS-05 Replay bits 6–7 and alternate replay extent

Unsupported community files and unexercised bits can cause false input interpretation.

- **Evidence and investigation.** Stock samples use low six bits. Fifteen local community files failed 1.1 extent checks, suggesting a 24-byte prefix instead of 26. [asset-formats.md](asset-formats.md#remaining-unknowns), [validation-coverage.md](validation-coverage.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Identify an independent version-specific loader, verify field offsets and test high-bit fixtures on the original.
- **Native impact.** Version readers and preserve opaque input bits through import and save.
- **Conservative representation.** Safe to store raw files and reject unknown versions for executable playback.
- **Milestone effect.** Blocks validated playback of the alternate extent.

#### AS-06 Font, editor and dialog text encoding, HIG byte 0x10 and string tails

Guessing Unicode mappings or normalizing untouched record suffixes loses round-trip fidelity.

- **Evidence and investigation.** Glyph indexes, score writer and histogram were reviewed. Untouched score string tails can retain partially initialized local data. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md), [validation-coverage.md](validation-coverage.md#difference-classification)
- **To resolve.** Find contemporaneous producer text or trace use of byte 0x10. Verify glyph and codepage mapping separately from advance widths.
- **Native impact.** Use reversible raw text plus explicit display mapping, preserve unedited bytes and compare defined score fields in semantic tests.
- **Conservative representation.** Safe to preserve complete records.
- **Milestone effect.** Blocks broad text/score editing fidelity for unknown values.

#### AS-07 Driver-specific VCE tails, length conventions, patch/timbre semantics and alternate banks

Directory sizes and VCE length words do not always agree. Unknown bytes matter for new bank content.

- **Evidence and investigation.** Physical extents, song events, bounded MT15 patch envelope and named resource offsets were checked. DSF/DVC/SLB samples were absent. [asset-formats.md](asset-formats.md#remaining-unknowns), [audio-and-input.md](audio-and-input.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Acquire authentic banks and trace device/driver reads for timbre and suffix bytes.
- **Native impact.** Known bank loading can use physical bounds. General patch and VCE authoring waits.
- **Conservative representation.** Safe to retain advisory sizes and opaque tails verbatim.
- **Milestone effect.** Blocks alternate bank interchange and complete audio authoring.

#### AS-08 CKM, TD and auxiliary formats with no tied reader

An invented schema would risk discarding unknown local inputs.

- **Evidence and investigation.** Recursive inventory found no CKM or TD sample and no tied gameplay reader. Setup and distribution have independent entry points. [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Obtain independently identified files and their consumers.
- **Native impact.** Inventory as opaque local assets.
- **Conservative representation.** Safe to preserve raw files.
- **Milestone effect.** Blocks only schema-dependent tools for these formats.

#### AS-09 PC15 sample resolution, AD15 sample path, MT15/TD15 backends, unused driver entries and runtime ABI details

Unknown descriptor resolution or timing changes optional sound, including PC crash sample output.

- **Evidence and investigation.** Synthetic PC15 original probe starts from a resolved descriptor. PCENG1/CRA2 has literal cras. AD15's nonzero-kind branch is known. MT15 patch sends and static driver vectors are mapped; dormant wrappers and slots lack demonstrated callers. [audio-and-input.md](audio-and-input.md#remaining-unknowns), [unresolved.md](../unresolved.md), [porting/audio-drivers.md](../porting/audio-drivers.md)
- **To resolve.** Capture the original PC15 crash descriptor chain, exercise AD15 nonzero-kind fixtures, and trace backend hardware calls, driver selection, cleanup and completion/unused slots.
- **Native impact.** Keep optional backends separate from sample-clock-independent gameplay.
- **Conservative representation.** Safe to preserve raw records and leave unsupported playback as explicit capability status.
- **Milestone effect.** Blocks full device and driver fidelity, including the unresolved sample path.

### Rendering

#### RE-01 Ordering graph across coplanar faces, intersecting volumes and extended tile visibility

Simple depth tests can reverse the legacy winner at a seam, road, pipe or overlay.

- **Evidence and investigation.** Static scene and stock coplanar witnesses show exact placement and precedence cases. The original 23-tile walk and lateral extension are known. [rendering-semantics.md](rendering-semantics.md#stock-counterexamples-to-depth-only-drawing), [scene-construction.md](scene-construction.md#remaining-unknowns)
- **To resolve.** Capture scene IDs and primitive winners around seams, tunnels, loops and long-distance overlaps over camera sweeps.
- **Native impact.** Use explicit layers, authored order and ordered compatibility composition.
- **Conservative representation.** Safe to retain authored sequence and original view reference.
- **Milestone effect.** Blocks unrestricted single-depth visual parity.

#### RE-02 Direction masks and continuation group semantics across all views

Independent cameras may reach regions where geometric backface culling changes original intent.

- **Evidence and investigation.** Source and machine tests pin decisions. Stock audit classifies face geometry without explaining all masks. [rendering-semantics.md](rendering-semantics.md#remaining-unknowns), [canonical-types.md](canonical-types.md#remaining-unknowns)
- **To resolve.** Sweep original view directions and compare mask decisions and visible groups with geometric candidates.
- **Native impact.** Carry raw masks and group structure.
- **Conservative representation.** Safe to use original masks for the classic view.
- **Milestone effect.** Blocks deleting directional rules globally.

#### RE-03 Warped, touching, collapsed and clipped polygon coverage, and a native tyre volume

Tessellation and near-plane changes can erase original pixels or reorder coincident wheel faces.

- **Evidence and investigation.** Integer raster and six-anchor wheel probes cover specific cases. Modern tessellation approximates some unusual shapes. [rendering-semantics.md](rendering-semantics.md#remaining-unknowns), [scene-construction.md](scene-construction.md#remaining-unknowns)
- **To resolve.** Compare projected contours, masks and seam winners per face and tyre at near/side clipping and extreme poses.
- **Native impact.** Retain projected wheel primitive and compatibility contours while validating replacements.
- **Conservative representation.** Safe to keep original anchor expansion and indexed fallback.
- **Milestone effect.** Blocks GPU pixel-equivalence and an exact replacement for the tyre primitive.

#### RE-04 Tentative sprite/pixel labels, indirect entries and less common render/menu transitions

Replacing a primitive without complete caller and write spans can change clipping or UI composition.

- **Evidence and investigation.** Known byte writes and raster tests cover common paths. Several entry extents and roles remain tentative. [native-source-handoff.md](native-source-handoff.md#remaining-unknowns), [unresolved.md](../unresolved.md), [porting/asm-migration.md](../porting/asm-migration.md)
- **To resolve.** Trace actual indirect entries, compositor layers and pixel writes for the suspect routines and modal transitions.
- **Native impact.** Retain reference implementation and compare per-layer coverage masks.
- **Conservative representation.** Safe to keep verified entry spans and full reference rendering.
- **Milestone effect.** Blocks removal of affected entry points under indexed parity.

### Cameras

#### CA-01 Classic camera placement across extreme terrain and view singularities

Cockpit, chase and external cameras can choose a different eye or orientation at jumps, banks and inverted/vertical poses.

- **Evidence and investigation.** Flat and elevated planes and one roll inversion were probed, with known polar-origin behavior. General footprints were not swept. [cameras-and-interpolation.md](cameras-and-interpolation.md#remaining-unknowns), [determinism.md](determinism.md#cross-object-reads-and-port-parity)
- **To resolve.** Compare original camera inputs, runtime plane and final eye/matrix on ramps, high banks, loop inversions and F3 near vertical.
- **Native impact.** Carry exact endpoint poses and use a read-only query interface.
- **Conservative representation.** Safe to keep raw endpoints and explicit cut epochs.
- **Milestone effect.** Blocks arbitrary-terrain classic camera equivalence.

#### CA-02 Camera scratch and listener impact under arbitrary publication schedules

Shared plane scratch and audio listener state can affect observables even where the next normal physics step overwrites scratch.

- **Evidence and investigation.** Source ordering and a bounded presentation matrix establish separation for normal forward gameplay cases. [cameras-and-interpolation.md](cameras-and-interpolation.md#remaining-unknowns), [determinism.md](determinism.md#cross-object-reads-and-port-parity)
- **To resolve.** Vary render cadence and camera changes on paired crash, seek and uncommon view scripts. Compare scratch uses, committed simulation and audio separately.
- **Native impact.** Keep private camera query workspace and an explicit listener policy.
- **Conservative representation.** Safe to keep independent query outputs and the legacy tick history.
- **Milestone effect.** Blocks a general all-schedules camera/audio equivalence claim.

#### CA-03 Rolling phase for a textured enhanced tyre

Stock geometry provides steering, suspension and anchors without a measured rolling-phase contract.

- **Evidence and investigation.** Wheel publication and geometry were inspected. Travel/contact-derived phase has not been validated. [cameras-and-interpolation.md](cameras-and-interpolation.md#remaining-unknowns), [scene-construction.md](scene-construction.md#remaining-unknowns)
- **To resolve.** Derive and test rolling distance and resets over travel, wheel slip, jumps and landings.
- **Native impact.** Treat spin as a cosmetic enhanced state.
- **Conservative representation.** Safe to keep the stock primitive or optional cosmetic phase.
- **Milestone effect.** Blocks only a calibrated textured tyre animation.

### Content creation

#### CO-01 TRK terrain trailer use and malformed or extended editor/renderer semantics

A new editor needs a defined feature boundary and safe import/export behavior.

- **Evidence and investigation.** All local terrain trailers are zero. The editor saves the byte. Plane and footprint checks identify invalid codes/children. Terrain 19 admits a narrow original case via adjacency. [track-model.md](track-model.md#remaining-unknowns), [asset-formats.md](asset-formats.md#remaining-unknowns), [unresolved.md](../unresolved.md)
- **To resolve.** Mutate the trailer through original load, edit, save and replay. Probe bounded invalid inputs only where compatibility is needed, and specify a versioned extended format.
- **Native impact.** Preserve unchanged legacy bytes and reject unsupported extensions at legacy export.
- **Conservative representation.** Safe to retain raw maps and use a checked typed grid.
- **Milestone effect.** Blocks exact malformed map behavior and a legacy authoring contract for unclassified values.

#### CO-02 Full TRKOBJINFO union discriminator, TRACKOBJECT+0x0D and independent route compiler products across user maps

New tracks need explicit reverse paths, guide signs and correctly placed checkpoints and gates.

- **Evidence and investigation.** Path selectors and many actual spans are known. Scene placement fixtures and local exact route compiles provide corpus evidence, leaving unusual reverse links and unobserved sign crossings open. [canonical-types.md](canonical-types.md#remaining-unknowns), [scene-construction.md](scene-construction.md#remaining-unknowns), [track-model.md](track-model.md#descriptor-spaces-and-aliases)
- **To resolve.** Enumerate relocated union entries and trace reversed paths, then compare end-to-end route compiler products across varied user tracks and replay maps.
- **Native impact.** Use verified catalog predicates and immutable compiled products during the migration.
- **Conservative representation.** Safe to retain raw unions and known contextual decoding.
- **Milestone effect.** Blocks unclassified variant authoring and broad replacement compiler signoff.

### Historical-only

#### HI-01 Original compiler/assembler attribution, audio debug rationale and source/build procedure

It determines provenance for the historical tree.

- **Evidence and investigation.** Matching compiler recipes and ordinary LINK/EXEPACK reproduce the image and relocations. They leave MSC 5.00/5.10 attribution, original TU/header/file boundaries, library order and original flags open. Evidence for hand-written ASM and the audio debug build rationale is absent. [reconstruction.md](../reconstruction.md), [unresolved.md](../unresolved.md), [README.md](../../README.md), [toolchain-hypotheses.json](../../evidence/toolchain-hypotheses.json)
- **To resolve.** Find original makefiles, object/library artifacts, independent debug records or author testimony.
- **Native impact.** No practical native consequence. The pinned reproduction remains usable.
- **Conservative representation.** Safe to retain current provenance qualifiers and immutable evidence.
- **Milestone effect.** None.

#### HI-02 Scope of original main-file definitions, merged declaration ordering and original control-flow provenance

These constrain historical source editing and attribution.

- **Evidence and investigation.** Object and LINK trials isolate COMDEF order, code-width changes and compiler budget behavior. Five individual shared-view substitutions have staged proofs reported as of 2026-12-15 / 7499d7d. Current census and historical goto estimate have different provenance. [reconstruction.md](../reconstruction.md), [source-quality.md](source-quality.md#shared-record-diagnostics), [residual-steering.md](residual-steering.md#remaining-unknowns)
- **To resolve.** Find independent source evidence to settle authorship or use staged acceptance on stable inputs if publishing cleanup.
- **Native impact.** No practical native consequence once per-consumer widths/spans are encoded.
- **Conservative representation.** Safe to keep the accepted source and canonical semantic records.
- **Milestone effect.** None for the native engine.

#### HI-03 Complete FM Towns naming crosswalk and earlier rejected-name receipts

A name match is useful for provenance and comparisons, with no change to executed semantics.

- **Evidence and investigation.** Export tables, fixed operands and tracked renames establish a subset. Surviving artifacts do not reconstruct every old pair or failed trial. [canonical-types.md](canonical-types.md#remaining-unknowns), [reconstruction.md](../reconstruction.md), [original-names.json](data/original-names.json)
- **To resolve.** Recover missing receipts or compare additional independent operand correspondences.
- **Native impact.** Use grounded alias mappings and maintain identifiers with unknown provenance.
- **Conservative representation.** Safe to leave unresolved mappings unapplied.
- **Milestone effect.** None.

#### HI-04 INT 60h–62h provider/reachability, dormant service and mixed CRT/no-op entries without demonstrated behavior

A future historical attribution or removal could require indirect call evidence.

- **Evidence and investigation.** Static source, accepted OMF entries and available caller/vector indexes were checked. No indexed normal caller or provider for the three interrupts was found. [unresolved.md](../unresolved.md), [reconstruction.md](../reconstruction.md), [native-source-handoff.md](native-source-handoff.md#remaining-unknowns), [audio-and-input.md](audio-and-input.md#remaining-unknowns)
- **To resolve.** Identify saved vectors, interior entry or callback execution in an original run or independent artifacts.
- **Native impact.** No demonstrated practical native consequence. Keep entries in the oracle and reopen if a live effect is found.
- **Conservative representation.** Safe to retain original code and optional raw resource data.
- **Milestone effect.** None for known gameplay. Removal from the reference would require proof.

#### HI-05 Historical retrace, VGA/palette traffic and BIOS mouse/vector lifecycle on real DOS

It matters for hardware archaeology where semantic frame and input fixtures already exist.

- **Evidence and investigation.** PortForge sampled FrameStart and confirmed pause freezes guest frame progress while timer/audio/video publications continue. It did not sample VerticalRetraceStart or full before/live/after vectors. Software mouse conversion is separately checked. [unresolved.md](../unresolved.md), [porting/CAPTURE.md](../porting/CAPTURE.md), [porting/platform-boundary.md](../porting/platform-boundary.md), [audio-and-input.md](audio-and-input.md)
- **To resolve.** Capture retrace events, per-frame ports and BIOS INT 15h C201h and IVT states under a defined DOS setup.
- **Native impact.** No practical consequence for snapshot presentation or normalized input. Hardware-authentic device timing remains a separate claim.
- **Conservative representation.** Safe to preserve emulator receipts and logical event contracts.
- **Milestone effect.** None for stunts_definitive.

## Resolved during native-ready-v1

Each resolution is limited to the evidence stated. A resolved cause may still need integration or wider tests.

- **NR-01 Jaguar wall-retry divergence at frame 899.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The four shock inputs inherit specific engine/handling scratch on the measured airborne player path. Signed low-word tripling is required before the shock shift. Both replay epochs matched in the isolated repaired build. Other producers and ZCT053's zero-speed angle remain SC-01. [validation-coverage.md](validation-coverage.md#difference-classification), [REPORT.md](../../build/workers/nr-divergence/REPORT.md), [test_native_ready_divergence_gameplay.py](../../tests/test_native_ready_divergence_gameplay.py)

- **NR-02 Route finish divergence at frame 1231.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The measured first missing-edge visit reads the prior marker byte and a wrapped word at FFFE, reaching node 0 in the AD15 layout. Both replay epochs matched with explicit compatibility inputs, including finish at 2605. See SC-02 for the remaining layouts. [track-model.md](track-model.md#route-data-across-storage-extents), [REPORT.md](../../build/workers/nr-divergence/REPORT.md), [test_native_ready_divergence_gameplay.py](../../tests/test_native_ready_divergence_gameplay.py)

- **NR-03 Opponent high-bit speed-limit cause.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. Original thresholds are unsigned 16-bit values after wrap. The initial arithmetic discrepancy is isolated by original-machine vectors and an eight-input prefix. Record source integration and corpus rerun separately from the established cause. [validation-coverage.md](validation-coverage.md#difference-classification), [test_native_ready_coverage_opponent.py](../../tests/test_native_ready_coverage_opponent.py), [HANDOFF-NOTES.md](../../build/workers/nr-coverage/HANDOFF-NOTES.md)

- **NR-04 Track plane pairing in build_obj/getpinfo.** VERIFIED_MACHINE. Editor and world-Z rows are reversed relative to each other. The asymmetric machine fixture identifies the same physical cell and gave asphalt at height 452. [unresolved.md](../unresolved.md), [track-model.md](track-model.md#file-and-coordinate-spaces), [HANDOFF-NOTES.md](../../build/workers/nr-track/HANDOFF-NOTES.md)

- **NR-05 State layout doubts settled for known fields.** VERIFIED_SOURCE and VERIFIED_MACHINE. The six named records have canonical native views with operational variants. GAMESTATE 0x3BE..0x3ED holds 24 signed vertical debris step words. GAMEINFO +0x16 is the rate byte and +0x17 is padding. Shared historical header publication and residual fields remain separate issues. [canonical-types.md](canonical-types.md), [state-ownership.md](state-ownership.md), [replay-model.md](replay-model.md#file-encoding), [HANDOFF-NOTES.md](../../build/workers/nr-state/HANDOFF-NOTES.md)

- **NR-06 10 Hz steering, water grip, polar origin and normal camera scratch.** VERIFIED_MACHINE and VERIFIED_SOURCE with bounded native checks. Explicit final steering row [0,+1,-1,0], signed water slot at SIMD+0xBE, and caller AX residue for the zero vector replace accidental adjacency or generic zero handling. Normal car updates overwrite relevant camera scratch before use. Broader camera/audio schedules remain CA-02. [determinism.md](determinism.md#cross-object-reads-and-port-parity), [physics-model.md](physics-model.md#characteristic-behaviours)

- **NR-07 Stock opponent spill and observed last-row geometry mechanics.** VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL. The stock route table reconstructs the decoded suffix and in-place packed overlap, followed by observed fill. The row-29 auxiliary query uses the CHHT resource offset as a Z origin. Other histories and the driving consequences remain SC-03 and SC-04. [determinism.md](determinism.md#cross-object-reads-and-port-parity), [collision-model.md](collision-model.md#remaining-unknowns)

- **NR-08 Native 10 Hz checkpoint span and silent-driver startup.** VERIFIED_SOURCE and native replay checks. The bounded port adds a second 20-slot bank at 10 Hz and steps across slot 20, as of 2026-12-15 / c2f18cb. The inactive driver loads AD resource names and reaches gameplay without aliases. Neither observation establishes original overwrite outcomes or audio event timing. [determinism.md](determinism.md#cross-object-reads-and-port-parity), [replay-model.md](replay-model.md#initialization-and-the-checkpoint-ring)

- **NR-09 RLE boundaries, Shape2D dispatch and known palette/font behavior.** VERIFIED_MACHINE with native codec checks. The original reads a four-byte RLE encoded count, terminates on consumed input and expands sequence repeat 0 and 1 to 256 and 257. PVS mode 3 and the 4–15 early return are verified. Known signed hotspots, PES attribute non-writes, !MGA synthetic mapping and separate fixed-font stride/advance are established. [asset-formats.md](asset-formats.md), [determinism.md](determinism.md#cross-object-reads-and-port-parity), [HANDOFF-NOTES.md](../../build/workers/nr-assets/HANDOFF-NOTES.md)

- **NR-10 Timer callback divider interpretation.** VERIFIED_SOURCE. Eligible raw callbacks have their own scan/counter. The divide-by-five path applies to elapsed ticks and BIOS chaining. Physical pacing and session audio interleaving remain DE-04 and DE-05. [audio-and-input.md](audio-and-input.md#sequencer-instruments-and-completion), [porting/platform-boundary.md](../porting/platform-boundary.md), [timerint.ASM](../../lib/timerint.ASM)

- **NR-11 Audio FAR offset arithmetic and relocated sound observer include.** VERIFIED_MACHINE and VERIFIED_SOURCE. The original load reads the bytes of cur itself and doubles its offset modulo 65536, preserving its segment. Full event extents remain PO-02. The port sound observer include uses stable header lookup as of 2026-12-15 / c2f18cb with complete object equality on the affected units. [portability.md](portability.md#portable-arithmetic-and-bytes), [native-source-handoff.md](native-source-handoff.md#reproduce-the-handoff), [determinism.md](determinism.md#cross-object-reads-and-port-parity)

- **NR-12 Track visual table aliases.** VERIFIED_SOURCE and VERIFIED_MACHINE. Used composite IDs 215 and 222–225 are explicit scene2 references. Terrain 19 uses padding/string bytes in the original checker and scene3[0] in drawing, with probes identifying the accepted corner case. Malformed map policy remains CO-01. [track-model.md](track-model.md#descriptor-spaces-and-aliases), [HANDOFF-NOTES.md](../../build/workers/nr-track/HANDOFF-NOTES.md)

- **NR-13 Original-compiler cleanup for tested sites.** VERIFIED_SOURCE. Nine unused labels, thirteen register qualifiers in the audio unit and selected proven-neutral changes have published exact-object receipts as of 2026-12-15 / 7499d7d. Isolated shared-header and rename trials have individual scope. Original source authorship remains HI-01 through HI-03. [source-quality.md](source-quality.md#published-changes), [residual-steering.md](residual-steering.md)

- **NR-14 Default replay engine division and scoped transport fixes.** VERIFIED_DIFFERENTIAL. The DEFAULT frame-252 disagreement was corrected by explicit unsigned division. Other earlier mismatches were fixed in input, inactive-update and save/character marker paths. Keep these cases as regressions across any rewrite. [validation-coverage.md](validation-coverage.md#difference-classification), [porting/step-divergences.md](../porting/step-divergences.md)

## Native recommendation

Prioritize the remaining first divergences that can change trajectory or race results. Keep full reference records and narrow, named compatibility profiles for historical storage effects. Advance renderer and editor work against independent scene and format fixtures while the remaining physics and session cases are investigated. [Definitive architecture](definitive-architecture.md), [Developer handoff](DEFINITIVE_HANDOFF.md).
