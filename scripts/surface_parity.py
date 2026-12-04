#!/usr/bin/env python3
"""Surface parity (port plan §6.2, every milestone's gate): every public item of the Rust spec has its Cyrius name.

    python3 -I -B scripts/surface_parity.py .

mastishk's scripts/surface_parity.py (rasayan 2.0.1's, ushma's before it), with jantu's names (D4), modules and
D13's comparison derives. For each Rust module whose milestone has come (PORTED), it lists rust-old/src/<module>.rs's
public items before `#[cfg(test)]` and checks that src/*.cyr defines the name D4's rules give (the f32 tier, which
2.0.0 ships; the f64 tier's `jnt64_` twins are generated, and gen_f64.py --check covers them):

- `pub fn f`                                -> `fn jnt_f(` (`fn jnt_log_f(` in logging)
- `impl T { pub fn m }`                     -> `fn jnt_<t>_m(`, with <t> from TYPES
- `pub struct T` / `pub enum T`             -> `struct <TYPES[T]>` / `enum <TYPES[T]>`
- `pub type T`                              -> MAPPED (a Rust alias has no single Cyrius form)
- `#[derive(Serialize)]` / `Deserialize`    -> `fn jnt_<t>_to_json(` / `fn jnt_<t>_from_json(` (D6, ADR 004)
- `#[derive(Debug)]`, `impl Debug for T`    -> `fn jnt_<t>_debug(` (D13, ADR 004)
- `#[derive(PartialEq)]` on a struct or a
  data-carrying enum / `PartialOrd`        -> `fn jnt_<t>_eq(` / `fn jnt_<t>_cmp(` (D13; a unit enum compares as
                                               its integer)
- `impl Default for T`                      -> `fn jnt_<t>_default(`
- `pub const X: <scalar>` (in `impl T` too) -> `const`/`var JNT_<MODULE>_[<SCOPE>_]X =` (src/constants.cyr,
                                               generated at M0 for every module; soorat's module is `SOORAT`)
- `JantuError::Variant`                     -> `JNT_ERR_<SNAKE>` in `enum JntErrorCode`
- `T::Variant`, another public enum         -> `JNT_<t>_<SNAKE>` in `enum <TYPES[T]>`

Where the rules give no single name, MAPPED lists the Cyrius names that carry the item, and they are checked too:
there are no exemptions. Every file under rust-old/src is PORTED, SCHEDULED (its milestone not yet come; counted) or
WIRING (module declarations, which Cyrius's flat namespace and the [lib] lists replace). Exits 1 on a missing name, an
unaccounted file or a MAPPED entry that names no Rust item. Nothing here runs Rust (ADR 001).
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()

# The modules whose milestone has come (math.rs is crate-private: it has no public item, and its tests are ported).
PORTED = ["math", "error", "logging", "stress", "instinct", "survival", "habituation", "memory", "social",
          "contagion", "kin", "pack", "swarm", "territory", "signals", "foraging",
          "landscape", "gametheory", "coevolution", "mating", "genetics", "lifecycle", "circadian",
          "migration", "bridge", "integration/soorat"]
# The rest, with their milestone (port plan §4.1).
SCHEDULED = {
}
WIRING = {
    "lib": "module declarations, re-exports and the `std` / `logging` / `soorat-compat` features: the [lib] lists",
    "integration/mod": "the `integration` module's declaration of `soorat`: Cyrius's flat namespace",
}
# The free-function prefix per module (default `jnt_`).
PREFIX = {"logging": "jnt_log_"}
# Rust type -> (Cyrius type, the `jnt_<t>_` prefix of its functions). Each module adds its types at its milestone.
TYPES = {
    "JantuError": ("JntError", "error"),
    "StressState": ("JntStressState", "stress_state"),
    "StressorType": ("JntStressorType", "stressor_type"),
    "DriveLevel": ("JntDriveLevel", "drive_level"),
    "InstinctType": ("JntInstinctType", "instinct_type"),
    "PriorityWeights": ("JntPriorityWeights", "priority_weights"),
    "Instinct": ("JntInstinct", "instinct"),
    "SurvivalState": ("JntSurvivalState", "survival_state"),
    "ThreatResponse": ("JntThreatResponse", "threat_response"),
    "StimulusResponse": ("JntStimulusResponse", "stimulus_response"),
    "HabituationParams": ("JntHabituationParams", "habituation_params"),
    "MemoryType": ("JntMemoryType", "memory_type"),
    "MemoryTrace": ("JntMemoryTrace", "memory_trace"),
    "SocialRole": ("JntSocialRole", "social_role"),
    "HierarchyPosition": ("JntHierarchyPosition", "hierarchy_position"),
    "EmotionalState": ("JntEmotionalState", "emotional_state"),
    "Susceptibility": ("JntSusceptibility", "susceptibility"),
    "Relatedness": ("JntRelatedness", "relatedness"),
    "HuntPhase": ("JntHuntPhase", "hunt_phase"),
    "SwarmBehavior": ("JntSwarmBehavior", "swarm_behavior"),
    "PheromoneType": ("JntPheromoneType", "pheromone_type"),
    "Pheromone": ("JntPheromone", "pheromone"),
    "TerritoryMark": ("JntTerritoryMark", "territory_mark"),
    "SignalModality": ("JntSignalModality", "signal_modality"),
    "SignalFunction": ("JntSignalFunction", "signal_function"),
    "Signal": ("JntSignal", "signal"),
    "PreyItem": ("JntPreyItem", "prey_item"),
    "HabitatType": ("JntHabitatType", "habitat_type"),
    "ContestStrategy": ("JntContestStrategy", "contest_strategy"),
    "EcologicalRole": ("JntEcologicalRole", "ecological_role"),
    "ArmsRaceTrait": ("JntArmsRaceTrait", "arms_race_trait"),
    "TraitMatchup": ("JntTraitMatchup", "trait_matchup"),
    "MatingSystem": ("JntMatingSystem", "mating_system"),
    "CourtshipPhase": ("JntCourtshipPhase", "courtship_phase"),
    "FitnessTraits": ("JntFitnessTraits", "fitness_traits"),
    "HeritableTrait": ("JntHeritableTrait", "heritable_trait"),
    "BehavioralGenome": ("JntBehavioralGenome", "behavioral_genome"),
    "LifeStage": ("JntLifeStage", "life_stage"),
    "ActivityPattern": ("JntActivityPattern", "activity_pattern"),
    "CircadianClock": ("JntCircadianClock", "circadian_clock"),
    "MigrationStrategy": ("JntMigrationStrategy", "migration_strategy"),
    "Season": ("JntSeason", "season"),
    "MigrationPhase": ("JntMigrationPhase", "migration_phase"),
    "NavigationMethod": ("JntNavigationMethod", "navigation_method"),
    "AgentField": ("JntAgentField", "agent_field"),
    "AgentViz": ("JntAgentViz", "agent_viz"),
    "TerritoryMap": ("JntTerritoryMap", "territory_map"),
    "TerritoryRegion": ("JntTerritoryRegion", "territory_region"),
    "MigrationPath": ("JntMigrationPath", "migration_path"),
    "SocialGraph": ("JntSocialGraph", "social_graph"),
    "SocialNode": ("JntSocialNode", "social_node"),
    "SocialEdge": ("JntSocialEdge", "social_edge"),
    "SwarmField": ("JntSwarmField", "swarm_field"),
}
# Rust item -> the Cyrius names that carry it ("fn x", "const X", "enum X", "struct X"), where the rules give none.
MAPPED = {
    # JantuError is an enum of String-carrying variants: its value is the record JntError (a code and a borrowed
    # text), and its variants are the codes of enum JntErrorCode, which every fallible function's Result carries
    # (D7, ADR 002 row 2).
    "error::enum JantuError": ["struct JntError", "enum JntErrorCode", "fn jnt_error_new"],
    # thiserror's Display: the code's fixed message, and the whole text into a caller's buffer.
    "error::JantuError: Display": ["fn jnt_error_message", "fn jnt_error_display", "fn jnt_sb_on"],
    # `Result<T> = core::result::Result<T, JantuError>`: a value-form Result whose Err payload is a JNT_ERR_* code.
    "error::type Result": ["enum JntErrorCode", "fn jnt_error_name"],
    # `InitError`, try_init's error once a global subscriber is set: the code jnt_log_try_init's Err carries.
    "logging::type InitError": ["member JNT_ERR_ALREADY_INITIALIZED", "fn jnt_log_try_init"],
}
# Items of a PORTED module that a later part of its milestone delivers, with that part: counted and listed, never
# silently passed. An entry whose name is defined is stale, and so is one naming no Rust item.
LATER = {
    "integration/soorat::struct AgentField": "M6 part 2 (the four structures)",
    "integration/soorat::AgentField: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::struct AgentViz": "M6 part 2 (the four structures)",
    "integration/soorat::AgentViz: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::struct TerritoryMap": "M6 part 2 (the four structures)",
    "integration/soorat::TerritoryMap: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::struct TerritoryRegion": "M6 part 2 (the four structures)",
    "integration/soorat::TerritoryRegion: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::struct MigrationPath": "M6 part 2 (the four structures)",
    "integration/soorat::MigrationPath: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::struct SocialGraph": "M6 part 2 (the four structures)",
    "integration/soorat::SocialGraph: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::struct SocialNode": "M6 part 2 (the four structures)",
    "integration/soorat::SocialNode: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::struct SocialEdge": "M6 part 2 (the four structures)",
    "integration/soorat::SocialEdge: PartialEq": "M6 part 2 (the four structures)",
    "integration/soorat::AgentField: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::AgentField: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::AgentField: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::AgentViz: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::AgentViz: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::AgentViz: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::TerritoryMap: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::TerritoryMap: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::TerritoryMap: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::TerritoryRegion: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::TerritoryRegion: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::TerritoryRegion: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::MigrationPath: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::MigrationPath: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::MigrationPath: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialGraph: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialGraph: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialGraph: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialNode: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialNode: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialNode: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialEdge: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialEdge: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SocialEdge: Debug": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SwarmField: Serialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SwarmField: Deserialize": "M6 part 3 (the JSON and Debug)",
    "integration/soorat::SwarmField: Debug": "M6 part 3 (the JSON and Debug)",
}
# Public scalar constants: the Rust types src/constants.cyr carries (an integer as `const`, an f32 as a typed `var`).
SCALAR = ("f32", "f64", "u32", "u64", "usize")


def snake(camel):
    return re.sub(r"(?<!^)([A-Z])", r"_\1", camel).lower()


def upper_snake(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()


def rust_source(module):
    src = (root / f"rust-old/src/{module}.rs").read_text()
    # The top-level `#[cfg(test)]` (column 0): pharmacology.rs has an indented one on a helper at line 292.
    cut = src.find("\n#[cfg(test)]")
    return src if cut < 0 else src[: cut + 1]


def data_enum(src, ty):
    """1 when `pub enum ty` has a variant with a payload (a `(` or `{` after a variant name)."""
    m = re.search(rf"^pub enum {ty}\b[^{{]*\{{\n(.*?)^\}}", src, re.M | re.S)
    return m is not None and re.search(r"^\s{4}[A-Z]\w*\s*[({]", m.group(1), re.M) is not None


def rust_items(module):
    """(label, kind, type, name) for each public item; a const in an `impl T` has type `T::<scalar>`."""
    src = rust_source(module)
    items = []
    impl = None
    depth = 0
    derives = []
    for line in src.splitlines():
        s = line.strip()
        dm = re.match(r"#\[derive\(([^)]*)\)\]", s)
        if dm and depth == 0:
            derives = [d.strip().split("::")[-1] for d in dm.group(1).split(",")]
        if depth == 0:
            im = re.match(r"impl(?:<[^>]*>)?\s+(?:(\w+(?:::\w+)*)\s+for\s+)?(\w+)", s)
            if im:
                impl = im.group(2) if im.group(1) is None else None
            tm = re.match(r"pub (struct|enum) (\w+)", s)
            if tm:
                kind, ty = tm.groups()
                items.append((f"{kind} {ty}", kind, ty, ty))
                for d in ("Serialize", "Deserialize", "Debug", "PartialOrd"):
                    if d in derives:
                        items.append((f"{ty}: {d}", d, ty, ty))
                if "PartialEq" in derives and (kind == "struct" or data_enum(src, ty)):
                    items.append((f"{ty}: PartialEq", "PartialEq", ty, ty))
                if "Error" in derives:
                    items.append((f"{ty}: Display", "Display", ty, ty))
                derives = []
        am = re.match(r"pub type (\w+)", s)
        if am and depth == 0:
            items.append((f"type {am.group(1)}", "type", am.group(1), am.group(1)))
        cm = re.match(r"pub const ([A-Z][A-Z0-9_]*)\s*:\s*(\w+)", s)
        if cm and (depth == 0 or (impl and depth == 1)):
            name, ty = cm.groups()
            label = f"const {impl}::{name}" if depth == 1 else f"const {name}"
            items.append((label, "const", ty, (impl, name) if depth == 1 else (None, name)))
        tr = re.match(r"impl(?:<[^>]*>)?\s+(?:std::fmt::|core::fmt::)?(Default|Debug)\s+for\s+(\w+)", s)
        if tr and depth == 0:
            items.append((f"{tr.group(2)}: {tr.group(1)}", tr.group(1), tr.group(2), tr.group(2)))
        fm = re.match(r"pub (?:const |async )?fn (\w+)", s)
        if fm:
            if impl and depth >= 1:
                items.append((f"{impl}::{fm.group(1)}", "method", impl, fm.group(1)))
            elif depth == 0:
                items.append((fm.group(1), "fn", None, fm.group(1)))
        depth += line.count("{") - line.count("}")
        if depth == 0 and s.endswith("}"):
            impl = None
    if module == "error":
        body = src[src.index("pub enum JantuError"):]
        body = body[: body.index("\n}")]
        for v in re.findall(r"^\s{4}([A-Z]\w+)", body, re.M):
            items.append((f"JantuError::{v}", "variant", "JantuError", v))
    for em in re.finditer(r"^pub enum (\w+) \{\n(.*?)^\}", src, re.M | re.S):
        if em.group(1) == "JantuError":
            continue
        for v in re.findall(r"^\s{4}([A-Z]\w+)", em.group(2), re.M):
            items.append((f"{em.group(1)}::{v}", "member", em.group(1), v))
    return items


cyr = "\n".join(p.read_text() for p in sorted((root / "src").glob("*.cyr")))


def defined(spec):
    """`fn x`, `const X`, `struct X` or `enum X`, defined at the start of a line, or `member X`, an enum member."""
    kind, name = spec.split(" ", 1)
    pat = {"fn": rf"^fn {name}\(", "const": rf"^(?:const|var) {name}\s*(?::\s*\w+\s*)?=",
           "struct": rf"^struct {name}\b", "enum": rf"^enum {name}\b", "member": rf"^\s+{name}\s*=\s*\d+;"}[kind]
    return re.search(pat, cyr, re.M) is not None


def const_name(module, scoped):
    """The generated const of a public Rust const (scripts/oracle/gen.py's cyr_base): `const` for an integer, a typed
    `var` for an f32 (D4); a nested module is named by its last part (`integration/soorat` -> `SOORAT`)."""
    impl, name = scoped
    scope = f"_{upper_snake(impl)}" if impl else ""
    return f"const JNT_{module.rsplit('/', 1)[-1].upper()}{scope}_{name}"


def counterpart(module, kind, ty, name):
    """The Cyrius names an item's rule gives, or None when the rule gives none."""
    t = TYPES.get(ty)
    if kind == "fn":
        return [f"fn {PREFIX.get(module, 'jnt_')}{name}"]
    if kind == "method" and t:
        return [f"fn jnt_{t[1]}_{name}"]
    if kind in ("struct", "enum") and t:
        return [f"{kind} {t[0]}"]
    if kind == "Serialize" and t:
        return [f"fn jnt_{t[1]}_to_json"]
    if kind == "Deserialize" and t:
        return [f"fn jnt_{t[1]}_from_json"]
    if kind == "Debug" and t:
        return [f"fn jnt_{t[1]}_debug"]
    if kind == "PartialEq" and t:
        return [f"fn jnt_{t[1]}_eq"]
    if kind == "PartialOrd" and t:
        return [f"fn jnt_{t[1]}_cmp"]
    if kind == "Default" and t:
        return [f"fn jnt_{t[1]}_default"]
    if kind == "const" and ty in SCALAR:
        return [const_name(module, name)]
    if kind == "variant":
        return [f"const JNT_ERR_{snake(name).upper()}"]
    if kind == "member" and t:
        return [f"{t[0]} JNT_{t[1].upper()}_{snake(name).upper()}"]
    return None


def variant_defined(spec, enum="JntErrorCode"):
    """An error code is a member of `enum MskError`; an enum value of its enum."""
    head, name = spec.split(" ", 1)
    if head != "const":
        enum = head
    m = re.search(rf"^enum {enum} \{{(.*?)^\}}", cyr, re.M | re.S)
    return m is not None and re.search(rf"\b{name}\s*=", m.group(1)) is not None


missing = 0
seen_mapped = set()
seen_later = set()
for module in PORTED:
    items = rust_items(module)
    found = 0
    later = 0
    for label, kind, ty, name in items:
        key = f"{module}::{label}"
        if key in LATER:
            seen_later.add(key)
            names = MAPPED.get(key) or counterpart(module, kind, ty, name) or []
            if names and all(defined(n) for n in names):
                missing += 1
                print(f"STALE    LATER lists {key}, whose Cyrius name is defined: remove the entry")
            else:
                later += 1
                print(f"LATER    {key}: {LATER[key]}")
            continue
        names = MAPPED.get(key)
        if names is not None:
            seen_mapped.add(key)
        else:
            names = counterpart(module, kind, ty, name)
        if names is None:
            missing += 1
            print(f"MISSING  {key}: no rule gives its Cyrius name and MAPPED has no entry")
            continue
        absent = [n for n in names if not (variant_defined(n) if kind in ("variant", "member") else defined(n))]
        if absent:
            missing += 1
            print(f"MISSING  {key}: {', '.join(absent)}")
        else:
            found += 1
    tail = f" ({later} due at a later part)" if later else ""
    print(f"{module:<20} {found} of {len(items)} Rust public items have their Cyrius names{tail}")
for key in sorted(set(LATER) - seen_later):
    missing += 1
    print(f"STALE    LATER names {key}, which is no public item of a PORTED module")
for key in sorted(set(MAPPED) - seen_mapped):
    module, label = key.split("::", 1)
    if module in SCHEDULED and label in {lab for lab, *_ in rust_items(module)}:
        continue  # mapped ahead of its milestone; checked once the module is PORTED
    missing += 1
    print(f"STALE    MAPPED names {key}, which is no public Rust item")
# Public scalar constants are generated for every module at once (src/constants.cyr), so they are checked everywhere.
consts = 0
for module in SCHEDULED:
    for label, kind, ty, name in rust_items(module):
        if kind == "const" and ty in SCALAR:
            consts += 1
            if not defined(const_name(module, name)):
                missing += 1
                print(f"MISSING  {module}::{label}: {const_name(module, name)}")
print(f"{'constants':<20} {consts} public scalar constants of the scheduled modules have their Cyrius names")
for module, ms in SCHEDULED.items():
    print(f"{module:<20} {len(rust_items(module))} Rust public items, scheduled for {ms}")
known = set(PORTED) | set(SCHEDULED) | set(WIRING)
for path in sorted((root / "rust-old/src").rglob("*.rs")):
    mod = str(path.relative_to(root / "rust-old/src"))[:-3]
    if mod not in known:
        missing += 1
        print(f"UNKNOWN  rust-old/src/{mod}.rs is not ported, scheduled or wiring")
for mod, why in WIRING.items():
    print(f"{mod:<20} wiring: {why}")
print(f"surface parity: {missing} missing")
sys.exit(1 if missing else 0)
