# Prover memory changes, version 1

This package contains all six local commits after upstream
`4363cf2a8501bbaab3e2e48f303b7bc019b245f9`, ending at
`3fb6d6018cbda7a74ccedfea92f1bb2f1ab53609`. The measured code revision is
`05cda8633283fc2fd82a47807817a5e2979d60c2`; the final commit corrects only the
design note. It changes no C, header, test or build file.

The [manifest](manifest.json) records subjects, dependency order, evidence paths
relative to the Primo repository and payload checksums. [series](series) orders
the six email patches. [cover-letter.md](cover-letter.md) is a prepared note
for Mirek; it has not been sent by this workflow. The upstream base is a pinned
historical revision, not a claim about the server's current branch.

## Restore without network access

[recovery.git.tar.gz](recovery.git.tar.gz) contains a standalone bare repository
named `micromath.git`. It includes the base and all six pending commits, with a
shallow history boundary at that base; older upstream ancestry is omitted.
It has no external alternates or dependency on the scratch checkout.

From a fresh directory containing the archive:

```sh
tar -xzf recovery.git.tar.gz
git --git-dir=micromath.git fsck --full
git clone --no-local micromath.git micromath
git -C micromath rev-parse HEAD
```

The final command must print
`3fb6d6018cbda7a74ccedfea92f1bb2f1ab53609`. This extraction, integrity check
and independent clone were verified before the package was committed.

## Import into a checkout that has the base

[micromath.bundle](micromath.bundle) preserves the exact commit identities but
requires the pinned upstream base. In an existing uM checkout, with the bundle
available at `/path/to/prover-memory-v1/micromath.bundle`:

```sh
git bundle verify /path/to/prover-memory-v1/micromath.bundle
git fetch /path/to/prover-memory-v1/micromath.bundle refs/heads/primo/shared-theorem-handles:refs/heads/review/primo-prover-memory-v1
git switch review/primo-prover-memory-v1
```

Alternatively, start a review branch at the pinned base and apply the numbered
patches with `git am /path/to/prover-memory-v1/patches/*.patch`. This reproduces
the final source tree; resulting commit IDs can differ. Choose either bundle
import or patch application for that review branch. No push to Mirek's server
is involved.

## Export one file to send

From the Primo repository, after committing this queue:

```sh
git archive --format=tar.gz HEAD:contrib/patches/micromath/prover-memory-v1 > um-prover-memory-v1.tar.gz
```

The resulting archive contains the note, ordered patches, bundle, offline
recovery archive and manifest. Its contents can be regenerated from the pushed
Primo commit, so the generated outer archive is not itself required storage.
