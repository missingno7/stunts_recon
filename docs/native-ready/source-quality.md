# Source quality

Measures historical-source readability and records each tested change against the pinned compiler and linker.

## Census

**DERIVED.** The same lexical census measures both revisions. The per-file JSON records each file SHA-256, line count and metric for 38 C units, 40 MASM units, and their project headers and include files. The files are `build/workers/nr-source/metrics-before.json` and `metrics-after.json`.

| Measure | Before | After | Change |
| --- | ---: | ---: | ---: |
| Gotos | 152 | 152 | +0 |
| Labels | 1,231 | 1,222 | -9 |
| Local views | 83 | 83 | +0 |
| Block externs | 40 | 40 | +0 |
| Casts | 400 | 400 | +0 |
| Temporary names | 573 | 568 | -5 |
| Offset names | 68 | 68 | +0 |
| Magic numbers | 15,046 | 15,046 | +0 |
| Matching comment markers | 211 | 191 | -20 |
| Register declarations | 135 | 122 | -13 |

The changed source files have the following site counts, shown as before to after.

| Source | Labels | Local views | Temporary names | Comment markers | Register qualifiers |
| --- | ---: | ---: | ---: | ---: | ---: |
| `game/audioeng.c` | 0 → 0 | 5 → 5 | 1 → 1 | 9 → 9 | 14 → 1 |
| `game/carsim.c` | 13 → 13 | 6 → 6 | 32 → 32 | 11 → 11 | 20 → 20 |
| `game/frontend.c` | 22 → 17 | 14 → 14 | 0 → 0 | 27 → 23 | 12 → 12 |
| `game/render.c` | 10 → 8 | 13 → 13 | 37 → 37 | 23 → 17 | 19 → 19 |
| `game/trkscene.c` | 18 → 17 | 6 → 6 | 0 → 0 | 17 → 9 | 11 → 11 |
| `game/uires.c` | 14 → 13 | 10 → 10 | 0 → 0 | 17 → 16 | 30 → 30 |
| `lib/heapsort.c` | 0 → 0 | 0 → 0 | 5 → 0 | 1 → 1 | 0 → 0 |
| `lib/linerend.ASM` | 19 → 19 | 0 → 0 | 10 → 10 | 1 → 0 | 0 → 0 |

Identifier metrics count occurrences of matching spellings. The scanner recognizes explicit C casts using historical primitive, width and record type spellings. Its assembly label count includes colon labels and MASM `LABEL` definitions. It counts integer literals with values other than 0 and 1, including named macro values, array extents and table entries. These counts locate review sites. Interpret each site using its source, callers and proof evidence. Comments are lexed separately. Terms such as “matching”, “keep” and “order” also occur in ordinary domain documentation.

## Published changes

**VERIFIED_SOURCE.** The source edits went through the repository promotion commands. The log identifies the proof receipts for individual screening and each composed publication.

- Removed nine unreferenced labels in `readhighs`, `selectcar`, `selectopponent`, `evaluation`, `logo`, `drawlogo`, `getpinfo` and `msetrender`. Removed the associated compiler notes whose claims no longer held. The combined pinned objects are byte-identical.
- Renamed `shellsort`'s scratch word from `temp` to `swap_word`. Both names occupy MSC 5.10 bucket 6. The complete object is byte-identical. The matched function begins at load offset `0x26BE8`.
- Inverted the signed `conn < 0` condition in the track route builder and removed the empty arm. Preserved all nonnegative-case work in its existing order. Removed two stale comments about former aliases in the track scene and clarified the assembly continuation comment in `lib/linerend.ASM`. The complete objects are byte-identical.
- Removed 13 `register` qualifiers in the MSC 6.00 audio engine. The combined complete object is byte-identical, including its CodeView data. Of all 135 qualifiers screened in the baseline, 122 independent removals differed at full OBJ comparison.
- Published nr-state's `initsim` checkpoint interval as `REPLAY_CHECKPOINT_INTERVAL_SECONDS`. The current `carsim.c` passed the complete raw-object check, followed by cosmetic promotion. The later historical rebuild reproduced the original image, relocations and packed file.

**Pending live promotion.** The isolated record proofs listed below passed on their staged inputs. Live snapshot guards discarded the shared `SPRITE` and `SHAPE3D` publications and the live declaration verification receipts. The `SPRITE` normal batch independently matched DOSBox-X and passed the staged whole image and BSS link. A live publication attempt reached its canonical rebuild and rolled back after the checked inputs changed. The nr-state `move_explode` singleton passed its staged historical worker trial but its live re-verification was discarded when port, documentation and tooling files changed. These live guards require a quiet acceptance window.

