#!/usr/bin/env bash
#SBATCH --job-name=primo-lia-split-verification
#SBATCH --cpus-per-task=4
#SBATCH --mem=12G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified split reconstruction workspace}"
: "${PRIMO_EXPECTED_GIT:?native/workflow revision}"
cd "$PRIMO_WORKDIR"
export PATH="$PWD/.venv-build/bin:$PATH"
export CMAKE_BUILD_PARALLEL_LEVEL=4
: "${PRIMO_CXX_HEADER_MANIFEST:?matching compiler include roots}"
header_flags=""
while IFS= read -r root; do
  case "$root" in ''|*[!a-zA-Z0-9_./-]*) echo 'invalid compiler include root' >&2; exit 2 ;; esac
  test -d "$root"
  header_flags="$header_flags -isystem $root"
done < "$PRIMO_CXX_HEADER_MANIFEST"
export CXXFLAGS="${CXXFLAGS:-}$header_flags"
out="$PWD/results/lia-split-verification-$SLURM_JOB_ID"
mkdir -p "$out"
build-slurm-rel/primo --version > "$out/native-version.txt"
grep -Fx "git: $PRIMO_EXPECTED_GIT" "$out/native-version.txt"
reuse_native=(-o contrib/local/.cli11.stamp -o contrib/local/.cadical.stamp -o contrib/local/.gmp.stamp)
make "${reuse_native[@]}" check BUILD_DIR=build-slurm-rel > "$out/check.log" 2>&1
cmake -S . -B build-asan -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_PREFIX_PATH="$PWD/contrib/local" -DPRIMO_SANITIZERS=address \
  -DPRIMO_GIT_REVISION_OVERRIDE="$PRIMO_EXPECTED_GIT" > "$out/asan-configure.log" 2>&1
make "${reuse_native[@]}" asan-test > "$out/asan-test.log" 2>&1
touch "$out/FINISHED"
