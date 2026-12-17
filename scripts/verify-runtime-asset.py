#!/usr/bin/env python3
"""Inspect the downloaded SFX launcher and payload, including every ELF, without executing it."""
import argparse, hashlib, io, json, re, struct, subprocess, tarfile, tempfile
from pathlib import Path, PurePosixPath

GLIBC_FLOOR = (2, 34, 0)
SYSTEM = {
    'libc.so.6',
    'libm.so.6',
    'libdl.so.2',
    'libpthread.so.0',
    'librt.so.1',
    'libresolv.so.2',
    'ld-linux-x86-64.so.2',
    'ld-linux-aarch64.so.1',
}


def parse_glibc_version(version):
    parts = tuple(int(part) for part in version.split('.'))
    return parts + (0,) * (3 - len(parts))


def format_glibc_version(version):
    if version == (0, 0, 0):
        return None
    return '.'.join(map(str, version[:2] if version[2] == 0 else version))


def check_elf(name, data, machine, probe, bundled_files=None):
    if len(data) < 20 or not data.startswith(b'\x7fELF'):
        raise ValueError('invalid ELF binary: ' + name)
    if data[4:6] != b'\x02\x01' or struct.unpack_from('<H', data, 18)[0] != machine:
        raise ValueError('mixed ELF architecture')
    probe.write_bytes(data)
    dynamic = subprocess.check_output(['readelf', '-d', str(probe)], text=True)
    versions = subprocess.check_output(['readelf', '--version-info', str(probe)], text=True)
    highest = (0, 0, 0)
    for v in re.findall(r'GLIBC_(\d+\.\d+(?:\.\d+)?)', versions):
        parsed = parse_glibc_version(v)
        if parsed > highest:
            highest = parsed
        if parsed > GLIBC_FLOOR:
            raise ValueError('glibc floor exceeded by ' + name)
    if 'GLIBC_ABI_DT_RELR' in versions:
        raise ValueError('newer glibc loader ABI in ' + name)
    for rpath in re.findall(r'\((?:RUNPATH|RPATH)\).*?\[(.*?)\]', dynamic):
        if any(not p.startswith('$ORIGIN') for p in rpath.split(':')):
            raise ValueError('nonrelocated search path')
    for dependency in re.findall(r'\(NEEDED\).*?\[(.*?)\]', dynamic):
        if dependency in SYSTEM:
            continue
        if bundled_files is None or 'lib/' + dependency not in bundled_files:
            raise ValueError('incomplete closure: ' + dependency)
    return highest


def verify(asset, arch, version):
    asset_size = asset.stat().st_size
    if asset_size < 96:
        raise ValueError('invalid runtime footer')
    with asset.open('rb') as f:
        f.seek(-96, 2)
        footer_bytes = f.read(96)
        magic, offset, size, digest = struct.unpack('<16sQQ64s', footer_bytes)
        if magic != b'LMVRT-PAYLOAD1\0\0' or offset == 0 or offset + size + 96 != asset_size:
            raise ValueError('invalid runtime footer')
        f.seek(0)
        launcher = f.read(offset)
        payload = f.read(size)
    payload_sha = hashlib.sha256(payload).hexdigest()
    if payload_sha.encode() != digest:
        raise ValueError('payload SHA mismatch')
    asset_hasher = hashlib.sha256()
    asset_hasher.update(launcher)
    asset_hasher.update(payload)
    asset_hasher.update(footer_bytes)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(payload), mode='r:gz') as tar:
        for m in tar:
            if m.isdir():
                continue
            path = PurePosixPath(m.name)
            if not m.isfile() or path.is_absolute() or '..' in path.parts or m.name in files:
                raise ValueError('unsafe runtime member')
            if m.size > 512 * 1024 * 1024:
                raise ValueError('oversized runtime member')
            files[m.name] = tar.extractfile(m).read()
    manifest = json.loads(files['MANIFEST.json'])
    if manifest['version'] != version or manifest['arch'] != arch:
        raise ValueError('runtime version/architecture mismatch')
    locked = {}
    for line in files['SHA256SUMS'].decode().splitlines():
        digest_hex, name = line.split('  ', 1)
        if name in locked or hashlib.sha256(files[name]).hexdigest() != digest_hex:
            raise ValueError('inner checksum mismatch')
        locked[name] = digest_hex
    if set(locked) != set(files) - {'SHA256SUMS'}:
        raise ValueError('unlocked runtime member')
    for name, digest_hex in manifest['files'].items():
        if hashlib.sha256(files[name]).hexdigest() != digest_hex:
            raise ValueError('manifest mismatch ' + name)
    machine = 62 if arch == 'x86_64' else 183
    count = 0
    max_glibc = (0, 0, 0)
    with tempfile.TemporaryDirectory(prefix='lmvideo-elf-verify-') as t:
        path = Path(t) / 'elf'
        max_glibc = max(max_glibc, check_elf(asset.name, launcher, machine, path))
        count += 1
        for name, data in files.items():
            if not data.startswith(b'\x7fELF'):
                continue
            max_glibc = max(max_glibc, check_elf(name, data, machine, path, files))
            count += 1
    if (
        not any('OpenImageDenoise_device_cpu.so' in n for n in files)
        or not any(n.startswith('lib/oiio/') for n in files)
        or not any(n.endswith('.tza') for n in files)
    ):
        raise ValueError('missing runtime plugin/weights')
    return {
        'status': 'PASS',
        'version': version,
        'arch': arch,
        'elfs': count,
        'files': len(files),
        'glibc_floor': format_glibc_version(GLIBC_FLOOR),
        'max_glibc': format_glibc_version(max_glibc),
        'payload_sha256': payload_sha,
        'asset_sha256': asset_hasher.hexdigest(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--asset', type=Path, required=True)
    p.add_argument('--arch', choices=['x86_64', 'arm64'], required=True)
    p.add_argument('--version', required=True)
    p.add_argument('--report', type=Path, required=True)
    a = p.parse_args()
    result = verify(a.asset, a.arch, a.version)
    a.report.parent.mkdir(parents=True, exist_ok=True)
    a.report.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS verified complete relocated', a.arch, 'runtime')


if __name__ == '__main__':
    main()
