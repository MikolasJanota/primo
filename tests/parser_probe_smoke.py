"""Check probe work boundaries and optional counters; run only inside SLURM."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def invoke(probe, mode, transport, version, policy, path, backend=None):
    result = subprocess.run(
        [probe, mode, transport, version, policy, str(path)]
        + ([backend] if backend else []),
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    return result.stdout if mode == "events" else json.loads(result.stdout)


def main():
    probe = sys.argv[1]
    version = subprocess.run(
        [probe, "--version"], capture_output=True, text=True, timeout=5, check=True
    ).stdout
    if "metrics: 1" in version:
        checked = subprocess.run(
            [probe, "--allocation-check"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        assert checked.returncode == 0, checked.stderr
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "script.smt2"
        for version in ("2.0", "2.5", "2.6", "2.7"):
            for policy in ("compat", "strict"):
                model = "(get-model)" if version != "2.0" else ""
                script = f"(set-info :smt-lib-version {version})"
                script += (
                    "(set-logic QF_UF)(declare-fun p () Bool)(define-fun q () Bool p)"
                )
                script += "(assert (let ((p false) (y q)) (or p y)))"
                script += "(push 1)(assert (not p))(check-sat)" + model
                script += "(pop 1)"
                if version != "2.0":
                    script += "(reset)(set-logic QF_UF)"
                script += "(assert false)(check-sat)(exit)garbage("
                path.write_text(script)
                for mode in ("commands", "typed"):
                    results = {}
                    for backend in ("tree", "events"):
                        rows = [
                            invoke(probe, mode, t, version, policy, path, backend)
                            for t in ("preload", "stream")
                        ]
                        results[backend] = rows
                        for row in rows:
                            assert (
                                row["status"] == "ok"
                                and row["parser_backend"] == backend
                            )
                            assert row["units"] == (12 if version == "2.0" else 15), row
                            assert row["skipped_queries"] == (
                                2 if version == "2.0" else 3
                            ), row
                            if row["metrics_enabled"]:
                                assert (
                                    row["syntax_nodes"] > 0 and row["max_nesting"] >= 4
                                ), row
                                assert row["new_calls"] > 0 and row["tokens"] > 0, row
                                if mode == "typed" and backend == "events":
                                    assert (
                                        row["handler_atoms"] > 0
                                        and row["direct_applications"] > 0
                                    )
                                    assert (
                                        row["parallel_let_scopes"] > 0
                                        and row["prepared_root_commits"] > 0
                                    )
                                else:
                                    assert (
                                        row["handler_atoms"]
                                        == row["direct_applications"]
                                        == 0
                                    )
                            else:
                                assert (
                                    row["tokens"]
                                    == row["new_calls"]
                                    == row["syntax_nodes"]
                                    == 0
                                )
                                assert row["prepared_root_commits"] == 0
                        assert rows[0]["checksum"] == rows[1]["checksum"]
                    assert (
                        results["tree"][0]["checksum"]
                        == results["events"][0]["checksum"]
                    )
                quoted = '"a\\"b\\\\c"' if version == "2.0" else '"a""b\\c"'
                path.write_text("(|a b| 0 0.5 #b01 #x0a :56 " + quoted + ")")
                event_rows = [
                    invoke(probe, "events", t, version, policy, path)
                    for t in ("preload", "stream")
                ]
                assert event_rows[0] == event_rows[1]
                events = event_rows[0].splitlines()
                assert len(events) == 9 and events[1] == "symbol 612062", events
                for transport in ("preload", "stream"):
                    row = invoke(probe, "lexer", transport, version, policy, path)
                    assert row["units"] == 9, row
        # Lexer mode deliberately scans to EOF rather than interpreting exit.
        path.write_text("(exit)tail")
        assert invoke(probe, "lexer", "preload", "auto", "compat", path)["units"] == 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
