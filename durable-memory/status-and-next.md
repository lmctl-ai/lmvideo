# Status and next

Last published and qualified release: v0.1.124.

Candidates v0.1.126, v0.1.127 and v0.1.128 failed qualification (dispatch runs, not code regressions here).
For v0.1.128 the macOS arm64 gate failed in `scripts/check-schema-bytes.py`: the candidate binary's
`--lmcode-schema --json` stdout differs from the locked schema sha256 `97d1643c...`. The schema in this repository
matches its lock, so the defect is in the private build output. Failed dispatch runs cannot be turned green by
re-running; replay of older candidates is refused by design.

Next: fix the host schema output in lmctlhq/lmvideo, cut a new candidate, and confirm the broker and platform
runs pass. Revoke bad tags in `REVOKED` per the pipeline doc if they must not be replayed.
