# Alethe QF_LIA replay for uM

The upstream base is `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
The first eight patches are the measured go-growth-v8 series. Patch 0009
adds the Alethe reader, prepared-clause references and direct integer v3
envelope support. Patch 0010 requires the Real decimal spelling of the integral multipliers in Alethe rule 11. The exact downstream tip is
`6c421fa0d5d57998e702965b3a708623d1b8da49`.

To restore offline, verify `sha256sum -c SHA256SUMS`, unpack
`recovery.git.tar.gz`, and clone the resulting bare repository. Its
`primo/alethe-lia-v10` branch contains the candidate and `upstream-base`
identifies the base. Alternatively, apply the patches in `series` in order
at the base with `git am`. The incremental bundle restores the original
commit IDs and requires the upstream base. Recovery was exercised by
unpacking the archive, running `git fsck --full`, cloning, verifying the
bundle and independently applying every patch and comparing the resulting
tree with the downstream checkout.

For Mirek, the entry point is `smt/prove-lia ... --alethe`. Build the challenge
from Primo's exported SMT-LIB statement. Validate the output using the
ordinary `check-solution` binary. The existing arithmetic theorem builder
and LRAT replay consume the resulting closed clauses. The source change is
in patches 0009 and 0010. This package is prepared for handoff. Delivery or upstream
integration has not been observed.

The [paired and fuzz qualification record](../../../../docs/evidence/alethe-lia-baseline.json)
identifies the producer, binaries, test data, limits and per-stage results.
The five paired replays ran in SLURM job 486528. Array 486529 exercised
1,000 generated inputs against Z3.
