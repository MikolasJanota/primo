#!/usr/bin/env bash
#SBATCH --job-name=primo-um-getline-api
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --time=00:05:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_READER_WORKFLOW:?frozen API repro source}"
: "${PRIMO_CXX_HEADER_MANIFEST:?provisioned compiler headers}"
out="$PRIMO_WORKDIR/results/um-getline-api-$SLURM_JOB_ID"
mkdir "$out"
c_headers=
while IFS= read -r root; do
  if [[ -f "$root/stdio.h" || -f "$root/bits/libc-header-start.h" || -f "$root/stdarg.h" ]]; then
    c_headers="${c_headers:+$c_headers:}$root"
  fi
done < "$PRIMO_CXX_HEADER_MANIFEST"
test -n "$c_headers"
export C_INCLUDE_PATH="$c_headers"
source_file="$UM_READER_WORKFLOW/scripts/um_getline_oom_reproducer.c"
observer="$UM_READER_WORKFLOW/scripts/um_lrat_reader_probe.c"
gcc -O2 -g -Wall -Wextra -Werror "$source_file" -o "$out/plain" \
  > "$out/build.out" 2> "$out/build.err"
gcc -O2 -g -Wall -Wextra -Werror "$source_file" "$observer" \
  -Wl,--wrap=getline -Wl,--wrap=reallocarray -o "$out/observed" \
  >> "$out/build.out" 2>> "$out/build.err"
for binary in plain observed; do
  for input in short long; do
    prlimit --as=67108864 --cpu=unlimited --fsize=unlimited -- "$out/$binary" "$input" \
      > "$out/$binary-$input.json" 2> "$out/$binary-$input.err"
  done
done
python3 - "$out" <<'PY'
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
for mode in ('short','long'):
    plain=json.loads((root/f'plain-{mode}.json').read_text())
    observed=json.loads((root/f'observed-{mode}.json').read_text())
    assert plain==observed,(mode,plain,observed)
    assert plain['result']==-1 and plain['ferror']==0
    assert bool(plain['feof'])==(mode=='short')
    assert plain['errno']==(0 if mode=='short' else 12)
(root/'summary.json').write_text(json.dumps({'tests':4,'passed':True,
    'scope':'libc getline API reproduction and observer invariance;not SMT proof verification'})+'\n')
PY
sha256sum "$source_file" "$observer" "$out/plain" "$out/observed" > "$out/checksums.txt"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
