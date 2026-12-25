<!-- Draft for bayan: appended to docs/development/issues/2026-11-09-json-integer-above-i64-max-refuses-the-document.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). bayan reads an integer from 2^63 to 2^64 − 1 as a node
of its own (`JTAG_UINT`, 1.11.2; cyrius 6.7.19). jantu's unsigned readers take it, and the pre-pass that rewrote such
integers (`_jnt_json_lift`) is gone. `tests/json.tcyr` reads u64::MAX, and `tests/territory.tcyr` (with its f64 twin)
reads it as an `owner_id` and refuses 2^64 there.

## Also hit by jantu (2026-12-02, bayan 1.11.1)

jantu (Rust 1.2.0 → Cyrius 2.0.0, ethology) has a u64 `owner_id` on `TerritoryMark`, and from 2.0 on `TerritoryRegion`
too (jantu ADR 002 row 8). 1.x writes any u64 there, and serde_json reads it back. Probe P7 (`jantu/scripts/probes/p7_json.cyr`,
`jantu/docs/development/port-parity.md` §4.4): bayan reads i64::MAX and i64::MIN exactly, and refuses the whole
document for `[9223372036854775808]` and `[18446744073709551615]`, on x86_64 ELF, aarch64 and PE alike.

jantu's readers will take pramana's pre-pass (`pramana/src/json.cyr` `_pmn_json_lift`) as their stand-in (jantu
ledger L7), and drop it when the tree has a u64 node.
