<!-- Draft for cyrius: appended to docs/development/issues/2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). cyrius 6.7.23 has Rust's `{:.N}`: `fmt_f32_fixed_buf`
and `fmt_float_fixed_buf` in `lib/float_text.cyr`. `fixed` in `docs/examples/show.cyr` calls the first, and the four
examples print the same bytes.

## Also needed: jantu (2026-12-03, cyrius 6.7.18), and a wrong value at 0 decimals

jantu (Rust 1.2.0 → Cyrius 2.0.0, ethology) ports 1.2.0's four examples, which print 85 values with a precision:
6 at `{:.0}`, 19 at `{:.1}`, 45 at `{:.2}` and 15 at `{:.3}`, every one an f32. Each example's output is compared byte
for byte with a model's (jantu ledger L13).

**A correction to the severity.** The issue says no value is wrong in the range most callers print. At 0 decimals one
is: `fmt_float_buf` rounds every exact `k + 0.5` down to `k`. Measured on x86_64, cyrius 6.7.18:

| Value, decimals | `fmt_float_buf` | Rust's `{:.N}` |
|---|---|---|
| 1.5, 0 | `1.0` | `2` |
| 3.5, 0 | `3.0` | `4` |
| −1.5, 0 | `-1.0` | `-2` |
| 1000001.5, 0 | `1000001.0` | `1000002` |
| 0.5, 2.5 and 62.5, 0 | `0.0`, `2.0`, `62.0` | `0`, `2`, `62` (the even neighbour, so only the point differs) |
| 0.25, 0.75 and 1.25, 1 | `0.2`, `0.8`, `1.2` | the same |
| 0.125 and 0.375, 2 | `0.12`, `0.38` | the same |

Over `k + 0.5` for k in [0, 1000), 500 values (every odd k) print the wrong integer part. The cause is in the binary64
path: the fraction is rounded half to even on its own, so at 0 decimals a tie's fraction 0.5 always rounds to 0, and
the integer part's parity is never consulted. At 1 or more decimals the fraction's last digit has the same parity as
the whole scaled value, so ties come out right there.

```cyrius
fn main(): i64 {
    var buf[64];
    var n = fmt_float_buf(1.5, &buf, 0);
    print(&buf, n);          # 1.0; Rust's format!("{:.0}", 1.5) is 2
    println("");
    return 0;
}
var rc = main();
sys_exit_group(rc);
```

**The stand-in.** `fixed` in `jantu/docs/examples/show.cyr` covers only the examples' f32 values. x = m · 2^e
exactly, so x · 10^p is the quotient of m · 10^p by 2^−e, rounded half to even on the remainder. For |x| · 10^p below
2^62 and p ≤ 9 that needs no bignum. A one-off check against Python's exact `f` format agreed on 3,240 values, with 0
differences. They were exact ties k/2^n (n up to 11), f32s drawn at exponents −40 to 30, and edges (−0, 2^24, 1e−45),
at 0 to 6 decimals. A `fmt_float_fixed` as the issue asks would replace it. jantu's library code never formats with a
precision; only the examples do.
