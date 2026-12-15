# Stunts 1.1 (MCGA): source reconstruction and SDL3 port

`game/`, `lib/` and `include/` are source code for the original MS-DOS executable: 38 C files and 40 MASM modules that, built with the original Microsoft toolchain, reproduce the executable byte for byte, including the order of its relocations. No bytes are copied from the original. `port/` builds a native SDL3 version of the game from the same sources.

## Current status

The reconstruction is complete in the sense of the proof: `python tools/validate.py` reports `HYBRID_EXACT` and `python tools/histbuild.py` rebuilds the packed executable from sources alone (`BUILT_EXACT`). What that proves about the original, which parts of the tree are our own choices, and what stays unknown is stated in [docs/reconstruction.md](docs/reconstruction.md).

Questions about the running game and its data formats are in [unresolved questions](docs/unresolved.md); the port is described in the [SDL3 handoff](docs/porting/HANDOFF.md) and measured against the [runtime oracle](docs/porting/runtime-oracle.md).

Two tags mark milestones: `exact-v1` (29 September 2026) is the first state that reproduces the executable byte for byte, with sources still in matching-campaign form ([freeze record](docs/freeze.md)); `source-v1` (14 November 2026) is the readable source tree that closed the reconstruction.

## Setup

The native SDL3 game lives in `port/`. Build with
`python port/build.py build`, then launch `build/sdl3/stunts.exe` or run
`python port/build.py run --no-build`. The executable finds its copied assets
next to itself. See the [SDL3 handoff](docs/porting/HANDOFF.md) for toolchain,
runtime coverage and validation details.
The resizable window defaults to 960Ă—720: the original 320Ă—200 grid is presented
at its intended 4:3 display aspect. Alt+Enter toggles borderless fullscreen on
the current monitor and restores the previous window size and position on exit.
Run with `--renderer=modern` for native world
polygons and additional horizontal visibility in widescreen, or
`--renderer=faithful` for the exact indexed reference (the default). The JSON
`renderer` setting accepts these same names. See the
[renderer contract and evidence](docs/porting/modern-renderer.md).
To install beside existing game files, run `python port/build.py package`,
extract `build/sdl3/stunts-sdl3-win32.zip` into the game folder, and launch
`stunts-sdl3.exe`. The ZIP includes the required SDL DLL.
First launch creates `config.json` beside the executable; upgrades preserve it.
Older files can omit the new settings and receive the defaults shown here:

```json
{
  "manual_word_check": false,
  "renderer": "faithful",
  "frame_rate": 20,
  "detail_level": 0,
  "drawing_path": "dirty_rects"
}
```

Set `manual_word_check` to `true` to restore the original manual-word prompt.
`renderer` accepts `faithful` or `modern`. Startup `frame_rate` accepts 10 or 20;
`detail_level` ranges from 0 (highest detail) to 4; `drawing_path` accepts
`dirty_rects` (the original dirty-region optimization) or `full` (full redraw).
These defaults explicitly retain the current fast-machine profile. The port
skips timing calibration; a recorded replay retains its rate where the game
originally uses the replay header. Override settings for a launch with
`--renderer=... --frame-rate=10 --detail-level=2 --drawing-path=full`.
Command-line overrides do not rewrite your config. The native panorama uses
nearest-neighbour sampling, preserving the original pixel art.

Players receive a fresh OS entropy seed each launch. Use `--seed=12345` (decimal
or `0x` hexadecimal) to reproduce startup randomness; `--debug` records the seed
and startup settings in the trace. The existing `--test-startup-seed=PATH`
original-state fixture remains available and takes precedence at its injection
point. It uses a fixed seed of 1 unless `--seed` is also supplied.

`--audio=ad15` (default) and `--audio=pc15` choose drivers and resource banks.
Use `--audio-output=none` to mute output while running identical sound logic;
`--audio-output=device` is the default. Legacy `--audio=none` still disables the
driver and its game-side callbacks, so it is not the equivalence-test null sink.
`--audio-buffer-frames=512` or `2048` requests device buffering (128..4096,
powers of two). The device consumes queued PCM only; all driver state advances
from game ticks. Queue diagnostics, including underruns, are written to traces.
These options also work with `python port/build.py run`.