## Candidate method and results

**VERIFIED_SOURCE.** The lexical census spans `game/`, `lib/` and `include/`. The automatic candidate pass locates scalar return casts, unused labels and locals, simple adjacent jumps and tail loops, and explicit register qualifiers. The same-bucket rename is limited to the reviewed `shellsort` local. Each emitted candidate goes to scratch. Individual `--verify-only` trials compare complete pinned-tool OBJs. Passing edits are composed and tested together before publication. Source keeps its line ending convention. Hand-checked trials cover overwritten stores, a dead arena advance, a dead vector advance, and branch inversion.

**VERIFIED_SOURCE.** The 22 quick trials produced ten raw-object matches. The failed boolean return cast in `front_facing` is separate from signed narrowing in `mousecursor`. Removing the return cast in the former already relies on the function return conversion and the pinned OBJ still differs. The original `mousecursor` includes `CBW` after choosing the match index, which gives signed low-byte return behavior. Adjacent jumps in the frontend and renderer, several other unused menu labels, and the unused `temp` in `audio_op_unk2` also failed the tested raw-object proof. See the [residual inventory](residual-steering.md) for precise sites and native representations.

**VERIFIED_SOURCE.** The branch and store experiments confirmed that the current compiler no longer needs the empty track-route arm. The tested deletions of the frontend's final arena advance, two frontend stores, the track-scene angle initialization, and the otherwise-unused collision cursor increment each changed a complete OBJ. The source retains these expressions.

```powershell
python -m tools.native_ready.source.metrics --output build/workers/nr-source/metrics-after.json
python -m tools.native_ready.source.candidates --output build/workers/nr-source/screen --verify --rule cast --rule unused-label --rule adjacent-goto --rule tail-loop --rule unused-local --rule inline-return --rule rename
python -m tools.native_ready.source.candidates --output build/workers/nr-source/register --rule register --verify
python -m tools.native_ready.source.record_order --output build/workers/nr-source/order-recheck --compensate
python tools/slotorder.py --names temp swap_word
python tools/context.py load_18e90 --asm
python -m unittest tests.test_native_ready_source_tools -v
```

The metrics and trial commands operate on the current checkout. The baseline JSON and the original candidate files preserve the starting revision and inputs for the reported counts. `rescreen/results.jsonl`, `register/results.jsonl`, `record-order/results.jsonl`, and `record-order-followup/results.jsonl` hold the historical-run observations under the worker's scratch directory. The scratch site census is reproducible with `python build/workers/nr-source/site-census.py`. The proof tool ran each hand-checked source file using `python tools/promote.py --cosmetic SOURCE CANDIDATE --verify-only`. `manual.py` reproduces the one-edit sources against the corresponding pre-publication revision. `published.md` lists the real acceptance receipt for each batch.

## Shared record diagnostics

**VERIFIED_SOURCE.** The ordering sweep tried the existing shared header or its record body in the original slot, across preceding and following file-scope anchors, and around the affected tentative global definitions. The check compared every segment and named fixup, and separately recorded raw OBJ identity and COMDEF order. Only promotion's staged LINK, ordered relocations and packed executable establish whether a declaration can be published.

| Record and TU | Result of the selected substitution |
| --- | --- |
| `GAMESTATE` in `trkscene.c` | All 23 compiling follow-up variants passed the named comparison. Positions before and after the original include group changed the first COMDEF at index 2 or 3. Moving `g_cursurfacekindvalue` advanced `_test_pln` instead in later variants. The isolated after-`car.h` trial reported `HYBRID_EXACT`, `PLACED` and `BUILT_EXACT`. |
| `GAMESTATE` in `frontend.c` | Ten compiling variants passed the named comparison and each changed COMDEF order. This smaller sweep stopped at the object comparison. |
| `SIMD` in `race.c` | Fourteen compiling positions changed the code at `UNIT_TEXT+0x184E` (decimal 6222). Restoring unsigned point-byte declarations in a scratch header retained that first mismatch. |
| `SIMD` in `frontend.c` | Eleven compiling positions passed the named comparison. The staged in-place real link swapped `_yrotrotveh` and `_element_min_wall` at 215430/215432. It also placed `_plncurrptr` at 216514 instead of 216420 and `_buf_g_path` at 216420 instead of 216424. The packed image failed exactness. |
| `SPRITE` in `mcgawnd.c` | Nine positions passed the named comparison with unchanged COMDEF order. The in-place isolated declaration gate and the normal batch `--verify-only` passed. |
| `SHAPE3D` in `trkconst.c` | Nine positions passed the named comparison with unchanged COMDEF order. The isolated in-place declaration gate accepted the shared type at the same 22-byte stride, with identical data bindings and packed bytes. |
| `SHAPE2D` in `unflipsz.c` | Ten positions changed code at `UNIT_TEXT+0x44`. A scratch header with a signed height field retained that first mismatch. |
| `SHAPE2D` in `uires.c` | Eleven positions passed the named comparison. The isolated in-place declaration gate passed through `BUILT_EXACT`. |
| `TRKOBJINFO` in `race.c` | All 30 follow-up positions compiled and passed the named comparison, including moves of `cam_idg`. Each changed COMDEF order. The isolated in-place declaration gate still passed through `BUILT_EXACT`. |

