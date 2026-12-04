# Original-source QF_LRA preprocessing checker

The upstream base is `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
The downstream branch `primo/substitution-prefix-v15` ends at
`c768efc368c6b0abb153fad464b418a05bdec447`. Patches 0001–0015 preserve the
v14 implementation. Patch 0016 extends v1/v2 replay and reads ordered,
typed Real conditional definitions in version 3.

From this directory run `sha256sum -c SHA256SUMS`. Extract
`recovery.git.tar.gz` into an empty directory and clone its bare repository
with `git clone --no-local recovery.git um`. In the clone, verify
`git fsck --full`, the exact HEAD above, and `origin/upstream-base`.
`git bundle verify /absolute/path/to/candidate.bundle` checks the incremental
bundle against those objects. Applying each patch in `series` at the upstream
base reproduces the downstream tree.

The [coverage guide](../../../../docs/leads/alethe-certificate-coverage.md#boolean-definitions-real-conditionals-and-affine-comparisons)
explains the proof obligations. The SLURM qualification job restores this
archive and runs the fixed-trace positive and negative controls via
`scripts/slurm_qualify_source_prefix.sbatch`. External handoff and upstream
incorporation are unconfirmed.
