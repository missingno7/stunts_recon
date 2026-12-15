
"""Reviewed subsystem recommendations. These judgments are intentionally maintainer-owned."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Policy:
    classification: str
    sources: str
    purpose: str
    state_ownership: str
    assumptions: str
    destination: str
    required_transformations: str
    risks: str
    safe_removal: str
    justification: str
    runtime_evidence: str | None = None


POLICIES = {
    "vehicle-simulation": Policy(
        "REUSE_WITH_EXPLICIT_ARITHMETIC", "game/carsim.c port/vehicle.c",
        "Integrate player and opponent cars, collisions, wheel and engine responses.",
        "Sim owns GAMESTATE, CARSTATE, opponent scratch and replay-relevant mutations.",
        "Keep original 20 Hz behavior and treat 10 Hz as a separate proven domain. Preserve tick update order.",
        "Deterministic vehicle simulation and collision modules.",
        "Use fixed-width operations for carries, wraps, narrowing, signed comparisons and conversions; make per-car state explicit.",
        "C integer promotion, near adjacency and tick ordering can cause delayed replay drift.",
        "Retire the guest implementation after step and state comparisons cover initialization, ordinary driving, crashes, airborne states and both rate contracts.",
        "Locked carsim expressions require word products and unsigned speed comparisons, as implemented by adapt_gameplay_word_arithmetic.",
        "Simulation clock, replay, and rendering"),
    "race-and-replay": Policy(
        "EXTRACT_AND_RESTRUCTURE", "game/race.c",
        "Manage race, game-time callbacks, replay controls, replay I/O and dashboard coordination.",
        "Race session owns input timeline, replay cursors, modes, frame counters and scoring state.",
        "Original pause, catch-up, seek and replay rate ordering is observable separately from rendering.",
        "Race session and replay codec/controller.",
        "Extract tick ingress, deterministic command consumption, state transitions and persistence; expose presentation snapshots.",
        "Duplicate render publications and paused clocks may obscure a missing or duplicated simulation step.",
        "Retire guest loop after native-independent replay/clock traces agree through pause, resume, seek, catch-up and end-of-race.",
        "run_game/gameint/moveeverything interleave time, inputs and rendering; adapt_host_idle_waits and adapt_boundary_phases alter this integration.",
        "Simulation clock, replay, and rendering"),
    "track-scene-and-geometry": Policy(
        "EXTRACT_AND_RESTRUCTURE", "game/trkconst.c game/trkscene.c lib/planes.c lib/whlhelp.c lib/whlhelp2.c lib/whlhelp3.c lib/wheel.c",
        "Construct course geometry and camera lookups, find surfaces and build wheel geometry.",
        "Track data owns immutable element descriptors; simulation owns queries and contact results; presentation owns wheel geometry.",
        "Historical offset aliases and element-dependent camera overrides require explicit validation.",
        "Track model, collision surface queries and scene asset builder.",
        "Decode aliases into indices/ranges, isolate collision math from the render builder, and verify quantization, winding and the ellipse word intermediates.",
        "A lookup can be valid in DGROUP with no corresponding host pointer.",
        "Remove the guest builders once fixtures compare element/orientation cases, collision queries and camera overrides.",
        "The executable substitutes cameraDataOffset + seven VECTORs for the DOS near-offset field."),
    "scene-and-camera": Policy(
        "EXTRACT_AND_RESTRUCTURE", "game/render.c game/polygon.c",
        "Construct and project frames, select cameras, and sort/clip original polygon submissions.",
        "Camera and scene own pose and transforms; the faithful backend owns the polygon pool and dirty regions.",
        "Projection comparisons use signed word semantics and explicit capacity/head aliasing.",
        "Scene extraction and capture contracts, camera system and faithful reference backend.",
        "Split scene and camera calculation from submission, retain discrete camera transitions and fixed-point projection evidence.",
        "Raw render tables, clearance/cockpit composition and offscreen behavior can differ under widescreen.",
        "Retire the production bridge after independent scene parity covers clipping, transitions, materials and both view configurations.",
        "adapt_polygon_storage, adapt_render_stream and the render adapters mark real layout and observation boundaries.",
        "Simulation clock, replay, and rendering"),
    "frontend-editor": Policy(
        "EXTRACT_AND_RESTRUCTURE", "game/frontend.c game/trackedt.c game/uires.c lib/lineedit.c lib/mouse.c lib/mousehk.c",
        "Run menus, editor, protection/settings dialogs, score flow and DOS-style text entry.",
        "Frontend mode owns modal selection, editor buffers, pending keys and resource handles.",
        "Preserve file formats, mode transitions and input behavior where guest compatibility is required.",
        "Native UI/editor and compatibility session state machines.",
        "Separate editing operations and persistence from widgets; model pause/repeat and native path spans explicitly.",
        "Bypassing a dialog can change RNG consumption or the timing of held-key drains.",
        "Exercise editor load/edit/save, menu navigation and replay/results dialogs before dropping the legacy flow.",
        "Frontend and uires rewrites show host entry/selection policy, cursor publishing, retry ABI, bounded file lists and poll handshakes.",
        "Capture scope"),
    "game-audio-sequencer": Policy(
        "EXTRACT_AND_RESTRUCTURE",
        "game/audioeng.c lib/audiochk.c lib/audiofn.c lib/audioply.c lib/audiores.c port/classic_song_tracks.inc",
        "Load sound resources and advance chunk, voice and engine events.",
        "Sequencer owns logical chunk, sample, and voice state plus guest-tick callback order.",
        "Disk assets and live host function pointers need distinct representations.",
        "Audio resource decoder and tick-driven logical sequencer.",
        "Translate inline x86 word math and far vectors into typed operations and preserve callback ordering.",
        "An inactive driver path, missing PC-speaker sample or callback wrap can change sequencing.",
        "Retire the guest sequencer once logical events, callback order and AD15/PC15 driver traces agree for used assets and transitions.",
        "PORT_BUILD routes audio vectors to typed native entries and preserves two recovered inline arithmetic operations in C.",
        "Keyboard and audio callbacks"),
    "startup-policy": Policy(
        "REPLACE", "lib/startup.c port/startup.c port/config.c port/main.c",
        "Start the native process and set initial guest mode, RNG and resource state.",
        "Application owns configuration and host entropy; simulation owns its seeded state after initialization.",
        "Expose explicit reproducible seeding while retaining required guest initialization and RNG ordering.",
        "Native application bootstrap and deterministic simulation initialization.",
        "Replace calibration and VGA-based entropy with explicit settings and a seed interface; extract required initialization.",
        "Startup fixture and manual-word settings may shift the original random stream.",
        "Delete the guest startup glue after startup state and seed progression checks agree under the selected compatibility profile.",
        "Production uses config in place of historical calibration and OS entropy/test seams in place of retrace waits.",
        "Retrace polling"),
    "resource-and-format-code": Policy(
        "REUSE_WITH_CLEANUP", "lib/reslook.c lib/shp2file.c lib/shp2res.c lib/expandsz.c lib/unflipsz.c port/resource.c",
        "Find, decode or repack game archives, resource entries and sprite payloads.",
        "Resource store owns validated asset byte spans and decoded records.",
        "Disk fields keep original byte order and offsets; host input lengths must be explicit.",
        "Bounded native archive and resource parsers.",
        "Split on-disk layouts from decoded objects, remove unbounded walking and keep exact palette/pixel interpretation.",
        "Historical allocators or scanner wrap can hide unchecked spans and zero-length edges.",
        "Retire the old decoders only after supported asset corpus and malformed-input cases exercise the replacement.",
        "shp2res run-scanner adaptation supplies page_remaining - literal_cnt rather than DOS offset wrap.",
        "Capture scope"),
    "fixed-math-and-rng": Policy(
        "REUSE_WITH_EXPLICIT_ARITHMETIC", "lib/matrot.c lib/polarrad.c port/matrix.c port/polang.c port/sincos.c port/random.c port/projection.c",
        "Provide integer matrices, trig, vector rotation, projection and deterministic random state.",
        "Math owns constants; callers own mutable vectors/matrices; simulation owns RNG state.",
        "Preserve signed word boundaries, aliasing and input/output extent contracts.",
        "Fixed-point math and per-session deterministic PRNG.",
        "Retain exact table lookups and rounding; replace implementation-dependent shifts and casts with explicit operations.",
        "Changes to zero/overflow cases, seed width, ordering and aliased writes alter later frames.",
        "Retire the old providers after locked-machine comparisons include edge operands, state sequences and aliases.",
        "Original routine diff tests include fixed-width matrix memory effects and captured RNG spans."),
    "heap-sort": Policy(
        "REUSE_DIRECTLY", "lib/heapsort.c",
        "Sort descending word keys and perform identical swaps in the paired data array.",
        "Caller owns both arrays and the signed word count.",
        "Keep the original comparison/tie order where it affects visible behavior.",
        "Utility algorithm in the compatibility layer.",
        "Retain ordering and test ties before replacing with a generic utility.",
        "Equal elements can be rearranged by a different sort.",
        "Remove the retained routine after callers either prove order insensitivity or reproduce ties.",
        "This is an isolated algorithm candidate; its recorded evidence determines admissible operand cases."),
    "faithful-raster": Policy(
        "REFERENCE_ONLY", "lib/deffont.c lib/mcgawnd.c lib/rectout.c lib/sphhelp.c lib/sphhelp2.c lib/sprrect.c port/video.c port/sprite.c port/sprite_aux.c port/font.c",
        "Draw and publish the legacy indexed screen, glyphs, sprites, spans and clip windows.",
        "Faithful backend owns the indexed buffers, palette, display pages and clipping/raster state.",
        "Treat byte-exact raster behavior as the visual oracle for the original profile.",
        "Reference renderer and regression fixture pipeline.",
        "Carry text/sprite/layout semantics into native presentation while retaining faithful captures for comparison.",
        "Removing palette, clip or dirty regions early loses a visual oracle and can erase cursor/frame semantics.",
        "Retire any production software backend only after replacement semantics are exercised and the independent reference path remains available.",
        "Faithful providers contain target-bounded coverage plus VGA/display assumptions that a GPU renderer need not inherit."),
    "modern-renderer": Policy(
        "REUSE_WITH_CLEANUP", "port/render/*.c",
        "Assemble native world, camera, wheel, horizon and UI presentation from generated inputs.",
        "Presentation owns scene snapshots and render resources.",
        "Modern renderer consumes the current bridge and must keep faithful mode available in this repository.",
        "Native scene presentation and SDL_GPU renderer.",
        "Keep reusable scene/tessellation algorithms and replace bridge-only data plumbing with owned scene state.",
        "The current bridge can have undocumented guest timing and viewport dependencies.",
        "Remove bridge code after native scene construction supplies equivalent inputs and projections.",
        "The modern providers already separate camera, UI, sky, tile expansion and edge-chain tessellation."),
    "native-host-services": Policy(
        "REUSE_WITH_CLEANUP", "port/sdl_host.c port/input.c port/file.c port/memory.c port/platform.c port/cleanup.c port/timer.c port/tick_clock.c",
        "Provide host file, memory, input, window, teardown and scheduled callback services.",
        "Platform owns services and handles; session owns admitted inputs and tick state.",
        "DOS-compatible paths, error codes, callback order and observable key edges require scoped adapters.",
        "SDL3 platform, file services and clock/input boundary.",
        "Keep host-facing providers where useful; remove Win32/guest pointer assumptions and model error contracts explicitly.",
        "Changing tick grants or callback re-entry can change a deterministic replay or audio events.",
        "Remove compatibility service wrappers only once retained callers consume native interfaces with verified boundary behavior.",
        "Production uses these C services in place of DOS BIOS, interrupts and VGA/PIT-facing calls.",
        "PIT and INT 8"),
    "sound-output-and-driver": Policy(
        "REUSE_WITH_CLEANUP", "port/audio.c port/audio_sdl.c port/pc_speaker.c port/ad15_driver.c port/port_opl3.c dependencies/nuked-opl3/opl3.c",
        "Implement native driver state, chip/speaker synthesis and SDL output.",
        "Audio subsystem owns driver state and PCM queue; device consumes queued PCM.",
        "The game clock advances driver state; muting output must preserve the logical schedule.",
        "Native audio mixer, original sound compatibility backend and pinned third-party chip library.",
        "Remove retained guest ABI types at the sequencer boundary and keep PCM/device policy separate.",
        "Treat other driver families and timing outside observed traces as open.",
        "Remove existing driver bridges after supported register/callback/PCM behavior remains covered.",
        "Production compiles native AD15 and PC speaker providers plus hash-pinned upstream OPL3.",
        "Keyboard and audio callbacks"),
    "legacy-views": Policy(
        "DISCARD", "lib/toupper.c port/legacy_views.c",
        "Bridge legacy stack words, character classification and call shapes into native C.",
        "Shared compatibility views can borrow guest buffers; caller owns those buffers.",
        "Retained callers still depend on exact bounds, timeout word assembly and byte classification.",
        "Native typed interfaces and explicit character policy.",
        "Keep caller behavior and replace compatibility spellings when state and signatures are independent.",
        "Changing text control, character casing or timeout views can break dialogs and asset lookup.",
        "Remove only once every active caller uses explicit buffer/timeout contracts and text behavior is regression-tested.",
        "These implementations primarily retain compatibility call or storage shapes."),
    "observation-and-fixtures": Policy(
        "REFERENCE_ONLY", "port/trace.c port/trace_hooks.c port/diagnostics.c port/boundary_record.c port/sound_record.c port/test_seed.c port/input_script.c port/determinism.c",
        "Collect diagnostics and bounded captures and inject scripted test inputs or seed state.",
        "Observer and test harness own trace/fixture state; production state stays under its normal subsystem.",
        "Instrumentation must leave default game semantics and wrapped call ordering intact.",
        "Independent test harness and optional native diagnostics.",
        "Retain observable contracts, decouple fixture transport and isolate intentional state injection.",
        "Dropping capture points prematurely destroys comparisons or hides test-only behavior differences.",
        "Remove guest hooks only when equivalent native observation and controlled fixture injection are available.",
        "Scenario/sound wrappers are generated into actual compiler inputs and can be found through the materializer manifest."),
}


ASM_POLICIES = {
    "asm-portable-algorithms": Policy(
        "REUSE_WITH_EXPLICIT_ARITHMETIC", "", "Recover numeric, state and format semantics from ASM algorithms.",
        "Use contracts per routine, including alias and working-buffer ownership.", "Accepted MASM and independently captured operands define the domain.",
        "Subsystem algorithms with fixed-width helpers.", "Use native replacements as candidates; carry flag, overflow, wrap and alias behavior forward.",
        "Some entries lack a mapped provider or comparative operand coverage.", "Retire individual bridges after the accepted routine and native implementation agree in its supported domain.",
        "The ASM migration inventory marks this group PORTABLE_ALGORITHM."),
    "asm-legacy-renderer": Policy(
        "REFERENCE_ONLY", "", "Preserve the indexed raster and presentation reference.",
        "Legacy software backend owns buffers, clip/window state and palette.", "Use faithful mode for original-grid comparisons.",
        "Faithful oracle and reference raster backend.", "Extract visible compositing behavior; let the GPU own independent buffers and formats.",
        "A current C replacement may only cover observed raster cases.", "Retire production raster bridges once an independent faithful oracle and visual regression coverage exist.",
        "The ASM migration inventory marks this group LEGACY_SOFTWARE_RENDERER."),
    "asm-platform": Policy(
        "REPLACE", "", "Adapt filesystem, memory, input, graphics hardware and interrupt services.",
        "Native platform owns OS/device handles; simulation owns observable guest state.", "Mixed ASM modules also contain algorithms and game-visible contracts.",
        "Native services with scoped original-behavior adapters.", "Replace device access and segmented addressing after extracting widths, error semantics and order.",
        "The source category can include higher-level routines whose algorithms still matter.", "Remove bridges per service after retained callers and startup/shutdown/error scenarios pass.",
        "The ASM migration inventory marks this group PLATFORM."),
    "asm-crt-and-nops": Policy(
        "UNKNOWN", "", "Inventory pinned CRT members, no-ops and entries of uncertain native reachability.",
        "CRT/legacy callers may own handles, memory, signals or observable errors.", "A mixed inventory category cannot certify dead code.",
        "Native CRT, legacy evidence, or explicit retained compatibility contract.", "Resolve reachable native/guest callers, including indirect callbacks, before choosing whether to discard each routine.",
        "No call in the current lexical graph can still mean an indirect call or an omitted path.", "Require symbol-level reachability and caller behavior evidence before deletion.",
        "The ASM migration inventory combines historical CRT, dead and no-op entries in one category."),
}