Crash reports go into the executable's `diagnostics` directory. Launch with
`stunts-sdl3.exe --debug` to also record detailed logs and gameplay/input traces;
ZIP the newest diagnostics session after a failure. See the SDL3 handoff for details.
For a visual bug, run with `--debug`, press **F12** at the problem, and provide
that diagnostics session with the saved replay, track, camera and replay frame.
Run `python tools/porting/semantic_audit.py` for the production layout/ABI checks
and function-level risk/coverage map. See the [semantic audit](docs/porting/semantic-audit.md)
for its bounded claims and unresolved coverage; normal validation includes it.
The build provisions the hash-pinned Nuked OPL source into ignored
`build/dependencies/nuked-opl3`. For an offline build, set `NUKED_OPL3_ROOT`
to a copy containing the pinned `opl3.c`, `opl3.h` and `LICENSE` files.

Use Python 3.10+ on Windows. Keep original `MCGA.HDR`, `EGA.CMN`, `MCGA.DIF`, and `MCGA.COD` under ignored `assets/`. The hash-pinned Microsoft C distributions and MS-DOS Player paths are in `layout/toolchain.json`; provisioning provenance is in `evidence/msc500-provenance.json`, `evidence/msc510-provenance.json`, and `evidence/msc600-provenance.json`. The local extraction helper is `toolchain/extract_pcjs.py`. Do not commit game or compiler binaries. The no-skip validation gate also runs the host compile checks, which require GCC on `PATH` or at `C:\msys64\mingw64\bin\gcc.exe`.

Install the diagnostic decoder and the original-machine routine runner with `python -m pip install --no-user --target build/python -r requirements-build.txt` (Capstone 5.0.3, Unicorn 2.1.4). `python tools/preflight.py` lists every missing local prerequisite; the gate runs it first. Evidence checkouts and commit/file identities are recorded in `layout/references.json`; the full Restunts checkout at `build/references/restunts` is optional for research/indexing tools. The clean-clone test and validation gates use the tracked, identity-pinned excerpts under `tests/fixtures/references/`. Keep any full reference checkout and reference executable as local inputs; they are not stored in Git history.

Full validation independently recompiles active C and reassembles active ASM under DOSBox-X at `C:/tools/dosbox-x/dosbox-x.exe` (hash-identical copy of `C:/DOSBox-X`); all compiles run under MS-DOS Player at `C:/tools/nmlgcdos/msdos.exe`. Configure local runner paths explicitly when moving machines, preserving pinned tool identities. The pinned MASM 5.10 ASM profile is a reproduction choice, not an attribution of the original assembler. No verification command updates the byte oracle.

## Clean-clone reproduction


The tests and byte-exact validation gate do not depend on ignored `build/workers/`, `build/references/`, or a pre-generated `build/oracle/` image. Copy the original assets to the clone's ignored `assets/`, install Capstone 5.0.3 into `build/python` as above, and provision the pinned tools at the paths in `layout/toolchain.json`. The no-skip gate also needs a current `build/sdl3` (`python port/build.py build`), the observer in `build/porting/dosbox-observer` ([how to build it](tools/porting/dosbox_observer/README.md)) and the community replays in `build/replays/zak` ([replay corpus](docs/porting/replay-corpus.md)). Then run:

```powershell
python tools/validate.py --image
python tools/porting/host_probe.py --mode compat
python tools/porting/host_probe.py --mode strict-central
```

`validate.py` creates the build directory and materializes the derived oracle image before running tests. It does not modify the oracle lock.


## Historical build

Run the complete historical toolchain pipeline from the repository root with:

```powershell
python tools/histbuild.py
```

Each run freshly compiles every accepted C contribution from `game/` and `lib/` with its recipe's pinned CL
profile, assembles the accepted ASM modules with pinned MASM, builds one library, and links with
LINK 3.65 followed by EXEPACK. It reports `BUILT_EXACT`: the load image, all 2,588 relocations in
order and the packed executable equal the locked original.

The link is an ordinary one. The explicit objects are the first ten C segments, one assembly object
and the track data module; `GAME.LIB` holds the Microsoft medium-model runtime followed by the game
modules; `LIBH.LIB` is searched second (`/DOSSEG /NOI /NOD /MAP /CP:1 /ST:8000`). LINK's own library
search selects and orders every runtime and game module. LINK 3.65 loads a library's needed members
in physical order, visits libraries in rotation, and holds at most 512 found symbols per visit, so no
object may reference every public.

What this configuration still assumes, and cannot recover from the executable:

- The member order of the library. It is taken from the image and the relocation table; 49 pairs of
  late code modules are not constrained by either.
