# Determinism experiments and headless simulation

This document records the fixed-input reference, the presentation and checkpoint experiments, and the scopes in which their results apply.

## Running the reference

Build once into the worker directory. Each run takes a local replay, copies the assets into an isolated run directory and uses the existing replay-file menu and loader. The harness pins the startup seed (default 1), then sets the six Kevin bytes at the initialized race boundary (default `010203040506`). Supply `--exe` before or after `run` and `batch` to select an isolated executable. Existing invocations retain the worker build path.

```powershell
$work = 'build/workers/nr-determinism'
python port/build.py build --build-dir "$work/sdl3"
python -m tools.native_ready.determinism --exe "$work/sdl3/stunts.exe" run assets/DEFAULT.RPL "$work/example" --mode direct --steps 620 --save-at 580
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/resume" --exe "$work/sdl3/stunts.exe" --mode direct --steps 620 --load "$work/example/snapshot.bin" --restore race
python -m tools.native_ready.determinism compare "$work/example/steps.jsonl" "$work/resume/steps.jsonl" --start 581 --profile continuation
python -m tools.native_ready.determinism hashes "$work/example/steps.jsonl"
```

- `--mode direct` is the default and is a native test bootstrap. It uses SDL event and timing services during boot, then calls `movesim` directly for each tape byte at a single machine tick. `--mode race` enters timer-driven playback at frame zero after the harness installs its seed. `--mode stage` runs the isolated gate approach with the original staging offset. Supply zero inputs to observe that approach before the outer controller takes over. The menu-driven experiment below runs the normal controller through all of its scripted transitions.
- `--inputs path.json` replaces only the input extent and the header count with a JSON array of 1–12,000 bytes. It keeps the header setup and embedded track. For instance, `[0,1,1,5,9,2,16,32]` models neutral, throttle, steering, brake and shifts. `--steps` counts committed steps in the tape, so save at N and compare resumed rows from N+1. The port verifies that the observed consumed byte agrees with the tape for every returned row.
- `--save-at N` writes an x86 diagnostic snapshot immediately after N committed steps, before step N+1. `--load` requires the same initialized asset set, mode, header, track and tape. The file embeds the full tape identity for equality checking. These are local build outputs and can contain original asset data. The diagnostic only restores forward stepping. `phase` and `angle` are experimental restore subsets.
- `compare` reports the first divergent step and field, both values, and the neighbouring steps' inputs, ticks, values and hashes. The comparison uses explicit step indices and fails on mismatched extents. `--radius` selects the number of neighbours. `hashes` emits one SHA-256 per step. Batch commands write per-case receipts and a combined report, and report any failed case while retaining completed runs.

## Observation profiles

The tool derives field names, offsets and widths from the operational `game/carsim.c:GAMESTATE` and shared `include/car.h:CARSTATE` declarations. It uses two-byte alignment, DOS scalar widths, little-endian bit patterns and validates the complete record size. It hashes the named, width-delimited fields in declaration order, preceded by the profile/version identifier and the consumed input byte. It does not hash implicit alignment gaps or any pointers. The C accessor asserts the core size, cursor and stored seed offsets at compile time. **VERIFIED_SOURCE** `port/build.py`, `port/trace_hooks.c:movesim`, `tools/native_ready/determinism/harness.py:layout,core_fields,field_values,digest`.

| Profile | Fields |
| --- | --- |
| `gameplay` | Race frame, delay/end fields, scores/speed metrics, input latch, route and position-related core fields, all player/opponent car fields used for continuation including swept positions, wheels, steering, engine, grip, gear/knob transition and crash, plus `game_track_object_broken`. Excludes chase/track camera, UI guidance/pass indicators, debris, the checkpoint-valid and saved-seed bytes, audio/brake/accelerator indicators, and the opaque `field_45F` and car words `field_B8`/`field_BA`. Broken-object bits stay because they gate a future collision effect. |
| `continuation` | Gameplay plus debris fields (including the operational signed word vertical steps), live Kevin bytes, elapsed offset, pending signal, gate phase and angle. This checks continued simulation and event state. |
| `state` | Diagnostic comparison of all named core fields except the three opaque spans above. Adds all observed external fields including the two penalty display variables. |
| `raw` | Diagnostic comparison of the full 0x460-byte core and input byte. Includes opaque/checkpoint/camera bytes. For a sealed original DOS capture use the existing `tools/porting/replay_corpus.py` raw comparator with the same original entry conditions. The focused original-step and original-tick suites also compare raw fixture-backed states separately. The forced-entry-seed presentation experiments are native self-comparisons. |

## Presentation matrix

These are **DERIVED from native experiments**. The baseline uses normal timer-driven playback with the faithful renderer at 960×720, detail 0, dirty rectangles, AD15 and the null PCM sink. Both `DEFAULT.RPL` and the optional local opponent replay `ZCT071_Z71DEMO.RPL` exercised 420 steps at 20 Hz. The opponent replay uses opponent index 4. Every case compares the consumed bytes and post-step state. Host attempt intervals are measured against the manual machine clock, approximately 100, 50 and 25 Hz. Identical images can be coalesced by the host. Repeat forces redraw of the same publication, so it actually issues duplicate presentations.

```powershell
python -m tools.native_ready.determinism batch assets/DEFAULT.RPL "$work/default-matrix" tools/native_ready/determinism/presentation-plan.json --steps 420
python -m tools.native_ready.determinism batch build/replays/zak/ZCT071_Z71DEMO.RPL "$work/opponent-matrix" tools/native_ready/determinism/presentation-plan.json --steps 420
```

