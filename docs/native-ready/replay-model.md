# Replay model

This document records the .RPL format, the historical checkpoint and seek rules, and the state required to continue a race.

## File encoding

**VERIFIED_SOURCE** The writer `game/race.c:savereplay` (0x12CE8) saves a contiguous span starting at `td13_replay_hdr`. The loader `loadreplay` (0x12C92) reads into that arena and copies the first 26 bytes into active `globalgamesettings`. `include/gamerec.h:GAMEINFO` and the arena allocations in `game/frontend.c:main` establish the spans. The serialized input count is little-endian.

| Offset | Bytes | Contents |
| --- | ---: | --- |
| 0x00 | 4 | Player car ID, fixed span |
| 0x04–0x06 | 3 | Player material, player transmission, opponent selector (zero means none) |
| 0x07 | 4 | Opponent car ID, fixed span |
| 0x0B–0x0C | 2 | Opponent material and transmission in the header. Opponent initialization passes automatic transmission directly. |
| 0x0D | 9 | Track name, bounded character storage |
| 0x16–0x17 | 2 | Rate byte (10 or 20 for classic simulations), then the alignment byte before the word |
| 0x18 | 2 | Count of input bytes N, stored as a short |
| 0x1A | 901 | Track element plane |
| 0x39F | 901 | Track terrain plane |
| 0x724 | N | One final control byte per frame, from frame index zero |

The embedded map retains both 901-byte track plane spans, including the bytes after the two 900-cell grids. Preserve fixed IDs, inactive-opponent bytes, the header alignment byte and original map bytes during a round trip. The writer emits no RNG, saved checkpoint, timestamp, analog sample, camera, or audio history. **VERIFIED_SOURCE** `game/frontend.c:main`, `game/carsim.c:initsim`, `game/race.c:savereplay,moveeverything,mousesteer`. The stock `assets/DEFAULT.RPL` is 12,474 bytes, has 10,646 inputs at 20 Hz and an exact 1,828-byte prefix (**VERIFIED_FORMAT**, the only original .RPL in this asset set). Read the stock file with `tools.native_ready.determinism.harness.read_tape`, or census other local files via `python tools/porting/replay_corpus.py --inventory --replay-dir build/replays/zak`. Third-party records can fail strict extent validation.

## Initialization and the checkpoint ring

**VERIFIED_SOURCE** The frontend reserves an input capacity of 12,000 bytes and allocates 22,400 bytes for `cvxs_a` (20 × 0x460). `initsim` (0x06B02) sets the rate-dependent steering table, `g_cvxintvl = 30 * rate_frame`, and `frmcs_time = 100 / rate_frame`. With argument −1 it clears elapsed offset `elaptm1` and checkpoint validity. With arguments other than −3 it calls `initworld`, resets clocks, input/crash/penalty/distance/camera flags, reinitializes both cars from the selected tuning and start marker, and rebuilds initial route targets. With −2 it skips the initial waypoint fetches. Core initialization assigns selected fields and leaves other storage to its owner or prior lifetime. See `game/carsim.c:initsim,initcar` and `game/race.c:initworld,loadgamefiles`.

**VERIFIED_SOURCE** Each checkpoint is the full pre-increment `GAMESTATE` at frame k, with k divisible by the interval. The input latch is set from byte k before the copy, and Kevin's current six bytes are written into the core immediately before copying. The slot is indexed by frame within the buffer. At capacity, live recording shifts the tape and checkpoint slots left by one 30-second interval and adds that interval to `elaptm1`. The buffer-full prompt precedes the first compaction when allowed. An absolute cap of `1500 * rate_frame` bounds recording. The save UI disables saving after elided history. **DERIVED** At 10 Hz the 20 allocated slots span only 6,000 steps even though the input allocation remains 12,000 bytes. Keep the two capacity concepts separate. The port now supplies separate storage for the additional 20 slots. The historical long 10 Hz edge remains a memory-overwrite case. References `game/carsim.c:movesim`, `game/race.c:moveeverything,doreplay`, `game/frontend.c:main`.

## Seek, play and race transitions

