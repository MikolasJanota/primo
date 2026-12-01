# uM SAT text reader allocation diagnostic

Apply the patch in `series` to upstream `e43fd815e257b2405b234774fa4fa02ae89c8d3d` with `git am`.
The downstream commit is `0f8f99ad3dc06cb29d5a8b65e4326f75f117af1b`.
This queue is prepared for handoff.

On a failed line read, the shared DIMACS, LRAT and SAT model reader checks
the stream indicators before accepting EOF. An allocation failure reports
the input path and the one-based number of the line it was trying to read.

Run `bash test-reader.sh /path/to/uM` on Linux with glibc. SLURM job 481384
checked genuine EOF, an I/O failure and a 32 MiB line under a 16 MiB address
limit. Job 481382 replayed the saved checkpass_pwd/prp-29-32 proof under the
original 5 GiB per-process limit and reported the allocation failure at LRAT
line 9,087,320. The proof still exceeds that limit.

Verify the files with `sha256sum -c SHA256SUMS`. The incremental bundle
requires the upstream commit above. The standalone `recovery.git.tar.gz`
contains a bare repository with both commits. Recovery verification included
extracting it, running `git fsck --full`, cloning it, verifying the bundle
and independently applying the patch to the base and comparing the tree.