| Perturbation | Observed equivalence |
| --- | --- |
| Windowless direct stepping, suppressed race draw, and race draw only at even frames | Same committed input and state. Stock replay race-loop draw calls drop from 1,258 to 0 and 628 respectively with race draw suppressed or skipped. The disabled race draw still allows boot and UI work. Direct stepping grants zero new machine ticks across the measured steps. |
| Host presentation suppressed, every tick, every second tick, every fourth tick, or three repeated presents per opportunity | Same committed input and state over all compared steps. The published frame remains immutable across host repeats. |
| Detail 0–4; dirty rectangles and full redraw | Same committed input and state. |
| Camera 0–3; faithful, projected and modern; 640×480, 960×720 and modern 1280×720 | Same committed input and state. Camera choice can change audio listener records by design. The viewport experiments use SDL's dummy video driver. |
| AD15 and PC15, device and null sink under each driver | Same committed input and state. The device experiment uses SDL's dummy audio device and exercises the device-open/queue path. |
| Pre-parity `--audio=none` with stock filenames | Both probes stop at the tick bound with zero steps. An independent 2,620-tick trace for the stock tape has only the initial palette publication and no input-script events. The disabled-driver prefix is `no`. The original voice loader looks up that prefix and the fixture has AD/PC voice banks. This blocks an unmodified launch before gameplay. Sources `port/audio.c:audio_load_driver`, `lib/audiores.c:load_sfx_ge,load_voice_file`, `game/frontend.c:run_intro_looped`. |
| `--audio=none` with `--audio-bank ad15` | The CLI aliases the local bank filenames only in the isolated asset directory. The backend remains disabled. With that resource lookup controlled, committed input and state match. Startup ticks differ. |

All 24 cases per replay matched the baseline in all four profiles. The stock race window recorded 843 actual host presentations at the baseline, 838/524 at the reduced intervals, zero with presentation disabled, and 5,035 with repeated presentation. AD15 and PC15 both reported a 1,024-frame buffer on the dummy device. See [the compact observation data](data/determinism-observations.json).

The commands below illustrate the stock launch and resource-bank control used in the original matrix. The stock launch now succeeds with the audio fix above.

```powershell
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/no-driver-stock" --mode race --steps 10 --audio none --host-trace
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/no-driver-aliased" --mode race --steps 420 --audio none --audio-bank ad15 --host-trace
```

A separate controlled tape exercised crash and debris through step 620. Normal rendering, drawing disabled, modern rendering, and an inactive audio driver with aliased banks agreed in every raw core byte. Generate the crash tape with the closure command below, then rerun the four cases.

```powershell
$crash = "$work/closure/crash-inputs.json"
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/crash-normal" --mode race --inputs $crash --steps 620
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/crash-skip" --mode race --inputs $crash --steps 620 --draw-every 0
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/crash-modern" --mode race --inputs $crash --steps 620 --renderer modern
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/crash-driver-off" --mode race --inputs $crash --steps 620 --audio none --audio-bank ad15
foreach ($case in 'skip','modern','driver-off') {
  python -m tools.native_ready.determinism compare "$work/crash-normal/steps.jsonl" "$work/crash-$case/steps.jsonl" --profile raw
}
```

In-race draws neither advance Kevin nor modify the compared core fields in these runs. This result is scoped to the race boundary. Intro, race-entry, and results presentation code consumes Kevin under historical session ordering. **VERIFIED_SOURCE** `game/render.c:logo`, `game/race.c:run_game`, `game/frontend.c:evaluation`, and the consumers listed in [simulation-boundary.md](simulation-boundary.md).

## Fresh-process continuation

`core` restores the aggregate alone on top of identical initialized resources/mode/tape. `checkpoint` additionally loads the saved seed from the core as the original seek does. `rng` instead loads the live Kevin bytes. `race` also restores the elapsed offset, pending signal, gate phase/angle and the two penalty-display globals. Each case tests a fresh process against uninterrupted execution.

```powershell
python -m tools.native_ready.determinism.experiments "$work/closure"
python -m unittest tests.test_native_ready_determinism_harness tests.test_native_ready_determinism_rng_machine -v
```

| Fixture and checkpoint | First divergence after omission | Sufficient tested restore |
| --- | --- | --- |
| Stock input prefix of 300 bytes followed by throttle, after step 580 | Crash begins at 571. Live seed is `342e465be03c`. The core seed remains `010203040506`. Core and historical stored-seed restores first differ at 581 in live Kevin byte 0, and at 601 in raw core 0x3EE when the next checkpoint samples it. The compared gameplay fields still agree through step 620. | Core plus live RNG matches state, continuation and raw through 620. |
| Continuous throttle, after step 590 | Penalty is 2,940 frames in the core. Removing the external penalty history changes `pen_flag_count` at 591 (70 vs 0). Gameplay, continuation and raw core agree through 630. | Core matches forward gameplay here. The exact penalty popup requires `pen_flag_count` and `g_penaltytm`. |
| Zero-input staging, after steps 48 and 51 | At 48 the gate is at angle 384 in phase 1. Omitting angle yields a step 49 speed sum of 0 instead of 429. At 51 the gate is at angle 408 in phase 2. Omitting both gate variables yields a step 52 speed sum of 2,574 instead of 3,861. Phase alone matches gameplay after 51 but the angle at 52 differs (8 vs 416). | Restoring angle on top of a fresh phase-1 start succeeds for both cuts because the first resumed step promotes phase 1 if needed. The full race restore also agrees through 85. Preserve phase for other controller states. |
| Stock replay near finish, after step 10,620 with a controlled `elaptm1 = 600` | Omitting elapsed history changes the first finish-time result at 10,626 (11,226 vs 10,626). The controlled offset isolates finish accounting without exercising tape compaction. | The race restore matches all profiles through 10,636. |

**DERIVED from the experiment and VERIFIED_SOURCE data flow** The smallest observed in-progress replay closure when race definition, mode, monotonic demand and tape are provided is cursor/core simulation fields plus live Kevin for RNG continuity. Add elapsed history in a compacted recording and the gate angle in the observed staging states. Retain gate phase for a general restore. Race signal/controller state is required when the outer program can pause, terminate or change phase. Exact particle continuation carries debris and broken-object state. Post-seek, pending record/sample work and a full restart of playback also need the relevant tape and checkpoint history. Pointer-bearing track/tuning, cache and clock values can be rebuilt in the fresh process under the tested conditions. Audio, camera selection and independent render scratch affected none of these forward comparisons. This is a minimal observed closure under the tested boundaries, with conservative scope at other phases.

