#!/usr/bin/env python3
"""JANTU_LOG's forms against Rust's own filter, through rasayan's measurement (port-parity.md §5).

    python3 -I -B scripts/oracle/logging_xcheck.py . [../rasayan] [-v]

mastishk's scripts/oracle/logging_xcheck.py, for jantu's `try_init` and its `warn` default. jantu runs no Rust
(ADR 001), so tests/golden/logging.tsv holds the port's level for each form (gen.py's model of the grammar ADR 002
row 13 reads). rasayan 2.0.1's tests/golden/logging.tsv holds, for the same forms with its own crate name, the level
Rust's filter itself gave every rasayan event target: its generator compiled `EnvFilter::try_from_env(..)
.unwrap_or_else(|_| EnvFilter::new(<default>))` against tracing-subscriber 0.3, the statement jantu 1.2.0 runs with
`JANTU_LOG` and `warn`. Filter behaviour depends on a target only through its text, so a form carries over with the
crate's name and prefixes renamed (gen.LOG_ENV_FORMS lists the forms in rasayan's row order).

This reads rasayan's frozen rows (no Rust is run) and checks, row by row:
- the pair is the same form: both read by the grammar, or both refused (each with its own crate name);
- the variable unset: Rust's `EnvFilter::new("warn")`, rasayan's `init_with_level(None, "warn")` row, is the port's
  WARN;
- a form the grammar reads gives the level Rust gives the host's targets (the default plays no part). jantu emits
  no events, so that is what its filter decides. A host target is matched by the form's level words alone, so Rust's
  level for it is rasayan's measurement of the form with its crate items dropped (`info,jantu=debug` → `info`;
  `jantu=debug` → `` → OFF), where that reduced form is among the measured ones; otherwise it is counted as
  unmeasured. A form with no crate item is its own reduction;
- a refused form: rasayan's Rust level for it was measured with an `info` default. INFO there means Rust either fell
  back (and jantu's Rust would give WARN, the port's level) or read the form as INFO for every target: those are
  counted apart. Any other level is a form Rust reads as directives the port doesn't carry (per target: "mixed"), a
  divergence ADR 002 row 13 accepts.
Exits 1 on a pair that is not the same form, or a read form or the unset case whose level differs.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen  # noqa: E402
import golden as g  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("-")]
root = pathlib.Path(args[0] if args else ".").resolve()
rasayan = pathlib.Path(args[1] if len(args) > 1 else root.parent / "rasayan").resolve()
theirs_path = rasayan / "tests/golden/logging.tsv"
if not theirs_path.exists():
    print(f"logging_xcheck: {theirs_path} not found (pass rasayan's checkout as the second argument): unverified")
    sys.exit(0)


def rasayan_list(text, empty):
    """rasayan's grammar (gen.log_list with its crate name: which forms it reads is the same as jantu's)."""
    saved = gen.CRATE
    gen.CRATE = b"rasayan"
    try:
        return gen.log_list(text, empty, crate_wins=True)
    finally:
        gen.CRATE = saved


def host_form(env):
    """The form with its crate items dropped: what a target no crate directive matches sees. rasayan's measurement of
    that form, at its own targets, is Rust's level for a host target under the full form."""
    return b",".join(item for item in env.split(b",") if not item.startswith(gen.CRATE))


def tok(t):
    return None if t == "n:" else g.unpct(t[2:])


inits, warn_default, measured = [], None, {}
for line in theirs_path.read_text().splitlines():
    if line.startswith("#") or not line.strip():
        continue
    fn, cls, ins, outs, *_ = line.split("\t")
    ins = ins.split(" ")
    levels = {o.split(".", 1)[1] for o in outs.split(" ")}
    level = levels.pop() if len(levels) == 1 else "mixed"
    if fn == "logging::init":
        inits.append((tok(ins[0]), level))
        if tok(ins[0]) is not None:
            measured.setdefault(tok(ins[0]), level)
    elif fn == "logging::init_with_level" and tok(ins[0]) is None and tok(ins[1]) == b"warn":
        warn_default = level

ours = [None] + list(gen.LOG_ENV_FORMS)
if len(ours) != len(inits) or warn_default is None:
    print(f"logging_xcheck: {len(ours)} jantu forms against {len(inits)} rasayan `init` rows "
          f"(and rasayan's `warn` default row: {warn_default})")
    sys.exit(1)


def reads(env, lister):
    if env is None:
        return None
    try:
        env.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return lister(env, "OFF") is not None


bad = read_same = unmeasured = refused_info = refused_other = 0
others = []
for env, (tenv, rust) in zip(ours, inits):
    if reads(env, gen.log_list) != reads(tenv, rasayan_list):
        bad += 1
        print(f"NOT THE SAME FORM  {env!r} against rasayan's {tenv!r}")
        continue
    level, refused = gen.log_level_of(env)
    if env is None:
        if level != warn_default:
            bad += 1
            print(f"DIFFERS  unset: the port applies {level}, Rust's EnvFilter::new(\"warn\") {warn_default}")
    elif not refused:
        reduced = host_form(env)
        host = measured.get(reduced.replace(gen.CRATE, b"rasayan"))
        if host is None:
            unmeasured += 1
            others.append(f"{env!r}: read as {level}; its host form {reduced!r} is not among the measured forms")
        elif host == level:
            read_same += 1
        else:
            bad += 1
            print(f"DIFFERS  {env!r}: the port reads {level} for the host's events, Rust gives {host} "
                  f"(rasayan's {reduced!r})")
    elif rust == "INFO":
        refused_info += 1
    else:
        refused_other += 1
        others.append(f"{env!r}: port {level}, Rust {rust}")
print(f"logging_xcheck: {len(ours)} forms against Rust's filter (rasayan 2.0.1's measurement): the unset default "
      f"{warn_default} as the port's; {read_same} read, identical for the host's events; {unmeasured} read with no "
      f"measurement of their host form; {refused_info} refused where Rust fell back to its "
      f"default or read INFO; {refused_other} refused where Rust reads directives the port doesn't carry (ADR 002 "
      f"row 13); {bad} problem(s)")
if "-v" in sys.argv:
    print("\n".join(others))
sys.exit(1 if bad else 0)
