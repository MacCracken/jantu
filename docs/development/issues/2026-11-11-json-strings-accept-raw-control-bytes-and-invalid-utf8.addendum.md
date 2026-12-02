<!-- Draft for bayan: appended to docs/development/issues/2026-11-11-json-strings-accept-raw-control-bytes-and-invalid-utf8.md -->

## Also hit by jantu (2026-12-02, bayan 1.11.1)

jantu's probe P7 (`jantu/docs/development/port-parity.md` §4.4) reads `["a<LF>b"]`, with a raw line feed, as the
string `61 0a 62`. serde_json refuses it. Escapes, raw UTF-8, surrogate pairs and `\u0000` all read as serde_json reads
them. A lone surrogate and an invalid escape are refused, as serde_json refuses them. jantu's `JantuError` messages
are the strings at stake. The stand-in is pramana's pre-pass, which refuses the raw byte (jantu ledger L7).
