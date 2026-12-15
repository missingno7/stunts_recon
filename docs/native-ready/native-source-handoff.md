
# Native source handoff

Identify the compiler inputs of the current SDL3 port and give stunts_definitive a traceable starting point for reuse.

## The compiler input boundary

**VERIFIED_SOURCE.** The SDL3 build compiles 38 accepted C translation units from the active owners in layout/manifest.json. It gets the file paths and owners through host_probe_declarations.collect_sources and the active recipes. Each C unit is read as Latin-1, runs through the production text pipeline, and compiles from host-build/overlay/game or host-build/overlay/lib. The build also compiles an explicit list of native C providers from port/ and its render/ subtree. Providers with bounded-call wrappers compile from boundary-overlay/. Nuked OPL3's opl3.c compiles separately from a hash-verified dependency cache, using GNU C11, -O2 and its own include directory. MinGW supplies the CRT and libgcc. SDL3 supplies the development headers and import library. The complete link rejects unresolved symbols. The fallback stub generator diagnoses a failed link and the build rejects an executable that needs a stub. [Production build](../../port/build.py) [Pinned source dependency](../../port/dependencies.py)

**VERIFIED_SOURCE.** The accepted MASM modules and pinned Microsoft OMF libraries are historical build inputs. The SDL3 compile commands contain C translation units. Native C services provide DOS-facing functions in file.c, memory.c, platform.c, input.c, timer.c, tick_clock.c and video.c, among others. Independently accepted ASM algorithms also have C counterparts, including matrix and projection operations, trig, the RNG and indexed drawing. Some correspondences are joined by name or by caller scope. The ASM migration inventory lists 241 reconstructed public routine rows and 92 pinned runtime public rows. The platform inventory lists 113 historical interfaces. The indexes overlap and have different coverage. [ASM migration](../porting/asm-migration.md) [Platform boundary](../porting/platform-boundary.md) [Port-layer inventory](../porting/port-layer.md)

| Stage | What the compiler sees and why |
| --- | --- |
| Project headers | **VERIFIED_SOURCE.** project_headers.expand_project_headers expands quoted historical includes under include/ in source order. It retains guards and routes the scalar include to stunts_types.h. Original character-class constants still enter the overlay. |
| Forced declaration views | **VERIFIED_SOURCE.** host_probe_modes.local_config builds a per-TU forced header from the accepted owner, declarations and source. The build adjusts central and local prototypes and width spellings. stunts_decls.h, declaration-evidence.json, stunts_structs.h and the target schema supply types, dimensions and source-specific views. The build copies and adapts stunts_decls.h and stunts_structs.h for recovered C. Native providers use the checked-in port_include on their search path. |
| Compatibility header and helpers | **VERIFIED_SOURCE.** host/compat.h supplies fixed-width aliases and removes memory-model and calling-convention qualifiers. host/include supplies DOS-like headers used to compile callers. transformed_source retains historical declarations in guarded blocks and fixes casts and call spellings. It replaces two inline-ASM bodies in game/audioeng.c with explicit arithmetic using seg007_arith.h. The production build uses the local configuration path, with STRICT_CENTRAL false. |
| ABI and storage | **VERIFIED_SOURCE.** port/build.py and game_abi.py type the line editor, retries, dialogs, timer and audio calls. The six-word instringz implementation remains in game/uires.c and callers use port_call_read_line through legacy_views.c. floadreq uses a host extension pointer and bounds the chooser list at 127. The finite shape scanner receives an explicit byte span. The polygon head has a real array element with an explicit alias, and original camera/track offset cases become offsets from the relevant VECTOR arrays. _ctype routes to the private MSC byte table. host_view_contracts emits compile-time layout assertions. |
| Word arithmetic and replacement bodies | **VERIFIED_SOURCE.** The native pipeline supplies explicit word products, shifts, signed/unsigned comparisons and sentinel conversions in vehicle, audio and render paths. startup.c's benchmark span becomes configuration and seedrandom's retrace wait becomes a host wait-count hook. The native audio loader owns backend initialization. The historical loader definition is renamed and the native guest audio shutdown routes through port_audio_shutdown. An unavailable instrument or disabled driver exits through explicit branches. |
| Scheduling and test seams | **VERIFIED_SOURCE.** stunts_game_main is called by the native process. The guest yields at idle polls, and run_game waits for progress between catch-up batches. Finite replay seek gets the no-tick poll. movesim's recovered implementation compiles as stunts_update_gamestate; port/trace_hooks.c supplies the wrapped public call. Sound hooks and scenario phases record bounded observations and support scripted input/seed fixtures. The current determinism provider and generated checkpoint/replay/draw seams add opt-in experiments at these same boundaries. |
| Faithful raster and modern scene | **VERIFIED_SOURCE.** C sprite/font/video helpers preserve the indexed 320×200 reference. The render adapters arm the compositor, emit legacy commands and camera/projection material, and feed widened tile and transform inputs. Native render providers assemble camera, scene, UI, sky, wheels and tessellation. Cursor and race publications are scoped in the generated overlays. |
| Observation wrappers | **VERIFIED_SOURCE.** boundary_adapter.instrument renames selected native definitions to port_boundary_impl_* and emits same-signature public wrappers that can observe their bounded arguments, return values and memory. phase_adapt generates scenario scopes around retained C functions. sound_adapter adds observations to the audio engine, chunk and resource paths. Provider and recovered-C flags enable their relevant hooks. |

