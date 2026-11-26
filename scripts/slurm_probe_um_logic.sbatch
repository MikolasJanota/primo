#!/usr/bin/env bash
#SBATCH --job-name=primo-um-logic-probe
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${UM_PROBE_DIR:?checker checkout with diagnostic binary}"
: "${UM_PROBE_WORKFLOW:?frozen probe workflow}"
: "${UM_PROBE_CASES:?saved full-sweep artifacts}"
: "${PRIMO_SAT_SOLVER:?pinned CaDiCaL executable}"
cases=(3190 96 3165 121)
index=${cases[$SLURM_ARRAY_TASK_ID]}
out="$PRIMO_WORKDIR/results/um-logic-probe-$SLURM_ARRAY_JOB_ID/case-$index"
mkdir -p "$out"
cd "$UM_PROBE_DIR"
git rev-parse HEAD > "$out/checker-git.txt"
git diff > "$out/source.diff"
sha256sum smt/prove-lia > "$out/producer.sha256"
certificate=/dev/null
if [[ -n ${UM_PROBE_CERTIFICATES:-} ]]; then
  certificate="$UM_PROBE_CERTIFICATES/case-$index/um-certificate.sexp"
fi
python3 - "$UM_PROBE_CASES/case-$index/challenge.umd" "$PRIMO_SAT_SOLVER" \
  "$out" "$certificate" <<'PY'
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
challenge,cadical,out,certificate=map(Path,sys.argv[1:])
hash_value=hashlib.sha256()
with challenge.open('rb') as f:
    while block:=f.read(1024*1024):hash_value.update(block)
command=['prlimit','--as=5368709120','--cpu=unlimited','--fsize=unlimited','--',
         './smt/prove-lia',str(challenge),str(certificate),'-','--raw','--cadical',str(cadical)]
start=time.monotonic()
with (out/'producer.err').open('wb') as error,open(os.devnull,'wb') as sink:
    child=subprocess.Popen(command,stdout=sink,stderr=error)
    _,status,usage=os.wait4(child.pid,0)
    child.returncode=os.waitstatus_to_exitcode(status)
result={'job_id':os.environ['SLURM_JOB_ID'],'mode':'producer diagnostic; stdout discarded, never proof verification',
        'command':command,'challenge_sha256':hash_value.hexdigest(),
        'challenge_bytes':challenge.stat().st_size,'exit_code':child.returncode,
        'seconds':time.monotonic()-start,'peak_rss_kib':usage.ru_maxrss,
        'user_seconds':usage.ru_utime,'system_seconds':usage.ru_stime}
(out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
PY
sed -n 's/.*caller=\(0x[0-9a-f]*\).*/\1/p' "$out/producer.err" |
  while read -r address; do addr2line -f -C -e smt/prove-lia "$address"; done > "$out/callers.txt"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
