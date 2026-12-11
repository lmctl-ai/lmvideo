# AGENTS.md

lmvideo public release-qualification repository: schema, docs, examples, and the
CI that qualifies release candidates built in the private lmctlhq/lmvideo repo.

Start at [durable-memory/index.md](durable-memory/index.md) and open only the
chapters you need. Read [docs/release-pipeline.md](docs/release-pipeline.md)
before touching workflows, `REVOKED`, or `release-state.json`.

Rules: never edit `REVOKED` or `release-state.json` by hand except as the release
pipeline doc describes; never force-push; no secrets in commits. Update the
durable-memory chapters and index when status changes.
