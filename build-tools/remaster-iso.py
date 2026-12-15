#!/usr/bin/env python3
"""Repack a qualified, decoded Live root while replaying the base ISO boot data.

Run only after the package chroot is complete and its dedicated guest share is
unmounted. remaster-metadata.py supplies the numeric ownership manifest. This
script verifies the real SquashFS contents; firmware boot tests remain separate.
It does not sign a release or claim hardware qualification.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import uuid
import zlib


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()


def verify_gpt(path):
    """Check the actual primary/backup GPT, including bounds and CRCs.

    A recognized boot record alone does not prove that resized HFS/EFI
    partitions fit before the backup GPT. This checks the bytes written.
    """
    size = path.stat().st_size
    if size % 512:
        raise SystemExit('ISO size is not a whole number of 512-byte sectors')
    sectors = size // 512
    with path.open('rb') as stream:
        def header(lba):
            if not 0 < lba < sectors:
                raise SystemExit('GPT header points outside the ISO')
            stream.seek(lba * 512)
            data = stream.read(512)
            if data[:8] != b'EFI PART':
                raise SystemExit('GPT header signature is missing')
            length, checksum = struct.unpack_from('<II', data, 12)
            if not 92 <= length <= 512:
                raise SystemExit('GPT header size is invalid')
            checked = bytearray(data[:length])
            checked[16:20] = bytes(4)
            if zlib.crc32(checked) != checksum:
                raise SystemExit('GPT header CRC does not match')
            own, other, first, last = struct.unpack_from('<QQQQ', data, 24)
            table_lba, count, entry_size, table_crc = struct.unpack_from('<QIII', data, 72)
            if own != lba or not 0 < first <= last < sectors:
                raise SystemExit('GPT header bounds are invalid')
            if not 1 <= count <= 4096 or not 128 <= entry_size <= 4096 or entry_size % 8:
                raise SystemExit('GPT entry table geometry is invalid')
            table_size = count * entry_size
            table_sectors = (table_size + 511) // 512
            if not 0 < table_lba or table_lba + table_sectors > sectors:
                raise SystemExit('GPT entry table points outside the ISO')
            stream.seek(table_lba * 512)
            entries = stream.read(table_size)
            if len(entries) != table_size or zlib.crc32(entries) != table_crc:
                raise SystemExit('GPT entry table CRC does not match')
            return {'own': own, 'other': other, 'first': first, 'last': last,
                    'guid': data[56:72], 'table_lba': table_lba,
                    'table_sectors': table_sectors, 'count': count,
                    'entry_size': entry_size, 'entries': entries}

        primary = header(1)
        if primary['other'] != sectors - 1:
            raise SystemExit('Backup GPT is not at the end of the complete ISO')
        backup = header(primary['other'])
        if backup['other'] != 1:
            raise SystemExit('Backup GPT does not point to the primary header')
        for field in ('first', 'last', 'guid', 'count', 'entry_size', 'entries'):
            if primary[field] != backup[field]:
                raise SystemExit('Primary and backup GPT differ: ' + field)
        if (primary['table_lba'] + primary['table_sectors'] > primary['first']
                or backup['table_lba'] <= primary['last']
                or backup['table_lba'] + backup['table_sectors'] > backup['own']):
            raise SystemExit('GPT entry arrays overlap the usable partition range')
        partitions = []
        for index in range(primary['count']):
            offset = index * primary['entry_size']
            entry = primary['entries'][offset:offset + primary['entry_size']]
            if entry[:16] == bytes(16):
                continue
            first, last = struct.unpack_from('<QQ', entry, 32)
            if not primary['first'] <= first <= last <= primary['last']:
                raise SystemExit('GPT partition lies outside the usable range')
            partitions.append({'number': index + 1, 'first_lba': first, 'last_lba': last,
                               'type_guid': str(uuid.UUID(bytes_le=entry[:16])),
                               'name': entry[56:128].decode('utf-16le').rstrip('\0')})
        ordered = sorted(partitions, key=lambda item: item['first_lba'])
        if any(a['last_lba'] >= b['first_lba'] for a, b in zip(ordered, ordered[1:])):
            raise SystemExit('GPT partitions overlap')
        if sum(item['type_guid'] == 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'
               for item in partitions) != 1:
            raise SystemExit('Expected exactly one GPT EFI system partition')
    return {'status': 'PASS', 'sector_size': 512, 'sectors': sectors,
            'primary_header_crc': 'PASS', 'backup_header_crc': 'PASS',
            'partition_array_crcs': 'PASS', 'nonoverlapping_partitions': 'PASS',
            'backup_at_end_of_image': True, 'partitions': partitions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rootfs', required=True, type=Path)
    parser.add_argument('--metadata', required=True, type=Path,
                        help='Pseudo file created by remaster-metadata.py decode')
    parser.add_argument('--base-iso', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--tools', type=Path,
                        help='Optional extracted Debian prefix containing squashfs-tools and xorriso')
    args = parser.parse_args()
    project = Path(__file__).resolve().parent.parent
    root = args.rootfs.resolve()
    output = args.output.resolve()
    partial = output.with_name(output.name + '.partial')
    stage = args.staging.resolve()
    evidence = args.evidence.resolve()
    base = args.base_iso.resolve()
    if (root == Path('/') or args.rootfs.is_symlink() or args.output.is_symlink()
            or output.exists() or partial.exists() or partial.is_symlink() or stage.exists()):
        raise SystemExit('Use a disposable decoded root and new output/staging paths')
    version = (project / 'VERSION').read_text().strip()
    expected_deb_version = version.replace('-rc.', '~rc')
    proof = root / 'usr/share/aether/build/image-remaster'
    provenance = json.loads((proof / 'provenance.json').read_text())
    verification = json.loads((proof / 'image-verification.json').read_text())
    for field in ('image_package_install', 'dpkg_audit', 'apt_dependency_check', 'native_libraries'):
        if verification.get(field) != 'PASS':
            raise SystemExit('The real package chroot has not passed: ' + field)
    if provenance['release'] != version or verification['release'] != version:
        raise SystemExit('Release metadata mismatch')
    if len(verification['component_versions']) != 6 or set(verification['component_versions'].values()) != {expected_deb_version}:
        raise SystemExit('All six components must have the intended package version')
    if (root / 'usr/sbin/policy-rc.d').exists():
        raise SystemExit('Temporary image service policy remains')
    if sha256(base) != provenance['base_iso_sha256']:
        raise SystemExit('The base ISO differs from its verified provenance')
    if (root / 'etc/machine-id').read_bytes() or list((root / 'home').iterdir()):
        raise SystemExit('Image machine identity or user homes were not cleaned')
    if (root / 'usr/share/aether/package-manifest.tsv').read_bytes() != (proof / 'package-manifest.tsv').read_bytes():
        raise SystemExit('The public package manifest differs from the verified image manifest')
    records = json.loads(args.metadata.with_suffix('.json').read_text())
    expected = {item['path']: item for item in records}
    specification = importlib.util.spec_from_file_location('metadata', project / 'build-tools/remaster-metadata.py')
    metadata = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(metadata)
    nodes = metadata.paths(root)
    if {str(path.relative_to(root)) for path in nodes} != expected.keys():
        raise SystemExit('Root paths changed after the ownership manifest was recorded')
    for path in nodes:
        name = str(path.relative_to(root))
        attributes = os.listxattr(path, follow_symlinks=False)
        if attributes:
            raise SystemExit('Unexpected xattrs remain: ' + name + ': ' + str(attributes))
        if path.lstat().st_mode != expected[name]['mode']:
            raise SystemExit('Root mode changed after metadata conversion: ' + name)
        if path.is_symlink() and os.readlink(path) != expected[name]['target']:
            raise SystemExit('Symlink changed after metadata conversion: ' + name)
    evidence.mkdir(parents=True, exist_ok=True)
    stage.mkdir(parents=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    prefix = args.tools.resolve() if args.tools else None
    if prefix:
        env['LD_LIBRARY_PATH'] = str(prefix / 'usr/lib/x86_64-linux-gnu')

    def tool(name):
        value = str(prefix / 'usr/bin' / name) if prefix else shutil.which(name)
        if not value:
            raise SystemExit('Missing build tool: ' + name)
        return value

    def run(command, log=None):
        print('RUN', ' '.join(map(str, command)), flush=True)
        result = subprocess.run(list(map(str, command)), env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if log:
            (evidence / log).write_text(result.stdout)
        if result.returncode:
            print(result.stdout[-10000:], flush=True)
            raise SystemExit('Build command failed: ' + str(result.returncode))
        return result.stdout

    def iso_file_hash(iso, name):
        readback = run([tool('xorriso'), '-osirrox', 'on', '-indev', iso,
                        '-concat', 'pipe', 'AETHER_HASH', '/usr/bin/sha256sum',
                        'AETHER_HASH', '/' + name])
        found = re.findall(r'^([a-f0-9]{64})\s+-\s*$', readback, re.M)
        if len(found) != 1:
            raise SystemExit('Unable to read ISO file checksum: ' + name)
        return found[0]

    def boot_uuid(iso, log):
        commands = run([tool('xorriso'), '-hfsplus', 'on', '-indev', iso,
                        '-report_el_torito', 'cmd', '-rollback_end'], log)
        found = re.findall(r"^-volume_date uuid '([0-9]{16})'\s*$", commands, re.M)
        if len(found) != 1:
            raise SystemExit('Unable to identify the ISO UUID used by GRUB')
        return found[0]

    (stage / 'live').mkdir()
    (stage / 'boot/grub').mkdir(parents=True)
    (stage / 'AETHER_OS').write_text('Aether OS ' + version + ' amd64\n')
    (stage / 'boot/grub/grub.cfg').write_text((project / 'build-tools/grub.cfg.in').read_text().replace('@VERSION@', version))
    quickstart = (project / 'docs/QUICKSTART.it.md').read_text().replace('1.0.0-rc.1', version)
    (stage / 'LEGGIMI.txt').write_text(quickstart +
        '\n\nQuesta immagine contiene Aether OS ' + version + '.\n'
        'Canale aggiornamenti Aether: preview, verificato con la chiave pubblica esistente.\n'
        'La classificazione release candidate resta valida: autonomia, sospensione e driver\n'
        'devono essere qualificati sul computer reale. Nessuna promessa di consumo zero.\n')
    shutil.copyfile(proof / 'package-manifest.tsv', stage / 'live/package-manifest.tsv')
    disk_size = subprocess.check_output(['du', '-sx', '--block-size=1', str(root)], text=True).split()[0]
    (stage / 'live/filesystem.size').write_text(disk_size + '\n')
    squash = stage / 'live/filesystem.squashfs'
    root_record = expected['.']
    excluded = ('proc/', 'sys/', 'dev/', 'run/', 'tmp/', 'aether-source/', 'workspace/',
                'var/cache/apt/archives/', 'var/lib/apt/lists/')
    run([tool('mksquashfs'), root, squash, '-comp', 'zstd', '-Xcompression-level', '15',
         '-b', '1M', '-noappend', '-processors', '2', '-no-progress', '-no-xattrs',
         '-pf', args.metadata.resolve(), '-root-uid', str(root_record['uid']),
         '-root-gid', str(root_record['gid']), '-root-mode', oct(stat.S_IMODE(root_record['mode']))[2:],
         '-root-time', str(root_record['mtime_ns'] // 1000000000),
         '-wildcards', '-e', *[name + '*' for name in excluded]], 'mksquashfs.log')
    listing_file = evidence / 'image-file-metadata.txt'
    listing_file.write_text(run([tool('unsquashfs'), '-lln', '-full-precision', '-UTC', squash]))
    actual = metadata.read_listing(listing_file)
    included = {name: record for name, record in expected.items() if not name.startswith(excluded)}
    if actual.keys() != included.keys():
        raise SystemExit('SquashFS path mismatch: missing=' + str(sorted(included.keys()-actual.keys())[:10]) +
                         ' extra=' + str(sorted(actual.keys()-included.keys())[:10]))
    for name, original in included.items():
        readback = actual[name]
        for field in ('uid', 'gid', 'mode'):
            if readback[field] != original[field]:
                raise SystemExit('SquashFS metadata mismatch: ' + name + ': ' + field)
        if readback['mtime'] != original['mtime_ns'] // 1000000000:
            raise SystemExit('SquashFS timestamp mismatch: ' + name)
        if stat.S_ISLNK(original['mode']) and readback['target'] != original['target']:
            raise SystemExit('SquashFS link mismatch: ' + name)
    summary = run([tool('unsquashfs'), '-s', squash], 'squashfs-superblock.log')
    if 'Xattrs are not stored' not in summary:
        raise SystemExit('Final SquashFS unexpectedly stores xattrs')
    payload_checks = {}
    for name in ('usr/bin/aether-control', 'var/lib/dpkg/status', 'usr/share/aether/version',
                 'usr/share/aether/package-manifest.tsv',
                 'usr/share/keyrings/aether-release.gpg', 'etc/aether-update/remote.json',
                 'etc/apt/sources.list.d/aether-release.sources', 'usr/share/calamares/aether/installer.py',
                 'etc/calamares/branding/aether/branding.desc'):
        contents = subprocess.check_output([tool('unsquashfs'), '-cat', str(squash), name], env=env)
        digest = hashlib.sha256(contents).hexdigest()
        if digest != sha256(root / name):
            raise SystemExit('SquashFS payload mismatch: ' + name)
        payload_checks[name] = digest
    original_sums = run([tool('xorriso'), '-osirrox', 'on', '-indev', base, '-concat', 'overwrite', '-', '/SHA256SUMS'])
    checksums = {}
    for line in original_sums.splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})\s+\./(.+)', line)
        if match:
            checksums[match.group(2)] = match.group(1)
    if 'live/filesystem.squashfs' not in checksums or 'live/initrd.img' not in checksums:
        raise SystemExit('Base ISO integrity manifest was not read')
    original_uuid = boot_uuid(base, 'base-boot-commands.log')
    # These images contain GRUB's original ISO UUID and must remain byte-identical.
    # The BIOS El Torito image is deliberately patched by xorriso with new LBAs.
    for name in ('efi.img', 'System/Library/CoreServices/boot.efi'):
        checksums[name] = iso_file_hash(base, name)
    replacements = sorted(path for path in stage.rglob('*') if path.is_file())
    for path in replacements:
        checksums[str(path.relative_to(stage))] = sha256(path)
    (stage / 'SHA256SUMS').write_text(''.join(digest + '  ./' + name + '\n' for name, digest in sorted(checksums.items())))
    replacements.append(stage / 'SHA256SUMS')
    volid = re.sub('[^A-Z0-9_]', '_', 'AETHER_OS_' + version.upper())[:32]
    # Match the single-session layout used by grub-mkrescue/mkisofs. Native
    # xorriso's emulated session-history prefix corrupts GPT geometry when this
    # HFS+/EFI hybrid is rewritten (observed: 80 overlapping 512-byte sectors).
    # HFS+ must be enabled before loading to retain existing AAIP blessings.
    # Replay follows all mappings and then the new volume identity is applied.
    command = [tool('xorriso'), '-abort_on', 'FAILURE', '-hfsplus', 'on',
               '-indev', base, '-outdev', partial, '-uid', '0', '-gid', '0']
    for path in replacements:
        command.extend(['-map', path, '/' + str(path.relative_to(stage))])
    command.extend(['-boot_image', 'any', 'replay', '-compliance', 'no_emul_toc',
                    '-padding', 'included', '-volid', volid,
                    '-publisher', 'Aether OS project',
                    '-application_id', 'Aether OS ' + version + ' Live', '-end'])
    run(command, 'xorriso-repack.log')
    boot = run([tool('xorriso'), '-indev', partial, '-report_el_torito', 'plain',
                '-report_system_area', 'plain'], 'image-boot-records.log')
    for token in ('BIOS  y', 'UEFI  y', 'grub2-mbr', 'GPT', 'APM', '/efi.img', '/boot/grub/i386-pc/eltorito.img'):
        if token not in boot:
            raise SystemExit('Expected boot record missing: ' + token)
    gpt = verify_gpt(partial)
    (evidence / 'image-gpt-verification.json').write_text(json.dumps(gpt, indent=2) + '\n')
    if boot_uuid(partial, 'image-boot-commands.log') != original_uuid:
        raise SystemExit('The ISO UUID embedded in the original GRUB images changed')
    blessing = run([tool('xorriso'), '-hfsplus', 'on', '-indev', partial,
                    '-find', '/', '-has_hfs_bless', 'intel_bootfile', '-exec', 'lsdl', '--', '-rollback_end'],
                   'image-hfs-blessing.log')
    if '/System/Library/CoreServices/boot.efi' not in blessing:
        raise SystemExit('The base HFS Intel boot-file blessing was not preserved')
    verified = {}
    for name, digest in checksums.items():
        found = iso_file_hash(partial, name)
        if found != digest:
            raise SystemExit('Final ISO content verification failed: ' + name + ': ' + found)
        verified[name] = digest
    digest = sha256(partial)
    # Publish only a completely written and verified ISO. link() refuses to
    # replace a destination which appeared during the build.
    with partial.open('rb') as stream:
        os.fsync(stream.fileno())
    os.link(partial, output)
    partial.unlink()
    output.with_suffix('.iso.sha256').write_text(digest + '  ' + output.name + '\n')
    shutil.copyfile(stage / 'live/package-manifest.tsv', output.with_name(output.stem + '-packages.tsv'))
    result = {'release': version, 'iso': output.name, 'bytes': output.stat().st_size, 'sha256': digest,
              'base_iso_sha256': provenance['base_iso_sha256'], 'volume_id': volid,
              'package_chroot': verification, 'squashfs_metadata_paths_verified': len(actual),
              'payload_sha256': payload_checks, 'iso_manifest_files_verified': verified,
              'internal_virtfs_xattrs': False, 'bios_uefi_boot_records': 'PASS',
              'gpt_validation': gpt,
              'grub_iso_uuid_preserved': original_uuid, 'hfs_intel_boot_blessing': 'PASS',
              'iso_write_policy': 'Single session, no emulated TOC, included padding; published after verification',
              'firmware_boot_test': 'PENDING', 'hardware_qualification': False,
              'source_commit': provenance['component_source_commit'],
              'installer_source_commit': provenance.get('installer_source_commit'),
              'installer_source_sha256': provenance.get('installer_source_sha256')}
    result_path = output.with_name(output.stem + '-ISO-VALIDATION.json')
    result_path.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'iso': str(output), 'sha256': digest, 'bytes': output.stat().st_size,
                      'validation': str(result_path)}, indent=2), flush=True)


if __name__ == '__main__':
    main()
