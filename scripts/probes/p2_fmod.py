"""Probe 2's reference (port plan §5 step 9, P2): the exact remainder on scripts/probes/p2_fmod.cyr's 10^6 pairs per
precision, by Python's math.fmod (exact, with C Annex F's special values), drawn from the same xorshift64* stream; then
circadian's `zeitgeber_correction` (rust-old/src/circadian.rs) in binary32, transcribed in the source's operation order
with its fast path and its `rem_euclid` fallback, on 200,000 quadruples from the same stream: the results' hash, and on
how many of the quadruples that take the fast path the fallback alone would give other bits.

    python3 -I -B scripts/probes/p2_fmod.py      # prints the lines p2_fmod.cyr must print, on every target

Its output is compared line for line by scripts/probes/run.sh. Nothing here runs Rust (ADR 001).
"""
import math
import struct
import sys

M64 = 0xFFFFFFFFFFFFFFFF
S = 0x6A616E7432


def nxt():
    global S
    x = S
    x ^= x >> 12
    x ^= (x << 25) & M64
    x ^= x >> 27
    S = x
    return (x * 0x2545F4914F6CDD1D) & M64


def signed(w):
    return w - (1 << 64) if w >= 1 << 63 else w


def f64_in(elo, ehi):
    r = nxt()
    e = elo + ((r >> 1) % (ehi - elo + 1))
    m = nxt() & 0x000FFFFFFFFFFFFF
    return (r & 0x8000000000000000) | (e << 52) | m


def f32_in(elo, ehi):
    r = nxt()
    e = elo + ((r >> 1) % (ehi - elo + 1))
    m = nxt() & 0x007FFFFF
    return (r & 0x80000000) | (e << 23) | m


