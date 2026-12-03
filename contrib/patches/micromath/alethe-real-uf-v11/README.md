# Real and object equality Alethe replay for uM

The upstream base is `e43fd815e257b2405b234774fa4fa02ae89c8d3d` and the
exact downstream tip is `8db6255b20edd2a6740e78bdb53f2defadeed58b`.
Patches 0001–0010 retain the measured v10 integer reader and memory changes.
Patch 0011 adds Alethe input to `smt/prove-lra` and the
`smt/translate-alethe-uf` interface to native congruence and direct LRAT.
Build and replay instructions are in `smt/LRA.md` and `smt/README.md`.

Run `sha256sum -c SHA256SUMS`, unpack `recovery.git.tar.gz` and clone the
bare repository offline. Its default branch is `primo/alethe-real-uf-v11`,
and `upstream-base` identifies the pinned base. The incremental bundle
restores original commits and requires the base. Alternatively, apply the
patches listed in `series` in order at the base. Recovery verification
includes an offline clone, full fsck, bundle verification and a patch
replay with an identical Git tree. Prepared for Mirek. External handoff
and upstream incorporation are unconfirmed.
