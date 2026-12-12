#!/usr/bin/env python3
"""The bundle's dead-code elimination, as port plan D5 and the M6 row ask: soorat, the one module that allocates, is in
every bundle (`[lib]`), and a consumer that never calls it must carry none of it.

    python3 -I -B scripts/dce_check.py .

Builds two consumers of dist/jantu.cyr (written by `cyrius distlib --all`) under build/dce/, with the compiler's
listing of the functions it drops (CYRIUS_DCE_VERBOSE=1):
- one that calls a non-soorat function only (`jnt_hamiltons_rule`): every function src/soorat.cyr and
  src/soorat_shared.cyr define must be listed as dropped;
- one that builds and drops a SwarmField: the functions it calls must not be (the check sees live code), and it must
  print the field's cell count.
Each consumer runs and must print its expected line. Exits 1 on any difference. Nothing here runs Rust (ADR 001).

From 2.1.0 (M8) it also checks the f64 tier's two bundles, as their consumers take them:
- dist/jantu-f64.cyr stands alone: it defines no f32-tier function (only the shared files and the twins), and a
  consumer of it alone builds and runs the twins of the calls bhava's `instinct` bridge makes (`jnt64_dominant_instinct`,
  `jnt64_hierarchy_position_value`, `jnt64_stimulus_response_response_multiplier`, `jnt64_territorial_response`);
- dist/jantu-dual.cyr links both tiers in one program: a consumer calls a function of each.
"""
import os
import re
import subprocess
import sys

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
out = os.path.join(root, "build", "dce")
os.makedirs(out, exist_ok=True)

PLAIN = """include "dist/jantu.cyr"
fn main(): i64 {
    alloc_init();
    var r: f32 = f32_from(0.5);
    var b: f32 = f32_from(1.0);
    var c: f32 = f32_from(0.1);
    println_int(jnt_hamiltons_rule(r, b, c));
    return 0;
}
var rc = main();
sys_exit_group(rc);
"""

SOORAT = """include "dist/jantu.cyr"
fn main(): i64 {
    alloc_init();
    var lo: f32[2];
    var hi: f32[2];
    _jnt_put(&lo, 0, f32_from(0.0));
    _jnt_put(&lo, 1, f32_from(0.0));
    _jnt_put(&hi, 0, f32_from(4.0));
    _jnt_put(&hi, 1, f32_from(4.0));
    var f: JntSwarmField;
    var t, e = jnt_swarm_field_from_agents(&f, 0, 0, 0, 0, &lo, &hi, f32_from(2.0));
    println_int(jnt_swarm_field_cells(&f));
    jnt_swarm_field_drop(&f);
    return 0;
}
var rc = main();
sys_exit_group(rc);
"""

F64 = """include "dist/jantu-f64.cyr"
fn main(): i64 {
    alloc_init();
    var r: f64 = 0.5;
    var b: f64 = 1.0;
    var c: f64 = 0.1;
    println_int(jnt64_hamiltons_rule(r, b, c));
    var a: Jnt64Instinct[2];
    jnt64_instinct_new(&a, JNT_INSTINCT_TYPE_FEAR);
    jnt64_instinct_new(&a + sizeof(Jnt64Instinct), JNT_INSTINCT_TYPE_HUNGER);
    jnt64_instinct_update_priority(&a);
    jnt64_instinct_update_priority(&a + sizeof(Jnt64Instinct));
    println_int(jnt64_dominant_instinct(&a, 2));
    var h: Jnt64HierarchyPosition;
    jnt64_hierarchy_position_new(&h, 0.75);
    var v: f64 = jnt64_hierarchy_position_value(&h);
    var sr: Jnt64StimulusResponse;
    jnt64_stimulus_response_new(&sr);
    var m: f64 = jnt64_stimulus_response_response_multiplier(&sr);
    var t: f64 = jnt64_territorial_response(0.8, 0.4, 0.5);
    var s: f64 = v + m + t;
    println_int(f64_to(s * 1000000.0));
    return 0;
}
var rc = main();
sys_exit_group(rc);
"""

