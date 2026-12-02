# uM theorem array growth

Patch 0005 retains the normal 50% theorem-array reserve. If that request fails,
the kernel retries once with 12.5% headroom, rounded down, or enough slots for
the destination theorem, whichever is larger. It skips an identical request.
A failed resize preserves the original pointer, entries and capacity. The
allocator regression in the workflow archive exercises both successful growth
paths, final refusal, and a destination beyond both geometric reserves.

Six of eight saved NEC QF_LIA challenges verify at 5 GiB per process. The two
remaining producers report allocation failures for shared instances and shared
theorems. The release suites, sanitizer tests, allocator regression and seeded
fuzz run passed. [Verification receipts](verification.json) record the exact
inputs, per-stage limits, checker revisions and pipeline outcomes.

The cumulative queue has five patches in `series` order for `git am` on
`e43fd815e257b2405b234774fa4fa02ae89c8d3d`. From v4 apply only 0005.
The downstream tip is `f5fdf636e94fb0310db6ca37f5f4ff5488d52e22`.
Verify artifacts with `sha256sum -c SHA256SUMS`. The bundle requires the base,
which is included with all pending history in `recovery.git.tar.gz`.
Recovery checks included extraction, fsck, a fresh clone, bundle verification,
and independent patch application reproducing the tip tree.
