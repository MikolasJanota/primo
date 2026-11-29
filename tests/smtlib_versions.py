"""CLI conformance boundaries for each pinned language and policy."""

import selectors
import subprocess
import sys
import tempfile
from pathlib import Path


def invoke(solver, args, text):
    return subprocess.run(
        [*solver, "--quiet", *args],
        input=text,
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def main():
    solver = [sys.argv[1], *sys.argv[2:]]
    for version in ("2.0", "2.5", "2.6", "2.7"):
        success = "success\n" if version in ("2.0", "2.5") else ""
        for strict in (False, True):
            options = ["--smtlib-version=" + version] + (
                ["--smtlib-strict"] if strict else []
            )
            script = (
                f"(set-info :smt-lib-version {version})"
                "(set-logic QF_UF)(declare-fun p () Bool)(assert p)(check-sat)(exit)garbage("
            )
            result = invoke(solver, options, script)
            assert result.returncode == 0, result.stderr
            assert result.stdout == success * 4 + "sat\n" + success, result.stdout
            parallel_let = (
                "(set-logic QF_LIA)"
                "(assert (distinct (let ((x 10)) (let ((x 1) (y x)) (+ x y))) 11))"
                "(check-sat)"
            )
            result = invoke(solver, options, parallel_let)
            assert result.returncode == 0, result.stderr
            assert result.stdout == success * 2 + "unsat\n", result.stdout
            result = invoke(solver, options, "(set-logic QF_UF)(assert |line\nname|)")
            assert result.returncode == 2 and "(error " in result.stdout
            if version == "2.0":
                assert result.stdout.count("\n") == 2, result.stdout
                assert "\\\\x0a" in result.stdout, result.stdout
            else:
                model_script = (
                    "(set-option :print-success false)"
                    "(set-option :produce-models true)(set-logic QF_UF)"
                    "(declare-fun p () Bool)(assert p)(check-sat)(get-model)"
                )
                result = invoke(solver, options, model_script)
                assert result.returncode == 0, result.stderr
                prefix = "sat\n(\n" if strict else "sat\n(model\n"
                assert result.stdout.startswith(prefix), result.stdout
            result = invoke(solver, options, "(declare-fun |@bad| () Bool)")
            assert result.returncode == 2  # strict lexical policy or missing set-logic
            conflict = "2.6" if version != "2.6" else "2.7"
            result = invoke(solver, options, f"(set-info :smt-lib-version {conflict})")
            assert result.returncode == 2 and "(error " in result.stdout
            if version != "2.0":
                result = invoke(
                    solver, options, "(set-option :print-success false)(reset)"
                )
                assert result.returncode == 0 and result.stdout == success
    for version in ("auto", "2.7"):
        result = invoke(
            solver, ["--smtlib-version=" + version], "(set-logic QF_UF)(check-sat)"
        )
        assert result.returncode == 0 and result.stdout == "sat\n"
    result = invoke(solver, ["--smtlib-version=2.60"], "")
    assert result.returncode != 0
    with tempfile.TemporaryDirectory() as directory:
        old = Path(directory) / "old.smt2"
        fresh = Path(directory) / "fresh.smt2"
        old.write_text("(set-info :smt-lib-version 2.0)(set-logic QF_UF)(check-sat)")
        fresh.write_text("(set-logic QF_UF)(check-sat)")
        result = invoke(solver, [str(old), str(fresh)], "")
        assert result.returncode == 0
        assert result.stdout == "success\nsuccess\nsat\nsat\n", result.stdout
    # A legacy declaration must be acknowledged without waiting for a second
    # command, a newline or EOF. This uses an actual pipe, not a seekable file.
    with subprocess.Popen(
        [*solver, "--quiet"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        try:
            process.stdin.write(b"(set-info :smt-lib-version 2.0)")
            process.stdin.flush()
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                assert selector.select(5), "blocked after version declaration"
            assert process.stdout.readline() == b"success\n"
            process.stdin.write(b'(set-info :source "a\\"b\\\\c")(exit)garbage')
            process.stdin.flush()
            output, error = process.communicate(timeout=5)
            assert process.returncode == 0, error
            assert output == b"success\nsuccess\n", output
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
