# Runtime execution model for an SDL3 port

The port-layer verification contract is now [semantic game-step comparison](runtime-oracle.md#port-layer-comparison-by-simulation-step).
Original IRQ time progresses during CPU work; native time progresses at explicit
host grants, so absolute IRQ equality is not whole-game acceptance. Race input is
anchored to recorded simulation input slots and menu input to consumed-key ordinals.
The [port-layer inventory](port-layer.md) and [measured race findings](step-divergences.md)
keep changed adapters and unexercised debt separate from reconstructed game logic.

> **Correction to the earlier P2c draft:** `.DRV` entry points are called through direct far-call vectors at offsets in the loaded driver image, not through INT 60h-62h. P3a established this from the callers and all four driver images; the observed offsets and unresolved callee semantics are detailed in [audio-drivers.md](audio-drivers.md).
>
> **Editor correction:** P3c found the complete in-executable track editor in `trackedt`; see [modes-and-editor.md](modes-and-editor.md).

## Evidence convention and scope

Paths below are workspace-relative. The cited C under game/ and lib/ is the project’s accepted reconstruction for the named member; where a matching image boundary is known, its segment offset is given as an additional anchor. Accepted assembly services and image addresses are called out separately. The Restunts checkout is used only as a semantic lead where noted. Negative findings mean “not found on the inspected accepted call path,” not proof that no other executable or data file implements the behavior.

This is an executable-scoped model of the Stunts 1.1 MCGA game. The in-game track chooser, preview, and built-in track editor are in scope. A later source-backed pass in [modes-and-editor.md](modes-and-editor.md) supersedes the earlier P2c draft claim that the editor was absent: `trackedt` contains the editor loop called from the track menu. The game checks for `tedit.*` on a separate idle/demo path; that check is not evidence that the editor itself is a separate executable. Dynamic DOSBox-X observations, capture conditions and explicit measurement gaps are collected in [runtime-measurements.md](runtime-measurements.md); they are kept separate from source/image-derived behavior below.

## Execution map

| Phase or state | Observed behavior | Evidence |
|---|---|---|
| DOS entry | The image entrypoint maps to load offset 0x1CC62. RT-CRT0-startup attributes the startup block to pinned MSC 5.10 CRT0.ASM; see the qualification below. | evidence/toolchain-hypotheses.json, RT-CRT0-startup; toolchain/msc510/STARTUP/DOS/CRT0.ASM:160-276 |
| Game initialization | main calls initmodes(argc, argv), then loads main data/fonts, allocates the track/replay arena, initializes the Kevin PRNG, and enters the menu loop. | game/frontend.c:424-430, 446-500, 520-530 |
| Menu routing | run_menu result 3 opens track selection, 2 opponent selection, 4 options, 1 car selection, and 0 starts a game. The options path may set up a loaded replay before entering run_game. | game/frontend.c:530-554; game/race.c:2129-2170 |
| Live start | run_game initializes a live session in mode 1 (waiting/pre-start), then the first mouse or keyboard/joystick 0x30 action bits change it to mode 0 (live/recording). | game/race.c:619-656, 865-873 |
| Playback | A default replay can be selected for the idle/demo path; a selected replay sets mode 2, restores or advances state, and reads recorded input events rather than physical input. | game/frontend.c:574-578; game/race.c:609-618, 661-675, 1099-1110 |
| Exit/return | run_game removes its frame/audio callbacks, then the outer main loop returns to menu, intro, or high-score handling according to timeout and result state. | game/race.c:885-910; game/frontend.c:594-624 |

The numeric gm_playmode values observed in this path are 0, 1, and 2. The source assignments and branches support the labels live/recording, waiting/pre-start, and replay/playback above; these are reconstructed semantic labels, not an enum declaration.

## DOS startup, configuration, and subsystem selection

The MZ header in build/references/restunts/stunts/game.exe has CS:IP 1CC5:0012, resolving to load offset 0x1CC62; this agrees with RT-CRT0-startup in evidence/toolchain-hypotheses.json. The compact toolchain hypothesis RT-CRT0-startup is SUPPORTED: 197 startup code bytes match pinned 5.10 dos/crt0.asm outside 24 fixup spans, and 11 relocation sites align with the oracle. The same hypothesis explicitly says the full DATA and STACK contributions and some header details are not proven. Accordingly, CRT0.ASM is an image-supported attribution for this startup block, while its source supplies the sequence: establish DGROUP stack and free-memory limit, release excess DOS memory, zero BSS/common, set DS, call _cinit, parse environment and argv, call main(argc, argv, envp), then call exit with main’s return value (toolchain/msc510/STARTUP/DOS/CRT0.ASM:160-276). Do not treat all pinned CRT data/stack facts as independently image-verified.

main immediately calls initmodes (game/frontend.c:424-430). The accepted initializer performs this observed order:

1. Installs the keyboard interrupt path, shift check, character callback, and shortcut callbacks (lib/startup.c:94-107; image keyboard handler seg012:0x208C6-0x209A5).
2. Initializes display globals and allocates the A000 video region (lib/startup.c:109-120). It sets g_videoflg5 to zero at line 117.
3. Parses argv tokens beginning with slash. /h selects video mode 4; /sXY selects the two-character audio driver code; /sSB aliases to code ad; /ns disables two audio flags; /nd is parsed into an unused local and has no effect in this path (lib/startup.c:122-158). The default code is pc15 (lib/startup.c:28).
4. Selects BIOS video mode 13h, optionally applies mode 4, sets up the timer interrupt, clears/copies the initial sprite page, initializes the mouse for 320 by 200, then loads the selected audio driver. A failed load exits with status 1 (lib/startup.c:160-181). There is no dynamically selected video-driver blob in this path.
5. Installs the critical-error handler, loads the display palette and cursor sprites, measures drawing cost, chooses the frame rate and detail level, waits on a video-status transition for a bounded loop, and stirs both rand() and the Kevin PRNG (lib/startup.c:183-267, 270-302).

The video selectors are BIOS calls: video_set_mode_13h uses INT 10h/AL=13h (seg012:0x23816-0x23848; lib/mode13h.ASM:18-24); video_set_mode4 is a separate path (seg012:0x2005E-0x200B6). Startup palette upload calls video_set_palette(0, 0x100, colors) after reading the !pal entry from SDMAIN and skipping 16 bytes; it copies exactly 0x300 bytes (lib/startup.c:270-285; BIOS INT 10h AX=1012h in lib/sprvideo.ASM:12-24). The 256 RGB triplet interpretation follows the BIOS service and byte count. No palette change was found in the accepted race render/update path.

No INI/config file parser appears in the accepted main/initializer path inspected. Game settings are held in GAMEINFO and are populated by menus and replay loading; a replay loads its 26-byte header into the settings structure (game/race.c:1267-1276). Menu settings and command-line switches must therefore remain separate inputs in a port.

After initmodes returns, main loads main data plus fontdef.fnt/fontn.fnt, allocates one 0x6BF3 track-data arena with named map/replay/high-score views, and calls mysetseeds("kevin") (game/frontend.c:446-500). It then runs intro/menu/track setup and the game loop (game/frontend.c:520-624). Runtime resources visible on these paths include main, fontdef.fnt, fontn.fnt, SDMAIN palette/cursors, car resource files, engine resources eng1 and eng, track .TRK files, replay .RPL files, high-score .HIG files, and audio .DRV/.KMS/.DSF/.SFX/.DVC/.VCE resources. The engine resources are loaded in vehicle setup (game/race.c:1616-1665); menu audio resources are requested at game/frontend.c:529, 636, 2068-2070; the accepted audio loader tries dsf/sfx effects, kms songs, and dvc/vce voice resources (lib/audiores.c:521-587).

## Menus, race, playback, and editor boundary

The top-level menu dispatch is not a single “race mode”: it routes to track selection, opponent selection, options, and car selection before track setup and run_game (game/frontend.c:526-554). When the idle/demo branch tests file_find("tedit.*"), zero routes to intro and nonzero routes to default replay (game/frontend.c:574-578); the Restunts semantic helper says file_find returns NULL on no hits (build/references/restunts/src/restunts/c/fileio.c:254-257), so that branch treats a missing matching file as intro. The accepted track chooser loads a resource named tedit only for button labels, draws a 3D track preview, and offers .TRK selection/restart/exit actions; it does not edit map cells (game/frontend.c:893-956, 1009-1035). Thus “editor” here is not an additional gm_playmode. The editor loop is in the accepted executable; TEDIT.PRE and SDTEDIT.PES supply resources used by that path (see modes-and-editor.md).

run_game states:

- Mode 1 initializes the selected live car/session and waits. Mouse buttons or the keyboard/joystick 0x30 action bits transition it to mode 0 and reinitialize game state (game/race.c:645-660, 865-873).
- Mode 0 runs live input, records one control byte per logical frame, and runs the physics/update kernel.
- Mode 2 plays a recorded stream. The playback branch advances tmr2 only up to game_recordedframes; seeking restores a saved GAMESTATE snapshot and replays forward from that point (game/race.c:661-675, 1099-1110; game/carsim.c:1671-1695). Slow/fast replay UI also adjusts callback scheduling in frame_callback (game/race.c:1045-1077).

The .TRK selector reads the selected file into td14tb; the accepted arena places the adjacent td15p_9 map view 0x385 bytes later (game/frontend.c:479-495, 1013-1022). The accepted source does not pass an explicit byte count to file_read_fatal, so treat 0x70A as the observed two-plane map extent, not a checked maximum-read argument. High scores are per-track .HIG files and read/write 0x16C bytes (game/frontend.c:1038-1068, 1214-1225). Replay load reads the whole .RPL into the contiguous arena and copies GAMEINFO from its first 0x1A bytes. Replay save writes recorded-frame-count plus 0x724 bytes (26-byte header + 0x70A-byte map + event bytes) (game/race.c:1267-1291). This agrees with the executable format evidence in docs/porting/formats.md:24-32. Track setup derives runtime track/physics data from map/resource inputs before simulation.

## PIT timer, callback counters, and simulation pacing

The accepted timer setup listing’s default entry loads DX=0x2E9C (decimal 11,932), writes control byte 0xB6 to port 43h, saves/replaces the INT 8 vector, then writes DL and DH to port 40h (lib/timerint.ASM:7-13, 41-76; timer setup image range seg012:0x201A0-0x20268). The interrupt listing decrements word_3F886 and reloads it from word_3F884 on expiry; each 5-IRQ rollover increments word_3F87C and carries into word_3F87E. When callback suppression word_3F88E is zero, every IRQ increments the 32-bit _timer_callback_counter and scans the four-byte far callback table. Reentry is guarded by byte_3F88C; reentrant hits increment word_3F88A and update its high-water value word_3F888. When byte_3F881 is nonzero, the rollover path also calls the sound countdown helper (lib/timerint.ASM:37-84; image range seg012:0x20329-0x203BA).

The control-word mismatch leaves the original PC's effective channel-0 mode unresolved. In the 8253/8254 encoding, 0xB6 selects channel 2 with low/high-byte access and mode 3, while port 40h is channel-0 data; this sequence therefore does not explicitly set channel 0's control word. A DOSBox-X harness using the exact sequence observed 93 INT 1Ch callbacks during a nominal one-second wait. The current [DOSBox-X runtime oracle](runtime-oracle.md) counts entries to the original handler directly; it does not infer IRQ identity from host time. The old interpreter deadline measurements are retired as the live reference.

At the game layer, initsim sets g_cvxintvl = rate_frame * 30 and frmcs_time = 100 / rate_frame (game/carsim.c:1552-1553; declarations/comments in game/race.c:284-285). Startup benchmark selects rate_frame 20 if timerdelta3 < 75, else 10, and chooses detail level by thresholds 35/55/75/100 (lib/startup.c:221-249). The new comparison profile sets the startup choice explicitly to 20; this does not dynamically verify the 10 Hz branch. Playback takes the rate from replay GAMEINFO (game/race.c:643-665, 2168-2169). The initialization selects a matching steering-response table and snapshots state every 30 simulation seconds; the 100 divisor in frmcs_time reflects the engine’s timer-unit assumption, not a universal PIT-frequency proof (game/carsim.c:1545-1553).

set_frame_callback registers frame_callback in the timer callback list and zeros g_clocks (game/race.c:1003-1007). The callback increments snd_tick_clock on each timer callback, decrements timeraud when simulation ticking is allowed, reloads timeraud from frmcs_time at zero, increments g_clocks, then calls replay_unk2 to advance logical input/playback ticks; sigframe, replay flags, and replay UI modes gate or alter that path (game/race.c:1021-1082). In live race, the foreground loop repeatedly calls update_gamestate while core.game_frame differs from tmr2, then renders (game/race.c:677-684, 784). If the foreground is late, it performs multiple logical updates before its next render. This is the source-supported “catch up, then draw” rule. Menu/dialog and post-race callbacks have their own behavior; the 10/20 target applies to this game loop, not every UI animation.

The PIT ambiguity does not invalidate the counter divisions visible in code. Preserve the implemented divider/counter logic and the 5/10 callback countdown while measuring the modern SDL clock source independently. The current observer records original handler entries and keyboard I/O. The earlier debugger-only I/O coverage limits remain historical; see [the runtime oracle](runtime-oracle.md) for the new boundary coverage.

## Timer-driven pacing and render relationship

The accepted startup benchmark selects a 10 or 20 frame-per-second target, and initialization sets `frmcs_time=100/rate_frame` (`lib/startup.c:314-321`; `game/carsim.c:1631`). The default timer setup writes divisor `0x2E9C` to channel 0 after a `0xB6` command word directed at channel 2, leaving channel 0's control mode/access state inherited (`lib/timerint.ASM:223-230,261-289`). Standard BIOS channel-0 mode 3 predicts about 100 raw IRQs/s. The ISR runs registered game callbacks at raw IRQ cadence and chains the saved BIOS INT 8 vector once each five raw callbacks while its chain gate is enabled (`lib/timerint.ASM:474-520,559-567`). Those values remain conditional until captured in the target host.

The per-timer frame callback advances `g_clocks` each `100/rate_frame` raw callback ticks. `gm_playmode` 0 is the live/input path, mode 1 is the no-recorded-replay demo path (which records zero input), and mode 2 plays a recorded replay (`game/race.c:701-730,1200-1202`). The main loop catches simulation state up to `tmr2` with repeated `movesim()` calls before its render/present path and can skip a repeated interactive frame (`game/race.c:733-745,777-782,1114-1164`). Static source therefore predicts up to one or more simulation steps per render pass under backlog; it does not prove fixed rendered-frame totals or actual average rates.

Replay internal branch 2 advances one recorded step every two target-clock events; branch 3 advances two per event. The UI case that assigns branch value 3 is at `game/race.c:2520-2524`; branch value 2 had no direct assignment in the inspected C and remains a reachability question. Do not attach labels such as slow/fast unless the replay UI mapping is independently established.

`seedrandom()` polls port `0x3DA` bit 3 for a transition during startup/track setup and is not the per-frame pacing mechanism (`game/frontend.c:602`; `lib/startup.c:342,351-359`; `lib/fontmat.ASM:5-9`). The keyboard ISR replaces INT 9 and returns after handling/acknowledging input without chaining its saved INT 9 vector; setup/teardown save and restore INT 9/16 (`lib/kbint.ASM:73-110,157-187,113-154`). AD15's successful entry result is below the `0x80` mode-switch threshold (`lib/audiores.c:515-525`; `assets/AD15.DRV`, hash in the measurement proposal). The registered driver event callback `audiodriver_timer` runs once per raw timer callback when its binary and locks permit and has no mode divider (`lib/audioply.c:113-131`). The separate `audio_driver_timer` pitch/rate updater runs every callback in mode 0 and every other callback in nonzero mode (`game/audioeng.c:180-227`).

The original-game reference now uses patched DOSBox-X with raw IRQ identity, consumed input, original driver calls, indexed publications and per-step GAMESTATE. [The runtime oracle](runtime-oracle.md) documents capture controls and [the divergence list](tick-divergences.md) separates exact agreements from unresolved timing differences.

## Host-granted clock, suspension, and sound-request observer

`port/tick_clock.c` / `.h` own absolute 64-bit raw tick N and the derived
32-bit callback/elapsed counters, setup generation, fifth-tick phase, deadlines,
and five live callback slots. Only explicit `port_clock_advance` creates ticks;
the core has no SDL, wall-clock, allocation, thread, or sleep dependency. Setup
preserves absolute/elapsed time and resets callback count/delta and divider
phase. Unsigned deadlines and `waitbios`'s independent high/low-word predicate
remain as reconstructed. Suppression tests `input_pushed`'s low byte, matching
`lib/timerint.ASM:727`; 0x0100 permits callbacks. The SDL-free unit test compiles
the accepted `gameint` countdown to check 20/10 Hz schedules.

`port/timer.c` now implements a host/game handshake, with no PIT producer thread.
The stackful `stunts-game` thread preserves deep ordinary C waits and the existing
unwind. At its first suspension it acknowledges startup tick zero. The main SDL
thread waits for that acknowledgement, polls input/presents, then grants exactly
one tick. The guest advances N, applies queued input, dispatches eligible callbacks
on its own thread, runs to a suspension, and acknowledges N; no next grant can be
pipelined. `port_timer_host_wait` / `port_timer_host_grant` are also the test API.
The interactive host sleeps once toward the absolute N*10,000,154 ns deadline;
`--clock=manual --run-ticks=N` grants immediately without sleeping and stops at
acknowledged N. A five-second host watchdog diagnoses a missing yield; it never
creates game time. Stop wakes a suspended guest before join and teardown.

Input scripts retain their original oracle ns format: load converts timestamps
to raw ticks with ceiling division by 10,000,154, with zero assigned to first
grant one. File order breaks equal-tick ties. SDL input is queued for the next
ungranted tick, or a later observation tick when the interactive host is catching
up. It cannot affect older overdue ticks. The guest applies script events before
live events at a tie; sequence ranges reserve 0..4095 for scripts, 2^32 upward
for FIFO live events, and 2^63 upward for synthetic protection answers. Input
is applied before callbacks. Traces add `raw_tick_id`; legacy `machine_tick`,
`scheduled_tick`, and `observed_tick` retain ns units on the canonical profile
N*10,000,154. `host_ns` is diagnostic only. Original fixtures and diffharness
remain unchanged: static original images prove pixels/palette, and historical
wall-clock captures do not acquire independently proven raw-tick labels.

`timedwait` / `waitticks` suspend until their callback-counter predicate holds;
`waitbios` uses the split-word elapsed-counter predicate; `flush_stdin` suspends
until input/stop. Suspensions block on the grant condition, not millisecond
polling. A wait nested inside a callback accepts/counts further ticks and input
without recursive callback dispatch, preserving the ISR reentry rule. Transition
work keeps cumulative deadlines on the same tick timeline. Production guest code
has no `SDL_Delay*`; legacy standalone input/video adapter probes retain their
isolated non-handshake timing branches. Window presentation and device callbacks remain downstream host work.

The build adapter's yield audit covers race catch-up, shared `mykey`/`hurrykey`
polls in menu/modal/editor/results/intro/replay loops (including held controls and
pending animations), line-edit `testkey` backedges, and the held-button branch in
`clear_keyboardbuffer` that bypasses `mykey`. Finite replay reconstruction stays
within a tick, and car selection completes its transform/draw pair before yielding.
These are port-only generated views; accepted game/library sources are unchanged.
Replay tests assert exactly 50 initial and 56 resumed steps at the scripted tick
boundaries; selection tests retain the original indexed-image comparisons. The
sound-record test asserts identical request bytes, GAMESTATE sequences and indexed
frames by tick on repeat and in two concurrent native sessions. Device-output comparisons now also assert AD15 and PC15 equivalence under real,
dummy and null output, with two requested/obtained device buffer sizes.

### Explicit startup policy and entropy

The generated `initmodes` view replaces only the benchmark block with its
necessary buffer clear/clip setup and explicit configuration assignments. No
benchmark timing is simulated. `config.json` defaults to `frame_rate:20`,
`detail_level:0`, `drawing_path:"dirty_rects"`: the current native fast profile
(20 Hz/highest detail, original dirty-region path, `slow_video_mode_state=1`).
Rates 10/20, detail 0..4, and `dirty_rects`/`full` are accepted. CLI overrides
`--frame-rate`, `--detail-level`, `--drawing-path` are launch-only. Accepted replay
rate assignments in `run_game`/replay selection are unchanged and keep precedence.

`port/startup.c` obtains a 64-bit launch seed from the OS (`BCryptGenRandom` on
Windows); unavailable entropy is an initialization error, never a time-based
fallback. `--seed` fixes it. The trace's `startup_settings` row records the exact
hex seed, source, rate, detail and drawing path. SplitMix64 derives bounded
mix counts at `seedrandom`'s status-polling boundary; its original PRNG stirring
loops remain, using the explicitly seeded Microsoft CRT recurrence and the
unchanged six-byte Kevin generator. There is no display-status polling or BIOS
entropy read in that path. Other display-status adapters remain for their own
contracts. The captured `test_seed.c` fixture preserves its pre-injection mix,
read-count accounting and post-wait CRT/Kevin/counter state; its source poll loop
is replaced by equivalent count bookkeeping. A fixture launch defaults to seed
1 for repeatable pre-injection work; an explicit `--seed` overrides that default.
A saved replay still does not serialize the Kevin seed; capture the launch seed
or original-state fixture alongside inputs when comparing random effects.

### Tick-owned sound and output queue

`port/audio.c` owns translated driver state and synthesis on the game thread.
Before the next raw tick is applied, `port_audio_advance_tick` renders the elapsed
interval from the previous tick's driver state. Its sample budget is exactly
`floor(N * 10000154 * 48000 / 1e9)` with carried integer remainder, regardless of
output demand. PC15 sample offsets, fractional PIT/sample remainders, completion,
IRQ/byte counters and speaker state therefore advance on that same clock before
the next callbacks observe them. The retained explicit `port_audio_render_s16`
API is also used by the original-machine/PCM routine probes; the device never
calls it. AD15 registers, driver state and OPL synthesis share guest ownership.
The guest/device spin lock is gone.

`port/audio_sdl.c` receives immutable mono PCM in a bounded single-producer,
single-consumer queue. Release/acquire cursors publish bytes; neither side waits
for the other. The SDL callback only copies queued samples to SDL, fills any
missing output with silence and updates presentation diagnostics. It never reads
game records, driver globals or resource pointers, and never invokes synthesis
or game tracing. Playback starts after a small prefill based on the obtained
device buffer. If a manual run outpaces playback, newly rendered presentation
samples may be dropped; rendering, logical sound state and game ticks continue
unchanged. Underruns/drops are diagnostics, not feedback into game behavior.
`audio_sink` trace rows report submitted/consumed/dropped frames, underrun counts
and obtained device buffer frames once per 100 raw ticks and after shutdown
joins the consumer. Counters are cumulative and never reset to hide a gap:
startup asset loading can stall the producer for several hundred milliseconds.
Measure steady-race underruns as a counter difference between explicit tick
boundaries; the startup counters remain visible separately.

`--audio-output=none` renders/discards the same tick budgets with the same selected
driver/banks/voices/timers; it opens no device. `device` uses SDL's selected device,
including `SDL_AUDIODRIVER=dummy`. `--audio-buffer-frames` requests a power-of-two
128..4096 buffer. Device drivers may clamp it: this Windows WASAPI device uses
480 frames for both requests. The equivalence matrix uses real DirectSound and
SDL dummy devices at obtained 512/2048 frames; the default WASAPI path is also
covered by repeat and interactive tests. Legacy `--audio=none` remains a disabled-driver diagnostic mode:
existing guards skip sound resources/driver callbacks in that mode, so changing
its meaning would alter established behavior. Equivalence tests use the new null
sink and compare requests, GAMESTATE and indexed captures at unchanged tick labels.

`--sound-requests=PATH` enables `port/sound_record.c`'s JSON-lines observer;
it is off by default. A failed open or write/close reports a nonzero exit.
The `stunts-sound-requests-v1` header names the guest-dispatched raw tick source,
which is independent of the seeded callback counter and host nanoseconds.
Each request has `raw_tick`, a zero-based within-tick `sequence`, foreground or
callback `source` and `callback_slot`, driver name, stable table indices and
reuse generations, and resource identity. Indices of -1 mean unassociated or
unresolved; the bulk +30 call has `voice_array=true`. Resource identity is the
uppercase basename, FNV-1a-64 of bytes at file/decompression load, and byte
offset before subsequent game pointer fixups; untracked spans explicitly say
`resolved:false`. This diagnostic hash does not replace the immutable oracle's
identity proof. Host pointer values, PCM demand and device timing are absent.
Typed `port_audio_driver_*` wrappers record even inert requested entries and
unsigned DOS-word argument bits, optional return bits, and raw byte payloads.
The +33 capability query is not represented as a driver request. Resource
registration/free hooks only maintain observer metadata and never modify assets.

`port/sound_adapter.py` adds observer-only hooks to generated audio views;
`game/` and `lib/` remain untouched. Logical rows include `chunk_init`
(volume, priority, index), `chunk_event` (named command, parameter, value kind, scalar value or resource
target, delta and length fields), `chunk_state` (delay, active voices, call depth, loop depth, volume,
sustain), `chunk_complete` (command, end-callback presence), `voice_progress`
(position, remaining, active/envelope state/value), and `voice_complete`
(position, remaining, envelope value), in `values_u32` except the named event
fields. CALL targets are resolved as resources; unused/stale parser values are
never serialized as scalar addresses. Chunk initialization
and voice starts advance their generations; bind/start requests associate
later voice-only operations with their chunk/resource. Recording observes the
existing logical engine and translated driver calls; it neither synthesizes
sound nor changes device ownership, callback timing, or disabled-driver behavior.

`tests/test_sdl3_sound_record.py` repeats the AD15 fixture and full driving
session, including concurrent manual runs. `test_sdl3_audio_sink.py` additionally
compares all sound requests, GAMESTATE and indexed frames for each driver across
real, dummy and null output and two obtained device buffer sizes. Historical
step-1 wall-paced streams differed; that finding is preserved in the worker
reports. Current assertions never remove tick labels or mismatched
rows to make streams agree, and never regenerate original expectations.

## Input sampling, normalization, and replay capture

The keyboard interrupt handler maintains key-down state from scan-code make/break (high bit distinguishes break) and feeds a character ring; its image entry is seg012:0x208C6-0x209A5. get_kb_or_joy_flags maps the configured scan codes in kbinput to action bits and calls the joystick poll only when no configured key bit is active (seg012:0x20538-0x205C8). The joystick helper polls port 201h and applies axis-extrema/hysteresis logic before returning flags (seg012:0x205FC-0x207B4). The game also samples DOS mouse state via mouse_get_state. No separate gameplay debounce timer was found: keyboard uses make/break state, mouse is polled, and joystick filtering occurs in its hardware polling path.

replay_unk2 is the logical input sampling/record point:

- In mode 2 it consumes the replay timeline without consulting physical controls.
- For mouse steering it centers X around 0xA0 (160), applies an 0x12 (18-pixel) dead zone, and maps the two mouse button tests into bits 2 or 1.
- For joystick mode it obtains replay_axis_value, converts the signed result through replay_axis_magnitude, and takes the digital portion from get_kb_or_joy_flags() & 0x33.
- Otherwise it polls get_kb_or_joy_flags directly. Scan codes 0x1E and 0x2C add bits 0x10 and 0x20.
- Mouse/joystick analog position is kept temporarily in a 64-entry ring. Immediately before the simulation step, replay_unk compares the steering target with current steering using a speed-indexed table and may OR event bit 4 or 8 into the current replay byte. The raw analog axis is not stored in the .RPL stream.
- The final event byte is written at g_tdreplay16buf[tmr2++] and recorded-frame count is incremented. At the 12,000-frame buffer limit, the code slides a 30-second block and associated snapshots forward rather than extending the buffer (game/race.c:1090-1177, 1734-1770).

Keep the control byte opaque at the SDL input boundary until its complete bitfield is independently mapped. Preserve polling/sampling once per logical frame, not once per render. Keyboard/mouse interaction can also control menus, playback, and pause; those UI checks are separate from the simulation event capture above.

## Deterministic simulation and replay requirements

update_gamestate reads the event byte for core.game_frame, latches the active-input state, optionally snapshots, increments game_frame and its elapsed-frame counter, then (when active) calls player_op, optional opponent_op, update_camera_target, optional move_explode (formerly update_crash_debris), and audio_carstate, in this order (game/carsim.c:1698-1743). player_op updates speed with doengine, applies the event steering field through upd_statef20_from_steer_input, then updates grip and player state, adds travel distance, and enters penalty/lap/collision handling (game/carsim.c:1775-1825 and following body). Those callees, their lookup tables, and their integer widths/overflow behavior are part of the deterministic simulation closure. The image anchors for update_gamestate and player_op are seg001:0x7008-0x71E8 and 0x71E8-0x7816; opponent_op is seg001:0x4712-0x4D6C.

The executable uses fixed-point/integer code rather than wall-clock delta or floating-point physics in this path. Preserve signedness, word/long widths, wrap points, arithmetic shifts, and expression order. World positions are kept in 64-scaled units in setup and converted with arithmetic right shifts in render/update paths (game/carsim.c:1649-1656; game/render.c:918-927). Trig comes through sinfast/cosfast and lookup tables; image anchors are seg012:0x226DE-0x22738. Do not substitute host floating-point trig or recompute fixed tables from idealized values.

The custom Kevin PRNG has a six-byte mutable seed. myrandom adds seed byte 5 into byte 4, then cumulatively into bytes 3..0 modulo 256, increments byte 5, and cascades the increment through earlier bytes on carry; it returns byte 0 zero-extended (game/rpmrand.ASM:196-230). mysetseeds copies the six-byte seed; main seeds it from the literal “kevin” (game/frontend.c:500). update_gamestate snapshots include the seed and restore it with GAMESTATE (game/carsim.c:1707-1712, 1684-1692). Crash debris consumes this generator (game/carsim.c:3163-3168). Preserve exact PRNG state and call order.

The .RPL stores GAMEINFO + track map + one event byte per recorded frame, but the writer does not serialize the six-byte Kevin seed (game/race.c:1280-1290). Main’s random_wait mixes rand() and myrandom() after a video-status wait (lib/startup.c:256-267), and race setup consumes myrandom() as well (game/race.c:606). In-memory snapshots support seeking within a running replay, but they are not a standalone sufficient continuation snapshot: live RNG, replay/controller state and other external dependencies also matter. A saved replay alone does not carry the seed needed to guarantee cross-session reproduction of random physics effects. See [native-ready replay model](../native-ready/replay-model.md) and [state ownership](../native-ready/state-ownership.md). Either preserve the legacy startup/call sequence or add a separately justified seed capture mechanism; do not claim the file is self-sufficient for random-state reproduction.

For a deterministic SDL tick comparison, preserve at least the current GAMESTATE, live Kevin seed, current event byte and track/car parameter tables through the ordered update_gamestate call closure. This is not a sufficient arbitrary-continuation boundary: staging flags, elapsed-frame state and relevant caches or inputs may also be required. See [native-ready state ownership](../native-ready/state-ownership.md). Rendering may run at a separate cadence only after the game-frame/timer coupling above is retained. Audio and camera/debris update calls are visibly inside this closure; moving or deleting them requires evidence that they do not alter authoritative state.

## Rendering, buffers, palette, and retrace

run_game chooses its drawing target before each frame. With g_videoflg5 nonzero it calls setup_mcgawnd2 and uses numid as page; otherwise it calls usebuffer. It conditionally prepares the dashboard/replay bar and car shapes, calls update_frame, draws mask/cockpit/clip overlays, then, only in the nonzero flag path, calls setup_mcgawnd1 and toggles numid with XOR 1 (game/race.c:718-815). g_videoflg5 is set to zero during initialization (lib/startup.c:117); in the observed default path there is no per-frame numid flip. This is software-window buffering/page selection, not evidence of VGA hardware page flipping.

Within update_frame, the game builds transformed track/car shape entries, orders them by distance with heapsortorder, and submits them through trans_op; then it renders the skybox and polygon/background, crash explosion shapes, windscreen crack/sink state, elapsed-time text, and HUD text (game/render.c:823-850, 1817-1964; image range seg003:0xA0F4-0xC302). run_game draws dashboard/replay-bar and car masks around that 3D call; overlays are not all part of the 3D sort queue (game/race.c:770-804). Preserve the scene order, sort keys, and clipping interactions; the image-matched order is the porting contract.

setup_mcgawnd2 selects the offscreen sprite window as the drawing target; setup_mcgawnd1 selects sprite2 and blits that window to it (lib/mcgawnd.c:12-25). Startup uploads the 256-entry palette as described earlier. No palette upload or explicit retrace wait occurs in the accepted per-frame run_game/update_frame source examined. A video-status service reads retrace/status bit 3 (video_get_status image seg012:0x22FFC-0x23006); initmodes calls it from random_wait only. A separate helper at seg012:0x22FEE-0x22FFC spins until bit 3 changes, but context.py reported no callers. Consequently, do not insert an assumed wait-for-vsync at every SDL frame: retrace pacing remains an unverified platform behavior.

## Audio driver contract and timer hooks

The game loads a raw .DRV binary, treats its base as executable code, and calls far entry points by byte offset (lib/audiores.c:440-490). The first entry at offset 0 is called as unsigned char far func(void); its returned voice count 0 or 0xFF is rejected. Counts above 0x7F select driver_mode 1 and are capped to 16. The driver is reset and audiodriver_timer is registered after a valid load. Default code pc15 and /sSB -> ad are game-side selectors; do not presume the same hardware mapping in SDL. AD15.DRV's runtime return value, selected mode and effective audio-hook cadence were not measured; see [runtime measurements](runtime-measurements.md#explicitly-unmeasured).

The following table records only observed game-side call shapes, not undocumented vendor semantics. Typed pointer arguments shown are far pointers in the C call. Offsets are relative to the loaded driver base.

| Offset | Observed use and game-side call shape | Evidence |
|---|---|---|
| +0x00 | unsigned char far function(void); returns voice count | lib/audiores.c:461-475 |
| +0x03, +0x06 | no-argument entries called during teardown/reset | lib/audiores.c:495-512, 712-728 |
| +0x09 | event/sample start: (int, AUDIOVOICE*, AUDIOCHUNK*, int, int, char far*) | lib/audioply.c:436-445 |
| +0x0C, +0x0F | voice operations: (int, AUDIOVOICE*) | lib/audioply.c:496-500, 643-657 |
| +0x12 | program/type update: (int, AUDIOVOICE*, int), or (int, null, int) in channel mode | lib/audioply.c:200-215, 310-332 |
| +0x15 | event/controller update: (int, AUDIOVOICE*, int, int), or (int, null, int, int) in channel mode | lib/audioply.c:280-295 |
| +0x18 | no-argument init entry | lib/audiores.c:157-173, 712-728 |
| +0x1B | chunk parameter update: (AUDIOCHUNK*, int, int) | lib/audioply.c:298-308 |
| +0x1E | reset/stop channel: (int) | lib/audiores.c:712-728; lib/audioply.c:754-778 |
| +0x21 | load sample/resource: (int, AUDIOVOICE*, AUDIOCHUNK*, char far*); channel mode passes null for AUDIOVOICE* | lib/audioply.c:200-215, 335-362 |
| +0x24 | (int, AUDIOVOICE*, unsigned short) for event delta; (int, AUDIOVOICE*, int) for a value update | lib/audioply.c:436-460 |
| +0x27 | per-voice update: (unsigned int, AUDIOVOICE*, AUDIOCHUNK*, char far*) | lib/audioply.c:748-751 |
| +0x30 | flush/update voice array: (AUDIOVOICE*) | lib/audiores.c:194-200; lib/audioply.c:748-752 |
| +0x39 | opaque audio-event bytes: (int, unsigned char*) | lib/audioply.c:170-182 |
| +0x3F | command buffer: (int, void far*); game sends 4 bytes {0x10, 0, 0x16, volume} | lib/audiores.c:153, 389-417, 477-484 |
| +0x42 | MT-32 patch-bank pointer: (void far*) | lib/audiores.c:477-484 |

Shared game-side data includes 24 packed AUDIOCHUNK records of 0x4C bytes and 16 AUDIOVOICE records of 0x2E bytes (lib/audiores.c:15-62). Known AUDIOCHUNK members include far data pointers at offsets 0 and 5, index at 0x23, priority at 0x24, volume at 0x28, another far pointer at 0x2E, and a long at 0x48; known AUDIOVOICE members include state at 1, position at 8, length at 0x0C, and additional words/flags through 0x2D. These records are packed; fields still named unk* remain part of the interface because the code passes and/or updates those whole objects. Engine audio uses a separate 25-entry AudioTimer table of 0x4C-byte records; its 0x30-byte AudioPayload is embedded at offset 0x1C and contains eight resource pointers (game/audioeng.c:7-36, 97-145). Do not conflate these engine profiles with the general voice table.

The general driver timer checks loaded state, update lock, and reentry lock, then processes music or voice state and effect chunks (lib/audioply.c:110-127). The engine audio subsystem independently registers audio_driver_timer with the PIT callback table and removes it at race shutdown (game/audioeng.c:63-83; game/race.c:885-910). Its callback smooths pitch/rate with integer moving averages, may suppress every other callback in one driver mode, and sends changed values to audio helpers (game/audioeng.c:180-227). audio_carstate is also called from update_gamestate each active tick (game/carsim.c:1726-1743).

These call sites establish far entry addresses, game-side argument layouts, and shared records. The game declares an unprototyped far DRVPROC at lib/audiores.c:119 and also casts entries to typed far function pointers. Exact callee stack cleanup rules and semantics of opaque resource/event records remain unresolved because the matching driver implementation is not in these sources. Keep the call signatures and record sizes; obtain the matching .DRV implementation or a verified runtime trace before assigning additional meanings.

## Port invariants and explicit unknowns

Preserve these observed contracts:

- Startup order and switches; load the same game assets and distinguish video mode, audio-driver code, and gameplay settings.
- One event byte per simulation step; collect device state at that boundary and preserve the separate temporary analog-steering path.
- Timer callback bookkeeping and 10/20 logical frames-per-second choices; keep hardware tick frequency marked conditional until measured.
- Exact GAMESTATE, fixed-point arithmetic, tables, PRNG state/call order, and checkpoint seek semantics.
- Track-map/replay byte extents, .HIG record length, and resource-loading order.
- 3D sorting and the 2D/dashboard/overlay order; preserve buffer-mode conditions and palette upload.
- Driver offsets, far entry calls, event records, and shared record extents without inventing vendor ABI meanings.

Open evidence gaps: actual PIT channel/rate under the target DOS/emulator setup; exact driver callee cleanup and undocumented audio record formats; literal editor button/dialog wording inside packed resources; and exact presentation/retrace behavior on the intended video hardware. The saved-replay seed omission is known from accepted serialization code, but makes cross-session random-effect reproduction dependent on startup and PRNG call order. These do not license substituting guessed timing, editor logic, or driver semantics.


## Original tick comparison

The port trace now records consumed BIOS keys and indexed/DAC6 FNV-1a hashes at
publication boundaries, alongside its existing raw-tick states and sound requests.
The [DOSBox-X observer](runtime-oracle.md) executes the locked original image and
drivers with the same scripted input and explicit settings. Strict comparisons
retain raw ticks and order; content resynchronization only diagnoses differences.
No complete scenario currently agrees. Input delivery and selected replay state
intervals agree exactly and are covered by `test_sdl3_original_ticks`; startup
benchmark/CPU work and the older transition-work profile still shift boundaries.
