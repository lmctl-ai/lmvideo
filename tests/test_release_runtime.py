"""Offline tests for scripts/verify-runtime-asset.py glibc floor and ELF checks."""
import hashlib
import io
import json
import runpy
import struct
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def fake_elf(machine, tag):
    header = bytearray(64)
    header[0:6] = b'\x7fELF\x02\x01'
    struct.pack_into('<H', header, 18, machine)
    return bytes(header) + tag.encode('ascii')


def build_sfx(path, *, arch='x86_64', version='0.1.129', launcher_bytes=None):
    machine = 62 if arch == 'x86_64' else 183
    launcher = launcher_bytes if launcher_bytes is not None else fake_elf(machine, 'launcher')
    members = {
        'bin/lmvideo': fake_elf(machine, 'bin/lmvideo'),
        'lib/libgcc_s.so.1': fake_elf(machine, 'lib/libgcc_s.so.1'),
        'lib/libOpenImageDenoise_device_cpu.so': fake_elf(machine, 'lib/libOpenImageDenoise_device_cpu.so'),
        'lib/oiio/png.imageio.so': fake_elf(machine, 'lib/oiio/png.imageio.so'),
        'share/oidn.tza': b'weights',
    }
    manifest = {
        'version': version,
        'arch': arch,
        'files': {name: hashlib.sha256(body).hexdigest() for name, body in members.items()},
    }
    members['MANIFEST.json'] = json.dumps(manifest, sort_keys=True).encode('utf-8')
    members['SHA256SUMS'] = ''.join(
        f'{hashlib.sha256(body).hexdigest()}  {name}\n'
        for name, body in sorted(members.items())
    ).encode('utf-8')

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as tar:
        for name, body in sorted(members.items()):
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    payload = buf.getvalue()
    payload_sha = hashlib.sha256(payload).hexdigest().encode('ascii')
    footer = struct.pack('<16sQQ64s', b'LMVRT-PAYLOAD1\0\0', len(launcher), len(payload), payload_sha)
    path.write_bytes(launcher + payload + footer)
    return path


class RuntimeAssetVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = runpy.run_path(str(ROOT / 'scripts/verify-runtime-asset.py'))

    def run_verify(self, asset, arch, version, readelf_map):
        def fake_check_output(cmd, text=True):
            flag = cmd[1]
            data = Path(cmd[2]).read_bytes()
            tag = data[64:].decode('ascii')
            dynamic, versions = readelf_map[tag]
            if flag == '-d':
                return dynamic
            if flag == '--version-info':
                return versions
            raise AssertionError(f'unexpected readelf call: {cmd}')

        with patch.object(self.module['subprocess'], 'check_output', side_effect=fake_check_output):
            return self.module['verify'](asset, arch, version)

    def default_readelf_map(self):
        return {
            'launcher': (
                '0x0000000000000001 (NEEDED) Shared library: [libc.so.6]\n',
                'Name: GLIBC_2.34\nName: GLIBC_2.17\n',
            ),
            'bin/lmvideo': (
                '0x0000000000000001 (NEEDED) Shared library: [libc.so.6]\n'
                '0x0000000000000001 (NEEDED) Shared library: [libm.so.6]\n'
                '0x0000000000000001 (NEEDED) Shared library: [libgcc_s.so.1]\n'
                '0x000000000000001d (RUNPATH) Library runpath: [$ORIGIN/../lib]\n',
                'Name: GLIBC_2.30\nName: GLIBC_2.29\n',
            ),
            'lib/libgcc_s.so.1': (
                '0x0000000000000001 (NEEDED) Shared library: [libc.so.6]\n'
                '0x000000000000001d (RUNPATH) Library runpath: [$ORIGIN]\n',
                'Name: GLIBC_2.14\n',
            ),
            'lib/libOpenImageDenoise_device_cpu.so': (
                '0x0000000000000001 (NEEDED) Shared library: [libc.so.6]\n'
                '0x000000000000001d (RUNPATH) Library runpath: [$ORIGIN]\n',
                'Name: GLIBC_2.17\n',
            ),
            'lib/oiio/png.imageio.so': (
                '0x0000000000000001 (NEEDED) Shared library: [libc.so.6]\n'
                '0x000000000000001d (RUNPATH) Library runpath: [$ORIGIN/..]\n',
                'Name: GLIBC_2.28\n',
            ),
        }

    def test_accepts_runtime_within_glibc_2_34_floor(self):
        for arch, name in [('x86_64', 'lmvideo-linux-x64'), ('arm64', 'lmvideo-linux-arm64')]:
            with self.subTest(arch=arch), tempfile.TemporaryDirectory() as tmp:
                asset = build_sfx(Path(tmp) / name, arch=arch, version='0.1.129')
                result = self.run_verify(asset, arch, '0.1.129', self.default_readelf_map())
                self.assertEqual(result['status'], 'PASS')
                self.assertEqual(result['elfs'], 5)
                self.assertEqual(result['glibc_floor'], '2.34')
                self.assertEqual(result['max_glibc'], '2.34')

    def test_rejects_inner_binary_requiring_glibc_2_35(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = build_sfx(Path(tmp) / 'lmvideo-linux-x64')
            rmap = self.default_readelf_map()
            dyn, _ = rmap['bin/lmvideo']
            rmap['bin/lmvideo'] = (dyn, 'Name: GLIBC_2.35\nName: GLIBC_2.29\n')
            with self.assertRaisesRegex(ValueError, r'glibc floor exceeded by bin/lmvideo'):
                self.run_verify(asset, 'x86_64', '0.1.129', rmap)

    def test_rejects_bundled_libgcc_requiring_glibc_2_35(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = build_sfx(Path(tmp) / 'lmvideo-linux-x64')
            rmap = self.default_readelf_map()
            dyn, _ = rmap['lib/libgcc_s.so.1']
            rmap['lib/libgcc_s.so.1'] = (dyn, 'Name: GLIBC_2.35\nName: GLIBC_2.14\n')
            with self.assertRaisesRegex(ValueError, r'glibc floor exceeded by lib/libgcc_s\.so\.1'):
                self.run_verify(asset, 'x86_64', '0.1.129', rmap)

    def test_rejects_outer_launcher_requiring_glibc_2_35(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = build_sfx(Path(tmp) / 'lmvideo-linux-x64')
            rmap = self.default_readelf_map()
            dyn, _ = rmap['launcher']
            rmap['launcher'] = (dyn, 'Name: GLIBC_2.35\nName: GLIBC_2.34\n')
            with self.assertRaisesRegex(ValueError, r'glibc floor exceeded by lmvideo-linux-x64'):
                self.run_verify(asset, 'x86_64', '0.1.129', rmap)

    def test_rejects_three_component_glibc_above_2_34(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = build_sfx(Path(tmp) / 'lmvideo-linux-x64')
            rmap = self.default_readelf_map()
            dyn, _ = rmap['bin/lmvideo']
            rmap['bin/lmvideo'] = (dyn, 'Name: GLIBC_2.33.1\n')
            self.assertEqual(self.run_verify(asset, 'x86_64', '0.1.129', rmap)['status'], 'PASS')
            rmap['bin/lmvideo'] = (dyn, 'Name: GLIBC_2.34.1\n')
            with self.assertRaisesRegex(ValueError, r'glibc floor exceeded by bin/lmvideo'):
                self.run_verify(asset, 'x86_64', '0.1.129', rmap)

    def test_rejects_outer_launcher_abi_closure_and_arch_violations(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = build_sfx(Path(tmp) / 'lmvideo-linux-x64')
            rmap = self.default_readelf_map()
            dyn, ver = rmap['launcher']
            rmap['launcher'] = (dyn, ver + 'Name: GLIBC_ABI_DT_RELR\n')
            with self.assertRaisesRegex(ValueError, r'newer glibc loader ABI in lmvideo-linux-x64'):
                self.run_verify(asset, 'x86_64', '0.1.129', rmap)

            rmap = self.default_readelf_map()
            rmap['launcher'] = (
                '0x0000000000000001 (NEEDED) Shared library: [libgcc_s.so.1]\n',
                ver,
            )
            with self.assertRaisesRegex(ValueError, r'incomplete closure: libgcc_s\.so\.1'):
                self.run_verify(asset, 'x86_64', '0.1.129', rmap)

            rmap = self.default_readelf_map()
            rmap['launcher'] = (
                dyn + '0x000000000000001d (RUNPATH) Library runpath: [/usr/local/lib]\n',
                ver,
            )
            with self.assertRaisesRegex(ValueError, r'nonrelocated search path'):
                self.run_verify(asset, 'x86_64', '0.1.129', rmap)

            wrong_arch = build_sfx(
                Path(tmp) / 'wrong-arch',
                arch='x86_64',
                launcher_bytes=fake_elf(183, 'launcher'),
            )
            with self.assertRaisesRegex(ValueError, r'mixed ELF architecture'):
                self.run_verify(wrong_arch, 'x86_64', '0.1.129', self.default_readelf_map())

            non_elf = build_sfx(
                Path(tmp) / 'non-elf',
                arch='x86_64',
                launcher_bytes=b'#!/bin/sh\necho hi\n',
            )
            with self.assertRaisesRegex(ValueError, r'invalid ELF binary'):
                self.run_verify(non_elf, 'x86_64', '0.1.129', self.default_readelf_map())


if __name__ == '__main__':
    unittest.main()
