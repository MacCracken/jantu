<!-- Draft for bayan: appended to docs/development/issues/2026-11-11-json-strings-accept-raw-control-bytes-and-invalid-utf8.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). bayan refuses a raw control byte and text that is not
UTF-8 since 1.11.2 (cyrius 6.7.19). The pre-pass that refused the control bytes (`_jnt_json_lift`) is gone. bayan
checks the UTF-8 of every string, where serde_json checks only the strings it reads, so jantu parses a document with
ill-formed bytes from a marked copy (`_jnt_json_mark`) and refuses such a string when a reader takes it.

## Also hit by jantu (2026-12-02, bayan 1.11.1)

jantu's probe P7 (`jantu/docs/development/port-parity.md` §4.4) reads `["a<LF>b"]`, with a raw line feed, as the
string `61 0a 62`. serde_json refuses it. Escapes, raw UTF-8, surrogate pairs and `\u0000` all read as serde_json reads
them. A lone surrogate and an invalid escape are refused, as serde_json refuses them. jantu's `JantuError` messages
are the strings at stake. The stand-in is pramana's pre-pass, which refuses the raw byte (jantu ledger L7).
