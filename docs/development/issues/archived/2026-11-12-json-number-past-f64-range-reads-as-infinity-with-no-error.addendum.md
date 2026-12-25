<!-- Draft for bayan: appended to docs/development/issues/2026-11-12-json-number-past-f64-range-reads-as-infinity-with-no-error.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). bayan refuses such a number since 1.11.2, and 1.11.3
(cyrius 6.7.19) has `JSON_OPT_KEEP_OUT_OF_RANGE`, which keeps it as an infinity. jantu asks for the second: serde_json
refuses the number only where it reads it, not in a member it skips. jantu's readers refuse the infinity, and both
cases are in `tests/json.tcyr`.

## Also hit by jantu (2026-12-02, bayan 1.11.1)

jantu's probe P7 (`jantu/docs/development/port-parity.md` §4.4) reads `[1e400]` as +inf, where serde_json refuses it
("number out of range"). `1e39`, past f32's range but inside f64's, reads as the finite f64, which is right: serde_json
reads it and `as f32` makes it inf. jantu's readers refuse a non-finite number from the tree, as pramana's do (jantu
ledger L7).
