# Build and test

No package build lives here. Local checks:

```
python3 -B -m unittest discover -s tests -p 'test_release*.py'
python3 tests/mutate-release-pipeline.py
python3 scripts/check-schema-bytes.py <path-to-lmvideo-host-binary>
python3 scripts/verify-runtime-asset.py --asset <path-to-lmvideo-linux-asset> --arch x86_64 --version <X.Y.Z> --report /tmp/runtime.json
```

Workflows: `public-ci.yml` (docs and examples), `integration.yml` (all OS, manual),
`qualify-private-draft.yml` (broker, runs on repository_dispatch from the private publisher) and
`qualify-platforms.yml` (native per-OS gates on the frozen artifact).
