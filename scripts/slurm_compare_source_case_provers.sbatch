#!/usr/bin/env bash
#SBATCH --job-name=primo-source-case-history
#SBATCH --cpus-per-task=4
#SBATCH --mem=6G
#SBATCH --time=00:12:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
# Compare two prior uM provers against the exact successful current fixtures.
set -euo pipefail
cd "${PRIMO_WORKDIR:?qualified Primo workspace}"
src="${PRIMO_PREFIX_RESULTS:?v17 qualification result directory}/gasburner"
out="$PWD/results/source-case-history-$SLURM_JOB_ID"
mkdir -p "$out"
headers=()
while IFS= read -r h; do
  if [[ -f "$h/stdio.h" || -f "$h/bits/libc-header-start.h" || -f "$h/stdarg.h" ]]; then headers+=("$h"); fi
done < "${PRIMO_CXX_HEADER_MANIFEST:?matching headers}"
export C_INCLUDE_PATH
C_INCLUDE_PATH=$(IFS=:; echo "${headers[*]}")
printf 'version\tcase\tresult\n' > "$out/summary.tsv"
old_auto=(3 6 9 12)
old_off=(7 12 14 16)
for version in 15 16; do
  dir="$out/v$version"
  queue="$PWD/contrib/patches/micromath/source-prefix-v$version"
  mkdir "$dir"
  (cd "$queue" && sha256sum -c SHA256SUMS) > "$dir/checksums.log"
  tar xzf "$queue/recovery.git.tar.gz" -C "$dir"
  git clone -q --no-local "$dir/recovery.git" "$dir/um"
  git -C "$dir/um" rev-parse HEAD > "$dir/um.revision"
  make -C "$dir/um" -j4 CPPFLAGS="-I. -Isat -I$PWD/contrib/local/include" LDFLAGS="-L$PWD/contrib/local/lib" smt/prove-lra check-solution > "$dir/build.log" 2>&1
  compare() {
    local label=$1 challenge=$2 prefix=$3 failure=$4
    local status=0 outcome
    timeout -k 2 120 "$dir/um/smt/prove-lra" "$src/$challenge.umd" "$src/$prefix.prefix" "$dir/$label.ump" \
      --source-prefix --cadical "$src/$prefix.replay" > "$dir/$label.prove" 2>&1 || status=$?
    if [[ $version == 15 || $label == branch-substitution-equal ]]; then
      [[ $status == 1 ]]
      grep -Fxq "Unsupported source-prefix input.$failure" "$dir/$label.prove"
      outcome="rejected at input.$failure"
    else
      [[ $status == 0 ]]
      timeout -k 2 120 "$dir/um/check-solution" "$src/$challenge.umd" "$dir/$label.ump" > "$dir/$label.kernel" 2>&1
      grep -Fq 'challenge proven' "$dir/$label.kernel"
      outcome='challenge proven'
    fi
    printf '%s\t%s\t%s\n' "$version" "$label" "$outcome" >> "$out/summary.tsv"
  }
  for n in 1 2 3 4; do
    seed="gasburner_gasburner-prop3-$n"
    compare "$seed-auto" "$seed" "$seed-auto" "${old_auto[n-1]}"
    compare "$seed-off" "$seed" "$seed-off" "${old_off[n-1]}"
  done
  compare branch-order-both branch-order-both branch-order 0
  compare branch-substitution-equal branch-substitution-equal branch-substitution 0
done
