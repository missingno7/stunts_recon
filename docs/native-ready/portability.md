# Native portability

Audit the effective SDL3 C program and supply explicit arithmetic for a future 64-bit engine.

Evidence classes in this report apply to the stated observation, not to an entire
function. `VERIFIED_SOURCE` includes inspection of the production host adapters;
compiler results establish compilation and diagnostics, not historical behavior.
The structured inventory is [portability-findings.json](data/portability-findings.json).

## Scope and reproducibility

`VERIFIED_SOURCE`: `port/build.py:build_game_objects` expands the accepted project
headers, creates source-selected declarations with `tools/porting/host_probe_modes.py`,
rewrites historical scalar spellings, and applies gameplay, preview, renderer,
resource, sound, scene, timing and ABI adapters. The effective inputs are the
generated `host-build/overlay`, `config` and `include` directories, plus the 46
native/provider objects selected by `compile_port_sources`. Auditing only `game/`
would miss both fixes and residual host assumptions. Original C, matching ASM,
pinned MSC runtime and raw ownership remain distinct; this work changes none of
them and introduces no raw contribution.

`VERIFIED_SOURCE`: The initial worker preserved the source used by the compiler
and replay experiments under `build/workers/nr-portability/source/`. Its 223-file
receipt over C, headers, Python and JSON in game/lib/port/tools/porting hashes to
`b8cc2830dee2002b170e7811faaece7baab7410f1a8badfdb643c100599a202a`.
This is an experiment identity, not an acceptance hash. Other workers have since
edited shared sources. Saved compiler/replay numbers below refer to that snapshot;
the separately rerun semantic audit and focused tests use the current checkout.
The snapshot and bulky outputs are local, ignored evidence, not clean-clone inputs.

Run the new maintained tests from the repository root:

```powershell
python -m unittest tests.test_native_ready_portability_arithmetic tests.test_native_ready_portability_layout -v
python -m unittest tests.test_sdl3_word_arithmetic tests.test_sdl3_preview_arithmetic tests.test_sdl3_renderer_arithmetic tests.test_sdl3_engine_arithmetic -v
python tools/porting/semantic_audit.py --work build/workers/nr-portability/semantic-current
```

Repeat build experiments against either the current tree (omit `--source-root`)
or the preserved local snapshot:

```powershell
python tools/native_ready/portability/probe.py baseline --source-root build/workers/nr-portability/source
python tools/native_ready/portability/probe.py warnings --source-root build/workers/nr-portability/source
python tools/native_ready/portability/probe.py x64 --source-root build/workers/nr-portability/source
python tools/native_ready/portability/probe.py perturbed --source-root build/workers/nr-portability/source
python tools/native_ready/portability/probe.py replay --drawing-path dirty_rects
python tools/native_ready/portability/probe.py replay --drawing-path full
python tools/native_ready/portability/probe.py compat
python tools/native_ready/portability/probe.py strict-central
python tools/native_ready/portability/probe.py sanitizer-smoke
python tools/native_ready/portability/probe.py undefined-trap --source-root build/workers/nr-portability/source
python tools/native_ready/portability/msvc_probe.py
python tools/native_ready/portability/msvc_probe.py --atomics
python tools/native_ready/portability/msvc_probe.py --arithmetic-only
python tools/native_ready/portability/clip_probe.py baseline observed
python tools/native_ready/portability/clip_probe.py perturbed observed
python tools/native_ready/portability/summarize.py --output build/workers/nr-portability/measurements.json
```

The experiments use their own build directories. Replay runs use SDL dummy video
and audio, a manual clock, the existing replay fixture and startup seed,
`--audio-output=none`, and a 60-second timeout. They execute 2,550 ticks and record
362 simulation steps. The null sink retains logical audio activity. Sanitizer
smoke intentionally checks a small failing example to establish that a detector
actually works. No complete reconstruction gate was run by this worker.

## Measured results

`VERIFIED_SOURCE` / compiler measurements:

