"""Replay a published proof archive against its original QF_LRA source files."""

import argparse
import csv
import shutil
import tarfile
import tempfile
from pathlib import Path

from compare_carcara import check
from easy_corpus import digest, save


def replay(corpus, carcara, archive, manifest, out):
    with manifest.open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["archive"] == archive.name]
    pending = {f"{int(r['index']):04}.alethe": r for r in rows}
    if not pending or len(pending) != len(rows):
        raise ValueError(f"missing or duplicate manifest indices for {archive.name}")
    checker = [carcara, "check", "--allow-int-real-subtyping", "--expand-let-bindings"]
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp, tarfile.open(archive, "r|xz") as tar:
        proof = Path(tmp) / "proof.alethe"
        for member in tar:
            row = pending.pop(member.name, None)
            if row is None or not member.isfile():
                raise ValueError(f"unexpected archive entry {member.name}")
            source = corpus / row["path"]
            with tar.extractfile(member) as content, proof.open("wb") as stream:
                shutil.copyfileobj(content, stream)
            if (
                digest(proof) != row["proof_sha256"]
                or digest(source) != row["source_sha256"]
            ):
                raise ValueError(f"proof or source digest mismatch for {member.name}")
            receipt = check(checker, proof, source, out, member.name)
            save(out / (member.name + ".json"), receipt)
            if receipt["status"] != "valid":
                raise ValueError(f"{member.name}: {receipt}")
    if pending:
        raise ValueError(f"missing proof files: {sorted(pending)}")
    print(f"{len(rows)} proofs valid from {archive.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("corpus", "carcara", "archive", "manifest", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    replay(args.corpus, args.carcara, args.archive, args.manifest, args.out)


if __name__ == "__main__":
    main()
