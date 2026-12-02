# Slot growth with a 256-element crossover

Patch 0008 changes the crossover in the v7 experiment from 1,048,576 to 256
slots. The four arrays start with the existing 64-slot allocation, double
through 256 slots, then grow by floor(C / 4) + 192 at capacity C. This uses
Go's capacity recurrence and crossover. uM continues to allocate contiguous C
arrays and to request growth through its free-bin allocator. [Go runtime source](https://go.dev/src/runtime/slice.go#L325)

The cumulative queue targets upstream `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
Apply the patches listed in `series` in order with `git am`. Starting at
v6 (`ecb3aa7`), apply 0007 and 0008. The measured downstream tip is
`f7d01659baefa7cff96f7ceac38ccd1b0a538f22`. Verify payloads with
`sha256sum -c SHA256SUMS`. The bundle requires the base. The standalone
bare repository in `recovery.git.tar.gz` includes the base and pending commits.
Recovery checks included fsck, a fresh clone, bundle verification and an
independent application of the series reproducing the candidate tree.

[Verification receipts](verification.json) record the eight saved proofs,
21 paired controls, growth traces, seeded fuzzing and checkpoint tests.

All eight cap-sensitive proofs and all 84 timed control replays verified at
5 GiB per process. Across the 21 controls, median pipeline wall time changed
by −0.08% and mean-per-case peak producer RSS by a median of −0.6 MiB relative
to v6. On the seven controls crossing the v6 threshold the median RSS change
was +9.5 MiB. [Per-control comparison](comparison.json)