| Experiment | Result | Evidence |
|---|---|---|
| Effective native i686 baseline, GCC 16.2.0 | 38 game + 46 provider objects and link succeed; zero generated stubs | `experiments/baseline/{compiler,build-report}.json` |
| High warnings, same compiler, `-O2` | All 84 objects and link succeed; 3,209 object diagnostics | `experiments/warnings/compiler.json` |
| Effective x64, GCC 12.2.0 | All 38 game objects fail existing ABI assertions; 46 provider objects compile; no link attempted | `experiments/x64/compiler.json` |
| Diagnostic `host_probe` compat, x64 GCC | 38/38 syntax and object checks pass | `host-compat/results.json` |
| Diagnostic `host_probe` strict-central, x64 GCC | 38/38 syntax and object checks pass | `host-strict-central/results.json` |
| Current production semantic audit | PASS, 675 compiler assertions, 2,855 advisory risk occurrences | `semantic-current/report.json` |
| New arithmetic/layout tests | Five tests pass, no skips | direct unittest command above |
| Existing word/preview/renderer/engine tests | Seven tests pass, no skips | focused unittest command above |

All evidence paths in this table are relative to `build/workers/nr-portability/`.
`host_probe` uses diagnostic declaration views: its success does not override the
effective executable's i686 ABI requirement. The x64 failures include
`sizeof(void *) == 4`, AudioPayload/AudioTimer strides, and other pointer-bearing
aggregate contracts. They were retained and reported, not bypassed.

The warnings experiment adds `-Wall -Wextra -Wpedantic -Wconversion
-Wsign-conversion -Wshadow -Wpointer-arith -Wcast-align=strict -Wcast-qual
-Wstrict-aliasing=3 -Warray-bounds=2 -Wstrict-prototypes -Wmissing-prototypes
-Wcast-function-type -Wformat=2 -Wshift-overflow=2 -Wstrict-overflow=2 -Wundef`.
It also demotes the production `type-limits` error for this diagnostic build;
the baseline and default port flags remain unchanged. The largest categories
are 834 strict-prototype, 689 conversion, 594 sign-conversion, 321 char-subscript,
255 incompatible-pointer, 133 missing-prototype, 68 maybe-uninitialized and 44
cast-alignment warnings. Counts include repeated headers and are not unique bug
counts. Lack of a strict-aliasing warning is not evidence that typed overlays
obey C/C++ aliasing rules. Production game compilation uses no global signed
wrap or aliasing guarantee; host providers default to `-O0`.

`VERIFIED_SOURCE`: MinGW32 GCC 16.2.0 and MinGW64 GCC 12.2.0 both fail to link the
UBSan and ASan smoke programs: `cannot find -lubsan` / `cannot find -lasan`.
`C:/msys64/ucrt64/bin/gcc.exe` and `C:/msys64/clang64/bin/clang.exe` are absent.
The Visual Studio LLVM bin directory contains formatting/analysis tools but no
clang compiler. MSVC `/fsanitize=undefined` emits D9002 and ignores the option;
an exit-zero compile with that option is not a UBSan build.

`VERIFIED_SOURCE`: MSVC 14.50 x86 AddressSanitizer is available. The saved smoke
clean run exits 0 and its intentional stack bounds violation exits 1 with an
ASan report (`msvc-asan/run3.log`). The new arithmetic probe also builds and
runs with ASan, exit 0 (`msvc-native-asan/arithmetic-result.json`). An initial
attempt compiles 81/84 effective native objects; timer.c, tick_clock.c and
audio_sdl.c require MSVC's C11 atomic support option. With
`/experimental:c11atomics`, all 84 compile and the program links successfully
against the installed SDL3 import archive. The bounded intro/replay run exits 1:
ASan reports a one-byte read immediately after `s_dos_memory` (1,048,576 bytes)
in `audio_map_song_tracks`, generated audiores.c:7831. Its callers are
init_audio_resources, file_load_audio_resource and run_intro_looped. The symbolic
report comes from an ordinary `/DEBUG` link and ASan run, with no debugger
session (`msvc-native-asan/{compiler-atomics,link,replay}.json`). This is a
confirmed native bounds fault before the replay completes, not sanitizer-clean
integration. ASan does not detect every access crossing allocations inside the
single DOS-memory array; it reports the eventual array boundary here.

