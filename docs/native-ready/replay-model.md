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

Evidence classes for the table are **VERIFIED_SOURCE** `game/carsim.c:movesim,gotosim,finishgame,moveplayer,myupdatesfx`, `game/race.c:gameint,run_game,moveeverything,doreplay`, and **INFERRED** for complete outer save/restore sufficiency. The controller probe exercises seek and live continuation in the same process, then reconstructs the recorded path through the original replay format in a fresh process. For original configurations that consume stack residue, a session snapshot also needs the applicable external writes. ZCT074 at 30,000 cycles consumes the ES word left by INT 8 at SS:CA5E. [Stack timing evidence](determinism.md#timing-counterexample).

## Measured controller sequence

**VERIFIED_DIFFERENTIAL** The 20 Hz DEFAULT.TRK script enters real staging, enables mouse driving through the M key, then leaves staging with the right mouse button and an off-center X position. The first live input is 5, combining throttle with right steering. A brake plus leftward sample follows. At committed frame 621 the script enters replay and requests two one-frame backwards seeks. Both restore slot 1 at frame 600 and reload Kevin `522fa92b974f`. The two resimulation demands are 620 and 619. The first commit after each restore consumes byte 0 at old frame 600 and gives true elapsed frame 601. The comparison records controller values independently of the 0x460-byte core.

| Boundary | Old frame | Committed frame | Consumed byte | Checkpoint activity |
| --- | ---: | ---: | ---: | --- |
| First live input | 0 | 1 | 5 | Copy slot 0 |
| Before first seek | 620 | 621 | 0 | Most recent copy slot 1 |
| First resimulation after seek 621 → 620 | 600 | 601 | 0 | Restore and recopy slot 1 |
| First resimulation after seek 620 → 619 | 600 | 601 | 0 | Restore and recopy slot 1 |
| Continue Driving after confirming truncation | 619 | 620 | 0 | Keep earlier slots and overwrite the future tape |
| Last commit before Save Replay | 636 | 637 | 0 | Recorded extent is 637 |
| First commit in the freshly loaded file | 0 | 1 | 5 | Rebuild slot 0 |

Elapsed offset is 0 throughout. At 20 Hz the saved extent of 637 frames represents 31.85 seconds. The original and native saves contain identical headers, embedded tracks and 637 consumed bytes. Their SHA-256 is `3ee2a90c0e454d27f15396d296e99c9abd5cecfba4f03bded8eee435fb07afba`. Both fresh loads replay from the beginning with the controlled entry seed and reconstruct all 637 core images. The file format carries the final tape, so process restoration here is replay reconstruction. The staged controller and the earlier contents of the tape exist only in the first session. [Per-boundary observations and raw hashes](data/controller-closure.json).

## 10 Hz checkpoint writes and rollover

**VERIFIED_MACHINE** The guarded Unicorn experiment executes the locked `movesim`, `gotosim` and `moveeverything` instructions on a separate 12,000-byte synthetic tape. It seeds the old frame at each 300-frame interval and exercises the buffer-full prompt and one compaction. Frame 6000 writes slot 20 at offsets [22400, 23520) from `cvxs_a`. The remaining interval commits extend the written span to [22400, 44800). A backward seek to exactly 6000 selects slot 19 at frame 5700. Guard bytes around the complete probe spans survive. This measurement is independent of whether the damaged original session can keep rendering and driving through all 12,000 frames.

**VERIFIED_MACHINE** A separate original AD15 run loads a short 10 Hz COUNTACH replay with the same DEFAULT.TRK geometry and measures the live resource descriptors. Its arena base is `4C37:0000`. The first 16 bytes of slot 20 land in allocator padding at the end of `cvx`. The rest crosses the following allocations. **DERIVED** The guarded writes and independently observed descriptors give these half-open overwrite ranges for that profile.

| Offsets from `cvxs_a` | Owner |
| --- | --- |
| [22400, 22416) | `cvx` allocator padding |
| [22416, 29424) | `stCOUN.p3s` |
| [29424, 30576) | `adeng1.vce` |
| [30576, 32656) | `geeng.sfx` |
| [32656, 33328) | `fontled.fnt` |
| [33328, 44800) | A prefix of `stdaCOUN` |

**VERIFIED_MACHINE** The first full-buffer call sets the prompt flag and leaves both buffers intact. With the prompt acknowledged, the next call shifts 39 checkpoint entries and 11,700 tape bytes, then records one new byte at index 11,700. The last source checkpoint's frame word at `cvxs_a+44000` is rebased in place. The other 299 tail bytes remain stale. After compaction the buffer cursor is 11,700, demand and count are 11,701, and the 300-frame offset puts the next old-frame position at true frame 12,000. The first commit recaptures slot 39, consumes zero, and leaves true frame 12,001. **VERIFIED_SOURCE** The native extension stores slots 20–39 separately and computes its seek limit from the rate-dependent slot count. [Guarded span and arena receipts](data/checkpoint-window.json).

```powershell
python -m tools.native_ready.determinism.checkpoint_window
python -m unittest tests.test_native_ready_determinism_controller -v
```

## Native recommendation

Keep a separate classic replay decoder, race-control state, and checkpoint format. Checkpoint each subsystem's live state at a single step boundary. Continuation after an arbitrary frame needs the live six-byte RNG, a compatible initialized race definition, the next tape byte or future normalized controls and the race-controller state appropriate to the phase. Store immutable identities and status separately, rebuild pointers and derived caches, and keep historical seek behavior available for comparison. Document an explicit race-entry RNG policy for classic files, since they carry no seed field.

## Remaining unknowns

- **UNKNOWN** The physical neighbors of `cvx` depend on the allocator history and selected resources. The guarded machine experiment measures the write extent and the AD15 COUNTACH run identifies the affected objects for that arrangement. A sustained 10 Hz DOS recording with resource and write observation would establish when an affected consumer changes behavior. Bounded native slots preserve the tape and checkpoint transport. Exact reproduction of the subsequent damaged DOS session remains outside the demonstrated case.
- **UNKNOWN** A fresh-process resume with an in-flight analog sample or open modal controller state remains open. The live differential covers two seeks, truncation and save. The fresh process reconstructs from frame zero and the guarded test covers compaction separately. A session-format round trip across compaction with an occupied input-ring slot would test the full boundary. Preserve the controller, queued samples, RNG and ring conservatively. This limits claims of arbitrary session restoration.
- **UNKNOWN** A file by itself cannot select the original session's pre-playback Kevin seed when its caller did additional UI work. The original source fixes the frontend initial seed and exposes the consumers. Sealed captures at race entry can reproduce specific sessions. A raw seed provided externally preserves those sessions and permits independent replay without blocking the classic simulation.