**VERIFIED_SOURCE.** The order-trial notes are in the two `record-order*/results.jsonl` files. `width-controls.py` reproduces the two signedness controls and writes their OMF comparisons to `width-controls.log`. The durable staged placement failure is in `build/workers/sharedhdr/proof-g5ac32r9/proof.log`; the result JSON files in `proof-z4jmmkwl`, `proof-y1812xba`, `proof-c0_yro0o`, `proof-2_kk4lot` and `proof-4soqb14d` document the five staged passes.

A COMDEF reorder changes an object record. LINK can preserve the communal address when its first effective declaration is elsewhere. The `TRKOBJINFO` race experiment illustrates that case. Its in-place trial reordered the first COMDEF from `_cam_idg` to `_g_tdreplay16buf`, and its isolated BSS proof reported all owners `PLACED`. The complete declaration command separately checks the live tree snapshot before granting a receipt.

## Acceptance

- **VERIFIED_SOURCE.** `python tools/histbuild.py` after the checkpoint publication reported `BUILT_EXACT`. The load image, the packed executable and all 2,588 ordered relocations matched. The initialized ownership was 137,978 C code bytes and 16,640 C data bytes, 30,977 ASM code bytes and 5,575 ASM data bytes, 7,576 pinned runtime code bytes and 1,192 pinned runtime data bytes, and zero raw bytes. Historical report `build/histbuild/build-20261214T235336179550Z/report.json`.
- **VERIFIED_SOURCE.** The live `python tools/validate.py` run recorded an input-snapshot failure during fresh construction. Its test runner reported 952 passes and 19 failures, all at stale shared SDL3 build checks. See `build/workers/nr-source/validate.log`. The exactness proof in the isolated snapshot passed `HYBRID_EXACT`, all 78 independent compiler obligations, and BSS placement.
- **VERIFIED_SOURCE.** `python -m unittest tests.test_native_ready_source_tools -v` passed seven tests. The focused run including the existing shared-header and track-info layout tests passed 13 tests.
- **VERIFIED_SOURCE.** The worker SDL3 build before the new port adapters landed linked 38 game C objects and 46 host objects with zero generated stubs. The source-only integration snapshot also rebuilt its worker-private SDL3 executable after the checkpoint publication.
- **VERIFIED_SOURCE.** The complete `python tools/validate.py` run on the isolated source-worker snapshot passed `HYBRID_EXACT`, its independent compiler backend, and all 951 tests with zero failures and zero skips. The snapshot's 219 historical files are byte-identical to the live published historical inputs. Its port and existing test/tool tree come from the tracked integration baseline, with the nr-source tools and tests added. See `build/workers/nr-source/validate-source-only-final.log`.
- **VERIFIED_SOURCE.** The final live `python port/build.py build --build-dir build/workers/nr-source/sdl3` succeeded with 38 game C objects, 46 host objects and zero generated stubs. The rebuilt game reached its four-tick boundary under the manual clock and dummy SDL drivers using the audio null sink. See `port-live-final.log` and `port-smoke.log`.

## Round 2

**VERIFIED_SOURCE.** The medium-model reconstruction now uses `isPlayer` in `dohandling`. The player caller passes 1 and the opponent caller passes 0. The renamed local GAMESTATE field `game_end_reason` occupies offset 0x3F6. Both edits preserve the complete carsim OBJ.

