# Large theorem-slot bookkeeping arrays

Patch 0006 changes the common capacity of the slot kind, run length, reference
count and definition-owner arrays. The producer starts with 64 slots, doubles
while the old capacity is below 1,048,576, then grows by one eighth. Numeric
handles still index the arrays directly, and the free bins still represent
contiguous runs. More frequent reallocations can increase copying; a move can
still fail under a hard address-space limit.

The cumulative queue targets upstream `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
Apply the patches listed in `series` in order with `git am`. Starting at
v5 (`f5fdf63`), only patch 0006 is needed. The measured downstream tip is
`ecb3aa771f7bd2f1548fa59bc3677568267da6a5`. Verify payloads with
`sha256sum -c SHA256SUMS`. The bundle requires the base. The standalone
bare repository in `recovery.git.tar.gz` includes the base and pending commits.
Verification included fsck, a fresh clone, bundle verification and an
independent application of the series that reproduced the candidate tree.

[Verification receipts](verification.json) record the eight saved challenge and
certificate pairs, strict kernel outcomes, seeded fuzz results and SLURM jobs.
The checkpoint test grows past one million slots before writing, verifies
restored definitions and grows again after reading. Both revisions read files
written by either build. A first version of the test mistook the output
directory name for the writer name (job 484101). Job 484110 corrected the
fixture and passed all four combinations.
