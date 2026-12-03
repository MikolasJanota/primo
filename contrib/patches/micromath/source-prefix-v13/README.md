# Original-source QF_LRA prefix replay

Upstream base is `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
The downstream tip is `638ab4beacdde6e13b6678c31b435008d86f8443`
on `primo/source-prefix-v13`. Patches 0001–0013 preserve the v12 history.
Patch 0014 adds signed clause obligations, Real order-bound projection and
direct Boolean proof of a preprocessing contradiction.

Run `sha256sum -c SHA256SUMS`. Unpack `recovery.git.tar.gz`, clone the
bare repository offline, and check `git fsck --full` and `git rev-parse HEAD`.
Its tag `upstream-base` identifies the prerequisite of `candidate.bundle`.
The incremental bundle preserves exact commit IDs. Applying the patches in
`series` order at the base reconstructs the downstream tree.

The [source-prefix qualification](../../../../docs/leads/alethe-certificate-coverage.md#replaying-a-source-prefix)
describes the producer, theorem obligations, kernel command and limitations.
External handoff and upstream incorporation are unconfirmed.

From a qualified Primo workspace submit the [fixture suite](../../../../scripts/slurm_qualify_source_prefix.sbatch)
with `sbatch scripts/slurm_qualify_source_prefix.sbatch`. Set `PRIMO_WORKDIR`,
`PRIMO_CXX_HEADER_MANIFEST` and `PRIMO_SAT_SOLVER` as described in the script.
It rebuilds uM from the recovery archive and records the three challenges and
their kernel and rejection logs under `results/source-prefix-JOB/fixtures/`.
