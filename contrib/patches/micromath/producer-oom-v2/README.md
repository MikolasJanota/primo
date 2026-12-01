# uM producer allocation diagnostics

The queue applies to upstream `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
Apply the patches in `series` order with `git am`. A checkout already at
the reader patch `0f8f99a` needs only patch 0002. The exact combined tip
is `e363b097c91f6109d989f5f32f910f63884bb62e`.

During proof recording, failed growth of the kernel theorem array reports
its current and requested slot counts and the size of one slot. The producer
exits with failure. The optional kernel notification runs only when the
array allocation fails. A caller that leaves it unset or returns from the
notification receives the usual failed rule result and can retry. The
recorder enables the notification on begin or checkpoint resume and clears
it at the end of recording.

The Linux regression exercises recovery, successful growth, and a rejected
substitution under the same address limit.

```sh
cc -I"$UM" test-theorem-allocation.c "$UM/kernel.c" -o test-theorem-allocation
prlimit --as=33554432 -- ./test-theorem-allocation
```

SLURM build 481584 used a fresh worktree. Make reported clock skew on
`tests/Makefile`. Job 481596 ran the allocation regression and upstream
`tests/sat/test-lrat.py` against the built binaries. See `verification.json`
for the eight capped producer replays.

Run `sha256sum -c SHA256SUMS` to verify the payload. The incremental bundle
requires the upstream base. The standalone bare repository in
`recovery.git.tar.gz` contains the base and both commits. Offline verification
included extraction, `git fsck --full`, cloning, verifying the bundle and
applying the series independently to reproduce the tip tree.
