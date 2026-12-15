# Determinism experiments and headless simulation

This document records the fixed-input reference, the presentation and checkpoint experiments, and the scopes in which their results apply.

## Running the reference

Build once into the worker directory. Each run takes a local replay, copies the installed asset set into an isolated run directory and uses the existing replay-file menu and loader. The harness pins the startup seed (default 1), then explicitly sets the six Kevin bytes at the initialized race boundary (default `010203040506`). The normal build defaults and original executable are independent of these opt-in hooks.

```powershell
$work = 'build/workers/nr-determinism'
python port/build.py build --build-dir "$work/sdl3"
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/example" --steps 620 --save-at 580
python -m tools.native_ready.determinism run assets/DEFAULT.RPL "$work/resume" --steps 620 --load "$work/example/snapshot.bin" --restore race
python -m tools.native_ready.determinism compare "$work/example/steps.jsonl" "$work/resume/steps.jsonl" --start 581 --profile continuation
python -m tools.native_ready.determinism hashes "$work/example/steps.jsonl"
```

- `--mode direct` uses SDL event/timing services at boot and creates no SDL window. After replay setup it calls the actual `movesim` entry for each tape byte, with no machine tick grants between steps. `--mode race` starts normal timer-driven replay at frame zero and leaves guest rendering and presentation active by default. `--mode stage` reproduces the gate approach of the inner step using the original staging offset. Supply zero inputs to observe automatic staging. It stops at its requested step boundary before handing control to the outer race loop.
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

## Cross-object reads and port parity

The Win32 compatibility overlay now makes the following inputs explicit. The machine references use the locked load image or the DOSBox-X observer. The Win32 observations use the isolated PE build, its generated overlays, or bounded runtime probes. The historical sources are unchanged by this follow-up.

