# Native compiler input replay

**VERIFIED_SOURCE and DERIVED.** `40a0a76` publishes the export and inventory regenerated against the project-input fingerprint `ea3998becd7983a6b98e26ddaa080287333e11505d87352935b894a167890c86`. GCC 16.2.0 and SDL3 3.4.16 compiled the i686 baseline with zero stubs. The exporter captured 84 translation units, 76 active project includes and the pinned license, including the project fragment `port/classic_song_tracks.inc` for `audiores.c`.

Run the [materialize/build/verify commands](../native-source-handoff.md#reproduce-the-handoff) in an isolated work directory. The manifest-driven replay checked all 84 include closures and matched all 84 complete COFF objects including debug data. Re-exporting with `--dependencies-from` matched all 161 files and the manifest. The fingerprint scopes these observations to the recorded inputs.

The detail generator joined 318 accepted C definitions, 1,217 effective C definitions in translation-unit files, 27 lexical definitions in opened includes, 241 reconstructed ASM entries and 92 pinned runtime entries. The tracked inventory has 21 subsystem policies. Five function-index identities remain without exact accepted-address joins. [Reuse inventory and fingerprint](../data/reuse-inventory.json).
