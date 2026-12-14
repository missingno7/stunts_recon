# State ownership and deterministic continuation

Map DOS storage to the lifetime and responsibility it needs in the native game.

[state-ownership.json](data/state-ownership.json) covers all 547 registered data addresses plus four accepted camera-button arrays. The census includes direct reader/writer leads, pointer escapes, storage, candidate ownership and absolute DS operands from selected locked routines. The 551 indexed views have sized extents based on declared types or linked bounds. A null result keeps the question open. A direct scan leaves indirect accesses and pointer lifetimes to further investigation.

## Ownership and boundary

| Native owner | Contents and lifetime | Evidence |
|---|---|---|
| GameData | Immutable math/trig tables, shape catalog entries and loaded resource identities. Runtime references are resolved when binding assets. | **VERIFIED_SOURCE** lib/mathres.ASM, game/trkconst.c, game/uires.c:makeobjdef |
| TrackData | Track planes, geometry, start tile, route graph, lookup arrays, collision resources and camera path samples. Replace when loading or editing the track. | **VERIFIED_SOURCE** game/frontend.c:main, game/trkscene.c:getpinfo, game/carsim.c:gettlistpoint, game/race.c:movehelicopters |
| VehicleDefinition | SIMD source values and generated drag tables, per selected car. Dashboard inputs share the resource and have their own presentation consumers. | **VERIFIED_SOURCE** game/carsim.c:getsimdata, doengine, dohandling, game/race.c:dodash |
| RaceConfiguration | Active car IDs and transmissions, opponent selection, rate, mode, start arrangement. Menu backup and loaded replay header have independent instances. | **VERIFIED_SOURCE** game/race.c:run_game and game/frontend.c selection |
| SimulationState / VehicleState / OpponentState | Both vehicle records, route progress, end reason, outcome timers, staging state and race results. For byte-exact continuation retain full checkpoint extent and other mutable tick inputs. | **VERIFIED_SOURCE** game/carsim.c:initsim, movesim, moveplayer, moveopponent, finishgame |
| RngState | Six live Kevin bytes, consumed by simulation, presentation/setup and results. Seed at startup and preserve or restore at appropriate boundaries. | **VERIFIED_MACHINE** checkpoint fixture for capture/restore. **VERIFIED_SOURCE** game/rpmrand.ASM:myrandom, game/frontend.c:main/end_hiscore and game/render.c startup |
| ReplayState | Immutable input for playback, mutable recorded input for live races, checkpoint ring, cursor, compacted elapsed offset and replay UI state. | **VERIFIED_SOURCE** game/carsim.c:movesim, gotosim, game/race.c:moveeverything, doreplay |
| CameraState / PresentationState | Camera history and path sampling travel with original core bytes. Display caches, clipping, dashboard, resources and polygon lists live in the appropriate renderer/UI instances. | **VERIFIED_SOURCE** game/race.c:movehelicopters, dodash, doreplay and game/polygon.c:INIT_BUFFERS |
| AudioState / InputState | Original callbacks and input sampling interact with race driver ordering. Audio samples derive from live car state and device layers have their own state. | **VERIFIED_SOURCE** game/carsim.c:myupdatesfx, game/race.c:gameint, moveeverything |
| EditorState / ResourceCache / PlatformState | Editor selection and temporary editing worksheets, decoded resource allocations, and I/O/service state. | **VERIFIED_SOURCE** game/trackedt.c and lib/memmgr.ASM |
| Temporary scratch / Historical compatibility | Function or invocation workspaces, cache key-value pairs, explicit overlap adapters and target-runtime bookkeeping. | **INFERRED** ownership proposal based on the reads, writes and addresses below. |

### Continuation candidate

The initial handoff is [closure-candidate.json](../../build/workers/nr-state/closure-candidate.json). It targets the boundary immediately before movesim and assumes the same next legacy input byte. It is an upper-bound starting set for restoration tests. Cases for a live input loop, rewind history, and exact renderer/audio output add observables and therefore have wider boundaries.