`VERIFIED_SOURCE`: A GCC `-fsanitize=undefined
-fsanitize-undefined-trap-on-error` build compiles all 84 objects and links
without libubsan. The earlier bounded run stopped at `audioresource_get_dword`.
Its source reads `*p` through a `U32 *` from resource bytes. The exact runtime
predicate and pointer were not retained as structured evidence; misalignment
is a plausible cause and a null/invalid span remains possible. This is a
code-correctness finding, not a sanitizer-clean run. No further debugger run
was made. Replace the typed load with a validated four-byte little-endian load;
also validate the resource lookup before loading, since a bytewise load alone
cannot repair a null/out-of-range pointer.

## Inventory and current handling

Each row has locations, historical intent, port handling and a proposed portable
formulation in the JSON. The list is an actionable inventory of risk classes,
not an exhaustive proof that all instances have been resolved.

| Risk | Existing handling and 64-bit consequence |
|---|---|
| Pointer truncation / pointer-integer conversions | `port/resource.c:segtoadr/adrtoseg` still round-trip via int32. Audio relocation also stores four bytes of native pointers. A 64-bit engine must use resource IDs/offsets and full host pointers in separate runtime storage. |
| int/long/pointer size assumptions | `legacy_target_widths` maps target int/long to 16/32-bit storage, but C promotions remain host promotions. Explicit native aggregate assertions require four-byte pointers. LLP64 Windows success does not establish LP64 portability. |
| Unaligned loads / strict aliasing | `lib/audiores.c:audioresource_get_word/get_dword` dereference typed pointers into byte streams. `line_input_font_header` is a live typed view of font bytes. Packing does not establish object lifetime or legal aliases. Decode bytes into owned fields; use byte access for serialized aliases. |
| Signed overflow / invalid shifts | Selected gameplay expressions have exact adapters; `game/race.c:run_game` staging offsets still shift potentially negative fixed-point values left. `game/render.c:drawhorizon` and sprite line steppers need their fractional-carry rules. Use unsigned bit arithmetic at the original width, explicit carries, and checked counts. |
| Signed right shifts | Preview SUB/SAR and selected gameplay shifts have portable helpers. Other retained `>>` expressions are advisory risk sites. Do not equate SAR with C division of a negative odd value. |
| Narrowing / sign and zero extension | Several adapters explicitly wrap and reconstruct signed values. Many native providers still cast high unsigned words to int16_t. Use the supplied sign-extension function and low-word operations, with tests at each truncation boundary. |
| Promotion / signed-unsigned comparison changes | Sentinel comparisons, wall threshold and inter-car penalty are adapted. A uint16_t promotes to signed 32-bit int on this host. Compare original word bits or sign-extended values explicitly; assigning only the final result to short is insufficient. |
| Negative division and modulo | Engine delta deliberately calls the MSC **unsigned** long divider after sign-extending a possibly negative product. Wheel-height division has a separate minimum-word anomaly. The supplied long/word divisions model their stated contracts; remainder is derived from the verified quotient identity, not a separately executed runtime remainder helper. |
| Fixed-point rounding | `fixedmult` at load 0x20044 takes product bits 14..29 then adds bit 13. `stunts_fixed_mul_round14` preserves that rule. Matrix products truncate without this rounding; word IMUL/SAR wraps the product before the shift. Keep these three operations distinct. |
| OOB indexing / cross-object spans | Wheel staging gathers 24 vectors and six origin words; the polygon link list explicitly owns index 400. `trackoverlapcheck` row 30 remains a conditional candidate for malformed maps. These registered fixes do not close arbitrary bounds questions. |
| Audio event bound uses pointer bits | `audio_map_song_tracks` computes track_end from `get_dword(&cur)`. The original adds only the returned low word to the FAR offset and retains the segment; the native expression instead adds process-address bits. MSVC ASan confirms the subsequent event scan reads beyond DOS-memory storage. Keep numeric offsets and checked resource cursors; changing only load alignment is insufficient. |
| Storage adjacency | Existing wheel/list contracts are handled. The global-layout replay experiment below detects an unresolved dirty-rendering sensitivity. No larger object extent is inferred from a symbol gap. |
| Packing / padding | Serialized and native pointer-bearing records have separate models. Target header and new layout assertions fix selected wire record sizes; native records still have a 32-bit ABI. Decode file bytes rather than reading C++ structs directly, and never hash native padding/pointers. |
| Cross-TU declarations | Audio aggregate and several function signatures are adapted. 255 incompatible-pointer diagnostics remain. Structurally similar local tags and old unspecified argument lists require one shared typed interface before a C++ migration. |
| Function pointers / unprototyped callbacks | `route_audio_vectors` replaces DOS driver-image calls with a typed host dispatcher; audio end callbacks become real function pointers. The historical line editor's split timeout is passed explicitly. Diagnostic declarations still retain many `f()` prototypes; C++ gives that spelling different semantics. |
| Initialization / lifetime | BSS zero initialization is defined; 68 optimized warnings identify possible uninitialized locals, including carsim's `targetPast.x`. They are candidates, not 68 confirmed faults. Font/resource typed views and in-place pointer relocation do not create C++ objects. Explicitly initialize semantic state and keep byte storage separate. |
| Endianness | `port/resource.c` already has bytewise LE decoders; legacy audio helpers and raw state copies retain little-endian assumptions. New LE helpers support arbitrary byte alignment. Layout assertions alone do not prove endian independence. |
| Threads / races | Guest timer callbacks run through the cooperative tick dispatcher; main/guest use a mutex/condition grant barrier. `audio_sdl.c` exchanges PCM using one-producer/one-consumer acquire/release atomics and does not expose game pointers to the device callback. This is source evidence, not a ThreadSanitizer proof of every shared diagnostic/shutdown field. |

