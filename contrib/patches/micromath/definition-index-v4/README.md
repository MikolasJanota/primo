# uM definition index growth

Patch 0004 lets the linearly probed definition index reach 75% occupancy.
A lookup that hits at the threshold returns immediately. On growth the prover
calls `realloc` on its handle array, clears the resulting buckets and rehashes
live definitions from node pages in symbol order. This preserves the first
live representative of duplicate imported bodies. The allocator may move the
array. Collection uses the same rebuild, including when capacity stays fixed.

On four NEC QF_LIA pairs that exhausted the definition index with v3, two now
verify. Two reach a later theorem-array allocation. Both previously successful
controls verify with either revision. Release, sanitizer, seeded fuzz, and all
four v3/v4 checkpoint writer/reader combinations passed. The paired inputs,
results and job IDs are in [verification.json](verification.json).

Apply the four patches listed in `series` in order with `git am` to
`e43fd815e257b2405b234774fa4fa02ae89c8d3d`. From v3 only 0004 is needed.
The downstream tip is `550c68f86d414382bfcb3a218b7850b1b1e4530b`.
Run `sha256sum -c SHA256SUMS` to verify the artifacts. The incremental bundle
requires the base. The standalone bare repository in `recovery.git.tar.gz`
retains it. Recovery checks included extraction, fsck, a fresh clone, bundle
verification and an independent application of the patches reproducing the tip tree.
