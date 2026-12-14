#!/usr/bin/env python3
"""Preserve SquashFS metadata through an unprivileged QEMU mapped-xattr share.

This only converts a disposable extracted root tree. It never changes ownership
on the host. A guest performs package scripts as real root; mksquashfs uses the
returned numeric ownership manifest. QEMU's mapped-xattr wire format is LE32 for
uid/gid/mode and LE64 for rdev (hw/9pfs/9p-local.c).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
from pathlib import Path
import re
import stat
import struct

ATTRS = {'uid': ('user.virtfs.uid', '<I'), 'gid': ('user.virtfs.gid', '<I'),
         'mode': ('user.virtfs.mode', '<I'), 'rdev': ('user.virtfs.rdev', '<Q')}
TYPES = {'-': stat.S_IFREG, 'd': stat.S_IFDIR, 'l': stat.S_IFLNK,
         'c': stat.S_IFCHR, 'b': stat.S_IFBLK, 'p': stat.S_IFIFO, 's': stat.S_IFSOCK}


def mode_number(value):
    if len(value) != 10 or value[0] not in TYPES:
        raise ValueError('Unsupported file mode: ' + value)
    mode = TYPES[value[0]]
    for i, bit in enumerate((0o400, 0o200, 0o100, 0o40, 0o20, 0o10, 0o4, 0o2, 0o1), 1):
        if value[i] in ('r', 'w', 'x', 's', 't'):
            mode |= bit
    if value[3] in 'sS': mode |= stat.S_ISUID
    if value[6] in 'sS': mode |= stat.S_ISGID
    if value[9] in 'tT': mode |= stat.S_ISVTX
    return mode


def read_listing(path):
    result = {}
    pattern = re.compile(r'^(\S{10}) (\d+)/(\d+)\s+(\d+) (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) squashfs-root(?:/(.*))?$')
    for line in path.read_text().splitlines():
        match = pattern.fullmatch(line)
        if not match:
            raise ValueError('Unrecognized SquashFS metadata line: ' + line[:200])
        permissions, uid, gid, size, stamp, name = match.groups()
        name = name or '.'
        target = None
        if permissions.startswith('l'):
            name, marker, target = name.partition(' -> ')
            if not marker: raise ValueError('Missing symlink target')
        if Path(name).is_absolute() or '..' in Path(name).parts or name in result:
            raise ValueError('Unsafe or duplicate path in filesystem listing')
        result[name] = {'uid': int(uid), 'gid': int(gid), 'mode': mode_number(permissions),
                        'rdev': 0, 'size': int(size), 'target': target,
                        'mtime': int(dt.datetime.fromisoformat(stamp).replace(tzinfo=dt.timezone.utc).timestamp())}
    return result


def checked_root(root):
    root = root.absolute()
    if root.is_symlink() or root.resolve() == Path('/') or not (root/'etc/debian_version').is_file():
        raise ValueError('Supply a disposable extracted Debian image root')
    return root


def paths(root):
    result = [root]
    for directory, directories, files in os.walk(root, followlinks=False):
        base = Path(directory)
        result.extend(base / name for name in sorted(directories + files))
    return result


def encode(root, listing, report):
    entries = read_listing(listing)
    nodes = paths(root)
    present = {str(p.relative_to(root)) for p in nodes}
    missing = entries.keys() - present
    if missing:
        raise ValueError('Extraction is incomplete: ' + ', '.join(sorted(missing)[:10]))
    counts = collections.Counter()
    owners = collections.Counter()
    timestamps = {}
    prepared = []
    for path in nodes:
        name = str(path.relative_to(root))
        info = path.lstat()
        timestamps[name] = info.st_mtime_ns
        present_attrs = set(os.listxattr(path, follow_symlinks=False))
        mapped_attrs = {item[0] for item in ATTRS.values()}
        encoded = bool(present_attrs & mapped_attrs)
        if encoded and not mapped_attrs.issubset(present_attrs):
            raise ValueError('Incomplete mapped metadata: ' + name)
        mapped = {field: struct.unpack(layout, os.getxattr(path, attribute))[0]
                  for field, (attribute, layout) in ATTRS.items()} if encoded else None
        original = entries.get(name)
        if original is None:
            # Files created by the image build before encoding are root-owned.
            original = mapped or {'uid': 0, 'gid': 0, 'mode': info.st_mode, 'rdev': info.st_rdev,
                        'mtime': int(info.st_mtime), 'target': os.readlink(path) if path.is_symlink() else None}
        mode = original['mode']
        physical_mode = mapped['mode'] if encoded else info.st_mode
        if stat.S_IFMT(mode) != stat.S_IFMT(physical_mode):
            raise ValueError('File type differs from source metadata: ' + name)
        if encoded and any(mapped[field] != original[field] for field in ATTRS):
            raise ValueError('Mapped metadata differs from source: ' + name)
        if stat.S_ISLNK(mode):
            target = os.fsdecode(path.read_bytes()) if encoded else os.readlink(path)
            if original.get('target', target) != target:
                raise ValueError('Symlink target differs from source: ' + name)
            counts['symlinks'] += 1
        elif stat.S_ISDIR(mode):
            counts['directories'] += 1
        elif stat.S_ISREG(mode):
            counts['files'] += 1
        else:
            raise ValueError('Special files must be excluded from a Live root: ' + name)
        prepared.append((path, original, encoded))
        owners[str(original['uid']) + ':' + str(original['gid'])] += 1
    # Validate the entire source before changing any path. An interrupted run
    # can resume because complete mapped records are checked against the source.
    for path, original, encoded in prepared:
        mode = original['mode']
        if stat.S_ISLNK(mode) and not encoded:
            target = os.readlink(path)
            path.unlink()
            path.write_bytes(os.fsencode(target))
        # QEMU opens files as the host user, while guest access is checked from
        # the mapped mode. Keep the host owner able to update every guest file.
        # A read-only original file also needs write access before setxattr.
        path.chmod(0o700 if stat.S_ISDIR(mode) else 0o600)
        for field, (attribute, layout) in ATTRS.items():
            os.setxattr(path, attribute, struct.pack(layout, original[field]), follow_symlinks=False)
    for path in reversed(nodes):
        stamp = timestamps[str(path.relative_to(root))]
        os.utime(path, ns=(stamp, stamp), follow_symlinks=False)
    report.write_text(json.dumps({'operation': 'encode', 'entries': len(nodes),
        'original_entries': len(entries), 'counts': counts, 'owners': owners}, indent=2) + '\n')


def escaped(name):
    if '\n' in name or '\r' in name or '\x00' in name:
        raise ValueError('Unrepresentable pseudo-file name')
    return name.replace('\\', '\\\\').replace(' ', '\\ ').replace('\t', '\\\t')


def decode(root, manifest, report):
    nodes = paths(root)
    records = []
    for path in nodes:
        if path.is_symlink():
            raise ValueError('Unexpected physical symlink in mapped share: ' + str(path))
        attributes = set(os.listxattr(path, follow_symlinks=False))
        unexpected = attributes - {item[0] for item in ATTRS.values()}
        if unexpected:
            raise ValueError('Additional xattrs require explicit preservation: ' + str(path) + ': ' + str(sorted(unexpected)))
        entry = {'path': str(path.relative_to(root)), 'mtime_ns': path.lstat().st_mtime_ns}
        for field, (attribute, layout) in ATTRS.items():
            try:
                entry[field] = struct.unpack(layout, os.getxattr(path, attribute, follow_symlinks=False))[0]
            except OSError:
                if field == 'rdev': entry[field] = 0
                else: raise ValueError('Missing mapped metadata: ' + str(path) + ': ' + attribute)
        mode = entry['mode']
        if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
            raise ValueError('Unexpected persistent special file in root image: ' + entry['path'])
        if stat.S_ISLNK(mode):
            entry['target'] = os.fsdecode(path.read_bytes())
        records.append(entry)
    # All metadata is validated before mutating any path.
    counts = collections.Counter()
    for path, entry in zip(nodes, records):
        mode = entry['mode']
        for attribute in os.listxattr(path, follow_symlinks=False):
            os.removexattr(path, attribute, follow_symlinks=False)
        if stat.S_ISLNK(mode):
            path.unlink()
            os.symlink(entry['target'], path)
            counts['symlinks'] += 1
        else:
            path.chmod(stat.S_IMODE(mode))
            counts['directories' if stat.S_ISDIR(mode) else 'files'] += 1
    for path, entry in reversed(list(zip(nodes, records))):
        os.utime(path, ns=(entry['mtime_ns'], entry['mtime_ns']), follow_symlinks=False)
    # Numeric pseudo metadata gives the final SquashFS the guest ownership;
    # no host chown or virtual-root workaround is required.
    definitions = []
    for entry in records:
        if entry['path'] == '.':
            continue  # Supply explicit -root-uid/-root-gid to mksquashfs.
        name = escaped(entry['path'])
        definitions.append(f"{name} m {stat.S_IMODE(entry['mode']):o} {entry['uid']} {entry['gid']}")
    manifest.write_text('\n'.join(definitions) + '\n')
    manifest.with_suffix('.json').write_text(json.dumps(records, ensure_ascii=True) + '\n')
    report.write_text(json.dumps({'operation': 'decode', 'entries': len(records), 'counts': counts,
        'owners': dict(collections.Counter(str(x['uid']) + ':' + str(x['gid']) for x in records))}, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('encode', 'decode'))
    parser.add_argument('root', type=Path)
    parser.add_argument('metadata', type=Path, help='SquashFS listing for encode; output pseudo manifest for decode')
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    root = checked_root(args.root)
    if args.action == 'encode': encode(root, args.metadata, args.report)
    else: decode(root, args.metadata, args.report)


if __name__ == '__main__': main()
