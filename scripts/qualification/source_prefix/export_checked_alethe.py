"""Publish a single-query QF_LRA refutation only after checking the original input."""

import os
import shutil
import sys
import tempfile
from pathlib import Path

from compare_carcara import check, run
from complete_prepared_alethe import complete, solve
from complete_source_clauses import SourceClauses, Unsupported
from source_order_clauses import parse, serialize


def source_proof(source, prefix, cadical, work):
    (document,) = parse(prefix)
    bindings = document[1]
    if bindings[0] != "bindings":
        raise Unsupported("missing source bindings")
    definitions = "\n".join(
        serialize(term)
        for term in bindings[1:]
        if isinstance(term, list) and term[:1] == [":define-real"]
    )
    problem = SourceClauses(
        source,
        definitions,
        publication=True,
        normalize_negations=True,
        normalize_ite_discharge=True,
    )
    # The prefix embeds each surviving lemma with its Alethe steps.
    theory = next(
        (
            section[1:]
            for section in document
            if isinstance(section, list) and section[:1] == ["theory"]
        ),
        [],
    )
    groups = (
        (None, step)
        for lemma in theory
        for step in lemma[2:]
        if step[:1] == ["step"] and step[3:5] == [":rule", "la_generic"]
    )
    problem.build("", native_groups=groups)
    trace = solve(problem, cadical, work, "source")
    proof, _, _ = problem.complete(trace, explicit_contraction=True)
    return proof


def export(primo, output, input_file):
    if os.path.lexists(output):
        raise ValueError(f"output already exists: {output}")
    # Local SAT obligations can generate thousands of intermediate CNFs. Only
    # the checked candidate needs to share a filesystem with its destination.
    with (
        tempfile.TemporaryDirectory() as tmp,
        tempfile.TemporaryDirectory(dir=output.parent) as publication,
    ):
        work = Path(tmp)
        original = work / "original.smt2"
        if input_file is None:
            with original.open("wb") as stream:
                shutil.copyfileobj(sys.stdin.buffer, stream)
        else:
            shutil.copyfile(input_file, original)
        source = original.read_text()
        forms = parse(source)
        queries = [i for i, form in enumerate(forms) if form == ["check-sat"]]
        allowed = {
            "set-logic",
            "set-info",
            "set-option",
            "declare-fun",
            "declare-const",
            "define-fun",
            "assert",
        }
        if (
            len(queries) != 1
            or ["set-logic", "QF_LRA"] not in forms
            or any(form[0] not in allowed for form in forms[: queries[0]])
            or forms[queries[0] + 1 :] not in ([], [["exit"]])
        ):
            raise Unsupported(
                "expected a single QF_LRA check-sat after the original assertions"
            )
        prefix = work / "prefix"
        result = run(
            [
                primo,
                "--quiet",
                "--preprocessing-mode=off",
                "--export-cnf-reduction=core",
                "--export-source-prefix",
                prefix,
                original,
            ],
            work,
            "prefix-export",
            90,
        )
        answer = (work / "prefix-export.out").read_text().strip()
        if result.get("rc") == 0 and answer == "sat":
            return "sat"
        if result.get("rc") != 0 or answer != "unsat":
            detail = (work / "prefix-export.err").read_text().strip()
            raise Unsupported(
                f"--export-source-prefix failed ({answer or result}): {detail}"
            )

        cadical, carcara = (
            os.environ.get(name.upper(), name) for name in ("cadical", "carcara")
        )
        prefix_text = prefix.read_text()
        candidate = Path(publication) / "candidate"
        checker = [
            carcara,
            "check",
            "--allow-int-real-subtyping",
            "--expand-let-bindings",
        ]
        # Early contradictions can close directly on the source, without a prepared CNF.
        try:
            proof = source_proof(source, prefix_text, cadical, work)
        except Unsupported:
            proof = None
        if proof is not None:
            candidate.write_text(proof)
            if (
                check(checker, candidate, original, work, "source-check")["status"]
                == "valid"
            ):
                os.link(candidate, output)
                return "unsat"

        proof, _ = complete(
            source,
            None,
            prefix_text,
            None,
            cadical,
            work,
            publication=True,
        )
        candidate.write_text(proof)
        verdict = check(checker, candidate, original, work, "prepared-check")
        if verdict["status"] != "valid":
            raise ValueError(
                f"Carcara did not validate the prepared proof: {verdict['status']}"
            )
        # Atomic publication, including when another invocation requests the same destination.
        os.link(candidate, output)
        return "unsat"


if __name__ == "__main__":
    try:
        print(
            export(
                sys.argv[1],
                Path(sys.argv[2]),
                sys.argv[3] if len(sys.argv) > 3 else None,
            )
        )
    except (OSError, ValueError, RecursionError) as err:
        sys.exit(f"error: Alethe export: {err}")
