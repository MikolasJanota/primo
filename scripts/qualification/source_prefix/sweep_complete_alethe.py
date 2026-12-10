"""Run a bounded whole-cohort experiment against the original frozen QF_LRA statements."""

import argparse
import csv
import os
import sys
from pathlib import Path

from compare_carcara import check, cvc5_proof, run
from complete_source_clauses import SourceClauses, Unsupported
from easy_corpus import digest, run_stage, save
from source_order_clauses import parse, serialize

ROOT = Path(__file__).resolve().parents[3]
LEDGER = ROOT / "docs/evidence/data/qflra-frozen-unsat-proofs.csv"


def detail(d, label):
    path = d / (label + ".err")
    with path.open(errors="replace") as stream:
        return stream.readline().strip()[:300]


def attempt(row, args, d, src, checker, receipt):
    raw = definitions = ""
    if row["sidecar_file"]:
        original = args.archive / row["producer_artifact"]
        side = original / row["sidecar_file"]
        if digest(side) != row["sidecar_sha256"]:
            raise ValueError("sidecar checksum mismatch")
        raw, definitions = side.read_text(), (original / "defs").read_text()
        receipt["sidecar"] = "archived"
    else:
        prepared = d / "prepared"
        cmd = [args.primo, "--quiet", "--preprocessing-mode=off"]
        gen = run([*cmd, "--export-alethe-fragment", prepared, src], d, "export", 20)
        if gen.get("rc") == 0 and (d / "export.out").read_text().strip() == "unsat":
            raw = (d / "prepared.alethe").read_text()
            receipt["sidecar"] = "fresh"
            if "$primo_ite_" in raw:
                prefix = d / "prefix"
                meta = run(
                    [*cmd, "--export-source-prefix", prefix, src], d, "prefix", 20
                )
                if meta.get("rc") != 0:
                    raise Unsupported("source-prefix export failed")
                definitions = "\n".join(
                    line.strip()
                    for line in prefix.read_text().splitlines()
                    if line.lstrip().startswith("(:define-real ")
                )
        else:
            receipt["sidecar"] = "unavailable"
    if receipt["sidecar"] == "archived":
        receipt["sidecar_sha256"] = row["sidecar_sha256"]
    elif receipt["sidecar"] == "fresh":
        receipt["sidecar_sha256"] = digest(d / "prepared.alethe")
    p = SourceClauses(src.read_text(), definitions)
    p.build(raw)
    receipt["available_native"] = len(p.native)
    if args.without_native:
        p.omit_native()
    cnf, trace = d / "clauses.cnf", d / "trace.lrat"
    cnf.write_text(p.dimacs())
    receipt.update(
        terms=len(p.nodes) - 1,
        clauses=len(p.clauses) - 1,
    )
    sat = run(
        [args.cadical, "-q", "-n", "--lrat", "--no-binary", "--no-factor", cnf, trace],
        d,
        "cadical",
        20,
    )
    ablation = sat
    if p.native:
        reduced = d / "no-native.cnf"
        reduced.write_text(p.dimacs(p.native))
        ablation = run([args.cadical, "-q", "-n", reduced], d, "no-native", 20)
    receipt["no_native"] = {10: "sat", 20: "unsat"}.get(
        ablation.get("rc"), ablation.get("status", "error")
    )
    if sat.get("rc") == 10:
        return "open abstraction"
    if sat.get("rc") != 20:
        return "SAT timeout" if sat.get("status") == "timeout" else "SAT error"
    text, used, assumptions = p.complete(trace.read_text(), args.explicit_contraction)
    proof = d / "complete.alethe"
    proof.write_text(text)
    receipt.update(
        used_native=len(used),
        used_assertions=assumptions,
        proof_sha256=digest(proof),
        proof_bytes=proof.stat().st_size,
    )
    # Carcara can validate the resolution premises by reverse unit propagation.
    options = [*checker, "--rup-resolution"]
    verdict = check(options, proof, src, d, "check")["status"]
    receipt["rup_check"] = verdict
    if verdict != "valid":
        receipt["diagnostic"] = detail(d, "check")
        return "checker " + verdict
    receipt["ite_branch_subproofs"] = text.count(":rule ite_simplify)")
    receipt["default_resolution"] = check(checker, proof, src, d, "default-check")[
        "status"
    ]
    if receipt["default_resolution"] != "valid":
        receipt["default_diagnostic"] = detail(d, "default-check")
    if used:
        raw = p.lines[used[0]].splitlines()[0]
        (step,) = parse(raw)
        if not step[6] or text.count(raw + "\n") != 1:
            raise ValueError("ambiguous arithmetic control")
        step[6] = ["0.0"] * len(step[6])
        damaged = d / "zero-weights.alethe"
        damaged.write_text(text.replace(raw + "\n", serialize(step) + "\n", 1))
        receipt["native_control_step"] = step[1]
        receipt["weight_control"] = check(options, damaged, src, d, "zero-weights")[
            "status"
        ]
        receipt["weight_diagnostic"] = detail(d, "zero-weights")
    control = d / "no-assertions.smt2"
    control.write_text(
        "\n".join(
            serialize(form)
            for form in p.forms
            if form[0] != "assert" and form[:2] != ["set-info", ":status"]
        )
        + "\n"
    )
    receipt["control"] = check(options, proof, control, d, "control")["status"]
    receipt["control_diagnostic"] = detail(d, "control")
    if (
        receipt["control"] != "invalid"
        or "original problem premises" not in receipt["control_diagnostic"]
    ):
        return "control failed"
    return "valid"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("corpus", "archive", "primo", "cadical", "carcara", "cvc5", "out"):
        parser.add_argument(key, type=lambda s: Path(s).resolve())
    parser.add_argument("--index", type=int)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reference", action="store_true")
    mode.add_argument("--without-native", action="store_true")
    parser.add_argument("--explicit-contraction", action="store_true")
    args = parser.parse_args()
    with LEDGER.open() as stream:
        rows = list(csv.DictReader(stream))
    if args.index is None:
        shard = int(os.environ.get("SLURM_ARRAY_TASK_ID", "0"))
        shards = int(os.environ.get("PRIMO_SHARDS", "1"))
        if not 0 <= shard < shards:
            parser.error("invalid shard selection")
        args.out.mkdir(parents=True, exist_ok=True)
        for j, r in enumerate(rows):
            if j % shards != shard:
                continue
            cmd = [
                sys.executable,
                str(Path(__file__).resolve()),
                args.corpus,
                args.archive,
                args.primo,
                args.cadical,
                args.carcara,
                args.cvc5,
                args.out,
                "--index",
                r["index"],
            ]
            if args.explicit_contraction:
                cmd.append("--explicit-contraction")
            if args.reference:
                cmd.append("--reference")
            if args.without_native:
                cmd.append("--without-native")
            d = args.out / r["index"].zfill(4)
            if d.exists():
                raise FileExistsError(f"refusing to overwrite existing experiment {d}")
            status = run_stage(args.out, "worker-" + d.name, cmd, 240)
            if status["status"] != "ok":
                d.mkdir(parents=True, exist_ok=True)
                save(
                    d / "result.json",
                    {
                        "index": r["index"],
                        "source_sha256": r["sha256"],
                        "outcome": "worker " + status["status"],
                        "worker": status,
                    },
                )
        return
    row = next(r for r in rows if int(r["index"]) == args.index)
    src = args.corpus / row["path"]
    d = args.out / row["index"].zfill(4)
    d.mkdir(parents=True)
    if digest(src) != row["sha256"]:
        raise ValueError("original checksum mismatch")
    checker = [
        args.carcara,
        "check",
        "--allow-int-real-subtyping",
        "--expand-let-bindings",
    ]
    receipt = {"index": row["index"], "source_sha256": row["sha256"]}
    if args.reference:
        receipt.update(cvc5_proof(args.cvc5, checker, src, d, "reference"))
        proof = d / "reference.alethe"
        if proof.exists():
            if receipt["status"] != "valid":
                receipt["diagnostic"] = detail(d, "reference-check")
            receipt["rup_check"] = check(
                [*checker, "--rup-resolution"], proof, src, d, "reference-rup"
            )["status"]
            if receipt["rup_check"] != "valid":
                receipt["rup_diagnostic"] = detail(d, "reference-rup")
    else:
        try:
            receipt["outcome"] = attempt(row, args, d, src, checker, receipt)
        except (Unsupported, RecursionError) as err:
            receipt.update(outcome="unsupported", diagnostic=str(err)[:300])
    save(d / "result.json", receipt)


if __name__ == "__main__":
    main()