- **VERIFIED_SOURCE** `gotosim(target)` (0x06F3A) calls `initsim(0)` when target and `elaptm1` are both zero. Then it computes the slot by integer division by `g_cvxintvl`, reducing an index of exactly 20 to 19. A target before the current core frame goes straight to restoring the selected slot. A forward seek walks down from that target slot, looking for a valid checkpoint strictly ahead of the current frame. The restore copies the full core, reloads the live seed from its checkpoint seed, and sets `tmr2` to the checkpoint frame. The caller sets its actual target demand and steps remaining tape bytes. Both seek directions run `movesim` during resimulation, so crossing intervals can populate checkpoints. Source `game/carsim.c:gotosim,movesim`, `game/race.c:doreplay`.
- **DERIVED** A normal rewind to zero with no elided history resets the cursor/core via `initsim(0)` before the slot checks. It can return without a slot copy and without any seed reset. With elided history, the current tape's frame zero can use the retained slot. `game/carsim.c:gotosim,initsim`, `game/race.c:initworld`.
- **VERIFIED_SOURCE** A loaded replay re-compiles its embedded track, reloads the selected car/opponent resources, uses the header rate, initializes and advances to the recorded end in the normal load path. The seek/play UI then controls the cursor. The timer responds to `inrepflg` only in playback mode. Pause leaves the cursor fixed while audio/UI/ticks can continue. Half and double speed change the number of requested step opportunities. At recorded end, `moveeverything` puts playback in the paused state and raises the signal. `game/frontend.c` replay-selection path, `game/race.c:run_game,gameint,moveeverything,doreplay`.
- **VERIFIED_SOURCE** Before first live input, the race loop can consume a zero byte and then zero the simulation cursor, demand cursor and recorded count. Neutral waiting before the first live input therefore does not grow the tape as normal race time. This branch is gated by live mode and the input latch. A third-party tape can still contain leading zero bytes and playback advances through them. `game/race.c:run_game`, `game/carsim.c:movesim`.
- **VERIFIED_SOURCE** Live race reset invalidates the slot list and clears elapsed history. The in-race Restart command also zeros the cursor and recorded count, restores normal live-mode/controller flags, and resets the penalty popup. Continue from an earlier playback position can discard the future recording, keeping `game_recordedframes = tmr2 = core.game_frame`. The fresh-race staging sequence can drive and animate the gate before this live recording starts. `game/race.c:doreplay,run_game,mainkey,initworld`, `game/carsim.c:initsim`.
- **VERIFIED_SOURCE** `finishgame` (0x095E6) avoids reapplying a terminal mode to an already terminal car. Mode 1 marks crash, initializes debris, and sets the player's impact speed and four-second initial end delay. Mode 5 reaches the same crash branch and also forces speed to zero. Mode 2 marks sinking and forces speed to zero. Mode 3 marks finish and computes the result from frame, elapsed offset, and player penalty. The player's delay is one second. Mode 4 is abort and sets the delay elapsed and limit to one. End frame and auto-evaluation state are recorded. A live post-crash car brakes and can keep moving for many steps. Playback consumes its tape rather than re-running live input sampling. The live race loop can then run extra zero-input steps while waiting for the opponent. `game/carsim.c:finishgame,movesim,moveplayer`, `game/race.c:run_game`.

## State outside GAMESTATE

| State | Role and restoration |
| --- | --- |
| Live `randomseeds[6]` | Arbitrary snapshots need the live bytes. `core.kevinseed` is a checkpoint-time copy. The stock-prefix crash experiment in [determinism.md](determinism.md) shows the copies differ between checkpoints. |
| Race configuration and compiled track | Rate, car definitions/tuning/aero spans, opponent type and speed table, compiled path, start columns/rows/heading, geometry/planes/walls and immutable math tables. Rebuild pointer-bearing representations from the same configuration, asset identities and source. |
| `gm_playmode`, `g_rpl_init`, `g_sgateopn`, `sigframe` | Select staging/termination behavior. Gate phase and angle can affect whether a step feeds artificial driving input. Pending signals affect outer transitions and crash-delay extension. |
| `elaptm1` | Enters finish times and changes interpretation of frame zero and the recording ceiling. Preserve across recording compaction. |
| Timer demand and capture state | `tmr2`, recorded extent, input tape, analog sample/validity queues, race tick countdown, replay speed/phase/pause, full checkpoint history and validity. Restore these for an exact outer live/replay/seek controller. Fixed-input continuation constructs demand from the next index and does not need pending physical input or past slots. |
| Penalty display and results | `g_penaltytm` and `pen_flag_count` are updated inside simulation but read for dashboard display. `race_stats` and `didrace` affect the outer result/evaluation workflow. `core.game_penalty` participates in finish calculations. |
| Camera/audio/platform | Chase camera state is carried in the original core. Selected view and audio listener state affect sound records. Driver/timer/input state belongs to outer services. Keep raw copies or reconstruct the visual state where exact continuation of presentation is needed. |

Evidence classes for the table are **VERIFIED_SOURCE** `game/carsim.c:movesim,gotosim,finishgame,moveplayer,myupdatesfx`, `game/race.c:gameint,run_game,moveeverything,doreplay`, and **INFERRED** for complete outer save/restore sufficiency. The maintained probe tests forward continuation after ordinary race resource setup.

## Native recommendation

Keep a separate classic replay decoder, race-control state, and checkpoint format. Checkpoint each subsystem's live state at a single step boundary. Continuation after an arbitrary frame needs the live six-byte RNG, a compatible initialized race definition, the next tape byte or future normalized controls and the race-controller state appropriate to the phase. Store immutable identities and status separately, rebuild pointers and derived caches, and keep historical seek behavior available for comparison. Document an explicit race-entry RNG policy for classic files, since they carry no seed field.

## Remaining unknowns

- **UNKNOWN** Original long 10 Hz live recording beyond slot 19 has no bounded machine capture here. The recorded interval arithmetic and 22,400-byte allocation imply a span mismatch, and the harness uses the port?s bounded extension. An original-machine guard/watchpoint plus a compatible track reaching frame 6000 could identify the first access and effect. Preserve unparsed long inputs as data and use the known slot bound for pointer-safe execution pending that result. This does not block ordinary-length playback.
- **UNKNOWN** Full live-mode controller restoration across buffer compaction, UI pause, finish and modal callbacks is beyond the forward adapter. Existing original replay tests cover the seek and pause paths, and an isolated offset experiment verifies finish timing. A round-trip experiment across compaction with queued analog samples and a second seek would resolve the larger closure. Preserve the controller and ring conservatively in a native full-session format. This blocks claiming exact arbitrary UI-session restore.
- **UNKNOWN** A file by itself cannot select the original session's pre-playback Kevin seed when its caller did additional UI work. The original source fixes the frontend initial seed and exposes the consumers. Sealed captures at race entry can reproduce specific sessions. A raw seed provided externally preserves those sessions and permits independent replay without blocking the classic simulation.
