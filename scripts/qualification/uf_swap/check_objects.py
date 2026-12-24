"""Replay archived object proofs with uM and require rejection of changed proofs."""

import hashlib
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path


def run(*cmd, fail=False):
    p = subprocess.run(cmd, text=True, capture_output=True, timeout=90, check=False)
    log = p.stdout + p.stderr
    if p.returncode != int(fail) or "Sanitizer" in log or "runtime error:" in log:
        raise RuntimeError((cmd, p.returncode, log))
    return log


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    job = os.environ["SLURM_JOB_ID"]
    um = Path(os.environ["UM"]).resolve()
    ax = Path(os.environ["AX"]).resolve()
    checker = um / "check-solution"
    driver = um / "smt/translate-typed-uf"
    carcara = os.environ["CARCARA"]
    out = Path(sys.argv[1]).resolve()
    out.mkdir()
    archive = Path("docs/evidence/data/uf-adjacent-proofs.tar.gz")
    with tarfile.open(archive) as tar:
        for item in tar:
            if not item.isfile() or Path(item.name).name != item.name:
                raise ValueError(item.name)
            (out / item.name).write_bytes(tar.extractfile(item).read())

    def challenge(src):
        ch = src.with_suffix(".umd")
        if not ch.exists():
            run(um / "smt/build-typed-challenge", ax, src, ch, "--typed-source")
        return ch

    rows = json.loads((out / "results.json").read_text())
    if len(rows) != 10:
        raise ValueError("expected ten archived candidates")
    for row in rows:
        name = row["case"]
        src = out / row["source"]
        proof, cert = (out / (name + ext) for ext in (".alethe", ".ump"))
        if digest(src) != row["source_sha256"] or digest(proof) != row["alethe_sha256"]:
            raise ValueError(name)
        if run(carcara, "check", "--strict-parsing", proof, src).strip() != "valid":
            raise ValueError(name)
        ch = challenge(src)
        stats = run(driver, "--bool-lemmas", src, proof, ch, cert)
        if f"applications={row['applications']}" not in stats.split():
            raise ValueError(stats)
        if "challenge proven" not in run(checker, ch, cert):
            raise ValueError(name)
        row.update(
            certificate_bytes=cert.stat().st_size,
            certificate_sha256=digest(cert),
            challenge_sha256=digest(ch),
            kernel="challenge proven",
            replay=stats.splitlines(),
        )
        del row["um_rejection"]
        print(name, row["certificate_bytes"])

    src = out / "predicate.smt2"
    proof = out / "predicate-exchange.alethe"
    original = proof.read_text()
    changes = {
        "permutation": (
            ":args ( primo!exchange.1 primo!exchange.0)",
            ":args ( primo!exchange.0 primo!exchange.1)",
        ),
        "guard": ("exchange.12 exchange.5 exchange.6", "exchange.12 exchange.6"),
        "witness": (
            "(p x) (p primo!value1))) :rule cong",
            "(p x) (p primo!value2))) :rule cong",
        ),
        "escape": ("exchange.17 exchange.22)", "exchange.19 exchange.22)"),
        "pivot": (
            "restricted.c2.open restricted.c6)",
            "restricted.c2.open restricted.c5)",
        ),
        "sort": ("(primo!value1 U)", "(primo!value1 Bool)"),
        "discharge": (":discharge ( exchange.18)", ":discharge ( exchange.16)"),
    }
    rejected = {}
    bad = out / "bad.ump"
    for label, (before, after) in changes.items():
        if before not in original:
            raise ValueError(label)
        mutated = out / (label + ".alethe")
        mutated.write_text(original.replace(before, after, 1))
        rejected[label] = run(
            driver, "--bool-lemmas", src, mutated, challenge(src), bad, fail=True
        )
        if bad.exists():
            raise ValueError("invalid certificate published")
    changed = out / "changed.smt2"
    changed.write_text(src.read_text().replace("(not (p x))", "(p x)"))
    other = challenge(changed)
    rejected["challenge"] = run(
        driver, "--bool-lemmas", src, proof, other, bad, fail=True
    )
    rejected["kernel"] = run(checker, other, proof.with_suffix(".ump"), fail=True)
    if bad.exists():
        raise ValueError("published against changed challenge")
    report = {"job": job, "cases": rows, "rejected": rejected}
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Accepted", len(rows), "rejected", len(rejected))


if __name__ == "__main__":
    main()
