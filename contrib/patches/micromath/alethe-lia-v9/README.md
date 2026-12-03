# Alethe QF_LIA replay for uM

The upstream base is `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
The first eight patches are the measured go-growth-v8 series. Patch 0009
adds the Alethe reader, prepared-clause references and direct integer v3
envelope support. The exact downstream tip is
`910b680940044cd0c39adb7d103da70bdf08eb38`.

To restore offline, verify `sha256sum -c SHA256SUMS`, unpack
`recovery.git.tar.gz`, and clone the resulting bare repository. Its
`primo/alethe-lia-v9` branch contains the candidate and `upstream-base`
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
in patch 0009. This package is prepared for handoff. Delivery or upstream
integration has not been observed.