Implementation anchors are port/build.py:build_game_objects and compile_port_sources, tools/porting/host_probe_modes.py:run_one, local_config and transformed_source, port/game_abi.py, port/sound_adapter.py, port/boundary_adapter.py, and port/render/*adapter.py. Earlier host-probe results in port-headers.md and the M0 design in sdl3-architecture.md provide context. The production extraction follows the build implementation and its actual flags. [Port headers](../porting/port-headers.md) [Architecture](../porting/sdl3-architecture.md) [SDL3 runtime handoff](../porting/HANDOFF.md)

**VERIFIED_SOURCE.** The native source pipeline depends on proof-owned manifest and recipe metadata, accepted source and header layout, OMF-derived symbol/declaration evidence and current port-only compatibility views. The materialization path consumes that metadata and the pinned dependency source. Machine images, original assets, the DOS toolchain, Unicorn and Capstone belong to historical acceptance, runtime assets or the separate behavioral proof paths. The original-machine runs and the locked image remain independent constraints on use of the materialized code. [Reconstruction](../reconstruction.md) [Semantic audit](../porting/semantic-audit.md)

## Reproduce the handoff

The export uses the local verified Nuked OPL3 cache. Set `NUKED_OPL3_ROOT` for an offline pinned copy with `opl3.c`, `opl3.h` and `LICENSE`. The default destination is ignored `build/native-source/`. The commands below use the default i686 MinGW GCC and SDL3 development SDK. `materialize.py` also accepts `--gcc` and `--sdl-root`. Use a separate directory for each build and replay. An asset-free source replay can point `--assets-source` at an empty directory.

~~~powershell
$work = 'build/native-source-check'
New-Item -ItemType Directory -Force "$work/no-assets" | Out-Null
python -B port/build.py build --build-dir "$work/sdl3" --assets-source "$work/no-assets"
python -B tools/native_ready/source_handoff/materialize.py --out "$work/native-source"
python -B tools/native_ready/source_handoff/verify.py --source "$work/native-source" --baseline "$work/sdl3" --out "$work/replay-objects"
python -B tools/native_ready/source_handoff/materialize.py --dependencies-from "$work/native-source/manifest.json" --out "$work/native-source-repeat"
python -B tools/porting/semantic_audit.py --work "$work/semantic-audit" --inventory-only
python -B tools/native_ready/source_handoff/inventory.py --source "$work/native-source" --semantic-audit "$work/semantic-audit/report.json" --out "$work/reuse-inventory.json" --details "$work/inventory-details.json"
python -B -m unittest tests.test_native_ready_source_handoff_dependencies tests.test_native_ready_source_handoff_materialize tests.test_native_ready_source_handoff_inventory -v
~~~

**VERIFIED_SOURCE.** `tree/` contains the exact preprocessor inputs from the production source preparation. The recorder constructs the production commands with process launch disabled. A separate GCC `-M` pass records each unit's forced, direct and transitive project includes under those flags. The exporter copies those files by path and records their byte hashes in the manifest and repository input fingerprint. `port/classic_parity.py` replaces the body of `lib/audiores.c:audio_map_song_tracks` with an include of `port/classic_song_tracks.inc`. GCC reports that fragment as an input of the generated audio unit. `--dependencies-from` reconstructs and checks the same export against a matching manifest without launching GCC.

**VERIFIED_SOURCE.** Each manifest file has its byte hash, origin and preparation inputs. Each observed rewrite records a kind, reason, `build.py` line, old and new text hashes with normalized line endings, affected definitions and half-open one-based line ranges. Lexical definitions carry original locations when available, native provider identity candidates where indexed, and relevant transformation indices. Preprocessor alternatives can appear as separate definitions. [Materializer](../../tools/native_ready/source_handoff/materialize.py) [Audio adapter](../../port/classic_parity.py)

**VERIFIED_SOURCE.** The compile argument tokens resolve `@TREE@` to `tree/`, `@OBJECTS@` to a scratch output directory, `@GCC@` to the selected compiler and `@SDL@` to the native SDK. The verifier compiles with `tree/` as the working directory and checks GCC `-MD` output against the recorded project closure for every object. The check rejects an include outside the export, selected SDK or MinGW installation. The compiler's file prefix maps preserve the baseline debug paths and `__FILE__` values. `--coverage` captures the production coverage flags. The byte comparison exercises the standard profile. [Verifier](../../tools/native_ready/source_handoff/verify.py)

**DERIVED.** The standard i686 export contained 84 translation units, 76 active project include files and the pinned OPL3 license. GCC 16.2.0 and SDL3 3.4.16 built the baseline with zero function or data stubs. The isolated replay checked all 84 include closures and produced **84/84 byte-identical complete COFF objects**, including debug data. The compiler-free repeat matched all 161 files and the manifest byte for byte. The replay receipt and tracked reuse inventory share the recorded `40a0a76` input fingerprint. Later overlays require a fresh export and replay. [Replay receipt](receipts/native-source.md) [Reuse inventory](data/reuse-inventory.json)

## Original-machine lookups

**DERIVED.** `python -B tools/context.py load_04da2 --asm` reads the original `movecar` window. The exact registry load offsets below resolve to the corresponding locked evidence rows. The context packet uses the evidence name when displaying the row and its recorded call leads. [Names registry](../../layout/names-registry.json) [Function inventory](../../evidence/functions.json)

| Current source name | Stable ID | Evidence name |
| --- | --- | --- |
| `movecar` | `load_04da2` | `update_player_state` |
| `movesim` | `load_07008` | `update_gamestate` |
| `moveeverything` | `load_12698` | `replay_unk2` |
| `getsimdata` | `load_09ca2` | `setup_aero_trackdata` |
| `dosteering` | `load_087b2` | `upd_statef20_from_steer_input` |
| `moveopponent` | `load_04712` | `opponent_op` |
| `move_explode` | `load_09ba0` | `sub_19BA0` |


## Reuse and discard inventory

**INFERRED.** The reuse policies apply to stunts_definitive. The tracked JSON records ownership, rationale, risks, evidence and removal conditions by subsystem. The detailed inventory joins lexical C definitions, indexed ASM and pinned CRT entries with address-grounded identity candidates, caller and global-touch candidates, and scoped coverage evidence. ASM dependency text and call confidence come from the historical indexes. [Reuse inventory](data/reuse-inventory.json)

**DERIVED.** The regenerated detail has 1,895 routine rows. It records 318 accepted C definitions, 1,217 effective C definitions in translation-unit files, 27 lexical definitions in files opened as includes, 241 reconstructed ASM entries and 92 pinned runtime entries. Three included definitions belong to the game audio sequencer, including the current `audio_map_song_tracks` body. The other 24 are catalogued as unreviewed. Five historical function-index rows lack an exact accepted-address join. The detail records three containing CRT members and the registry's separately grounded sprite public-label candidate. [Inventory receipt](receipts/native-source.md)

| Classification | Subsystems | Starting point | Gate before retirement or reuse |
| --- | ---: | --- | --- |
| REUSE_DIRECTLY | 1 | Shell sort of paired word arrays | Preserve gap and tie behavior where callers depend on it. |
| REUSE_WITH_CLEANUP | 4 | Formats, native host and audio services, modern scene helpers | Specify spans, lifetime, native types and update order. |
| REUSE_WITH_EXPLICIT_ARITHMETIC | 3 | Vehicle physics, fixed math/RNG, portable ASM algorithms | Prove wrapping, aliasing, signedness and visible state at the original rate. |
| EXTRACT_AND_RESTRUCTURE | 5 | Race/replay loop, track/scene/camera, frontend/editor and logical sequencer | Extract deterministic operations and explicit state owners before changing presentation or scheduling. |
| REFERENCE_ONLY | 3 | Faithful raster and original-graphics ASM, compared observations and fixtures | Keep the independent visual and behavioral oracles until the new engine exposes equivalent observables. |
| REPLACE | 2 | Startup policy and DOS/platform ASM service layer | Recover caller-visible setup, error, timer and teardown semantics in the new services. |
| DISCARD | 1 | Legacy call and storage compatibility views in the new engine | Verify new callers preserve required word, byte, timeout and buffer semantics before removal. |
| UNKNOWN | 2 | Mixed historical CRT/no-op entries and unreviewed include definitions | Establish call edges, arithmetic contracts and observability before reuse or removal. |

**DERIVED.** The data generator joins `port_layer_coverage.py` execution classifications and `semantic_audit.py` output by source and routine or indexed ASM row. Counts describe matched report rows, which can overlap. Execution evidence carries the bounded assertions of its scenario. GCC's include closure identifies the files processed by each unit. A lexical definition in an opened file may belong to a disabled preprocessor branch. Lexical calls and global touches can miss indirect calls and include shadowed variables. Runtime measurements add clock or route evidence at subsystem scope. [Reuse data](data/reuse-inventory.json) [Port execution coverage](../porting/port-layer.md#measured-execution-coverage) [Runtime measurements](../porting/runtime-measurements.md)

## Native recommendation

**INFERRED.** Build a deterministic 20 Hz simulation library with explicit simulation state, fixed-width contracts and an independent render snapshot boundary. Use the materialized code to trace arithmetic, state aliases, event order and original behavior through the current wrappers. Extract tested semantics into typed C++ interfaces. Retain the indexed reference, original-machine fixtures and format corpus while replacing the DOS services, generated declaration views and render interception in the new engine. Keep the 10 Hz path as a separate compatibility case until its timing and state evolution are exercised.

## Remaining unknowns

- **UNKNOWN — Indirect entry reachability and aliasing.** Mixed historical CRT/no-op and platform modules may contain observed service behavior reached through a callback, saved vector or interior label. The inventory joined accepted OMF entries and available original caller indexes and preserved confidence and unresolved joins. Resolving removal needs call-site and live-boundary evidence for the affected entry. Keep raw historical records or the existing conservative provider meanwhile. This blocks removal of an affected entry, with no dependency for source export.
- **UNKNOWN — Reuse contracts for included helpers.** The unreviewed include definitions cover arithmetic, view and renderer helpers that can affect simulation and presentation. The GCC closure identifies their including units, and the inventory adds lexical calls and existing scoped test links. Reuse decisions need caller review and tests of the applicable widths, spans and ordering. The existing native bodies are the conservative starting point. This blocks promotion of those helpers to reusable APIs.
- **UNKNOWN — Routine behavior beyond sampled scenarios.** Coverage for 10 Hz operation, collision and airborne edges, additional audio drivers and ordering in less common render/menu transitions is incomplete. The inventory examined the port coverage classifications, semantic contract scopes and available runtime measurements. Add locked-machine or original-runtime captures around the specific operands and state transitions. Preserve the current word-level behavior and explicit unknown bytes while gathering that evidence. This blocks claims of compatibility for those domains and the corresponding enhanced simulation work.
- **UNKNOWN — Preprocessor and compiler profiles outside the verified build.** The lexical catalog preserves alternative source definitions and knows the recorded production flags. Compiler-dependent macro expansion, system headers, a different SDK and coverage/debug paths can vary across profiles. Verify another profile with matched toolchain and flags before claiming binary equivalence for it. Keep the exact pre-GCC sources and command operands for each profile. The standard i686 handoff can proceed.