def d(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def bd(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def s(b):
    return struct.unpack("<f", struct.pack("<I", b))[0]


def bs(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def f32(x):
    """The nearest binary32 (ties to even), ±inf past the overflow threshold (struct refuses to round there)."""
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def fmod(x, y):
    if x != x or y != y or math.isinf(x) or y == 0:
        return math.nan
    if math.isinf(y):
        return x
    return math.fmod(x, y)


def mod_d(v):
    """Cyrius's `%` on a non-negative divisor, for signed i64 v: the remainder takes v's sign (C semantics)."""
    return math.fmod(v, 7) if False else (abs(v) % 7) * (1 if v >= 0 else -1)


def pair64():
    kind = nxt() & 3
    if kind == 0:
        return nxt(), nxt()
    if kind == 1:
        return f64_in(993, 1053), f64_in(1027, 1027)
    if kind == 2:
        k = nxt() & 0xFFFFFFFFFF
        x = float(k) * 24.0
        dd = mod_d(signed(nxt())) - 3
        return (bd(x) + dd) & M64, bd(24.0)
    return f64_in(0, 2046), f64_in(0, 2046)


def pair32():
    kind = nxt() & 3
    if kind == 0:
        return nxt() & 0xFFFFFFFF, nxt() & 0xFFFFFFFF
    if kind == 1:
        return f32_in(97, 157), f32_in(131, 131)
    if kind == 2:
        k = nxt() & 0xFFFFFF
        x = f32(f32(float(k)) * 24.0)
        dd = mod_d(signed(nxt())) - 3
        return (bs(x) + dd) & 0xFFFFFFFF, bs(24.0)
    return f32_in(0, 254), f32_in(0, 254)


def mix(h, w):
    return ((h ^ w) * 0x100000001B3) & M64


def clamp(x, lo, hi):
    """Rust's clamp: NaN passes through."""
    if x < lo:
        x = lo
    if x > hi:
        x = hi
    return x


def rem_euclid(x, m):
    """circadian.rs's `rem_euclid`: `x % m` (C's exact fmod), plus m when negative, in binary32."""
    r = f32(fmod(x, m))
    return f32(r + m) if r < 0.0 else r


def zeitgeber(cur, light, period, rate, fast):
    """`zeitgeber_correction` in binary32, the source's operation order; `fast` False skips the one-wrap fast path."""
    if not (math.isfinite(period) and period > 0.0):
        return 0.0
    rate = clamp(rate, 0.0, 1.0)
    half = f32(period * 0.5)
    diff = f32(light - cur)
    if fast:
        if diff >= half:
            diff = f32(diff - period)
        elif diff < -half:
            diff = f32(diff + period)
    if diff < -half or diff >= half:
        diff = f32(rem_euclid(f32(diff + half), period) - half)
    return f32(diff * rate)


def took_fast(cur, light, period):
    if not (math.isfinite(period) and period > 0.0):
        return False
    half = f32(period * 0.5)
    diff = f32(light - cur)
    return diff >= half or diff < -half


def quad():
    """(current_phase, light_phase, period, entrainment_rate) as binary32 bits, by kind: phases within a cycle; large,
    signed, un-normalized current phases; raw bit patterns; light phases a few ulps from multiples of half a period."""
    kind = nxt() & 3
    if kind == 0:
        cur = f32_in(100, 131) & 0x7FFFFFFF
        light = f32_in(100, 131) & 0x7FFFFFFF
        per = bs(24.0) if nxt() & 1 else f32_in(125, 132) & 0x7FFFFFFF
        rate = f32_in(110, 127) & 0x7FFFFFFF
    elif kind == 1:
        cur = f32_in(127, 152)
        light = f32_in(100, 131) & 0x7FFFFFFF
        per = bs(24.0)
        rate = bs(1.0) if nxt() & 1 else f32_in(110, 127) & 0x7FFFFFFF
    elif kind == 2:
        cur = nxt() & 0xFFFFFFFF
        light = nxt() & 0xFFFFFFFF
        per = nxt() & 0xFFFFFFFF
        rate = nxt() & 0xFFFFFFFF
    else:
        k = nxt() & 0xFFFF
        dd = mod_d(signed(nxt())) - 3
        light = (bs(f32(float(k) * 12.0)) + dd) & 0xFFFFFFFF
        cur = 0
        per = bs(24.0)
        rate = bs(1.0)
    return cur, light, per, rate


def bits_or_nan(x):
    return 0x7FC00000 if x != x else bs(x)


def main():
    n = 1_000_000
    h = 0xCBF29CE484222325
    for i in range(n):
        xb, yb = pair64()
        r = fmod(d(xb), d(yb))
        rb = 0x7FF8000000000000 if r != r else bd(r)
        h = mix(h, rb)
        if i % 100_000 == 0:
            print(f"s64 {i} 0x{xb:x} 0x{yb:x} 0x{rb:x}")
    print(f"p2 fmod64: {n} pairs, hash 0x{h:x}")
    g = 0xCBF29CE484222325
    for i in range(n):
        xb, yb = pair32()
        r = fmod(s(xb), s(yb))
        rb = 0x7FC00000 if r != r else bs(f32(r))
        g = mix(g, rb)
        if i % 100_000 == 0:
            print(f"s32 {i} 0x{xb:x} 0x{yb:x} 0x{rb:x}")
    print(f"p2 fmod32: {n} pairs, hash 0x{g:x}")
    nz = 200_000
    z = 0xCBF29CE484222325
    fast_n = 0
    differ = 0
    for i in range(nz):
        cb, lb, pb, rb = quad()
        cur, light, per, rate = s(cb), s(lb), s(pb), s(rb)
        out = bits_or_nan(zeitgeber(cur, light, per, rate, True))
        z = mix(z, out)
        if took_fast(cur, light, per):
            fast_n += 1
            if bits_or_nan(zeitgeber(cur, light, per, rate, False)) != out:
                differ += 1
        if i % 20_000 == 0:
            print(f"z32 {i} 0x{cb:x} 0x{lb:x} 0x{pb:x} 0x{rb:x} 0x{out:x}")
    print(f"p2 zeitgeber32: {nz} quadruples, hash 0x{z:x}")
    print(f"p2 zeitgeber32: the fast path taken {fast_n} times; the fallback alone differs on {differ}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
