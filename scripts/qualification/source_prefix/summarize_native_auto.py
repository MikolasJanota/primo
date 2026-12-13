"""Join the native Auto export and independent kernel receipts to the approved cohort."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path


def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "exports", "ordinary", "csv"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    counts = Counter()
    with args.manifest.open() as manifest, args.csv.open("x") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=(
                "index",
                "path",
                "sha256",
                "require_kernel",
                "ordinary",
                "ordinary_seconds",
                "ordinary_peak_kib",
                "export",
                "export_rc",
                "export_seconds",
                "export_peak_kib",
                "proof_bytes",
                "proof_sha256",
                "carcara",
                "challenge_sha256",
                "kernel",
                "challenge_seconds",
                "elaborate_seconds",
                "kernel_seconds",
                "diagnostic",
                "elaborate_rc",
                "kernel_rc",
                "replay_diagnostic",
            ),
            lineterminator="\n",
        )
        writer.writeheader()
        for original in csv.DictReader(manifest):
            row = {
                key: original[key]
                for key in ("index", "path", "sha256", "require_kernel")
            }
            index = row["index"]
            directory = args.exports / index
            publication = read(directory / "result.json")
            ordinary = read(args.ordinary / index / "result.json")
            kernel = read(directory / "replay.json")
            if publication and publication["source_sha256"] != row["sha256"]:
                raise ValueError(f"{index}: checked export source hash mismatch")
            if ordinary and ordinary["sha256"] != row["sha256"]:
                raise ValueError(f"{index}: ordinary source hash mismatch")
            diag = publication.get("stderr") or publication.get("error", "")
            # Keep the producer's specific message, omitting per-run temp paths.
            diagnostics = [
                line
                for line in diag.splitlines()
                if line.startswith("error:")
                and line != "error: checked proof unavailable"
            ]
            row.update(
                ordinary=ordinary.get("answer", "missing"),
                ordinary_seconds=ordinary.get("export_seconds", ""),
                ordinary_peak_kib=ordinary.get("export_peak_kib", ""),
                elaborate_rc=kernel.get("elaborate", {}).get("rc", ""),
                kernel_rc=kernel.get("kernel", {}).get("rc", ""),
                replay_diagnostic=kernel.get("diagnostic", ""),
                export=(
                    "missing"
                    if not publication
                    else "checked"
                    if publication["passed"]
                    else "failed"
                ),
                export_rc=publication.get("rc", ""),
                carcara=publication.get("check", ""),
                kernel=kernel.get("status", ""),
                challenge_sha256=kernel.get("challenge_sha256", ""),
                diagnostic=" | ".join(diagnostics)
                or ("timeout" if publication.get("error") else ""),
            )
            for key in (
                "export_seconds",
                "export_peak_kib",
                "proof_bytes",
                "proof_sha256",
            ):
                row[key] = publication.get(key, "")
            for stage in ("challenge", "elaborate", "kernel"):
                row[stage + "_seconds"] = kernel.get(stage, {}).get("seconds", "")
            counts["inputs"] += 1
            counts["checked"] += (
                row["export"] == "checked" and row["carcara"] == "valid"
            )
            counts["missing_export"] += not publication
            counts["challenges"] += bool(row["challenge_sha256"])
            counts["kernel"] += row["kernel"] == "kernel-proven"
            counts["required_kernel_pass"] += (
                row["require_kernel"] == "1" and row["kernel"] == "kernel-proven"
            )
            writer.writerow(row)
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