`VERIFIED_SOURCE`: `port/semantic-spans.json` has two registered contracts:
wheel cross-global inputs and polygon head index 400. The current audit covers
the corresponding producer/consumer spans and retains other candidates as
unresolved. `port/semantic-contracts.json` distinguishes expression windows,
routine cases, composite render paths and layout-only evidence. The audit
does not rerun its referenced behavioral tests or certify an enclosing routine
from an expression match. The existing static audit's mouse, alias-order,
filesystem and joystick findings remain bounded evidence; this report does
not reopen their source conclusions.

## Controlled storage-layout experiment

`VERIFIED_SOURCE`: The scratch perturbed build adds `-fdata-sections`, reverses
the link object order, and uses `--sort-common=descending`. Its map and `nm -n`
comparison show 1,007 of 1,009 common data symbols moved. For example,
pts_set-to-secondveccar changes from 64 bytes to 124,275,360 bytes, and
pos_pt-to-ancv2 from 8 to -88,444 bytes. This tests actual changed relationships,
not merely a new executable hash. These three changes form one perturbation;
the experiment does not isolate a particular symbol or optimizer effect.

`VERIFIED_SOURCE` / native-to-native experiment: For each drawing path, baseline,
baseline-repeat and perturbed replay runs complete. The baseline repeats match
all recorded observations after removing only host timestamps and frame IDs.
All three runs match 362 simulation-step events and 362 state snapshots.
With `full`, all 681 frame events and 3,074 publication events also match.
With `dirty_rects`, 139 of 681 frame hashes differ, first at tick 996,
simulation step 115, game frame 80. Publications change from 3,697 to 3,396;
sprite_blit_to_video publications account for that count change (1,965 to 1,664).
See `experiments/layout-replay-{dirty_rects,full}/comparison.json`.
This is a native metamorphic result, not an original-versus-native differential
claim and not proof that all simulation state was observed.

`VERIFIED_SOURCE`: A follow-up instruments the unchanged `addzone` append site
to report writes to rectclip at indices >=15. Both layout variants complete
with zero such reports. This bounded negative result does not establish all
rectangle bounds or identify the mismatch's cause. Expanding rectclip is not a
justified fix. No default source/storage change was made.

