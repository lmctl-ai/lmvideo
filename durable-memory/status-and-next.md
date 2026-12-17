# Status and next

Last published and qualified release: v0.1.124.

Candidates v0.1.126, v0.1.127 and v0.1.128 failed qualification (dispatch runs, not code regressions here).
Cause (found 2026-12-11): the public schema lock was stale, the private build was right. The private host's
`--lmcode-schema --json` output (sha256 `d6e104d0...`) legitimately grew after v0.1.124 (Experience profile and
callbacks in lmctlhq/lmvideo), while this repository still locked `97d1643c...`. `schema/lmvideo.dsl.json` and its
`.sha256` now carry the private schema; `scripts/check-schema-bytes.py` passes against the private build. Failed
dispatch runs cannot be turned green by re-running; replay of older candidates is refused by design.

Next: cut a new candidate from lmctlhq/lmvideo (the owner or broker does this, not by hand) and confirm the broker and
platform runs pass. Revoke bad tags in `REVOKED` per the pipeline doc if they must not be replayed.

### Linux glibc floor gate (issue #1, 2026-12-17)

- `scripts/verify-runtime-asset.py` now enforces `GLIBC_FLOOR = (2, 34, 0)` (down from `2.35`) and inspects both the
  outer self-extracting launcher ELF and every bundled runtime ELF (commit `485bf4d`).
- Covered by offline unit tests (`tests/test_release_runtime.py`) and mutation controls (`tests/mutate-release-pipeline.py`:
  `runtime-glibc-floor` and `runtime-launcher-elf-check`).
- Issue #1 remains open until the next release (built against the `<= 2.34` glibc floor) is published and verified;
  once that release is published, update `README.md` (which currently documents `glibc 2.35+` for the earlier pinned release).