- Microsoft's `toupper` is absent from the library (the game's own is the only provider), and five
  Microsoft members (`__ldiv`, `__lmul`, `__lshr`, `__uldiv` thunks and `strrchr`) sit after every
  other runtime member.
- Some original object declared the four old helper names; their thunks are in the image and nothing
  calls them. A four-symbol reference object stands in for that declaration (`tools/reallink.py`,
  `HISTORICAL_OLD_HELPER_NAMES`).

`python tools/validate.py --image` remains the separate diagnostic that links every accepted unit in
the oracle-derived order.

Detailed logs, compiler commands, the DOS-side `MAKEFILE`/response bundle and `report.json` are
written under a unique `build/histbuild/<run>/` directory.

## Everyday work

```powershell
python tools/context.py --list rect
python tools/context.py rect_adjust_from_point
python tools/context.py rect_adjust_from_point --asm --callers --symbols
# Write self-contained C into your own build/workers/NAME/ directory.
python tools/search.py build/workers/NAME/candidate.c --function rect_adjust_from_point
# Repeat or pass several candidate files; compiler failures are useful evidence.
python tools/promote.py FUNCTION build/workers/NAME/candidate.c --verify-only
python tools/promote.py FUNCTION build/workers/NAME/candidate.c
# Several candidates, one transaction (each verified alone, one union whole-image build):
python tools/promote.py --batch build/workers/NAME/batch.txt [--verify-only]
python tools/validate.py
# Exactness proof alone (image, relocations, independent compiles, BSS link); the fast check after a source change:
python tools/validate.py --proof-only
# Unchanged units reuse their earlier compiler and assembler runs (build/toolcache); the complete gate
# and --fresh run every tool again:
python tools/validate.py --proof-only --fresh
# One test group with or without the proof: tools (reconstruction tooling) or port (SDL3 port):
python tools/validate.py --tests tools
python tools/validate.py --tests port --no-proof
# Diagnostic real LINK 3.65 + EXEPACK rebuild (not a gate):
python tools/validate.py --image
# Library-search experiment against the pinned MLIBCR.LIB/LIBH.LIB (diagnostic):
python tools/reallink.py --order library --runtime libraries --library-order combined --game-order address
# Image-derived game member order (DGROUP data anchors; no relocation-table input):
python tools/reallink.py --order library --runtime libraries --library-order combined --game-order image
# Real link with a candidate composed as promotion would (BSS storage is accepted only when this places it):
python tools/reallink.py --tag NAME --stage FUNCTION build/workers/NAME/candidate.c build/workers/NAME/candidate.recipe.json
# Pinned runtime members, including data-only members (`module_form: data-only`),
# word-alignment / DOSSEG-lead LINK_FILL rows or RUNTIME_STORAGE ownership
# updates, from a JSON list; runs the staged real link that must place all linked storage:
python tools/promote_runtime.py build/workers/NAME/rows.json [--verify-only]
```

Declaration/header changes have a separate proof from `--cosmetic`:

```powershell
python tools/promote.py --declarations lib/polarrad.c build/workers/NAME/unit.c --header include/vec3.h=build/workers/NAME/vec3.h --verify-only
# Omit --verify-only to publish the same proven source/header/recipe transaction.
```

Repeat `--header` for new or changed DOS 8.3 header basenames. MASM sources can
stage `.inc` files through the same command; those always require raw OBJ equality.
Add
`--object-exact` to require the entire raw OBJ explicitly. The tool also selects
raw OBJ equality automatically when function signatures, body tokens/directives,
or their preprocessing dependencies change; this includes literal-to-macro edits.
Block-scope extern moves remain declaration edits. The tool stages
an isolated tree, derives every affected recipe's include closure and OMF
indexes, compares complete segment bytes/extents and ordered fixups by target
name, and requires exact BSS placement, identical historical loaded modules,
`BUILT_EXACT`, and the independent `HYBRID_EXACT` proof. Unused ordinary EXTDEF
imports may change as an API header grows; public, local and communal declarations
remain equal. Shared external scopes and type indexes stay equal. Every change
in imported names is recorded in the receipt. The rename command retains its
stricter complete external-declaration multiset comparison.

For the pinned MSC 6 `/Zi` unit, declaration proof explicitly permits LINNUM
records and the contents and lengths of the reviewed private `$$SYMBOLS` and
`$$TYPES` segments to differ. Their other declarations stay exact; linked code,
data, fixups, relocations and the packed executable do too. The strict production
OMF decoder still rejects unsupported records and image references into debug
segments. `--cosmetic` continues to compare the entire raw object, including
debug records. New untracked project headers require explicit staging, then an
exact hash in a published recipe closure; the tool never changes the git index.

