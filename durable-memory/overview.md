# Overview

lmvideo is built and sealed in the private lmctlhq/lmvideo repository. This public repository holds the
schema (`schema/lmvideo.dsl.json` plus its sha256 lock), docs, examples, release policy and state, and the
workflows that independently qualify each frozen release candidate before it is published.

- `REVOKED` is an append-only list of revoked tags.
- `release-state.json` records the outcome of each qualified candidate.
- Pipeline details: [release-pipeline](../docs/release-pipeline.md).