**VERIFIED_SOURCE.** Other complete-OBJ publications adopted shared SHAPE3D in uires and trkscene, and shared SHAPE2D in expandsz and shp2res. The SHAPE2D users explicitly retain the signed height operation. The branch also aligned several interface declarations, removed repeated declarations, and removed three redundant casts. The retained inner cast in `findcar` supplies the low signed byte before the subtraction. The shared byte globals `test_pln` and `g_cursurfacekindvalue` now have consistent unsigned declarations, and the renderer uses the producer's `messagebox` signature.

| Measure | Round 2 before | Round 2 after |
| --- | ---: | ---: |
| Gotos | 152 | 152 |
| Labels | 1,222 | 1,222 |
| Local views | 83 | 61 |
| Block externs | 40 | 40 |
| Casts | 400 | 399 |
| Temporary names | 568 | 568 |
| Offset names | 68 | 62 |
| Magic numbers | 15,046 | 15,041 |
| Matching comment markers | 191 | 169 |
| Register declarations | 122 | 122 |

| Record adoption | Publication | Evidence |
| --- | --- | --- |
| SPRITE in mcgawnd.c | Published | `build/workers/nr-source/r2-sprite-publish.log` |
| SHAPE3D in trkconst.c | Published | `build/workers/nr-source/r2-final-atomic-publication-six-names.log` |
| GAMESTATE in trkscene.c | Published | `build/workers/nr-source/r2-final-atomic-publication-six-names.log` |
| SHAPE2D in uires.c | Published | `build/workers/nr-source/r2-final-atomic-publication-six-names.log` |
| TRKOBJINFO in race.c | Published | `build/workers/nr-source/r2-final-atomic-publication-six-names.log` |
| SPRITE and SHAPE2D in trackedt.c | Published | `build/workers/nr-source/r2-final-atomic-publication-six-names.log` |

The declaration-order trials produced these layout and compiler witnesses.

- **VERIFIED_SOURCE.** In-place GAMESTATE and SIMD in frontend move _yrotrotveh from 215430 to 215432 and _element_min_wall from 215432 to 215430. _plncurrptr moves from 216420 to 216514 and _buf_g_path from 216424 to 216420. [Round 2 GAMESTATE proof](../../build/workers/nr-source/r2-frontend-state.log)
- **VERIFIED_SOURCE.** The paired SIMD and TRKOBJINFO render experiment swaps _rect_num3 and _scene_idx at 221542 and 221543. The linked _rect_num3 operands at 40980 and 40899 also change. [Render declaration proof](../../build/workers/nr-source/r2-render-simd-info.log)
- **VERIFIED_SOURCE.** The combined uires SHAPE2D and SPRITE experiment swaps _musicfile and _mouse_ptr_cursor at 213856 and 213860. Their linked operands at 101965 and 104554 move with them. [UI declaration proof](../../build/workers/nr-source/r2-uires-full.log)
- **VERIFIED_SOURCE.** The in-place trkconst SHAPE3D substitution changes the PUBDEF order at OMF record 13. Its staged payload, fixups, full real-link placement and packed file match. Forty header-placement controls retain a raw OBJ difference. [PUBDEF controls](../../build/workers/nr-source/r2-trkconst-pubdef.log)
- **VERIFIED_SOURCE.** Shared GAMESTATE in render with explicit unsigned byte reads changes the first COMDEF from _scene_idx to _brav. Shared TRKOBJINFO in trkscene with explicit unsigned reads and the same camera pointer arm changes the first COMDEF from _ywhlang to _ancv2. Both preserve the named object comparison. [Width-preserving controls](../../build/workers/nr-source/r2-record-widths.log)
- **VERIFIED_SOURCE.** Explicit shared member mapping changes the carsim GAMESTATE object's UNIT_TEXT at offset 20525. The mapped frontend SHAPE2D trial changes UNIT_TEXT at offset 2014. [GAMESTATE aliases](../../build/workers/nr-source/r2-record-aliases.log) · [SHAPE2D aliases](../../build/workers/nr-source/r2-record-members.log)

**VERIFIED_SOURCE.** The 80 original-name leads were submitted to the rename proof in batches of five. The per-name statuses retain the exact object, link or preflight witness. [Name registry](data/original-names.json)

| Outcome | Names |
| --- | ---: |
| applied | 7 |
| name-sensitive | 68 |
| proof-error | 1 |
| refused | 4 |

**VERIFIED_SOURCE.** The 69 starting category-6 sites received concrete trials. Published proofs resolved 22 sites from the full residual inventory, and 31 current entries remain in category 6. The retained rows include each attempted declaration and its first observed difference. The expression screen also tested temporary inlining, a wheel retry loop, a table offset and shifted accumulators. [Residual inventory](data/residual-steering.json), [Expression trials](../../build/workers/nr-source/round2/construct-probes/results.jsonl)