For a reviewed assembly extent, use a self-contained MASM source and an explicit recipe with `"kind": "asm"`, `"profile": "masm510-game"`, `"assembler_flags": ["/Mx", "/I."]`, complete OMF declarations, FIXUPPs, and ordered relocations:

```powershell
python tools/search.py build/workers/NAME/candidate.ASM --function FUNCTION --recipe build/workers/NAME/candidate.recipe.json
python tools/promote.py FUNCTION build/workers/NAME/candidate.ASM --recipe build/workers/NAME/candidate.recipe.json --verify-only
```

Predict local BP homes with `python tools/slotorder.py --source lib/shp2res.c --function copy_string`, or suggest names with `python tools/slotorder.py --names first second third`.
The same helper predicts explicit `register` SI/DI assignment in declaration order with `--registers si:index di:source`; BP homes still follow the independent identifier hash rule. Supply `--other-register-uses` when generated code also saves SI or DI.

For CODE record-cut and ordered relocation diagnostics, run `python tools/cut_simulator.py INPUT.json OUTPUT.json` with ordered members, instruction boundaries, fixups, and relocation sites.

Map candidate translation units with `python tools/tubench.py --map`, then compare a whole C source per member with `python tools/tubench.py SOURCE --tu ID` or `--interval START END`.
`tubench.py` includes reviewed function-boundary overlays and diagnoses TU-owned `_DATA`/`CONST` placements only when original code operands agree on one base and the complete initialized payload matches the image. A member with no outgoing near calls may be verified as a standalone source when its full object and bindings match; members using TU-owned data must include that data in the contribution.

Context reads the function inventory directly. `--history` expands local search observations; `--raw` shows underlying evidence. Search accepts standalone source, a pinned profile, and an optional `--recipe` for strict binding diagnostics. Full source files also permit small family/TU context hypotheses; their original grouping remains unknown. Search has no eligibility gate, attempt counter, or global workflow fingerprint. Its frozen source/environment and detailed compiler reports live under ignored `build/search/`.

Promotion accepts an existing recipe or an explicit `--recipe PATH`. Without either, it constructs a no-fixup recipe from independently mapped function boundaries. Contributions with fixups require a recipe using the tested binding modes and independently grounded symbols. A missing production capability does not prevent scratch investigation. No general linker or original TU reconstruction is implied.

Run complete validation at acceptance or tooling-change boundaries. Ordinary source iterations only need search. The optional `inspect_object.py` tool provides explicitly diagnostic OMF inspection; it is an evidence tool, not a task-control command.

## State and proof

`layout/manifest.json` is the sole ownership authority. Its active `recipes/` entries configure complete C contributions from `game/` and `lib/` and ASM contributions from tracked `game/` and `lib/`; runtime owners carry pinned library/member/record policies directly. `layout/oracle.lock.json`, symbol bindings, reviewed function overlays, and `evidence/` supply independent facts. Reports under `build/` are derived and never confer ownership. Raw BSS debt is one reviewed placeholder per object (`evidence/bss-partition.json`), linked where that object's `_BSS` would be; `tools/communal_order.py` and `tools/msc_static_model.py` are diagnostic naming aids only. LINK c_common communals are accepted only as one whole unit (`tools/communal_unit.py`).

Promotion freezes the candidate, recompiles it, verifies its full contribution, then recompiles the entire staged hybrid image. It protects existing ownership, complete declarations, fixups, and exact ordered relocation obligations. The single publisher checks stable inputs, journals source/recipe/manifest writes, and freshly verifies the canonical image. `--verify-only` exercises the complete staged gate without changing canonical files. Validation also runs focused negative/isolation/transaction tests and the independent compiler backend.

After an interruption, `python tools/promote.py --recover` obtains the same OS lock and rolls back the journal. It refuses to overwrite conflicting user edits. Resolve any reported conflict against `build/publication.json`, then retry recovery and validation. The persistent `build/promotion.lock` file is harmless: the operating system releases its lock when a process exits. Do not delete a live publisher's journal or lock.

Program-wide public names (one per address) are recorded in `layout/names-registry.json`. Recovered C, matching ASM, pinned runtime (code and owned runtime data), and unresolved/raw bytes are reported separately by validation. See [technical scope](docs/acceptance.md) and the [toolchain hypothesis register](evidence/toolchain-hypotheses.json).
