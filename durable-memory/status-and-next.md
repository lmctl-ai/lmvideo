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