```powershell
python build/workers/nr-source/round2/probe-residual.py
python build/workers/nr-source/round2/probe-prototypes.py
python build/workers/nr-source/round2/probe-placement.py
python build/workers/nr-source/round2/probe-record-members.py
python build/workers/nr-source/round2/probe-record-widths.py
python build/workers/nr-source/round2/probe-constructs.py
python build/workers/nr-source/round2/probe-byte-declarations.py
python build/workers/nr-source/round2/probe-names.py
python -m tools.native_ready.source.metrics --output build/workers/nr-source/metrics-after.json
```

The trial generators use the matching source revision and declaration anchors. The scratch candidate sources and receipts preserve the tests after a successful publication. The remaining records can use common native types with explicit access widths. The historical inventories retain the tested placements for future compiler experiments.

### Round 2 live gates

```text
Exactness proof: PASS HYBRID_EXACT
Proof: PASS HYBRID_EXACT ; independent compiler PASS
BSS/runtime real-link gate: PLACED ['frontend:_BSS', 'carsim:_BSS', 'race:_BSS', 'polygon:_BSS', 'audioeng:_BSS', 'uires:_BSS', 'trackedt:_BSS', 'audiores:_BSS', 'audioply:_BSS', 'lineedit:_BSS', 'c_common', 'library_output_120254:_BSS']
Tests (all): 953 passed, 32 failed, 2 skipped
FAILED:
  - tests: Tests failed/skipped; see build/validation/tests.log
```

```text
oracle: load image True packed EXE True relocation positions 2588 / 2588 exact banks ['0', '1', '2', '3']
STATUS: BUILT_EXACT
```

The SDL3 worker build linked 38 game C objects and 46 host objects with zero stubs after the port adapter changed. The four-tick headless smoke passed. Both optional replay regressions passed separately with the fresh worker executable. The complete live gate still reports failures from stale default SDL3 artifacts, outdated source-name and record fixtures, and separate host probe overlays. [Per-test triage](../../build/workers/nr-source/round2/validation-summary.md), [Worker handoff](../../build/workers/nr-source/HANDOFF-NOTES.md)

## Round 3

**VERIFIED_SOURCE.** The baseline has 152 C gotos across eight files. The audit identifies each function, target, original source line, and native replacement. It compiled 73 distinct generated candidates using `promote.py --cosmetic --verify-only`. A trial can cover several edges in a shared function. Local experiments try early exits, guarded regions, existing loop continuations, and short loops. The 25 multi-entry function dispatch experiments use a loop and switch and record each affected edge. Linear disassembly of the compiled function extent provides a diagnostic for jump form and block placement. The complete pinned object comparison determines acceptance. [Census and trials](../../build/workers/nr-source/round3/goto/sites.json), [first changed object and jump witnesses](../../build/workers/nr-source/round3/goto/witnesses.jsonl)

**VERIFIED_SOURCE.** The published control-flow batch removes 15 gotos from `game/frontend.c`, `game/polygon.c`, `game/render.c`, `game/trackedt.c`, `game/trkscene.c`. The polygon insertion scan becomes a single pre-test loop and keeps the original short-circuit order for the index, remaining-steps decrement and depth check. The menu wait is post-tested, and the menu exit still tears down its window before returning. Grouped experiments for the track-editor palette show the simpler combined condition changes the object. The single-pass region retains the historical result. [Grouped proof log](../../build/workers/nr-source/r3-goto-groups.log)

**VERIFIED_SOURCE.** The declaration pass screened all 61 per-file views and all 40 block-scope extern declarations. Nine extern declarations moved in `game/uires.c` through the live complete-image, real-link BSS and packed-file declarations proof. The grouped renderer move changes UNIT_TEXT at offset 7161 from 158 to 223. Other individual trials show external table or COMDEF changes, including `_rectclip` to `_rotpr` at COMDEF index 19. The inventory includes the placement trial and witness for each declaration. [Declaration trials](../../build/workers/nr-source/round3/steering/results.jsonl)

**VERIFIED_SOURCE.** The combined declaration proof published `include/resloc.h` with the nine UI extern moves. The header declares `locate_shape_fatal` and replaces the per-file declarations at their existing slots in `game/uires.c`, `game/race.c`, `game/trackedt.c`, `game/trkscene.c`, `lib/reslook.c`, and `lib/startup.c`. The five header-only consumers preserved their complete raw objects in a separate promotion batch. The earlier `audioeng.c` control changed raw OBJ offset 2843 from 240 to 50. The current renderer control reproduced the `UNIT_TEXT[7161]` mismatch. [UI and header proof](../../build/workers/nr-declare/uires-publish.log), [header consumer proof](../../build/workers/nr-declare/resloc-consumers-publish.log), [renderer control](../../build/workers/nr-declare/render-control.log)

