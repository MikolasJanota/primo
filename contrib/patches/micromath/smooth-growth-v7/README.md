# Smooth slot growth experiment

Patch 0007 replaces the large-array increment for the four theorem-slot
bookkeeping arrays. With threshold T = 1,048,576 and capacity C ≥ T, the
increment is floor(C / 4) + 3T / 4. At T the array doubles; at 4T the growth
factor is 1.4375, tending to 1.25 as C increases. Below T the producer keeps
doubling. The existing free-bin allocator still chooses when to request another
growth. This adapts the capacity recurrence from Go, whose slice threshold is
256 elements and whose allocation size also depends on allocator rounding.
[Go runtime, nextslicecap](https://go.dev/src/runtime/slice.go#L325)

The cumulative queue targets upstream `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
Apply the patches listed in `series` in order with `git am`. Starting at
v6 (`ecb3aa7`), only patch 0007 is needed. The measured downstream tip is
`cb39c4ade010139ed4ee655bf97684dd54d60f24`. Verify payloads with
`sha256sum -c SHA256SUMS`. The bundle requires the base. The standalone
bare repository in `recovery.git.tar.gz` includes the base and pending commits.
Recovery checks included fsck, a fresh clone, bundle verification and an
independent application of the series reproducing the candidate tree.

[Verification receipts](verification.json) record the eight saved proofs,
the seven counterbalanced controls, the fuzz gate and checkpoint tests.

This candidate is retained for comparison. Seven of the eight cap-sensitive
proofs verified. On `prp-33-40`, v7 exhausted memory growing the shared theorem
table. All 28 control replays passed; their median per-input wall time was
0.81% lower than v6 and producer peak RSS was 18.0 MiB higher.