DUAL = """include "dist/jantu-dual.cyr"
fn main(): i64 {
    alloc_init();
    var r: f32 = f32_from(0.5);
    var b: f32 = f32_from(1.0);
    var c: f32 = f32_from(0.1);
    var r64: f64 = 0.5;
    var b64: f64 = 1.0;
    var c64: f64 = 0.1;
    println_int(jnt_hamiltons_rule(r, b, c) + jnt64_hamiltons_rule(r64, b64, c64));
    return 0;
}
var rc = main();
sys_exit_group(rc);
"""


def build(name, text):
    """(the dropped functions, the program's output) of one consumer; exits on a failed build or run."""
    src = os.path.join(out, f"{name}.cyr")
    exe = os.path.join(out, name)
    with open(src, "w", encoding="utf-8") as f:
        f.write(text)
    env = dict(os.environ, CYRIUS_DCE_VERBOSE="1")
    b = subprocess.run(["cyrius", "build", src, exe], cwd=root, env=env, capture_output=True, text=True)
    if b.returncode != 0:
        print(b.stdout[-2000:] + b.stderr[-2000:])
        sys.exit(f"dce: the {name} consumer did not build")
    r = subprocess.run([exe], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"dce: the {name} consumer exited {r.returncode}")
    return set(re.findall(r"dead: (\S+)", b.stdout + b.stderr)), r.stdout.strip()


def defined(path):
    with open(os.path.join(root, path), encoding="utf-8") as f:
        return re.findall(r"^fn (\w+)", f.read(), re.M)


# The f64 consumer's lines: Hamilton's rule holds; the dominant instinct is the first (fear's default weight, 2.0,
# above hunger's 1.5 at the same default drive); then 10^6 times the rank's value (0.75), a fresh response's multiplier
# and the territorial response at (0.8, 0.4, 0.5), truncated.
F64_SAYS = "1\n0\n2725609"

names = defined("src/soorat_shared.cyr") + defined("src/soorat.cyr")
problems = []
dead, said = build("plain", PLAIN)
kept = [n for n in names if n not in dead]
if kept:
    problems.append(f"a consumer that never calls soorat keeps {len(kept)} of its functions: {', '.join(kept[:8])}")
if said != "1":
    problems.append(f"the plain consumer printed {said!r}, not '1'")
dead2, said2 = build("soorat", SOORAT)
used = ["jnt_swarm_field_from_agents", "jnt_swarm_field_drop", "jnt_swarm_field_cells", "_jnt_axis_cells"]
dropped = [n for n in used if n in dead2]
if dropped:
    problems.append(f"the soorat consumer's own calls are listed dropped: {', '.join(dropped)} (the check is blind)")
if said2 != "4":
    problems.append(f"the soorat consumer printed {said2!r}, not '4'")
tier_fns = set()
for f in sorted(os.listdir(os.path.join(root, "src", "f64"))):
    tier_fns |= set(defined(os.path.join("src", f)))
leaked = sorted(tier_fns & set(defined(os.path.join("dist", "jantu-f64.cyr"))))
if leaked:
    problems.append(f"dist/jantu-f64.cyr defines {len(leaked)} f32-tier functions: {', '.join(leaked[:8])}")
_, said3 = build("f64", F64)
if said3 != F64_SAYS:
    problems.append(f"the f64 consumer printed {said3!r}, not {F64_SAYS!r}")
_, said4 = build("dual", DUAL)
if said4 != "2":
    problems.append(f"the dual consumer printed {said4!r}, not '2'")
for p in problems:
    print(f"dce: {p}")
print(f"dce: {len(names)} soorat functions; a consumer that never calls them drops {len(names) - len(kept)}, "
      f"and one that builds a SwarmField keeps the {len(used)} it calls; dist/jantu-f64.cyr stands alone and "
      f"dist/jantu-dual.cyr links both tiers; {len(problems)} problem(s)")
sys.exit(1 if problems else 0)