**VERIFIED_SOURCE.** All 31 prior unresolved sites received a new trial. 23 current inventory entries remain in category 6. The typed-interface controls distinguish changes in declaration placement from conversion or ABI questions. Replacing the opaque GAMESTATE tail byte with a one-byte unsigned array preserves the reviewed objects. Its semantic role still needs evidence. [Unresolved controls](../../build/workers/nr-source/round3/unresolved/results.jsonl)

**VERIFIED_SOURCE.** There were 117 automated scalar and temporary trials. Reviewed casts use an existing assignment conversion, ordinary arithmetic promotion, a call parameter conversion, or an already unsigned table index. The `movesim` replay byte, the crash-state pointer and the horizontal plane distance now have role-based names. The split replay temporary changes the complete object even though the two roles are disjoint in source. The metric counts occurrences, including assembly names. The Round 3 C baseline contains 80 temporary-name occurrences. [Expression trials](../../build/workers/nr-source/round3/expressions/results.jsonl), [directed controls](../../build/workers/nr-source/round3/directed/results.json)

| Measure | Round 3 before | Round 3 after |
| --- | ---: | ---: |
| Gotos | 152 | 137 |
| Labels | 1,222 | 1,213 |
| Local views | 61 | 55 |
| Block externs | 40 | 31 |
| Casts | 399 | 382 |
| Temporary names | 568 | 548 |
| Offset names | 62 | 62 |
| Magic numbers | 15,041 | 15,041 |
| Matching comment markers | 169 | 163 |
| Register declarations | 122 | 122 |

The exact source vectors and evidence are reproducible from the Round 2 checkout. Once a batch has published, the frozen candidates and receipts retain its comparison.

```powershell
python build/workers/nr-source/round3/goto_audit.py --dispatch --verify
python build/workers/nr-source/round3/goto_witness.py
python build/workers/nr-source/round3/goto_groups.py
python build/workers/nr-source/round3/steering_audit.py
python build/workers/nr-source/round3/unresolved_controls.py
python build/workers/nr-source/round3/expression_screen.py
python -m tools.native_ready.source.metrics --output build/workers/nr-source/round3/metrics-after.json
```

### Round 3 live gates before the declaration replay

```text
Proof: PASS HYBRID_EXACT ; independent compiler PASS
Tests (all): 973 passed, 20 failed, 0 skipped
FAILED:
  - tests: Tests failed/skipped; see build/validation/tests.log
```

```text
oracle: load image True packed EXE True relocation positions 2588 / 2588 exact banks ['0', '1', '2', '3']
STATUS: BUILT_EXACT
```

The full gate and port build observations are in the worker handoff. [Handoff](../../build/workers/nr-source/HANDOFF-NOTES.md)

## Native recommendation

Use ordinary function-local values, scoped state interfaces and logical control flow. Keep the 16-bit arithmetic conversions and serialized memory layouts explicit at the boundaries that consume them. Use the existing canonical layout reference and native-ready type evidence to resolve the operational views before changing gameplay.

## Remaining unknowns

- **UNKNOWN — combined declaration ordering.** The sweep covers individual header positions and one-declaration compensation. The renderer's C2 pressure limits leave other permutations open. The tested moves isolate the first changing COMDEFs and code offsets. Test further type and first-reference changes against complete pinned objects and LINK when there is a concrete native benefit. Existing operational views are safe for the historical build. The native type model can proceed with those views.
- **UNKNOWN — provenance of retained low-level idioms.** A pinned OBJ mismatch establishes sensitivity to the tested transformation. Authorship requires separate evidence. The audit tried scope, label, lifetime and declaration changes. Original source or independently identified debug records could resolve authorship. Native code can retain the tested semantics while leaving the source-provenance question open.
- **UNKNOWN — unreviewed numeric sites and exact arithmetic intent.** The integer-literal and generic-name metrics include data tables and domain constants. Review machine use and asset interpretation before applying a name at a particular address. Conservative storage is safe when all consumers preserve the original width and order. The high-impact observations are in the residual inventory. An unresolved constant blocks a native feature only when behavior depends on an interpretation absent from its contract.

