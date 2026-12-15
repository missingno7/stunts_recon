# Residual compiler steering

Records source constructs whose simplification or native interpretation still needs evidence. The [machine-readable inventory](data/residual-steering.json) identifies the source anchor, classification, proof and risk for reviewed sites.

## How to read the inventory

1. **Removable while retaining matching.** Published removals and their exact receipts are in [source quality](source-quality.md) and the [source trial receipt](receipts/source-trials.md).
2. **Required by historical compiler behavior in the tested formulation.** An equivalent C rewrite can change generated instructions, OMF, reference order or private debug data. Examples include the adjacent branch in `getpinfo`, the retained angle initialization and the explicit `register` qualifiers with failed trials. The native replacement can use direct control flow and ordinary locals. `VERIFIED_SOURCE`, complete-object proof logs in the corresponding inventory rows.
3. **Required by original arithmetic semantics.** `mousecursor` returns the selected low byte sign-extended to a word. The first candidate rectangle wins and -1 is the miss sentinel. The original code sign-extends the result with `CBW` at function `load_18e90`. Preserve the explicit narrowing and sign extension in legacy callers. `VERIFIED_SOURCE`, `game/uires.c::mousecursor`, `python tools/context.py load_18e90 --asm`.
4. **Required by original memory layout.** `gettlistpoint` uses the two-byte overlap between the route-link word and opponent flags. The alternate route path also changes the load order of the edge points. The `vector_to_point` assembly routine reads one input after the first output store, which matters for overlap. Preserve these interpretations with a decoder and an alias-aware compatibility API. `VERIFIED_SOURCE`, `game/carsim.c::gettlistpoint`, `include/trkinfo.h::TRKOBJINFO`, `lib/project.ASM::_vector_to_point`.
5. **Likely genuine source idiom.** The branch from successful replay loading to common UI teardown has a natural source-level purpose. Use structured resource lifetime in the native code, preserving teardown order. `INFERRED`, `game/frontend.c::run_option_menu`.
6. **Unresolved.** Retained declaration comments identify a type discrepancy or scope difference. The precise historical or native requirement needs the original access or call contract. For example, `GAMESTATE.field_45F` has a known serialized byte position and an open semantic name. `VERIFIED_SOURCE`, `include/gamestat.h::GAMESTATE` and the per-file declarations listed in the data.

The inventory includes each remaining `Local view:` marker, representative tested expression and control-flow sites, and the register refusals grouped by translation unit. At each category 2 site the proposed native replacement applies to the reported trial. Candidate failure under the current proof does not establish the impossibility of every equivalent formulation. The full lexical census includes other labels, casts, temporaries and numeric occurrences whose presence did not establish steering.

## Reproducing the evidence

```powershell
python -m tools.native_ready.source.metrics --output build/workers/nr-source/metrics-current.json
python -m tools.native_ready.source.candidates --output build/workers/nr-source/register --rule register --verify
python -m tools.native_ready.source.record_order --output build/workers/nr-source/order-recheck --compensate
python tools/context.py load_18e90 --asm
```

The recorded candidate source paths in the scratch receipts can be submitted again using the `tools/promote.py` commands in [source quality](source-quality.md).

## Round 2

**VERIFIED_SOURCE.** The 69 original category-6 entries received concrete trials with the pinned compiler. These included an existing shared header, earlier and later include positions, explicit shared member access and producer prototype copies. Round 3 corrected the tail-byte control. The edited header changes the race OMF when the byte is removed. An explicit one-byte array preserves the reviewed objects, and the byte’s meaning remains open.

The round-two snapshot had 31 category-6 entries. Published rows appear in `resolved_round2`. Active and resolved rows retain their source references and trial witnesses. The category-2 placement claims refer to the tested formulations in the cited proof logs. [Round 2 source quality](source-quality.md#round-2)

The mixed `audio_init_chunk` prototypes are category 4. The accepted provider uses a six-slot prefix and the caller uses seven word slots. A legacy-compatible boundary must preserve the slot interpretation while the native API can use a typed set of arguments.

**UNKNOWN.** The accepted last byte of GAMESTATE at offset 0x45F still has no verified purpose. A race compilation check removes the byte without changing the race object. Check every load and save boundary before deciding how a native serializer should write it. An opaque byte is safe for the legacy buffer and allows native work on the known members.

## Round 3

**VERIFIED_SOURCE.** The full goto census records 152 sites and 15 published replacements. Each retained goto has a tested variant with an object, jump-form or compiler-resource witness. A whole-function dispatch is a control for the shared region. Its rejection leaves smaller arrangements open. Retain the incoming test, target phase and side-effect order when choosing a native loop or branch.

**VERIFIED_SOURCE.** The inventory records all 40 original block-scope externs, including nine `game/uires.c` moves accepted by the whole-image proof. Six of the 61 local declaration views now use `include/resloc.h`. The published rows and their proof references appear in `resolved_round3`. All 31 prior category-6 sites received a trial. The current category-6 count is 23.

**UNKNOWN.** The matching compiler's heap limits prevent some full switch refactorings from producing an object. The current labelled regions retain their established control. A smaller refactoring needs a separate trial matching the observable trace and preserving cleanup, repeated reads and update order. The known edges let a native implementation proceed while their historical source form remains open. [Round 3 source quality](source-quality.md#round-3-and-declaration-follow-up)

## Native recommendation

Keep the width, signedness and aliasing behavior in typed interfaces and binary decoders. Use ordinary control flow and local lifetimes outside those contracts. Treat a source alias or layout view as evidence about each consumer and verify the corresponding access before choosing a shared native type.

## Remaining unknowns

- **UNKNOWN — unclassified local declaration differences.** Some signatures differ only by a pointer pointee type, while others may change a caller's signed extension or the accessed region. The inventory preserves the current source reason and first obvious uncertainty. The record sweep checks concrete whole-unit examples. Compare the original callers and callees and add differential cases when an apparent ABI difference affects gameplay. The currently accepted declaration is conservative for the historical build. Unresolved width or span blocks only the native consumer that needs it.
- **UNKNOWN — original source form of accepted behavior.** Negative compiler experiments show which simplifications fail the present proof. The original names and control structure remain unknown where there is no independent symbol or source evidence. Use the accepted reconstruction as a conservative reference and keep provenance open. This does not block a semantics-preserving native rewrite of a tested routine.
- **UNKNOWN — unresolved byte and constant meanings.** The metrics record candidates such as `field_45F` without assigning their meaning. Track actual readers and writers and compare saved state or replay differences to determine whether they are significant. Preserve unknown bytes in legacy serialization until that work establishes safe handling.
