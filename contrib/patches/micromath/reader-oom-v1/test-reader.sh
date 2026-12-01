#!/usr/bin/env bash
# Linux/glibc regression for the shared SAT text reader. Pass the uM source directory.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc -std=gnu11 -Wall -Wextra -Werror -I"${1:?uM source directory}" -x c -o "$tmp/reader" - <<'C'
#include "sat/text.h"

int main(void) {
  Reader input = {.f = stdin, .path = "input"};
  while (word(&input)) {}
  free(input.line);
  return 0;
}
C
# A complete final token can end directly at EOF.
printf '1 0' | "$tmp/reader"
# Disallow silent EOF for ordinary I/O errors as well as ENOMEM.
if "$tmp/reader" < "$tmp" 2> "$tmp/io.err"; then exit 1; fi
grep -Fx 'input:1: read failure' "$tmp/io.err"
# One small line followed by a line larger than the child's entire address space.
python3 - "$tmp/input" <<'PY'
import sys
with open(sys.argv[1], "wb") as stream:
    stream.write(b"1\n")
    for _ in range(32):
        stream.write(b"x" * (1 << 20))
PY
if prlimit --as=16777216 -- "$tmp/reader" < "$tmp/input" 2> "$tmp/oom.err"; then exit 1; fi
grep -Fx 'input:2: out of memory reading input line' "$tmp/oom.err"
