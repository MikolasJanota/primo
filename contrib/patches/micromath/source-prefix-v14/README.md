# Mixed QF_LRA source proofs

This queue pins upstream base `e43fd815e257b2405b234774fa4fa02ae89c8d3d`
and downstream commit `4001400cc75608d77e50b0a1e6138f2170c24c4c`
on `primo/mixed-prefix-v14`. Patches 0001–0014 preserve the v13 history.
Patch 0015 checks retained Alethe Real clauses against the original-source
SAT bindings and installs their kernel theorems at the corresponding LRAT IDs.

Verify the files with `sha256sum -c SHA256SUMS`. Unpack `recovery.git.tar.gz`
and clone its bare repository offline. In the clone, `HEAD` identifies the exact
tip and `origin/upstream-base` the base. Run `git fsck --full` and
`git bundle verify /path/to/candidate.bundle` in the clone. The ordered
patches in `series` reconstruct the same tree when applied at the base.

From a qualified Primo workspace submit
`sbatch scripts/slurm_qualify_source_prefix.sbatch` with `PRIMO_WORKDIR`,
`PRIMO_CXX_HEADER_MANIFEST` and `PRIMO_SAT_SOLVER` set. It restores uM, builds
the tools, checks the five fixtures and runs the rejection controls. See the
[proof format and replay instructions](../../../../docs/leads/alethe-certificate-coverage.md#joining-a-real-theory-clause-to-the-source-prefix).
External handoff and upstream incorporation are unconfirmed.
