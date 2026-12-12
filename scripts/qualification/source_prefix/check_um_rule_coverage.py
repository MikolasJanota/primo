"""Verify the Alethe coverage matrix or identify unreviewed shapes in a new proof."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from contextlib import ExitStack
from pathlib import Path

from alethe_definitions import parse
from check_um_emitted_shapes import focused_cases, original
from inventory_um_alethe import inventory

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs/evidence/data"
MATRIX = DATA / "qflra-um-alethe-coverage-v33.csv.gz"
SHAPE = (
    "rule",
    "scope_depth",
    "premises",
    "discharges",
    "width",
    "written_duplicates",
    "literal_shapes",
    "arguments_or_signs",
    "duplicate_multiplicities",
    "mechanism",
)

SOURCE = "complete_source_clauses.py:"
PREPARED = "complete_prepared_alethe.py:"
NATIVE = "src/smt/alethe_lemma.cpp:write_alethe_real_lemma"
CONG = "conditional_comparisons.py:prove_branch"
SOURCES = {
    "define-fun": (
        "alethe_definitions.py:proof_definitions; " + SOURCE + "SourceClauses.intern",
        "typed nullary definition",
        "ite_disequality",
    ),
    "assume": (
        SOURCE + "SourceClauses.build; " + PREPARED + "justify; " + CONG,
        "assertion projection or local meet projection",
        "prepared_discharge",
    ),
    "anchor": (
        SOURCE + "SourceClauses.real_ite; " + PREPARED + "justify; " + CONG,
        "extend active frame",
        "prepared_discharge",
    ),
    "subproof": (
        SOURCE + "SourceClauses.real_ite; " + PREPARED + "justify; " + CONG,
        "meet_curry and OR reassociation",
        "prepared_discharge",
    ),
    "cong": (
        SOURCE + "SourceClauses.real_ite; " + CONG,
        "single-argument congruence and guarded transitivity",
        "real_ite_true",
    ),
    "ite_simplify": (
        SOURCE + "SourceClauses.real_ite",
        "ite_true or ite_false",
        "real_ite_true",
    ),
    "trans": (SOURCE + "SourceClauses.real_ite", "eq_transitivity", "real_ite_true"),
    "eq_transitive": (
        PREPARED + "connect_conditional_equalities",
        "eq_transitivity and Boolean transport",
        "eq_transitive",
    ),
    "refl": ("short original Alethe comparison", "eq_reflexive", "refl_real"),
    "weakening": (NATIVE, "prefix check and Boolean implication", "weakening"),
    "reordering": (
        NATIVE + "; " + SOURCE + "NumberedClauses.resolution_steps",
        "multiset check and Boolean implication",
        "reordering",
    ),
    "contraction": (
        SOURCE + "NumberedClauses.resolution_steps",
        "subsequence, distinctness and Boolean implication",
        "contraction",
    ),
    "resolution": (
        SOURCE
        + "NumberedClauses.resolution_steps; SourceClauses.add/build/real_ite; "
        + PREPARED
        + "justify",
        "signed LRAT of named premises",
        "constant_residual",
    ),
    "not_not": (
        SOURCE + "SourceClauses.add",
        "double-negation syntax and Boolean tautology",
        "not_not",
    ),
    "or": (
        SOURCE + "SourceClauses.real_equality",
        "original disjunction theorem and written operand list",
        "wide_or",
    ),
    "la_generic": (
        NATIVE + "; " + SOURCE + "SourceClauses.build/real_equality/order_bridges",
        "signed normalized Farkas combination",
        "la_generic",
    ),
    "la_disequality": (
        SOURCE + "SourceClauses.real_equality",
        "rat-eq-order and De Morgan",
        "ite_disequality",
    ),
}
for prefix, suffixes in [
    ("and", ("pos", "neg")),
    ("or", ("pos", "neg")),
    ("implies", ("pos", "neg1", "neg2")),
    ("equiv", ("pos1", "pos2", "neg1", "neg2")),
    ("ite", ("pos1", "pos2", "neg1", "neg2")),
    ("xor", ("pos1", "pos2", "neg1", "neg2")),
]:
    for suffix in suffixes:
        rule = f"{prefix}_{suffix}"
        derivation = {
            "and_pos": "and projection along indexed path",
            "or_neg": "or introduction along indexed path",
            "and_neg": "complement, De Morgan and reassociation",
            "or_pos": "complement and reassociation",
        }.get(rule, "typed gate conversion and cached Boolean schema")
        SOURCES[rule] = (SOURCE + "SourceClauses.build", derivation, rule)
for rule in ("true", "false"):
    SOURCES[rule] = (
        SOURCE + "SourceClauses.build/real_ite",
        "Boolean constant theorem",
        rule,
    )


def live_commands(text):
    """Follow named premises and the implicit last premise of each subproof."""
    by_id = {}
    previous = None
    anchors = set()
    for cmd in parse(text):
        if cmd[0] == "define-fun":
            continue
        if cmd[0] == "anchor":
            anchors.add(cmd[2])
            continue
        rule = cmd[0]
        dependencies = []
        if rule == "step":
            attrs = dict(zip(cmd[3::2], cmd[4::2], strict=True))
            rule = attrs[":rule"]
            dependencies += attrs.get(":premises", [])
            dependencies += attrs.get(":discharge", [])
            if rule == "subproof":
                dependencies.append(previous)
        by_id[cmd[1]] = (rule, dependencies)
        previous = cmd[1]
    if cmd[0] != "step" or cmd[2] != ["cl"]:
        raise ValueError("fixture lacks a final empty clause")
    todo = [previous]
    live = set()
    rules = set()
    while todo:
        label = todo.pop()
        if label in live:
            continue
        live.add(label)
        rule, refs = by_id[label]
        rules.add(rule)
        if label in anchors and rule == "subproof":
            rules.add("anchor")
        todo.extend(refs)
    # Each proof-local constant must occur in a reached step or a reached
    # definition body before it can witness the header branch.
    commands = parse(text)
    needed = set()
    for cmd in reversed(commands):
        if cmd[0] == "anchor" or (cmd[1] not in live and cmd[1] not in needed):
            continue
        if cmd[0] == "define-fun":
            rules.add("define-fun")
        pending = list(cmd[2:])
        while pending:
            t = pending.pop()
            if isinstance(t, list):
                pending.extend(t)
            else:
                needed.add(t)
    return rules, live | needed


def receipts():
    with (DATA / "qflra-um-alethe-focused-v34.csv").open() as f:
        rows = {r["case"]: r for r in csv.DictReader(f)}
    with (DATA / "qflra-um-alethe-focused-v33.csv").open() as f:
        if rows != {r["case"]: r for r in csv.DictReader(f)}:
            raise ValueError("frozen and current fixture receipts differ")
    cases = {c.name: c for c in focused_cases()}
    if cases.keys() != rows.keys():
        raise ValueError("focused fixtures and kernel receipts differ")
    rules = {}
    fixture_shapes = {}
    for name, case in cases.items():
        r = rows[name]
        if (
            r["carcara"] != "valid"
            or r["kernel"] != "challenge proven"
            or r["error"]
            or int(r["mutations"]) != len(case.mutations)
            or hashlib.sha256(case.proof.encode()).hexdigest() != r["proof_sha256"]
            or hashlib.sha256(original(case).encode()).hexdigest() != r["source_sha256"]
        ):
            raise ValueError(f"stale or failed fixture {name}")
        rules[name], labels = live_commands(case.proof)
        for shape, label in inventory(case.proof, original(case), details=True):
            if label in labels:
                fixture_shapes.setdefault(tuple(map(str, shape)), (name, label))
    return rules, fixture_shapes


def classify(row):
    rule = row["rule"]
    if rule not in SOURCES:
        raise ValueError(
            f"{rule}: register an emitter branch, derivation and kernel fixture"
        )
    branch, theorem, fixture = SOURCES[rule]
    mechanism = row["mechanism"]
    if rule == "ite_simplify":
        fixture = {
            "condition=true": "real_ite_true",
            "condition=false": "real_ite_false",
        }[mechanism]
    elif rule == "refl" and mechanism == "operand=Bool":
        fixture = "refl_bool"
    elif rule == "cong":
        op = mechanism.rpartition("/")[0]
        if op != "ite":
            key = {
                "+": "add",
                "-": "sub",
                "*": "mul",
                "/": "div",
                "<": "lt",
                "<=": "le",
                ">": "gt",
                ">=": "ge",
                "=": "eq",
            }[op]
            fixture = f"cong_{key}_1"
            if key == "add" and "," in mechanism:
                fixture = "cong_add_2"
    elif rule == "subproof":
        fixture = {
            "last=resolution": "prepared_discharge",
            "last=trans": "real_ite_false",
            "last=cong": "cong_le_1",
        }[mechanism]
    elif rule == "assume" and row["scope_depth"] == "0":
        fixture = "la_generic"
    elif rule == "resolution" and row["scope_depth"] != "0":
        fixture = "real_ite_true"
    elif rule == "and_neg" and row["width"] == "160":
        fixture = "and_neg_159"
    return branch, theorem, fixture


def publication_recipe(row):
    """Current emitter owners for shapes introduced by the selected proof."""
    owner, theorem, fixture = classify(row)
    if row["rule"] == "resolution":
        owner = owner.replace(
            "NumberedClauses.resolution_steps", "NumberedClauses.write_resolution"
        )
    return owner, theorem, fixture


def publication_shapes(frozen, existing, rules):
    with (DATA / "qflra-um-alethe-publication-v34.csv").open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != len(frozen) or {r["index"] for r in rows} != frozen.keys():
        raise ValueError("incomplete publication cohort")
    for row in rows:
        path, source, old_proof, challenge = frozen[row["index"]]
        if (
            (path, source, old_proof, challenge)
            != tuple(
                row[k]
                for k in (
                    "path",
                    "source_sha256",
                    "baseline_sha256",
                    "challenge_sha256",
                )
            )
            or row["kernel"] != "challenge proven"
            or row["carcara"] != "valid"
        ):
            raise ValueError(f"unverified publication at {row['index']}")
    historical = read_publication_shapes(
        DATA / "qflra-um-alethe-new-shapes-v34.csv.gz", frozen, existing, rules
    )
    if len(historical) != 6493:
        raise ValueError("incomplete v34 publication shape supplement")

    with (DATA / "qflra-um-alethe-core-publications.csv").open() as stream:
        receipts = list(csv.DictReader(stream))
    core = {r["index"]: r for r in receipts if r["cohort"] == "frozen"}
    if (
        len({(r["cohort"], r["index"]) for r in receipts}) != 458
        or len(receipts) != 458
    ):
        raise ValueError("incomplete native conflict audit")
    for receipt in receipts:
        selected = int(receipt["reconstruction.selected"])
        if (
            selected + int(receipt["reduction.core-removed"])
            != int(receipt["theory.conflicts-collected"])
            or selected != int(receipt["reconstruction.attempted"])
            or selected != int(receipt["reconstruction.lemmas"])
            or (
                receipt["carcara"] == "valid"
                and not 0 <= int(receipt["published_native_groups"]) <= selected
            )
        ):
            raise ValueError(f"inconsistent witness accounting for {receipt['path']}")
    if core.keys() != frozen.keys():
        raise ValueError("incomplete frozen core cohort")
    for i, row in core.items():
        path, source, _, challenge = frozen[i]
        if (
            (row["path"], row["source_sha256"], row["challenge_sha256"])
            != (path, source, challenge)
            or row["kernel"] not in ("kernel-proven", "identical-kernel-proven")
            or row["carcara"] != "valid"
            or len(row["proof_sha256"]) != 64
            or row["final_sha256"] != row["proof_sha256"]
            or row["final_kernel"] != row["kernel"]
        ):
            raise ValueError(f"unverified core publication at {i}")
    current = read_publication_shapes(
        DATA / "qflra-um-alethe-new-shapes-core.csv.gz",
        core,
        existing | historical,
        rules,
    )
    if len(current) != 33828:
        raise ValueError("incomplete core publication shape supplement")
    return historical | current


def read_publication_shapes(path, frozen, existing, rules):
    extra = set()
    with gzip.open(path, "rt") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[k] for k in SHAPE)
            expected = publication_recipe(row)
            if (
                key in existing
                or key in extra
                or row["first_index"] not in frozen
                or tuple(row[k] for k in ("emitter", "derivation", "focused_fixture"))
                != expected
                or row["rule"] not in rules[expected[-1]]
            ):
                raise ValueError(f"unverified publication shape at {row['first_id']}")
            extra.add(key)
    return extra


def verify_frozen():
    paths = [
        DATA / name
        for name in ("qflra-um-alethe-replay-v30.csv", "qflra-um-alethe-replay-v33.csv")
    ]
    cohorts = []
    for path in paths:
        with path.open() as f:
            rows = list(csv.DictReader(f))
        if len(rows) != 395 or len({r["index"] for r in rows}) != 395:
            raise ValueError(f"invalid frozen cohort: {path}")
        cohorts.append(
            {
                r["index"]: tuple(
                    r[k]
                    for k in (
                        "path",
                        "source_sha256",
                        "alethe_sha256",
                        "challenge_sha256",
                    )
                )
                for r in rows
            }
        )
    if cohorts[0] != cohorts[1] or any(
        r["result"] != "kernel-proven" or r["kernel_exit"] != "0" for r in rows
    ):
        raise ValueError("frozen hashes or standalone kernel verdicts differ")
    return cohorts[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--observations", type=Path, help="CSV from inventory_um_alethe.py --details"
    )
    p.add_argument(
        "--write", type=Path, help="create a reviewed matrix at a fresh path"
    )
    p.add_argument("--proof", type=Path)
    p.add_argument("--source", type=Path)
    args = p.parse_args()
    if bool(args.proof) != bool(args.source) or (args.write and not args.observations):
        p.error("pair --proof with --source and --write with --observations")
    for path, digest in json.loads(
        (DATA / "qflra-um-alethe-emitters-native-source.json").read_text()
    ).items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise ValueError(
                f"{path}: review changed emitter branches and register their kernel-checked fixtures"
            )
    frozen = verify_frozen()
    rules, fixture_shapes = receipts()
    # Refl is a supported short comparison absent from the 395 default files.
    for name in ("refl_real", "refl_bool"):
        if "refl" not in rules[name]:
            raise ValueError(f"{name}: refl must reach the final empty clause")
    seen = set()
    total = 0
    columns = ["emitter", "derivation", "focused_fixture"]
    observed_rules = set()
    with ExitStack() as stack:
        stream = (
            stack.enter_context(args.observations.open())
            if args.observations
            else stack.enter_context(gzip.open(MATRIX, "rt"))
        )
        reader = csv.DictReader(stream)
        writer = None
        if args.write:
            raw = stack.enter_context(args.write.open("xb"))
            compressed = stack.enter_context(
                gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0)
            )
            output = stack.enter_context(io.TextIOWrapper(compressed))
            writer = csv.DictWriter(
                output, fieldnames=[*reader.fieldnames, *columns], lineterminator="\n"
            )
            writer.writeheader()
        for r in reader:
            info = classify(r)
            if r["rule"] not in rules[info[-1]] or r["first_index"] not in frozen:
                raise ValueError(
                    f"{r['rule']}: missing live fixture or frozen representative"
                )
            if not args.observations and tuple(r[k] for k in columns) != info:
                raise ValueError(f"{r['rule']}: matrix and rule contract differ")
            key = tuple(r[k] for k in SHAPE)
            if key in seen:
                raise ValueError("duplicate shape")
            seen.add(key)
            observed_rules.add(r["rule"])
            total += int(r["occurrences"])
            if writer:
                writer.writerow(r | dict(zip(columns, info, strict=True)))
    if args.observations and not args.write:
        with gzip.open(MATRIX, "rt") as archived:
            if seen != {
                tuple(row[k] for k in SHAPE) for row in csv.DictReader(archived)
            }:
                raise ValueError("new inventory differs from the reviewed matrix")
    supplement = DATA / "qflra-um-alethe-focused-shapes-v33.csv"
    extra = []
    for key in sorted(fixture_shapes.keys() - seen):
        fixture, label = fixture_shapes[key]
        emitter, theorem, _ = classify(dict(zip(SHAPE, key, strict=True)))
        extra.append([*key, emitter, theorem, fixture, label])
    headings = [*SHAPE, *columns, "step"]
    if args.write:
        with args.write.with_name(supplement.name).open("x") as f:
            csv.writer(f, lineterminator="\n").writerows([headings, *extra])
    else:
        with supplement.open() as f:
            if list(csv.reader(f)) != [headings, *extra]:
                raise ValueError("focused-only shapes and fixture receipts differ")
    if observed_rules != SOURCES.keys() - {"refl"} or total != 8230160:
        raise ValueError("incomplete frozen inventory")
    current = publication_shapes(frozen, seen | fixture_shapes.keys(), rules)
    if args.proof:
        for shape, label in inventory(
            args.proof.read_text(), args.source.read_text(), details=True
        ):
            if (
                tuple(map(str, shape)) not in seen
                and tuple(map(str, shape)) not in current
                and tuple(map(str, shape)) not in fixture_shapes
            ):
                p.exit(
                    1,
                    f"{label}: unreviewed shape {shape}; register the emitter branch and a kernel-checked fixture\n",
                )
    print(
        f"{len(seen)} frozen shapes, {len(extra)} focused-only shapes, {total} commands, {len(rules)} focused fixtures, {len(frozen)} kernel verdicts, {len(current)} additional publication shapes"
    )


if __name__ == "__main__":
    main()