### Live controller and fresh-process replay reconstruction

**VERIFIED_DIFFERENTIAL** The [controller probe](../../tools/native_ready/determinism/controller.py) runs the same semantic script through the original AD15 DOS game and SDL3 at 20 Hz. It records actual mouse steering, two nonzero backward seeks, Continue Driving with truncation, and a replay save. After staging, every one of the 678 committed controller rows matches across consumed input, demand and recorded extent, checkpoint index, true elapsed frame, Kevin bytes, and all 1,120 core bytes. The two saves are byte-identical. Both programs then load their own save in fresh processes and agree on every one of the 637 reconstructed commits.

The original commits 50 staging steps and the native manual-clock run commits 51 in this script. The first 50 core images match. DOS and SDL3 deliver the mouse-device selection and the stage-exit click at different points relative to the timer callback. The native loop had also carried the staged recorded count into the first live input, producing recorded count 52 for frame 1 in the failing control. The port now clears the recorded extent at the three stage-to-live reset sites. The divergent staging count stays visible in the report. [Boundary states and original capture identity](data/controller-closure.json).

**VERIFIED_MACHINE** The same tool records the intro logo field store, the first commits of a short neutral-to-throttle replay, and the 10 Hz resource arena. Optional runs trace the attract demo after the menu timeout and complete the staged gate approach without driving input. [Worked first commits](simulation-boundary.md#worked-first-commits-on-default), [10 Hz rollover](replay-model.md#10-hz-checkpoint-writes-and-rollover).

```powershell
$work = 'build/workers/nr-closure'
$env:PYTHONPATH = '.;build/python'
python port/build.py build --build-dir "$work/sdl3"
python -m tools.porting.dosbox_observer.build --out "$work/observer"
python -m tools.native_ready.determinism.controller "$work/capture" --exe "$work/sdl3/stunts.exe" --dosbox "$work/observer/dosbox-x.exe" --demo --natural-stage
python -m tools.native_ready.determinism.checkpoint_window --output "$work/checkpoint-window.json"
python -m unittest tests.test_native_ready_determinism_controller -v
```

The controller requires the local pinned DOS assets and observer prerequisites. GDB defaults to the MinGW i686 installation and can be set with `--gdb`. Native uses dummy SDL drivers and an active logical driver with a null sink. The DOS observer reads the locked routine sites and adds no simulation or controller writes beyond the inherited startup controls. The native debugger only observes. Both produce larger traces under the chosen capture directory.

## Cross-object reads and port parity

The Win32 compatibility overlay now makes the following inputs explicit. The machine references use the locked load image or the DOSBox-X observer. The Win32 observations use the isolated PE build, its generated overlays, or bounded runtime probes. The historical sources are unchanged by this follow-up.

1. **10 Hz steering — VERIFIED_DIFFERENTIAL.** Locked `dosteering` reads DS:0688/0689 for the final two entries in the 240+ mph row. These are FF and 00 from the first divisor word (255). The 62-element native array formerly ended before those bytes. The isolated PE probe observed [0, +1, 0, 0] from padding. The generated view now has an explicit 64-element table and the production routine returns [0, +1, −1, 0] in that bucket. A native engine should define a complete speed-indexed table.
2. **Water grip — VERIFIED_SOURCE, VERIFIED_FORMAT, and native routine check.** At surface code 5, `dohandling` reads SIMD+0xBE, immediately beyond `sliding[4]` and within `simd_unk3`. All eleven stock car records contain zero there. The native layout preserves that offset, now asserted at compile time. The generated step reads the signed little-endian word through the owning byte field. A mixed-wheel native case with a nonzero water word confirms that it contributes to total grip. A clean engine should deserialize six grip classes explicitly.
3. **Zero-vector polar angle — VERIFIED_MACHINE and VERIFIED_SOURCE.** The callee at 0x1EA4E returns incoming AX at (0,0). The generic native helper used zero. The menu preview passes a fixed (?840, 2880) pair, so that call cannot reach zero. Most race call sites already place an axis delta in AX, which gives zero for the singularity. This covers the player's route calls, the opponent's route-bearing update, `move_on_plane`, the three wheel-orientation calls, chase tracking, replay-control direction, the final view bearing/elevation, intro/blimp view and sky/culling calculations. The third `getpinfo` polar call is gated by a nonzero radius. The two other `getpinfo` calls have an axis calculation in AX. `inthypot` uses zero-vector magnitude zero in the port. The steering call in `moveopponent` (0x4A93), the intermediate orbit bearing in `drawworld` (0xA290), and the heading in `INIT_OBJECTS_BUFFER` push coordinates from memory immediately after `mat_vec`. Those calls now explicitly reconstruct the AX value left by the last matrix product. It is the coefficient _33 if the product was bypassed, otherwise the low word of the signed product shifted left twice. The native test checks both residue cases. A clean engine should define an explicit steering/camera rule at the singularity and keep the original residue convention only for classic parity.
4. **Camera-plane scratch — VERIFIED_SOURCE, supported by the native presentation matrix.** The in-race camera calls `getpinfo` and can call `move_on_plane`. It writes the most recent plane outputs, `g_planidx2`, `tvec2`, and the transform/steering scratch before computing its corrected eye. At the next `movecar`, the body overwrites `car_roty_pln`, `pln_rotate_z`, `car_rotate_xc` and the car matrix, sets `g_planidx2 = -1`, and provides `tvec2` and `frwhl_angadjusted` before using `move_on_plane`. Each subsequent wheel query runs `getpinfo` before consuming that query's plane, origins, wall and surface outputs. On the outside-track path the neutral plane selector bypasses the stale element-origin values. The shared rotation matrix caches are regenerated by a changed angle and can be reused at the same angle. The camera step therefore changes scratch and cache residency without supplying input to the next normal car update. The fixed-tape matrix and a dedicated camera/disabled-driver test agree in raw core bytes. A native engine should use per-query plane results and private camera scratch.
5. **Opponent route costs — VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL.** At 0x1183E and 0x118EA–0x118F9, route search starts from `sped` and indexes by the effective element code. The first 16 bytes belong to `sped`. Later bytes initially come from the remaining decoded archive, including the two result strings. Beyond the archive are remnants of the packed file. DOS `lib/fileio.ASM:_loadpacka` puts that input at `16 * (ceil(decoded/16) + 4 - ceil(packed/16))`, decompresses over its low end, then shrinks the allocation. The captured remainder agrees byte for byte with that formula in every stock opponent capture and the PC15 OPP1 control. The following bytes in the captured window are uniformly 9. Native first-fit `loadpacka` places input and decoded output in separate allocations and frees input, so it formerly read other allocations or padding. For example, at code 186 OPP3 saw 9 in DOS and 40 in the native baseline. The port now builds a bounded table from the archive and surviving packed overlap, with 9 as an explicit policy beyond those two sources. Car target speed still uses the separate 16-byte `opponent_spd_tbl`. A clean engine should use an explicit routing weight table. Preserve this data-derived table for classic comparisons. The 9-fill applies to fresh launches. A full pause-menu replacement from FAST with matching COUN or JAGU cars to DEFAULT with matching PMIN cars instead reads the prior `car2` copy, at offsets 2401 and 1953 respectively. The production port retains that owned span before release and projects it from the checkpoint-relative paragraph layout, using those bytes only when the interval is verified to survive the intervening writes. The COUN route retains successor 10 and the JAGU route takes 59; the JAGU correction matches all eight prior states and all 650 target states, including the former divergence at state 321. The in-place PMIN recompile reads high-arena zeros under both measured DOS profiles; the native fallback still uses 9 for that unowned tail, so 157 costs differ while the selected lap and all 50 measured states agree. Unsupported allocation histories retain the same fallback. A clean replay snapshot can preserve the resolved 256 costs or the selected route. See [Route costs and preparation histories](route-heap.md).
6. **Last-row auxiliary geometry — VERIFIED_MACHINE and native routine check.** In `getwpinfo`, the two-row child on track row 29 reads `r_zp[30]`, the low word of `chhtsample` at DGROUP:81B8. The machine fixture moves both auxiliary Z points by 512 when that offset changes from 128 to 640. At the sampled stock race start the slot is zero. AD15's preceding title resource gives 0x0902 and PC15 gives zero. The Win32 baseline read a two-word zero-initialized gap after its array. The port now keeps the resource-relative CHHT word when `init_audio_resources` maps an archive and explicitly uses it for the row-29 case. `getpinfo` wheel-contact placement is a separate query. A clean engine should specify boundary geometry in map coordinates, with the audio-offset rule confined to classic compatibility.
7. **Missing primary successor and wrapped route word — VERIFIED_MACHINE, VERIFIED_DIFFERENTIAL.** The compiler corpus has 15 primary dead ends across CTRACK10, HELL2, HELL3 and HELL4. At load 0x078CF, `findcar` reads `mark[-1]` at BP−0x5A3. The adjacent temporary's high byte starts at zero for a valid coordinate. Visiting the pseudo-node at 0x0793D or popping a fork at 0x078E9 makes it nonzero on the observed stack. The port gives this marker its own byte and takes row, column, road and alternate values from the actual owning track spans. If the pseudo-node advances, offset arithmetic at 0x078B9–0x078C5 reads `trakdata:FFFE`. In ZCT076 that word is zero, letting the search reach node 40 and earn the finish at frame 2605. In ZCT069 it is 247. The loaded DOS resource descriptor places the word at byte 0x1DCE of the PMIN dashboard. The native dashboard has the same bytes at that offset, although it lives elsewhere in the native heap. Forcing zero there produced a 720-frame penalty at replay frame 155, where DOS applied 6,720. The port now projects the original paragraph counts of the race resources and reads only inside the identified owning span. It bounds node and fork indices and terminates invalid links. A primary-only fixture without the companion spans still returns recovery penalty −2. A clean engine should represent missing edges and recovery explicitly and avoid reading any neighboring object.
8. **Checkpoint capacity at 10 Hz — VERIFIED_MACHINE, VERIFIED_SOURCE, and native replay check.** The original requests 22,400 bytes of CVX data, rounded to 22,416 by `resmem`. The first 10 Hz write beyond 20 slots is at input frame 6000. The stride is 1,120 bytes, so 1,104 bytes of that first extra checkpoint lie beyond the paragraph allocation. The previous port also used a 22,416-byte live arena allocation. In the probed stock 10 Hz setup the first out-of-bounds slot would overwrite the first 1,104 bytes of ADENG1.VCE. Subsequent slots also reach the LED font, car geometry, engine bank, dashboard and windows. The allocation addresses were read before stepping to avoid performing the overwrite. The generated view keeps the existing 20-slot arena reservation and uses distinct storage for slots 20–39. Reset clears validity across both banks. Seek and rolling use the same accessor with a rate-specific limit. A 6,302-step 10 Hz replay passes both the twentieth and twenty-first boundaries. A clean engine should size the ring from the retained tape span and interval. The effects of overwriting unrelated original memory are outside the bounded port behavior.
9. **Disabled audio startup — VERIFIED_SOURCE and native replay check.** The old `none` backend was inactive but advertised the NO file prefix. Stock asset loading waited for missing banks. `port/audio.c:audio_load_driver` now selects the stock AD resource prefix for the inactive backend only. AD15 and PC15 retain their own selection and output logic. A stock unaliased replay reaches gameplay with no device samples and agrees with normal playback in raw core.
10. **RLE boundaries — VERIFIED_MACHINE and native codec checks.** `lib/fileio.ASM:_file_decomp_rle` reads the four-byte encoded count at offset 4 and its run pass counts input bytes. Sequence repeat values 0 and 1 expand to 256 and 257 copies. Native formerly used a three-byte count for the sequence path and stopped runs upon producing the advertised output. It now consumes the declared input span, including trailing empty runs, and rejects overruns or inconsistent produced sizes. For existing native direct streams that omit the count (zero), it uses the remaining bounded input span. This compatibility rule preserves the existing synthetic resource loader case. A clean decoder should distinguish encoded length, produced length and optional extensions.
11. **Portable sound observer include — VERIFIED_SOURCE and native object check.** The generated overlay includes `<sound_record.h>` through the existing ordered port include path. It no longer embeds the checkout location in the directive. Recompiling the same three overlay translation units with the old absolute spelling and the stable spelling produced byte-identical objects with and without debug information. The comparison covers complete object contents, including relocations. A clean engine should keep header lookup in the build configuration.
12. **Unwritten wheel heights and word-width shock — VERIFIED_MACHINE, VERIFIED_DIFFERENTIAL.** ZCT049 enters the fifth wall pass at load 0x05145 before reaching the normal stores at 0x056F9 for wheels 1–3. The original `calcrpm` call at 0x07F54–0x07F5D and the saved SI at 0x07FDD leave the height words `(10999, -11342, 13287, 81)` at entry. Wheel zero is overwritten with zero. At 0x08771–0x08779 `doshock` triples the height in a word and arithmetically shifts twice. For −11,342 the low signed word is 31,510, so the resulting change is 7,877. The port passes the observed caller inputs explicitly and uses a word-width multiply and shift. The locked and native frame 899 agree on suspension `(256, 8261, 384, 384)` and position `(1100543, 25751, 427269)`. This is a separate defect from the route-guidance and finish divergence fixed by item 7. A clean engine should commit a defined contact result for every wheel, including when wall resolution runs out of retries.
13. **Opponent limit comparisons — VERIFIED_MACHINE, VERIFIED_DIFFERENTIAL.** At load 19,406–19,444, `moveopponent` compares speed as an unsigned word against a wrapped `limit - 0x100` and `limit + 0x300`. The two threshold equalities select neither pedal. Input mode 2 uses 0x4000. The old signed native comparison selected braking at otherwise accelerating high-bit limits. The port now performs both truncations before comparison and converts the limit byte to unsigned before widening. The native PE test breaks at the actual `doengine` call and checks the same thirteen branch cases as the original instruction test. A clean engine should specify the Q8 threshold widths and comparisons in the opponent policy.
14. **Audio track end — VERIFIED_MACHINE and native routine check.** At load 164,857–164,881, `audio_map_song_tracks` uses the address of the pointer variable, adds the returned low word to the previous offset, then keeps the segment. Its track-end offset is therefore twice the allocation-relative FAR offset modulo 65,536. The host pointer representation formerly supplied the addition and could run off `s_dos_memory`. The port projects the original offset using the owning allocation, checks the numeric track end when starting events, and bounds the directory, header, event and relocation reads and writes by that allocation. A started event can finish within the owned span. The native test checks the wrapped, straddling and truncated cases. A clean engine should decode tracks to owned event records with declared lengths and explicit reference IDs.

15. **Zero-step wheel angles — VERIFIED_MACHINE, VERIFIED_DIFFERENTIAL.** The previous moving step, the other car, drawing and even a timer interrupt can supply the words read by `movecar`. The classic port carries two arrays of four words and applies the measured synchronous writes in call order. [Wheel stack history](#wheel-stack-history) gives the offsets, both replay epochs and a counterexample to any rule based on simulation state alone.

### Opponent capture bounds

| Archive | Decoded bytes | sped offset | Packed start in DOS temporary allocation | First byte after the shifted packed data, relative to sped |
| --- | ---: | ---: | ---: | ---: |
| OPP1 | 1882 | 1849 | 688 | 93 |
| OPP2 | 2003 | 1961 | 752 | 112 |
| OPP3 | 1462 | 1422 | 528 | 99 |
| OPP4 | 2019 | 1969 | 720 | 123 |
| OPP5 | 1888 | 1843 | 688 | 101 |
| OPP6 | 1937 | 1885 | 704 | 116 |

The read locations were established in DOSBox-X by recording the far archive segment at `closeresource`, matching the same call ordinal to the archive header, and sampling 256 bytes from its speed chunk before close in a second run. The native pre-change window was read at the corresponding `closeresource` call under GDB. The new production table matched all 256 observed DOS values for each of the six archives. The 9-fill observation is scoped to these stock race loads, not a guarantee about arbitrary DOS allocation histories. No captured asset bytes are included in source or tracked evidence.

### Reproducing the follow-up

```powershell
$work = 'build/workers/nr-determinism'
python port/build.py build --build-dir "$work/parity-sdl3-accept"
$env:STUNTS_TEST_EXECUTABLE = (Resolve-Path "$work/parity-sdl3-accept/stunts.exe").Path
python -m unittest tests.test_native_ready_determinism_parity tests.test_native_ready_determinism_resource_parity -v
python "$work/original-dead-end.py"
python "$work/native-dead-end.py"
python "$work/original-segments.py"
python "$work/original-values.py"
python "$work/native-route-neighbours.py"
python "$work/native-route-fixed.py"
python "$work/checkpoint-overlap.py"
python "$work/sound-include-parity.py" --debug
```

The two DOS capture scripts use the existing sealed observer at `build/workers/replaycorpus/observer/dosbox-x.exe`, and the native baseline probes use the earlier isolated build in `$work/sdl3`. The port gate runs in a private source mirror with the isolated executable placed at the test suite's conventional path in that mirror.

## Round 3 replay corpus

These are the historical results before parity item 15. The first-epoch angle tuples below describe the initial replay scan. The subsequent playback can have different writers at the same frame.

**VERIFIED_DIFFERENTIAL.** The sealed sweep compares the two complete epochs of each replay by frame and checks all 1,120 bytes of `GAMESTATE` at each frame. It reuses the original captures from `nr-coverage` and the two earlier pilots from `replaycorpus`. The manifest checks the locked image, replay and input script hashes before the port runs. The comparison preserves its independent raw sound report, including divergences in driver request counts and timing.

| Cohort | Complete workloads | Compared steps | Byte-exact steps | Fully byte-exact workloads |
| --- | ---: | ---: | ---: | ---: |
| Cumulative corpus | 25 | 93,192 | 72,487 | 22 |
| Diagnostic repeats | 4 | 4,636 | 4,636 | 4 |
| All comparisons | 29 | 97,828 | 77,123 | 26 |

The Jaguar impact, both ZCT076 tapes and the ZCT069 penalty now match in both epochs. ZCT071 matches end to end. ZCT074 and ZCT077 pass their former high-bit speed-limit divergences and expose later contact differences. The LM02 cars reach the original car-contact and crash event at frame 1021.

**VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL.** The three remaining first state divergences share one cause. At load 0x04FBB, `movecar` writes `wheelAngle[4]` only when its integer movement step is nonzero. Its plane corrections at 0x058A3, 0x059CF and 0x05B7D can read those words at zero movement, using the DOS stack's previous contents. The earlier native build read the previous contents of a different stack layout. Supplying the four measured original words in GDB made all 1,120 bytes of the first divergent native state agree in each replay, with every prior frame in each probe already equal. The original probe frame labels are taken before the update and the native breakpoint uses the observed `core.game_frame` at entry to `movecar`.

| Replay | First frames, epochs 1 and 2 | First changed field | Classification and observed cause boundary |
| --- | --- | --- | --- |
| ZCT053_28ALANCHUYTRIX | 2992, 2992 | `playerstate.car_posWorld1.x` | Uninitialized historical data affects gameplay. DOS retains `(32,32,0,0)` from input 2984 at SS:CA46. The player crosses plane 0 and uses angle 32 with a 64-unit vector. |
| ZCT074_03KRYSTOFF | 538, 538 | `opponentstate.car_posWorld1.x` | Uninitialized historical data affects gameplay. DOS reads `(-2,-2,0,0)` at SS:CA5A and applies two 64-unit corrections to the opponent's front wheels. |
| ZCT077_01CTG | 1053, 1054 | `opponentstate.car_posWorld1.x` | Uninitialized historical data affects gameplay. DOS reads four angle words of 75 at SS:CA5A and applies a 64-unit plane-292 correction before a zero-length movement. At the second epoch's first difference the same slots contain `(0,0,76,8)`. Substituting that set also recovers the first differing state. |

The corpus JSON lists the sound target and raw driver request divergences for each tape. In all 29 tapes the first target difference is the ninth word, with the other eight equal. The raw request stream first differs by a missing or extra poll in 26 runs. Two short opponent controls first differ in other callback requests and one replay agrees in the raw requests. The combined sound comparison reports a difference in all 29 runs.

### Reproducing Round 3

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$work = 'build/workers/nr-determinism'
python -B port/build.py build
python -B "$work/stage-round3.py" "$work/repro-round3"
$replays = Get-Content "$work/repro-round3/replays.json" -Raw | ConvertFrom-Json
python -B -m tools.native_ready.coverage.sweep --out "$work/repro-round3" --dosbox build/workers/replaycorpus/observer/dosbox-x.exe --port-exe build/sdl3/stunts.exe --jobs 3 --timeout 450 @replays
python -B "$work/summarize-round3.py" "$work/repro-round3"
$env:STUNTS_TEST_EXECUTABLE = (Resolve-Path 'build/sdl3/stunts.exe').Path
python -B "$work/round3-focused.py"
python -B tools/validate.py --tests port --no-proof --jobs 2
```

The sweep exits nonzero when an independent state or sound comparison differs. Its outputs include complete state axes, per-case sound and field differences, and first divergences by epoch. The diagnostic probes `probe-zct069-route.py`, `probe-zct069-native.py`, `probe-zct053-stack.py` and `prove-wheel-residue.py` under the same scratch directory use the already staged corpus inputs. The last two take a replay selector of `zct053`, `zct074` or `zct077`. The stack probe also accepts `plane` or `contact` to capture the original correction calls. Use a fresh output directory for each original capture.

During the source-name promotion, `run-promoted-sweep.py` accepts the same sweep arguments and loads the pending coverage catalog reader from scratch. Both catalog spellings produce the same 215 model values. Once the staged reader is integrated the ordinary module command above accepts either spelling.

On the promoted-source build, the concurrent DEFAULT and ZCT053 pilot attempts stopped at the host tick watchdog after 11,493 and 12,910 native states. The serial retries completed both axes and reproduced the table totals and all first state divergence frames. `summarize-round3.py --retry-sweep` uses the full retry captures and records the watchdog attempts in the same JSON.

Build `$work/round3-sdl3` with `python -B port/build.py build --build-dir "$work/round3-sdl3"` to supply the debug PE and generated source for the native debugger probes. Run `python -B "$work/prove-wheel-residue.py" zct077 epoch2` for the second-epoch correction.


## Wheel stack history

**VERIFIED_MACHINE and VERIFIED_SOURCE.** In `game/carsim.c:movecar` the gate at load 0x0510B tests the integer displacement. `spd` is `car_speed2 * 0x580` divided by 0x1E00 at 10 Hz or 0x3C00 otherwise. Thus even a nonzero unsigned Q8 speed can take the zero branch (0–5 at 10 Hz, 0–10 at 20 Hz). On a moving step 0x04FBB writes four words. The rear pair gets `car_36MwhlAngle`. The front pair subtracts the arithmetic quarter of `car_40MfrontWhlAngle` when `car_sumSurfAllWheels` is nonzero. On the zero branch none of these writes happens. The signed angle for wheel `w` still comes from `SS:[BP - 0x140 + 2*w]`. The plane correction length is 64 at 0x058A3, `spd` at 0x059CF and the calculated remaining distance at 0x05B7D. Only the middle path necessarily gives zero displacement at zero step.

**VERIFIED_MACHINE and DERIVED.** Addresses below are hexadecimal load-image offsets. The stock observer loads at 0824h with SS = DGROUP = 339Bh. The frame number is the incremented `core.game_frame` at 07079, one greater than the input index. The watch reconstructs the last writer of each byte in access order and checks the value actually read. Each table row gives the four resident words, including slots the correction did not consume.

| Replay and frame | Epoch | Four words in wheel order, hex | Last writers in the same order |
| --- | --- | --- | --- |
| ZCT053 2992, player | 1 | `0020 0020 0000 0000` | 04FBB at 2985 |
| ZCT053 2992, player | 2 | `013F 0000 CA9A 131F` | 21834, 2182C, 217B2, 1607A at 2991 |
| ZCT074 538, opponent | 1 | `FFFE FFFE 0000 0000` | 04FBB at 532 |
| ZCT074 538, opponent | 2 | `77DD 03D6 42EC 1CFA` | 1608F, 16042, 1601B, 162C5 at 537 |
| ZCT077 1053–1054, opponent | 1 | `004B 004B 004B 004B` | 04FBB at 1048 |
| ZCT077 1053–1054, opponent | 2 | `0000 0000 004C 0008` | 1EB71, 1EB74, 16381, 16380 at 1052 and again at 1053 |

**VERIFIED_MACHINE and DERIVED.** The following call depths account for these writes. A far return address occupies four bytes, including the near calls preceded by `push cs`. Each callee also pushes BP.

- `movesim` has BP CBFC. Four bytes of locals and two saved registers leave SP CBF4. The calls at 070CB and 070D9 pass one and zero words respectively, so `moveplayer` and `moveopponent` have BP CBEC and CBEE. Their locals occupy 52h and 40h bytes. Each saves two registers, passes five words and calls `movecar` at 07293 or 04C39. This gives BP CB86 and CB9A, with angle arrays at CA46 and CA5A.
- The opponent's `oldWhls` starts at BP−176h. At offset 22h the high word of wheel 2's old Z and the low/high X and low Y words of wheel 3 cover CA46–CA4D (05108, 050DE, 050E0, 050F1). In the other direction the player's `localPlane` at BP−134h spans CA5A–CA61 with coefficients 4–7, counting from zero. The plane copy at 05804 or `xformy` called at 052F5 can replace these words. In ZCT074 epoch 1, the copies at frames 685, 734, 916 and 919 supplied the nonzero-length corrections at 696, 909, 917 and 923 respectively. At 923 wheel 3 consumed E66D (−6547).
- `game/render.c:drawworld` has BP CBF8. Its 154h bytes of locals and two saved registers leave SP CAA0. At 0B079 `DRAW_OBJECTS` sets BP CA9A. A solid face calls `drawpolypt` with three words at 1607A. The return IP 131F, saved BP CA9A and `polycmn` clip limits at BP CA4A leave the player tuple above. The inclusive right limit is 319 after `clippix(0,320,...)`. The opponent slots receive the last pattern temporary (1608F, retained across later solid faces), end offset of the last polygon's point array (16042, pool offset + 6 + 4 per point), and its segment (1601B, 42EC in this AD15 layout). Secondary fill stores twice the material index at 1611D.
- The earlier call at 0A504 to `INIT_OBJECTS_BUFFER` sets BP CA90. Its second `makematrix` at 14E5C has BP CA70. With at least two active axes, `transmult` saves SI (Z/X/Y bits 4/2/1), BP and the far return over CA5A–CA61. The saved CS at CA60 is 0824h + 14D6h = 1CFAh. It survives at ZCT074 playback 933 (162C5) and in the 31,000-cycle control at 938 (16355). At 938 the saved SI of 7 also survives at CA5A (229F5). A sloping dirty horizon can replace CA60 with `rc.top` (0C7AD).
- In the dirty-rectangle crash path `mergezones` already has two arguments live at 0C153. `crack` gets BP CA90. Its final stroke at 0D6FD gives `preRender_line` BP CA62 and a 1Ch-byte descriptor at CA46. `clipline` stores the clipped row counts at CA5A/CA5C, both zero for this stroke. The last `zonecheck` at 0D787 has BP CA68. Its saves at 16380/16381 leave DI at CA60 and SI at CA5E. SI is the final crack index, `total_lines - 1`. DI is the normalized far offset of the crack resource, the low nibble of its offset in the paragraph-aligned archive (see `lib/fileio.ASM:_locate_shape_fatal`). In ZCT077 wheel 0 takes the 64-unit path at 1053 and wheel 2 at 1054, explaining why playback first diverged one frame later.

### Timing counterexample

**VERIFIED_MACHINE.** In ZCT074 playback between frames 923 and 924, the 30,000-cycle watch records `lib/timerint.ASM:_timer_intr_callback` saving DS, ES, AX and BX at 2032A–2032D. SP is CA62 on entry. The register pops leave the bytes in memory. At emulated 51905.708633 ms the ES push writes 7F6B to CA5E. At 51907.997833 ms 058A3 reads it for wheel 2's 64-unit correction on plane 15. The other three wheels read through 059CF with length zero. A wider watch shows `fortextxy` updating its glyph row at 23807 immediately around the interrupt. The 30,001-cycle control also reads 7F6B. At 31,000 cycles the last writer of CA5E is instead 1601B, with 42EC. The two originals have identical first epochs and identical playback states through 923. Their first differing state is 924. Opponent position is `(843291,27207,490887)` at 30,000 and `(843302,27212,490890)` at 31,000.

**VERIFIED_DIFFERENTIAL.** The port uses `port/classic_wheel.h`, `port/classic_parity.py:wheel_scratch` and the existing bounded line clipper in `port/sprite.c`. The compatibility state starts at zero in `initsim`, tracks the synchronous producers above and converts each read from its 16-bit representation. It stores numeric DOS words outside `GAMESTATE` and never reads a host stack slot. The loader and polygon segments are fixed to the measured stock profile. There is no host timer injection or replay-specific override.

| Original capture | Epoch 1 exact / total | Epoch 2 exact / total | First mismatch |
| --- | ---: | ---: | --- |
| ZCT053, 30,000 | 11,989 / 11,989 | 11,989 / 11,989 | none |
| ZCT074, 30,000 | 1,843 / 1,843 | 923 / 1,843 | playback 924 |
| ZCT074, 31,000 | 1,843 / 1,843 | 1,843 / 1,843 | none |
| ZCT077, 30,000 | 1,101 / 1,101 | 1,101 / 1,101 | none |

Every comparison checks frame order and all 1,120 state bytes. In a separate diagnostic build substituting only the saved ES for that single wheel-2 read restored all 3,686 states against the 30,000-cycle capture. The alternate clock and the substitution are controls. The 920 differing states in the standard comparison remain failures. No renderer or sound equality is implied.

### Reproducing the wheel experiment

Use the packed Round 3 originals, local Zak replays and the observer build from the replay corpus. The probe captures one bounded DOSBox-X process at a time when a watch directory is missing. Supply a fresh native output directory with `--exe`. Omit `--exe` and `--dosbox` to inspect existing traces. Each printed word is `value@writer/frame`. The combined command exits 1 on the known 30,000-cycle mismatch. Running with only `--watches` and `--references` checks the original evidence separately.

```powershell
$w = 'build/workers/nr-stack'
$env:PYTHONPATH = '.;build/python'
python -B tools/context.py update_player_state --asm --callers
python -B tools/context.py get_a_poly_info --asm
python -B port/build.py build --build-dir "$w/proof"
$env:STUNTS_TEST_EXECUTABLE = (Resolve-Path "$w/proof/stunts.exe").Path
python -B -m unittest tests.test_native_ready_stack_wheel -v
python -B -m tools.native_ready.stack.probe --references build/workers/nr-determinism/corpus-round3 --watches "$w" --dosbox build/workers/replaycorpus/observer/dosbox-x.exe --native "$w/repeat" --exe $env:STUNTS_TEST_EXECUTABLE
```

## Native recommendation

Define the zero-step wheel angle explicitly in a clean engine. A simple choice is to apply the same steering calculation at every speed. For classic-exact replay retain the eight scratch words across steps and checkpoints, replay the measured writes in order and include the observed asynchronous writes when available. Keep any recorded interrupt input tied to its original execution profile.

Make frame commit a distinct operation with a fixed input byte and explicit RNG. Run both player and opponent in the proven order from [simulation-boundary.md](simulation-boundary.md). Publish separate immutable gameplay and presentation snapshots. Serialize mode-specific controller state, preserve the original normalized tape, and keep a raw comparison to the sealed machine oracle for cases needing historical slot and byte parity. Use full bank logic with a null sink as the ordinary unattended reference. Keep the driver-disabled probe as its own configuration.

## Remaining unknowns

- **UNKNOWN** The exact original input-to-presentation coupling with physical clocks and inactive-to-active controls is outside these fixed-tape runs. The stock and opponent comparisons vary only presentation under manual clock control. Historical IRQ and step regressions cover independent fixtures and expose clock-specific divergences. Matching recorded inputs and entry seed is safe for classic reference runs, and original wall-clock/joystick characterization remains a separate milestone.
- **UNKNOWN** A complete session snapshot with pending analog input, compacted history or modal UI state remains open. The controller trace measures the supported live path and reconstructs its save through the classic file loader. The guarded compaction and phase-omission probes exercise those operations separately. An arbitrary snapshot round trip across compaction with an occupied input-ring slot would test the combined dependency. Preserve the controller, queue and ring while exact full-session restoration remains a target.
- **UNKNOWN** The experiment supports software/dummy presentation. It did not vary real monitor refresh scheduling, physical audio devices or OS timing under load. A fixed replay plus host timing and audio captures on those devices would close this. The immutable frame handoff and normalized tape remain the safe boundary for native hardware drivers.
- **UNKNOWN** Unobserved stack writers after seeking, other draw paths and different loader or interrupt schedules can affect zero-step contact. The two ZCT074 clock profiles and the single-read intervention establish that simulation state alone cannot select the original result. The port's zero reset and synchronous projections cover the measured paths. A raw eight-word snapshot is safe to carry but cannot predict future asynchronous writes. Trace the affected SS ranges on new failures and record interrupt writes or reproduce the original CPU schedule for strict parity. This limits general classic replay and resume guarantees. It does not block a clean engine with a defined zero-step rule.
- **UNKNOWN** The `findcar` projection covers the observed low-arena race resource order. The original can read padding, released resources, or marker bytes outside the compiled route count for different allocation histories. The port stops at the supported table extent and routes an exposed pseudo-node through bounded player recovery. Varying driver profile, car pair, race reload order and track layout under the original observer would delimit further classic cases. A clean route representation with explicit missing links is safe without reconstructing the allocator side effects.
- **UNKNOWN** The general unwritten wheel-height inputs cannot be derived from `GAMESTATE` alone. ZCT049's call sequence and saved SI are measured. Other ground-contact and replay call stacks can leave different words, so the port's explicit initialization is a bounded compatibility policy in the unmeasured paths. Capture the writer and retry boundaries whenever a new replay first takes the fifth-pass exit. A clean engine can define all four wheel results and include those results in its simulation contract.
