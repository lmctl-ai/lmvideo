# Status and next

Last published and qualified release: v0.1.124.

Candidates v0.1.126, v0.1.127 and v0.1.128 failed qualification (dispatch runs, not code regressions here).
Cause (found 2026-12-11, corrected 2026-12-18): the public schema lock was stale. While this repository originally
locked `97d1643c...` (v0.1.124), commit `87c62f2` updated it to `d6e104d0...` (Experience profile and callbacks), which
was an intermediate snapshot missing the `Molecule` annotation methods (`show_residue`, `show_atom`, `measure`,
`trace_backbone`, `color_backbone`, `clear_annotations`) shipped in later candidates. Commit `6a07b41` updates
`schema/lmvideo.dsl.json` and `.sha256` to the current host schema (`1bceb628...`, 52,451 LF bytes), verified with
`scripts/check-schema-bytes.py`, and adds offline lock tests (`tests/test_release_schema.py`) plus mutation controls
(`schema-lock-stale`, `schema-bytes-crlf-check`, `schema-bytes-mismatch-check`). Failed dispatch runs cannot be turned
green by re-running; replay of older candidates is refused by design.

Next: cut a new candidate (do not publish draft `v0.1.128`: its Linux x64 asset predates the glibc <= 2.34 build fix
and still requires `GLIBC_2.35` in `bin/lmvideo`, `lib/libOpenImageIO.so.3.1`, and `lib/libgcc_s.so.1`, so
`scripts/verify-runtime-asset.py` rejects it) and confirm the broker and platform runs pass. Revoke bad tags in `REVOKED`
per the pipeline doc if they must not be replayed.

### Linux glibc floor gate (issue #1, 2026-12-17)

- `scripts/verify-runtime-asset.py` now enforces `GLIBC_FLOOR = (2, 34, 0)` (down from `2.35`) and inspects both the
  outer self-extracting launcher ELF and every bundled runtime ELF (commit `485bf4d`).
- Covered by offline unit tests (`tests/test_release_runtime.py`) and mutation controls (`tests/mutate-release-pipeline.py`:
  `runtime-glibc-floor` and `runtime-launcher-elf-check`).
- Issue #1 remains open until the next release (built against the `<= 2.34` glibc floor) is published and verified;
  once that release is published, update `README.md` (which currently documents `glibc 2.35+` for the earlier pinned release).
