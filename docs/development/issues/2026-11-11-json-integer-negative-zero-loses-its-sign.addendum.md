<!-- Draft for bayan: appended to docs/development/issues/2026-11-11-json-integer-negative-zero-loses-its-sign.md -->

## Also hit by jantu (2026-12-02, bayan 1.11.1)

jantu's probe P7 (`jantu/docs/development/port-parity.md` §4.4) reads `[-0]` as `int 0` and `[-0.0]` and `[-0e0]` as
−0.0. 1.x always writes −0.0 as `-0.0`, so only hand-written documents meet this, but jantu's f32 fields read `-0` as
serde_json does (−0.0). The stand-in is pramana's pre-pass, which rewrites a negative integer as a float (jantu ledger
L7).
