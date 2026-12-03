# Real and object equality Alethe replay for uM

The upstream base is `e43fd815e257b2405b234774fa4fa02ae89c8d3d` and the
exact downstream tip is `4e76b0cc286bda2fce38f43b8a851fe4f538f58f`.
Patches 0001–0010 retain the measured v10 integer reader and memory changes.
Patch 0011 adds Alethe input to `smt/prove-lra` and the
`smt/translate-alethe-uf` interface to native congruence and direct LRAT.
Patches 0012 and 0013 check every proof term against the declared signatures
and document prepared assertion references. Build and replay instructions are in `smt/LRA.md` and `smt/README.md`.

Run `sha256sum -c SHA256SUMS`, unpack `recovery.git.tar.gz` and clone the
bare repository offline. Its default branch is `primo/alethe-real-uf-v12`,
and `upstream-base` identifies the pinned base. The incremental bundle
restores original commits and requires the base. Alternatively, apply the
patches listed in `series` in order at the base. Recovery verification
includes an offline clone, full fsck, bundle verification and a patch
replay with an identical Git tree. Prepared for Mirek. External handoff
and upstream incorporation are unconfirmed.

The [Primo qualification record](../../../../docs/evidence/alethe-theory-fragments.json)
contains the producer and checker revisions, per-stage size and memory
measurements, fuzz seeds, binary hashes and commands. Job 486560 exercised
the integer interface, including late splits. The LRA and UF replays used
arrays 486576 and 486561 (tasks 4–7), respectively.
