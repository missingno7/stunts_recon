# Earlier integration gate

**VERIFIED_SOURCE.** The integration logs recorded in [the tracker](../STATUS.md) cover the round-three integration of `fc7b280` and `20a229a`. The available gate logs omit a Git SHA. The receipt identifies the reported integration inputs and oracle.

- `python tools/validate.py` reported HYBRID_EXACT, 78 independent compiler obligations, 12 BSS owners placed and 997 passed, 0 failed, 0 skipped.
- `python tools/histbuild.py` reported BUILT_EXACT, with 38 fresh C units and 40 fresh ASM units, packed executable and load image equality, and 2,588 ordered relocations exact.
- Linked owners account for 154,618 C bytes, 36,552 ASM bytes, 8,768 pinned runtime bytes, 56 link fill bytes and six BSS-in-image bytes. Unresolved raw bytes were zero.

The locked 200,000-byte image SHA-256 is `4fc3340e2dc5d139a95a9a92278ef09902003d2c6857e5d9cdf0112870f3789e`. The packed SHA-256 is `f57ac2775b6156b0413775eb61a1c48743f64248f72d13ca970dc645029eb41d`. [Oracle lock](../../../layout/oracle.lock.json), [setup](../../../README.md#setup).

## Final milestone gate

**VERIFIED_SOURCE.** Run by the supervising session on 2026-12-15 on the tree of commit `e5b6a61` plus the final documentation commit (documentation is outside the proof inputs).

- `python tools/validate.py` reported Proof PASS HYBRID_EXACT, independent compiler PASS (78 obligations), all 12 BSS owners placed, and tests 1059 passed, 0 failed, 0 skipped.
- `python tools/histbuild.py` reported BUILT_EXACT: load image and packed EXE equal to the oracle, 2,588 / 2,588 relocation positions exact, banks 0-3.
- Ownership was unchanged in total: MATCHING_C 137,978 + C data 16,640, MATCHING_ASM 30,977 + ASM data 5,575, pinned runtime 7,576 + 1,192, link fill 56, BSS in image 6, UNRESOLVED_RAW 0.
