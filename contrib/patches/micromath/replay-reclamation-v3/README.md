# uM LRAT deletion and header reclamation

Apply the three patches in `series` order with `git am` to upstream
`e43fd815e257b2405b234774fa4fa02ae89c8d3d`. A checkout at `e363b09`
needs only patch 0003. The downstream tip is `347deb2dd897d0c8f7d8591df6570949eed83dfb`.

The LRAT parser consumes deletion IDs individually in dependency planning, goal
planning, and final replay. Final replay releases a deleted header and its
goal bitmap when the last deferred use releases its pin. The hash table retains
its bucket capacity. The dependency pass can still traverse earlier headers
backwards before final replay starts. The per-case counter measures physical
header removals. Multiplying it by header size counts cumulative freed
allocations, which can differ from a change in process RSS.

The [verification record](verification.json) identifies the release, sanitizer,
fuzz and four capped replay runs. Build and release tests reported filesystem
clock skew on the cluster. The source worktrees were newly created for this
revision. The four signed/filter, LRA and LIA release suites completed with
their solver-dependent checks, including invalid references and deferred pins.

Verify payload checksums with `sha256sum -c SHA256SUMS`. The incremental
bundle requires the upstream base. The standalone bare repository in
`recovery.git.tar.gz` contains the base and the three commits. Verification
included extraction, `git fsck --full`, cloning, verifying the bundle and
applying the series independently to reproduce the tip tree.