1. **10 Hz steering — VERIFIED_DIFFERENTIAL.** Locked `dosteering` reads DS:0688/0689 for the final two entries in the 240+ mph row. These are FF and 00 from the first divisor word (255). The 62-element native array formerly ended before those bytes. The isolated PE probe observed [0, +1, 0, 0] from padding. The generated view now has an explicit 64-element table and the production routine returns [0, +1, −1, 0] in that bucket. A native engine should define a complete speed-indexed table.
2. **Water grip — VERIFIED_SOURCE, VERIFIED_FORMAT, and native routine check.** At surface code 5, `dohandling` reads SIMD+0xBE, immediately beyond `sliding[4]` and within `simd_unk3`. All eleven stock car records contain zero there. The native layout preserves that offset, now asserted at compile time. The generated step reads the signed little-endian word through the owning byte field. A mixed-wheel native case with a nonzero water word confirms that it contributes to total grip. A clean engine should deserialize six grip classes explicitly.
3. **Zero-vector polar angle — VERIFIED_MACHINE and VERIFIED_SOURCE.** The callee at 0x1EA4E returns incoming AX at (0,0). The generic native helper used zero. The menu preview passes a fixed (?840, 2880) pair, so that call cannot reach zero. Most race call sites already place an axis delta in AX, which gives zero for the singularity. This covers the player's route calls, the opponent's route-bearing update, `move_on_plane`, the three wheel-orientation calls, chase tracking, replay-control direction, the final view bearing/elevation, intro/blimp view and sky/culling calculations. The third `getpinfo` polar call is gated by a nonzero radius. The two other `getpinfo` calls have an axis calculation in AX. `inthypot` uses zero-vector magnitude zero in the port. The steering call in `moveopponent` (0x4A93), the intermediate orbit bearing in `drawworld` (0xA290), and the heading in `INIT_OBJECTS_BUFFER` push coordinates from memory immediately after `mat_vec`. Those calls now explicitly reconstruct the AX value left by the last matrix product. It is the coefficient _33 if the product was bypassed, otherwise the low word of the signed product shifted left twice. The native test checks both residue cases. A clean engine should define an explicit steering/camera rule at the singularity and keep the original residue convention only for classic parity.
4. **Camera-plane scratch — VERIFIED_SOURCE, supported by the native presentation matrix.** The in-race camera calls `getpinfo` and can call `move_on_plane`. It writes the most recent plane outputs, `g_planidx2`, `tvec2`, and the transform/steering scratch before computing its corrected eye. At the next `movecar`, the body overwrites `car_roty_pln`, `pln_rotate_z`, `car_rotate_xc` and the car matrix, sets `g_planidx2 = -1`, and provides `tvec2` and `frwhl_angadjusted` before using `move_on_plane`. Each subsequent wheel query runs `getpinfo` before consuming that query's plane, origins, wall and surface outputs. On the outside-track path the neutral plane selector bypasses the stale element-origin values. The shared rotation matrix caches are regenerated by a changed angle and can be reused at the same angle. The camera step therefore changes scratch and cache residency without supplying input to the next normal car update. The fixed-tape matrix and a dedicated camera/disabled-driver test agree in raw core bytes. A native engine should use per-query plane results and private camera scratch.
5. **Opponent route costs — VERIFIED_MACHINE and VERIFIED_DIFFERENTIAL.** At 0x1183E and 0x118EA–0x118F9, route search starts from `sped` and indexes by the effective element code. The first 16 bytes belong to `sped`. Later bytes initially come from the remaining decoded archive, including the two result strings. Beyond the archive are remnants of the packed file. DOS `lib/fileio.ASM:_loadpacka` puts that input at `16 * (ceil(decoded/16) + 4 - ceil(packed/16))`, decompresses over its low end, then shrinks the allocation. The captured remainder agrees byte for byte with that formula in every stock opponent capture and the PC15 OPP1 control. The following bytes in the captured window are uniformly 9. Native first-fit `loadpacka` places input and decoded output in separate allocations and frees input, so it formerly read other allocations or padding. For example, at code 186 OPP3 saw 9 in DOS and 40 in the native baseline. The port now builds a bounded table from the archive and surviving packed overlap, with 9 as an explicit policy beyond those two sources. Car target speed still uses the separate 16-byte `opponent_spd_tbl`. A clean engine should use an explicit routing weight table. Preserve this data-derived table for classic comparisons.
6. **Last-row auxiliary geometry — VERIFIED_MACHINE and native routine check.** In `getwpinfo`, the two-row child on track row 29 reads `r_zp[30]`, the low word of `chhtsample` at DGROUP:81B8. The machine fixture moves both auxiliary Z points by 512 when that offset changes from 128 to 640. At the sampled stock race start the slot is zero. AD15's preceding title resource gives 0x0902 and PC15 gives zero. The Win32 baseline read a two-word zero-initialized gap after its array. The port now keeps the resource-relative CHHT word when `init_audio_resources` maps an archive and explicitly uses it for the row-29 case. `getpinfo` wheel-contact placement is a separate query. A clean engine should specify boundary geometry in map coordinates, with the audio-offset rule confined to classic compatibility.
7. **Missing primary successor — VERIFIED_MACHINE, VERIFIED_SOURCE, and native routine check.** The compiler corpus has 15 primary dead ends across CTRACK10, HELL2, HELL3 and HELL4. Original `findcar` at 0x078CF reads `mark[-1]` at BP−0x5A3, the high byte of its adjacent temporary at BP−0x5A4. That word initially holds a sign-extended cell coordinate and can later hold a stack address after a fork pop. A zero byte lets it write to that temporary and then read row, road and column bytes before their arrays. In a machine fixture with matching neighbouring tile values it returned route index −1 and penalty 0. The Win32 baseline reads EBP−0x4A0 at 0x407181, outside its initialized marker array. The new path treats the missing edge as terminal, follows pending branches if present and otherwise uses the existing recovery return. The focused case returns penalty −2 and leaves the input route index valid. A clean engine should represent missing edges explicitly and avoid falling through into adjacent route data.
8. **Checkpoint capacity at 10 Hz — VERIFIED_MACHINE, VERIFIED_SOURCE, and native replay check.** The original requests 22,400 bytes of CVX data, rounded to 22,416 by `resmem`. The first 10 Hz write beyond 20 slots is at input frame 6000. The stride is 1,120 bytes, so 1,104 bytes of that first extra checkpoint lie beyond the paragraph allocation. The previous port also used a 22,416-byte live arena allocation. In the probed stock 10 Hz setup the first out-of-bounds slot would overwrite the first 1,104 bytes of ADENG1.VCE. Subsequent slots also reach the LED font, car geometry, engine bank, dashboard and windows. The allocation addresses were read before stepping to avoid performing the overwrite. The generated view keeps the existing 20-slot arena reservation and uses distinct storage for slots 20–39. Reset clears validity across both banks. Seek and rolling use the same accessor with a rate-specific limit. A 6,302-step 10 Hz replay passes both the twentieth and twenty-first boundaries. A clean engine should size the ring from the retained tape span and interval. The effects of overwriting unrelated original memory are outside the bounded port behavior.
9. **Disabled audio startup — VERIFIED_SOURCE and native replay check.** The old `none` backend was inactive but advertised the NO file prefix. Stock asset loading waited for missing banks. `port/audio.c:audio_load_driver` now selects the stock AD resource prefix for the inactive backend only. AD15 and PC15 retain their own selection and output logic. A stock unaliased replay reaches gameplay with no device samples and agrees with normal playback in raw core.
10. **RLE boundaries — VERIFIED_MACHINE and native codec checks.** `lib/fileio.ASM:_file_decomp_rle` reads the four-byte encoded count at offset 4 and its run pass counts input bytes. Sequence repeat values 0 and 1 expand to 256 and 257 copies. Native formerly used a three-byte count for the sequence path and stopped runs upon producing the advertised output. It now consumes the declared input span, including trailing empty runs, and rejects overruns or inconsistent produced sizes. For existing native direct streams that omit the count (zero), it uses the remaining bounded input span. This compatibility rule preserves the existing synthetic resource loader case. A clean decoder should distinguish encoded length, produced length and optional extensions.
11. **Portable sound observer include — VERIFIED_SOURCE and native object check.** The generated overlay includes `<sound_record.h>` through the existing ordered port include path. It no longer embeds the checkout location in the directive. Recompiling the same three overlay translation units with the old absolute spelling and the stable spelling produced byte-identical objects with and without debug information. The comparison covers complete object contents, including relocations. A clean engine should keep header lookup in the build configuration.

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