## Portable arithmetic and bytes

`DERIVED`, with the finite machine checks below:
`tools/native_ready/portability/include/word_arithmetic.h` represents register
contents as uint16_t/uint32_t. Signed interpretation is a value calculation,
not an out-of-range unsigned-to-signed cast. It supplies low-word add/sub/mul,
signed/unsigned comparison, signed/unsigned 16x16 products, low-32 long multiply,
sign/zero extension, narrowing, arithmetic shifts, truncated full-product and
wrapped-word fixed-point shifts, rounded Q14 multiply, division/remainder,
0x400-unit angle wrapping, and bytewise LE load/store. It is header-only C11 and
C++20-compatible, with no global state. LE helpers require a valid live span.

The arithmetic shift takes an **effective distance**, saturating to sign fill
for >=32. The MSC long shift wrapper separately narrows its count to CL; for
example, 256 becomes zero. This is not a universal model of every x86 shift
opcode's count masking. Division returns a status for zero instead of executing
host UB. Word signed division reports overflow for -32768/-1. The original MSC
long helper returns 0x80000000 for INT32_MIN/-1, and the long primitive preserves
those bits. No arithmetic trap is silently converted to a valid guest result by
the production port; integration must choose its existing guest-error boundary.

`VERIFIED_MACHINE`: The new test loads the locked image through diffharness,
checks recorded far-call anchors and accepted runtime owner extents, and
executes __aFlmul, __aFldiv, __aFuldiv and the actual DX:AX/CL right-shift helper.
It also executes `multiply_and_scale` at load 0x20044, the original engine
delta window at load 32330..32365 (including unsigned runtime division), and
the wall word-arithmetic window at 21706..21736. There are 1,151 operation/input
rows: 233 each for multiply, signed divide, unsigned divide and rounded Q14;
143 shifts; 48 engine cases; 28 wall cases. This includes 26 zero-denominator
trap cases. Remainder follows `n = q*d + r` in independent Python/int64
arithmetic; no standalone MSC remainder helper is claimed to have been run.

`VERIFIED_MACHINE`: A separate 18-case original-window test at
load 164857..164881 executes the call to audioresource_get_dword and the
track_end assignment. Across six offsets and three segments, the original
stores `(segment, (offset + offset) & 0xffff)`. It passes **the address of cur**
to the load helper, not cur's pointee. The generated C preserves that source
expression but loses MSC's low-word FAR pointer addition when executed on host
pointers. This explains a concrete representation error on the ASan path;
whether all of the original event walk is semantically intended remains unknown.
The test compares the original result to the portable word-add primitive with
an unchanged numeric segment. A normalized host-to-FAR conversion can lose the
original non-normalized offset and is not automatically a valid repair.

`DERIVED` / independent arithmetic tests: The C program checks all 65,536 word
values against eight boundary operands (524,288 pairs, not all 2^32 pairs),
18 arithmetic-shift distances per word, all-word extension/narrowing and angle
wrap, negative division/remainders, distinct fixed-point rounding rules,
misaligned byte loads/stores and dword sign boundaries. Expectations use
wider arithmetic and floor-division formulas. It compiles with high warnings
as errors in both C and C++. Serialized layout assertions pass under installed
i686 and x64 GCC for replay GAMEINFO (26 bytes), high score (52), target SIMD
(776, including its four-byte runtime pointer token slot), shape2d (16),
shape3d header (4), vertex (6), and selected field offsets. These are source
layout checks, not a claim that every resource was decoded or that native
pointer-bearing structs can be serialized.

## Native recommendation

Keep the faithful indexed renderer as an oracle. Use owned C++ runtime records,
typed resource handles/spans and fieldwise little-endian codecs. Keep the
classic arithmetic boundary small: explicit widths, wrap points, signedness,
rounding and alias/write order are gameplay behavior; native pointers and
compiler-specific packing are representation choices.

