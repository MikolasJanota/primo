#!/usr/bin/env bash
#SBATCH --job-name=qflra-preprocessing-control
#SBATCH --array=0-19%12
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=00:26:00
#SBATCH --output=logs/%x-%A-%a.log
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
ulimit -v 4194304
ulimit -f 262144
out=$PWD/results/preprocessing-control-$SLURM_ARRAY_JOB_ID/$SLURM_ARRAY_TASK_ID
mkdir -p "$out"
# Keep the original stage timing and verify against the exact same challenge.
cat > "$out/solver" <<'SH'
#!/usr/bin/env bash
exec "${PRIMO_WORKDIR:?}/build-slurm-rel/primo" --preprocessing-mode=off "$@"
SH
chmod +x "$out/solver"
export PYTHONPATH=$PWD/scripts/qualification/source_prefix
python3 - "$out" <<'PY'
import os
import pathlib
import sys
import tempfile

from easy_corpus import digest, read, replay, save

out = pathlib.Path(sys.argv[1])
cohort = read(pathlib.Path(os.environ["PRIMO_COHORT"]))
frozen = pathlib.Path(os.environ["PRIMO_FROZEN_RESULTS"])
root = pathlib.Path(os.environ["PRIMO_CORPUS"])
tools = dict(
    um=pathlib.Path(os.environ["PRIMO_PREFIX_UM"]),
    base=pathlib.Path(os.environ["PRIMO_PREFIX_AXIOMS"]),
    primo=out / "solver",
    cadical=pathlib.Path(os.environ["PRIMO_SAT_SOLVER"]),
)
for i in range(int(os.environ["SLURM_ARRAY_TASK_ID"]), len(cohort), 20):
    baseline = read(frozen / f"{i:04}.json")
    if baseline["result"] == "verified":
        continue
    row = {k: baseline[k] for k in ("path", "index", "sha256")}
    row["frozen_result"] = baseline["result"]
    src = root / row["path"]
    if cohort[i]["path"] != row["path"] or row["sha256"] != digest(src):
        raise ValueError(f"source mismatch for {i}")
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        d = pathlib.Path(scratch)
        row["result"] = replay(src, d, row, tools)
        if (d / "kernel.log").exists():
            row["kernel_message"] = (d / "kernel.log").read_text().strip()
        if (d / "prove.log").exists() and row["result"] != "verified":
            row["last_prover_messages"] = (
                (d / "prove.log").read_text(errors="replace").splitlines()[-2:]
            )
    save(out / f"{i:04}.json", row)
PY