## Native recommendation

Make frame commit a distinct operation with a fixed input byte and explicit RNG. Run both player and opponent in the proven order from [simulation-boundary.md](simulation-boundary.md). Publish separate immutable gameplay and presentation snapshots. Serialize mode-specific controller state, preserve the original normalized tape, and keep a raw comparison to the sealed machine oracle for cases needing historical slot and byte parity. Use full bank logic with a null sink as the ordinary unattended reference. Keep the driver-disabled probe as its own configuration.

## Remaining unknowns

- **UNKNOWN** The exact original input-to-presentation coupling with physical clocks and inactive-to-active controls is outside these fixed-tape runs. The stock and opponent comparisons vary only presentation under manual clock control. Historical IRQ and step regressions cover independent fixtures and expose clock-specific divergences. Matching recorded inputs and entry seed is safe for classic reference runs, and original wall-clock/joystick characterization remains a separate milestone.
- **UNKNOWN** No omission trial here proves the entire closure for pause/seek, pending analog input, dynamic race settings, a live screen transition, or long compaction. The phase and elapsed probes isolate state reads. A sustained controlled recording with in-flight analog samples, then separate two-way seeks and a fresh-process continuation, would close this. Preserve the historical controller/input and ring state conservatively if full session resumption is required.
- **UNKNOWN** The experiment supports software/dummy presentation. It did not vary real monitor refresh scheduling, physical audio devices or OS timing under load. A fixed replay plus host timing and audio captures on those devices would close this. The immutable frame handoff and normalized tape remain the safe boundary for native hardware drivers.
