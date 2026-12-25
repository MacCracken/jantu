<!-- Draft for cyrius: docs/development/issues/2026-12-02-no-wasm-target.md (new issue) -->

# No WebAssembly target: a `no_std` Rust library that builds for `wasm32-unknown-unknown` has no Cyrius equivalent

**Status:** 🟡 **OPEN** — feature request, checked on cyrius 6.7.18, 2026-12-02.
**Checked again 2026-12-24:** cyrius 6.7.24 has no WebAssembly backend either. This waits for one; jantu has nothing to
change before then.
**Discovered:** 2026-12-02, by jantu's Rust → Cyrius port (port plan D10, ledger L4; ADR 002 row 15).
**Severity:** Low. A platform request. It never blocks a port; it is a capability the Rust versions had and the
Cyrius versions lose.

## Summary

jantu 1.2.0 is `no_std + alloc` by default, and its CI builds the library for `wasm32-unknown-unknown`
(`jantu/rust-old/.github/workflows/ci.yml:74`) beside a bare-metal ARM target. Cyrius 6.7.18 targets x86_64 Linux ELF,
Windows PE, macOS, aarch64, bare-metal ELF and AGNOS userspace (`docs/platform-status.md`). It has no WebAssembly
backend, and no open issue or proposal asks for one; only two archived proposals mention WASM in passing.

## What the port does meanwhile

jantu 2.0.0 is gated on x86_64 ELF, PE and aarch64. Its probe P10 builds `[lib]` for both bare-metal ELF targets and
AGNOS userspace (`jantu/docs/development/port-parity.md` §4.6). Its WASM support is recorded as dropped, in ADR 002
row 15.

## Ask

A `wasm32` target: a module with linear memory, and imports for whatever I/O the stdlib's host arms need. A pure
library such as jantu's math and behaviour functions needs no imports. f32 and f64 arithmetic maps onto WASM's own
types, so a correctly rounded library gives the same bits there as on the other targets.