Integrate the new header through a reviewed port-only adapter change, with the
existing machine tests retained. Replace equivalent helper bodies one at a
time, especially distinguishing rounded fixedmult from matrix truncation.
First close the confirmed audio event-bound fault, audio byte-load and
pointer-relocation assumptions, and the dirty renderer's layout sensitivity;
then unify cross-TU declarations before widening
the executable ABI. Do not remove i686 assertions to obtain a superficial x64
compile. Integration details and concrete follow-ups are in
`build/workers/nr-portability/HANDOFF-NOTES.md`.

## Remaining unknowns

1. **Dirty-rendering layout sensitivity.** Unknown: the precise storage/read
   dependency causing the pixel/publication differences. It matters for faithful
   rendering after source reorganization. Evidence: matched repeats and
   simulation snapshots, differing dirty output, fully matching full redraw.
   Tried: object/data layout perturbation and rectclip append instrumentation;
   no rectclip append >=15 occurred. Resolve with bounded comparison of dirty
   lists, sprite/cache state and aliases at tick 996, then a smaller isolated
   layout change. Native impact: do not certify dirty rendering as storage-order
   independent. Conservative full redraw is safe for the measured path; it is
   not a proof for every scene. Blocks closing portability of that faithful
   renderer path, not native architecture planning.
2. **Resource-load runtime check.** Unknown: the exact alignment/null/span
   predicate at the earlier audioresource_get_dword stop. Evidence: worker
   continuation observation and the source's typed dereference. Tried: UBSan
   trap build and bounded replay; no further debugger sessions. Resolve with
   explicit validated spans and byte-load unit/differential cases, not a
   guessed fallback value. Native impact: alignment-safe loads plus proper
   resource lookup failure handling are required. Conservatively retaining
   resource bytes is safe storage; dereferencing an unchecked pointer is not.
   Blocks claiming sanitizer-clean resource handling.
3. **Unreviewed arithmetic/aliases/declarations.** Unknown: which of 2,855
   advisory sites and 68 optimized initialization warnings are reachable faults
   versus deliberate target behavior or analysis limits. Evidence: current
   semantic report and snapshot diagnostics; selected helper tests pass.
   Tried: high warnings, both host-probe modes, native x64 assertions and finite
   original-machine checks. Resolve by per-routine width/span/alias contracts
   and varied replay/routine cases. Native impact: no wholesale direct C++
   reuse certification. Raw bytes plus explicit checked operations are safe
   conservative representations; incompatible function calls are not. Blocks
   affected subsystems' portability signoff, not all engine work.
4. **Audio event-bound semantics beyond the window.** Unknown: the purpose of
   the original FAR offset doubling and the complete valid-input event spans.
   It matters because native ASan confirms a bounds fault during intro audio
   initialization. Evidence: symbolic native ASan report, source expression,
   and 18 original machine cases proving offset/segment behavior. Tried: full
   84-object ASan build/link, bounded run and original instruction-window tests.
   Resolve with resource-owned cursors and independently established event and
   relocation extents, compared against original valid assets. Native impact:
   do not reuse this pointer arithmetic or guess that `get_dword(&cur)` meant
   a header load. Raw immutable bytes and separately decoded references are
   safe; unchecked native pointer scanning is not. Blocks sanitizer-clean
   intro/audio loading and direct 64-bit reuse of that function.
5. **Full memory/race detector coverage.** Unknown: all replay paths under
   memory, alignment, UB and race instrumentation, including live audio and
   shutdown timing. Evidence: missing MinGW sanitizer libraries, MSVC smoke
   detection, clean arithmetic ASan run, native compile/link and first-fault
   receipts, and source-reviewed guest/audio ownership. Tried: installed toolchains and
   the bounded probes above. Resolve with an integrated sanitizer-capable
   toolchain after fixing the first fault, plus device/shutdown stress and a
   race detector on a supported platform. Native impact: retain
   ownership/barriers and immutable PCM exchange.
   Conservative single-owner simulation is safe by design; unreviewed host
   fields remain unproven. Blocks a global sanitizer/race-free claim, not the
   tested arithmetic primitives or the wire-record model.