- **VERIFIED_MACHINE.** Movesim copies the full 0x460-byte core, including both cars, camera history and opaque bytes, on a checkpoint tick before incrementing its frame. Gotosim restores the copied aggregate and restores the live seed. Between ring copies core.kevinseed can lag the live randomseeds. Use the actual six-byte RNG at arbitrary checkpoint boundaries. Original 0x07008 and 0x06F3A. Reproduce with the checkpoint unit test.
- **VERIFIED_SOURCE.** Core omits stage variables g_rpl_init and g_sgateopn, mode gm_playmode and completion latch sigframe. Movesim can feed acceleration, coasting or braking into moveplayer with game_inputmode still clear. Rate affects tick arithmetic. Elaptm1 adds compacted-out frames to finish times. Outer replay cursor tmr2, cadence and slots govern seek/record history. Pin the race config and resources, and rebind all replay and track buffers.
- **VERIFIED_SOURCE.** Resource and table inputs include selected SIMD and drag spans, opponent speed table, rate-selected steering table, route edges and links, collision geometry, row/column lookup arrays and the original math tables. A whole-core comparison additionally needs the camera path sample data used by movehelicopters. Original absolute DS evidence is in the worker report generated by machine_refs.py. Indexed uses require source, fixups or dynamic tracing. The separate source walk from movesim and gotosim found 67 routine leads and 137 globals, including audio and presentation consumers. That graph is an over-approximation of direct calls and leaves callbacks and pointer-derived accesses open.
- **VERIFIED_SOURCE.** Pen_flag_count is an external countdown written by moveplayer and read by dodash. G_penaltytm is calculated on the penalty transition, added to the core then and used later for display. Preserve both for faithful dashboard continuity. The last increment after it has already been applied can be omitted from a physics-only checkpoint if no replay presentation is restored.
- **VERIFIED_SOURCE.** Simulation debris consumes the Kevin stream via init_explode. Race startup, clouds and score presentation consume the same stream elsewhere. Restore the live stream and hold intervening callback order constant in experiments. Independent native RNG streams require evidence that splitting them preserves required outcomes.

### Aliases, sharing and storage

| Dependency | Evidence | Ownership consequence |
|---|---|---|
| Replay header/maps/input are one arena | **VERIFIED_SOURCE** game/frontend.c:main advances trackBlock by 0x1A then twice by 0x385. Game/race.c saves a single range beginning at td13_replay_hdr. | Have a codec write four spans in order. Retain one complete allocation for an original-machine compatibility call. |
| Route-result pointer aliases CARSTATE | **VERIFIED_SOURCE** game/carsim.c passes the address of car_route_center to gettlistpoint. Its result spans +0xA4 through +0xB7, including the link word. | Use the complete TRACKRESULT extent or an explicit result assignment. An isolated VECTOR destination is too short. |
| Cross-object wheel indices | **VERIFIED_SOURCE** game/render.c passes the first of four six-vector groups to the wheel path. The historical consumer reads 24 vectors and six origin words across the original adjacent allocations. See [semantic audit](../porting/semantic-audit.md). | Supply one explicitly gathered 24-vector span and both origins. |
| Polygon link head at index 400 | **VERIFIED_SOURCE** game/polygon.c:INIT_BUFFERS sets facenodeiterator to 400 and initializes polyinfo_reset_marker. Machine-grounded bindings place the 400-word list at 0x30ED6 and the next word at 0x311F6. See [semantic audit](../porting/semantic-audit.md). | Make the head slot element 400 of an owning buffer. |
| Font far-pointer overlay | **VERIFIED_SOURCE** lib/lineedit.c uses line_input_font_header as a far pointer. Layout/data-symbols binds its first word at 0x305FE and fontdefseg at 0x30600. | Rebind a font reference and maintain both words for original call fixtures. |
| Resource archive address | **VERIFIED_SOURCE** lib/fileio.ASM:_locate_shape_fatal and _alt_locate_resource parse the directory using the incoming offset, then construct the payload address from the supplied segment and directory-relative position. The synthetic getsimdata fixture uses a zero archive offset. An initial nonzero-offset probe read the wrong payload slice, consistent with the accepted paragraph-aligned calling convention. | Allocate normalized zero-offset buffers for DOS fixtures. The native archive codec should add checked entry offsets to its full backing span. |
| DOS find-service DTA and filename | **VERIFIED_SOURCE** lib/gfxres.ASM find-service paths pass the address of the 30-byte DTA block to DOS. Its filename field extends into the immediately following foundfilepath buffer. | Own the full DTA or expose a path result through the host adapter. |
| Rotation caches | **VERIFIED_SOURCE** game/carsim.c:move_on_plane reads plane_rotation_cache when last_track_rotation matches, and fallback_rotation_cache when f36f40_whlData matches. Keys start at 9999 while matrices use BSS. Makematrix also shares g_matrix_yrot and its unregistered key mat_y_rot_angle at 0x2EB02 with the renderer. The latter key starts at 0xFFFF. | Restore each key and matrix together or invalidate both keys and recompute. Persist a cache pair for arbitrary legacy entry until derived equivalence is tested. |
| Shared collision scratch | **VERIFIED_SOURCE** game/trkscene.c:getpinfo sets plane, surface and wall globals. Movecar consumes them before the next query overwrites them. Plncurrptr is an interior far pointer into the g_planlist backing span. | Return a typed query result. Carry per-wheel result state if allowing interleaving or parallel vehicle calls. |
| Replay and dashboard statics | **VERIFIED_SOURCE** game/race.c:moveeverything, dodash and doreplay use static locals for replay control, display indices and widget caches. Physical storage is process lifetime, with logical reset by owning routine. | Give replay control a replay session and dashboard/cache fields a view instance. |
| Compact data aliases | **DERIVED** from the 35 instruction-anchored bindings in layout/data-symbols.json. Source names or wider reference spans can differ from link addresses. | Retain address/offset aliases where a verified read or write needs them. Use the extent evidence for allocation width. |

