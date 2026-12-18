"""Offline tests for the locked host schema and scripts/check-schema-bytes.py."""
import hashlib
import json
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseSchemaLock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = runpy.run_path(str(ROOT / 'scripts/check-schema-bytes.py'))

    def write_host_stub(self, path, payload, returncode=0):
        script = (
            f'#!{sys.executable}\n'
            'import sys\n'
            f'sys.stdout.buffer.write({payload!r})\n'
            f'raise SystemExit({returncode})\n'
        )
        path.write_text(script, encoding='utf-8')
        path.chmod(0o755)

    def test_committed_schema_matches_lf_sha256_lock(self):
        schema_bytes = (ROOT / 'schema/lmvideo.dsl.json').read_bytes()
        digest_raw = (ROOT / 'schema/lmvideo.dsl.json.sha256').read_bytes()
        self.assertNotIn(b'\r', schema_bytes)
        self.assertNotIn(b'\r', digest_raw)
        digest = digest_raw.decode('ascii').strip()
        self.assertEqual(digest, hashlib.sha256(schema_bytes).hexdigest())
        self.module['verify_bytes'](schema_bytes, schema_bytes, digest)
        parsed = json.loads(schema_bytes.decode('utf-8'))
        self.assertIsInstance(parsed, dict)
        for key in ('context', 'dsl.schema', 'functions', 'interfaces', 'name', 'result', 'types'):
            self.assertIn(key, parsed)
        molecule_methods = parsed['types']['Molecule']['methods']
        for method in (
            'show_residue',
            'show_atom',
            'measure',
            'trace_backbone',
            'color_backbone',
            'clear_annotations',
        ):
            self.assertIn(method, molecule_methods)

    def test_check_schema_bytes_accepts_exact_lf_stdout(self):
        schema_bytes = (ROOT / 'schema/lmvideo.dsl.json').read_bytes()
        digest = (ROOT / 'schema/lmvideo.dsl.json.sha256').read_text(encoding='ascii').strip()
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp) / 'lmvideo-stub'
            self.write_host_stub(host, schema_bytes)
            report = self.module['verify'](host, ROOT)
            self.assertEqual(report['status'], 'PASS')
            self.assertEqual(report['schema_sha256'], digest)
            self.assertEqual(report['schema_bytes'], len(schema_bytes))

    def test_check_schema_bytes_rejects_stale_or_mismatched_host_stdout(self):
        schema_bytes = (ROOT / 'schema/lmvideo.dsl.json').read_bytes()
        stale = schema_bytes.replace(b'"color_backbone"', b'"removed_method"', 1)
        self.assertNotEqual(stale, schema_bytes)
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp) / 'lmvideo-stub'
            self.write_host_stub(host, stale)
            with self.assertRaisesRegex(ValueError, r'host schema stdout differs from locked schema sha256'):
                self.module['verify'](host, ROOT)

    def test_check_schema_bytes_rejects_crlf_source_and_invalid_lock(self):
        expected = b'{"ok": true}\n'
        digest = hashlib.sha256(expected).hexdigest()
        with self.assertRaisesRegex(ValueError, r'invalid schema SHA256 lock'):
            self.module['verify_bytes'](expected, expected, 'NOT_A_SHA256')
        crlf = b'{"ok": true}\r\n'
        with self.assertRaisesRegex(ValueError, r'source schema differs from its locked LF bytes'):
            self.module['verify_bytes'](crlf, crlf, hashlib.sha256(crlf).hexdigest())
        with self.assertRaisesRegex(ValueError, r'CR bytes'):
            self.module['verify_bytes'](crlf, expected, digest)


if __name__ == '__main__':
    unittest.main()
