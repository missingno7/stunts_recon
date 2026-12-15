# Route costs, missing successors and last-row contact

This note identifies which values a classic race must retain when the original reads across allocation boundaries. It supplements [Route data across storage extents](track-model.md#route-data-across-storage-extents) and [determinism](determinism.md). All instruction locations are load-image offsets in hexadecimal. The [measurements](data/route-heap.json) contain hashes and derived values only.

## One track, two opponent routes

**VERIFIED_DIFFERENTIAL, baseline.** The earlier port sent the opponent down a different road after a reload. Start FAST with JAGU against opponent 3 in another JAGU, play eight throttle inputs, open the pause menu and load DEFAULT with PMIN against opponent 3 in another PMIN. Keep accelerating. With AD15, DOS chooses successor 59 at node 9. The baseline port chooses 10. The eight prior states and the first 320 target states agree across all 1,120 bytes. At state 321 both opponents index word 10 of `td3`. DOS steering is -1 and baseline steering is +1. Their world positions are respectively (491524, 29331, 960987) and (491535, 29331, 961010). Both drivers also show the same fork discrepancy in the short setup tests. The extended drive ran with AD15 only. See `drive-ad15-3` in the measurements.

**VERIFIED_MACHINE.** Each row below starts in its own DOSBox-X process. History 0 loads the target directly. Histories 1 to 3 first play eight recorded FAST steps with opponent 3 and matching player and opponent models. The same process loads DEFAULT from the replay menu. History 2 retains the models and sky, invoking the in-place recompile in `game/race.c:doreplay`. The other reloads replace the race resources. Both driver profiles produce identical 256-byte tables for each history. These are pre-increment weights. Each candidate sum includes one extra unit for each visited node. The two paths have 59 and 80 charged nodes respectively.

| History | Source of weight indices 99 through 255 | Sum via 10 | Sum via 59 | DOS word 10 | Baseline word 10 | Production word 10 |
|---|---|---:|---:|---:|---:|---:|
| 0 fresh | 157 bytes of value 9 | 2370 | 3078 | 10 | 10 | 10 |
| 1 COUN | previous copy at byte 2401 | 2419 | 3591 | 10 | unavailable | 10 |
| 2 PMIN | 157 zeros at the higher allocation | 2199 | 3024 | 10 | 10 | 10 |
| 3 JAGU | previous copy at byte 1953 | 3675 | 3552 | 59 | 10 | 59 |

**VERIFIED_SOURCE and VERIFIED_MACHINE.** `game/trkscene.c:opponentcompile` obtains `sped` at 1183E. The speed copy at 11849 reads 16 bytes. The unsigned road-code lookup at 118EE and byte fetch at 118F9 use the same base. DFS explores primary links first and only replaces a winner on strictly lower cost. The compared live sequence includes the closing 0 and both extra words. Subsequent untouched words can retain an earlier sequence.

**VERIFIED_MACHINE.** At the target `file_decomp_vle` entry the 993 packed OPP3 bytes occupy [528,1521) relative to the output base. On return [0,1462) matches the full independently decoded file. Bytes [1462,1678) survive unchanged through `closeresource` entry. The base segments are 539D and 5349 for AD15 and PC15 respectively, except for history 2 at 8A9C and 8A42. The dump covers [0,2048) in four observer regions. The following classification applies to the measured OPP3 archive.

| Read site | Classification | Producer |
|---|---|---|
| `sped[0..15]` | Invariant for fixed archive | Declared speed chunk at 1422 |
| `sped[16..39]` | Invariant for fixed archive | Remainder of decoded archive |
| `sped[40..98]` | Invariant for these loads | Last 59 bytes of the shifted packed input |
| `sped[99..255]` | History-dependent | Previous contents at [1521,1678), including the released second car copy |

**DERIVED, checked against all 256 entries.** Let R round up to a multiple of 16. The packed start is R(decoded) + 64 - R(packed), from `lib/fileio.ASM:_loadpacka`. For two successive races each using a matched car pair, `game/trkscene.c:init_3dcars` allocates the first model and copies it into `car2`. `lib/startup.c:resmem` adds a paragraph to the already rounded copy size. Relative to the common end of the checkpoint allocation, the new archive starts at 2 R(new model) + 16. Subtract R(old model) and add 1521 to locate the first surviving byte inside the old copy. The decoded PMIN size is 3932, COUN 6994 and JAGU 7456. The predicted offsets agree with the prior live module descriptors and all 157 bytes of the corresponding decoded models. This formula requires the measured allocation order, an actual reload, and the absence of intervening writes. The in-place recompile has a different base.

**VERIFIED_DIFFERENTIAL, baseline.** GDB reads the post-adapter table and native `td3` at initialization. The baseline agrees for every fresh cost and differs at all 157 trailing indices in histories 2 and 3. For history 1 the baseline stops at the second load dialog after eight matching states.

**VERIFIED_DIFFERENTIAL, causal control.** The historical private build in `experiment.py` copied the second model before release and projected the next archive position from both live model sizes. It recovered the interval beginning at 1953. All 256 weights, the live lap including sentinels, the prior eight states and all 650 target states agreed with DOS.

**DERIVED, production rule.** During the first direct pause-menu resource replacement after the initial race, `port/resource.c:port_classic_route_save_copy` takes ownership of the known decoded bytes of the earlier matching pair's `car2` at `removegamefiles`. The hook at the purge refreshes the copy after the original tire reset. After `init_3dcars`, the same checkpoint anchor and a newly allocated matching pair establish `R(player) + copy_span` as the next archive base. The code checks the bounded packed workspace and the two temporary simulation-data reads. It counts allocations across those calls to detect extra allocations, and bounds the original temporary writes by their paragraph spans, including the additional four paragraphs for packed archives. It preserves decoded bytes and the surviving packed input. The remaining bytes come from the saved model only if the entire interval belongs to its decoded span and starts beyond both earlier writes. The saved state is consumed once. Single cars, different cars within a pair, in-place recompiles, later replacement histories and unverified spans retain the value-9 fallback. The route compiler uses unsigned road bytes as indices and the existing DFS tie break.

**VERIFIED_DIFFERENTIAL, production.** The production build matches all 256 costs and the live lap for fresh loads, the COUN full replacement and the JAGU full replacement under AD15 and PC15. The AD15 JAGU drive agrees for the prior eight states and all 650 target states. Both PMIN in-place captures still differ at 157 costs. Their selected paths and all 50 measured target states agree. All 21 case streams agree across complete serialized states, including the COUN row and missing-link cases that the baseline could not load.

**VERIFIED_DIFFERENTIAL, corpus.** Independent existing DOS receipts confirm 21292 states for DEFAULT, 410 for ZCT069_18BONZAIJOE and 5250 for ZCT076_01CTG. The reruns reproduce the same pre-existing first sound-target difference for each replay. The 26952 state comparisons reuse corpus evidence and add no unique mileage.

**VERIFIED_MACHINE, CO-02 scope.** The independent track model agrees with every active primary and alternate link, effective road byte, column and row on the captured FAST (169 nodes), DEFAULT (128), ZCT069 (188) and custom (8) graphs. This separates the gameplay discrepancy from graph compilation.

## COUN load-dialog memory

**VERIFIED_SOURCE and VERIFIED_MACHINE.** `lib/memmgr.ASM:_unlockedmemory` at 2117B subtracts the low top descriptor's start and size from the absolute arena ceiling. Holes below that descriptor count toward the low span. The ceiling remains independent of cached high descriptors. `lib/fileio.ASM:_loadpacka` at 20DE6 reserves a single workspace, reads packed bytes near its end and shrinks the same block to the decoded paragraphs. `arena.py` records the low descriptor and ceiling entering `game/uires.c:point_in_rectangle` at 274B0. The DOS top is the race's MCGA window in both profiles. The ceiling is segment 9FFF.

**VERIFIED_DIFFERENTIAL.** The baseline native loader kept its packed source allocation live while reserving the decoded archive. Its first-fit arena left holes after the short-lived buffers went away. For AD15, GDB measured 319744 live padded bytes at the second dialog and another 51760 bytes below the top in holes. The fix copies the packed overlap while the source is live, then frees the input before reserving the decoded archive. The AD15 live padded total remains 319744 and the holes shrink to 18464. `port/memory.c:unlockedmemory` measures the current top using the original contract.

| Driver | Second dialog requires | DOS free | Baseline free | Production free | COUN target states matched across branch, missing link and child runs |
|---|---:|---:|---:|---:|---:|
| AD15 | 23202 | 70480 | 21712 | 55008 | 375 |
| PC15 | 23202 | 71920 | 23056 | 56464 | 375 |

## Missing successor

**VERIFIED_MACHINE.** The local community replay `ZCT069_18BONZAIJOE.RPL` has 188 route nodes. DOSBox-X captured `findcar` at 07816 on inputs 113 and 154 for both driver profiles and histories 0, 1 and 3. The diffharness re-enters the locked routine with the captured tables, cell, position, anchor, stack address and exposed marker byte. It checks AX, the output words and cached cell. Memory hooks verify the following reads.

| Read site | Classification and producer |
|---|---|
| `mark[-1]`, 078CF | Invariant on entry to the first missing edge for these searches. BP-5A3 is the high byte of a valid coordinate temporary. It reads zero. The visit writes 1 at 0793D. A later pop at 078E9 leaves CB hex on this stack. |
| Road, column, row and alternate of -1 | Invariant in this matrix at 0, 0, 0, -1. Respectively the last tape byte, last backup byte, column slot 900 and primary slot 900. Measured track-relative offsets are 527D, 64B8, 683D and 0708 hex. The spans belong to the startup layout in `game/frontend.c:main`. |
| Primary of -1, 078B9 through 078C5 | Driver and model-layout dependent. Doubling FFFF wraps to FFFE within the track segment. The owning dashboard is stable across reloads for a fixed race profile. |
| `mark[247]` on AD15 | History-dependent. The clear loop stops at 188. Fresh input 113 reads 0 at SS:C6E1 and leaves 1. With either earlier FAST race the byte is already 1 at target frame 0. The unused node's road and coordinates are zero and both links are -1. All three paths return distance 111. |
| `mark[6428]` on PC15 | Invariant in these runs at 121. SS:DF06 maps to the live `MAIN.RES` at byte 502. The alternate stack byte for 247 is irrelevant here. |

**VERIFIED_MACHINE.** The observed track segment is 4577 hex under AD15 and 4523 under PC15. The single-PMIN dashboard offsets are 1DCE and 1E2E hex, yielding 247 and 6428. The two-PMIN offsets are 0E5E and 0EBE, yielding 7935 and 3148. The latter are setup measurements, with no claim that these words were followed in the DEFAULT race. The single-car offset difference is six paragraphs, matching the engine voice allocation difference of 72 versus 66 paragraphs. At input 154 both actual marker reads are nonzero. The search returns distance 112 and the penalty rises from 0 to 6720 at state 155. Replacing just the wrapped input with zero under Unicorn changes the distance to 12. **DERIVED** from `game/carsim.c:moveplayer`, this would cost 720 frames at 20 Hz.

**VERIFIED_DIFFERENTIAL.** The bounded native stop for an index beyond the compiled count reproduces all 155 states on fresh and JAGU reload runs under either driver. It bypasses the unused-slot read on fresh AD15. The earlier ZCT076 result in [determinism](determinism.md) shows why a rule that always stops at -1 would lose a legitimate finish when the wrapped index is zero.

## Last-row child

**VERIFIED_MACHINE.** `capture.py:tape` builds an eight-node closed road circuit with a start at (5,29) facing east. A horizontal corkscrew at (7,28) owns the FE child at (7,29). Continuous throttle carries the car straight beyond the bend. All six sessions reach the child at input 92. All 49 child probes per session return two points, (7620,0,-512) and (7740,0,512). The first `finishgame` call is mode 5 for player 0 at input 156. In `game/carsim.c:movecar` the auxiliary hit path would call mode 1. This run exercises the read without showing a crash caused by it.

**VERIFIED_MACHINE and VERIFIED_SOURCE.** At 0FB86 and 0FBEB, `game/trkscene.c:getwpinfo` uses the row-plus-one word for qualifying FD and FE children. The FE example reaches DGROUP:81B8. The word is **resource-dependent**, invariant at zero during all measured drives. The first `initsim` sees 0902 hex on AD15 and zero on PC15. The race resource setup leaves zero before driving, including after reload. See `lib/audiores.c:audio_map_song_instruments` and `port/classic_parity.py`. The diffharness control varies the offset from 128 to 640 and both returned Z values increase by 512. This does not establish a corresponding wheel displacement. Wheel contact uses `getpinfo`.

**VERIFIED_DIFFERENTIAL.** All 170 states match on the two fresh and two JAGU reload runs. The auxiliary coordinates are original routine measurements. The comparison covers serialized state, not the native routine's scratch vertices.

## Sequence guards

**VERIFIED_MACHINE.** `machine.py:guard` invokes the entire locked `opponentcompile` at 117CA with an OPP1 archive in its resource cache and a synthetic single-cycle graph. It verifies the complete sequence, preceding canary, and all 64 words in the following aerodynamic span. The lap copy at 11974 includes closing node 0. The extra stores at 1198C and 1199F write 0 and 1. With 898 nodes all stores fit through index 900. At 899 nodes index 901 writes 1 to player aero word 0. At 900 indices 901 and 902 overwrite aero words 0 and 1 with 0 and 1. All remaining guards survive. These are compiler inputs, not evidence that a shipped course reaches these sizes.

## Native recommendation

**Design.** Give the clean engine explicit missing links, parent-relative contact geometry and a route-cost table covering every effective element. Allocate lap length plus three words when exporting a classic sequence. Keep the extra words separate from aerodynamics. Preserve the visited order and strict tie break.

**Design for classic replay.** Record the resolved 256 unsigned weights or the compiled opponent sequence at preparation. Store the driver/model-derived wrapped transition, bounded predecessor values, any exposed out-of-count marker and the signed CHHT offset alongside the track. Preserve a changing marker across calls where that profile consumes it. Recompute the preparation on reload, including same-car recompilation. A checkpoint that references the immutable prepared data can avoid copying it. A replay that restarts from only the tape and asset names cannot select between the measured JAGU and fresh paths. A loader that must reproduce the preparation should retain a bounded record of displaced spans and overlay each later write, including temporary packed input. Never dereference a freed allocation or let the current sound device drive collision geometry.

## Remaining unknowns

- **UNKNOWN, SC-03.** The last writers of the fresh 9s and high-arena zeros, and the behavior of different car pairs, cache hits and repeated menu cycles remain open. We measured four histories and matched two surviving spans to prior car copies. The in-place cost difference remains observable in the table and could affect another track. Trace the high span's last writes and instrument low allocations, moves and releases across additional histories. Saving the resolved table is safe. Exact arbitrary-history replay imports remain blocked without a profile or extra metadata. Clean route construction can proceed.
- **UNKNOWN, SC-02.** The writer that seeds C6E1 between FAST and target frame zero, nonzero predecessor tails and other unbounded successor indices could change recovery. We checked two searches per session and forced only the wrapped word in a separate control. A write watch across the pause UI and a full 12000-byte tape with a nonzero last byte would distinguish those producers. Preserve observed inputs for classic profiles and reject unsafe indices elsewhere. This limits historical replay guarantees only.
- **UNKNOWN, SC-04.** No tested race kept a nonzero CHHT offset at contact. Trace alternate resource mappings through the first physical hit, including an FD child, to establish whether a live crash changes. Retaining the observed word is safe. Defined map geometry can proceed independently.
- **UNKNOWN, CO-02.** The four verified graphs do not exercise every reverse-path union, sign crossing or scene-object variant. Compare those products on a broader authoring corpus before replacing the entire compiler. Keeping unresolved raw selectors and independently verified route products is safe for these races. General authoring remains open.
- **UNKNOWN, extreme laps.** A legal 899- or 900-node course reaching a later aero lookup remains unobserved. Exercise editor output and watch the next aero use before claiming a physics effect. The guarded sequence is safe for new content. The measured replay histories can proceed.
- **UNKNOWN, remaining arena difference.** Native free counts still differ from the original because their live resources occupy different spans. The staging control isolated the COUN dialog failure and verified that both drivers can reload. Match each remaining hole to the allocation and resize that produced it to predict tighter menu histories. Bounding writes and allowing the existing allocator fallback is safe for the measured paths. Exact arbitrary-history window capacity remains open.

## Reproduction

Run from the repository root with the pinned Python dependencies, original assets, local ZCT069 file, sealed observer, i686 build tools and GDB. Set `$dosbox` to the sealed build. Pass it to capture and arena, and use `ROUTEHEAP_OBSERVER` for the production tests. The tracked utilities use worker-local output roots. [Corpus receipt](receipts/corpus.md). Each output directory must be new.

```powershell
$w = "build/workers/nr-routefix"
$t = "tools/native_ready/routeheap"
$env:ROUTEHEAP_OBSERVER = (Resolve-Path $dosbox).Path
python -B port/build.py build --build-dir "$w/sdl3"
$run = [guid]::NewGuid().ToString('N')
python -B "$t/capture.py" --dosbox "$dosbox" --out $run
$captures = "build/workers/nr-routeheap/$run"
python -B "$t/native.py" --build-dir "$w/sdl3" --inspect --arena --out $run
python -B "$t/production.py" --captures "$captures" --native "$w/$run"
python -B "$t/arena.py" --dosbox "$dosbox" --out "arena-$run"
python -B "$t/machine.py"
$env:STUNTS_TEST_EXECUTABLE = (Resolve-Path "$w/sdl3/stunts.exe").Path
python -B -m unittest tests.test_native_ready_routeheap_ownership tests.test_native_ready_routeheap_production -v
```

**Evidence scope.** Historical runs used `evidence`, `native-evidence` and `control` under `nr-routeheap`. The first command regenerates the original series. Capture can be split by `--audio ad15` and `--audio pc15`. JSON counters are per target and exclude the eight-step prior session. Address pilots and repeated prefixes add no unique coverage. `production.py` uses `report.py` to verify receipt hashes, live pointers, packed and decoded spans, all cost bytes and ordered lap words, then compares complete state snapshots. The first-difference pair lists DOS first. The live tests use the sealed observer and skip unavailable local inputs.

The corpus control used `tools/porting/replay_corpus.py:run_port,compare_reference` with the original input scripts and packed references. Use the [tracked corpus batch](validation-coverage.md#reproduction) for new captures or recovery. [Result receipt](receipts/corpus.md).