## Native recommendation

Use a tick API that takes one normalized recorded input, race configuration, immutable TrackData and VehicleDefinition references, plus an explicit SimulationState and RngState. Keep checkpoint codec, outer replay cursor and history under ReplayState. Publish camera, audio and render events in original order from the tick. The faithful renderer can consume the full camera/debris state while physics continuation tests compare a projected result. Resolve resource references by ID or checked spans and keep graphics scratch and caches in the applicable view. Measure reduced state experimentally before removing a byte from the compatibility checkpoint.

## Remaining unknowns

| Unknown | Evidence and investigation | Resolution and native impact |
|---|---|---|
| Minimal sufficient tick state | Source/machine sweep and synthetic checkpoint prove important inputs and copy semantics, with no exhaustive perturbation proof. | Continue the determinism worker's independent omissions across staging, crashes, AI and replay compaction. Preserve the upper-bound closure and the three cache pairs in the meantime. A minimal format waits. |
| Unseen indirect uses, lifetime and reset for unreviewed rows | Named references and 35 anchored compact aliases give a partial static graph. Machine sweep covers absolute DS operands and excludes register-dependent addresses. BSS implies initial zero, with reset behavior requiring callers. | Add range hooks and branch/callback traces, then establish read-before-write along relevant paths. Unknown raw fields and conservative scopes are safe while reproducing the current game. Thread-safe extraction needs proof first. |
| Unnamed interior views | Explicit declarations, literal bounds and the pinned ctype extent provide sizes for the indexed views. An address inside one object can still be a separate semantic view. | Confirm escaped/interior spans via original writes, declarations and fixups. Preserve overlaps for compatible callers until their full access contracts are known. |
| Audio and platform isolation | Audio logic, input callbacks and clock share the legacy race driver. Direct physics reads and callback order are different questions. | Hold driver inputs constant per checkpoint trial. Compare null sink with driver enabled and exercise UI transitions and audio callback interleaving. Native device decoupling can proceed through an explicit boundary. |

## Reproduce

~~~powershell
python -m tools.native_ready.datamodel.census
python -m tools.native_ready.datamodel.machine_refs --out build/workers/nr-state/machine-refs.json
python -m tools.native_ready.datamodel.ownership build/workers/nr-state/state-model.json --machine build/workers/nr-state/machine-refs.json --out docs/native-ready/data/state-ownership.json
python -m tools.native_ready.datamodel.closure_scan --out build/workers/nr-state/closure-scan.json
python -m unittest tests.test_native_ready_datamodel_layouts tests.test_data_alias_bounds -v
~~~

The inherited compiler probes fail broadly on current standalone snippets because required macros and types moved to headers. This audit uses the probes' source census and independently derives widths from the current declarations for the fixed-width macro and shared-record cases. No canonical source or gate changed by this audit.
