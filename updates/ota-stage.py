#!/usr/bin/env python3
"""Verify and stage a signed Preview archive, preserving published package bytes."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

NAMES = {"aether-control", "aether-desktop", "aether-power", "aether-release",
         "aether-runtime", "aether-update"}
ARCH = {n: ("amd64" if n == "aether-control" else "all") for n in NAMES}
CHANNEL = "preview"
PIN = "1206944B41278832B3DF6568BA712D1AD1ABBC23"


def run(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing regular file: {path}")
    return path


def identity(path):
    name, version, arch = run("dpkg-deb", "-W", "--showformat=${Package}\t${Version}\t${Architecture}", str(path)).split("\t")
    if name not in NAMES or arch != ARCH[name]:
        raise ValueError("Unexpected package identity: " + path.name)
    subprocess.run(["dpkg", "--validate-version", version], check=True)
    if path.name != f"{name}_{version}_{arch}.deb":
        raise ValueError("Package filename does not match identity: " + path.name)
    return name, version, arch


def verify_key(key, pin):
    with tempfile.TemporaryDirectory() as home:
        output = run("gpg", "--batch", "--no-options", "--homedir", home,
                     "--with-colons", "--show-keys", str(regular(key)))
    primaries, waiting = [], False
    for line in output.splitlines():
        fields = line.split(":")
        if fields[0] == "pub":
            waiting = True
        elif fields[0] in ("sub", "sec", "ssb"):
            waiting = False
        elif fields[0] == "fpr" and waiting:
            primaries.append(fields[9])
            waiting = False
    if primaries != [pin]:
        raise ValueError("Public signing key does not match the pinned fingerprint")


def verify_site(site, pin):
    key = site / "aether-release.gpg"
    verify_key(key, pin)
    dist = site / "dists" / CHANNEL
    with tempfile.TemporaryDirectory() as temp:
        signed = Path(temp) / "signed-release"
        subprocess.run(["gpgv", "--keyring", str(key.resolve()), "--output", str(signed),
                        str(regular(dist / "InRelease"))], check=True)
        data = signed.read_text()
    if "Suite: preview\n" not in data or "Codename: preview\n" not in data:
        raise ValueError("Wrong suite in signed Release")
    # Verify both variants of the package index against signed SHA256 metadata.
    expected = {}
    in_hashes = False
    for line in data.splitlines():
        if line == "SHA256:":
            in_hashes = True
            continue
        if not in_hashes:
            continue
        if not line.startswith(" "):
            break
        sha, size, name = line.split()
        if name in expected:
            raise ValueError("Duplicate signed hash entry")
        expected[name] = (sha, int(size))
    for filename in ("Packages", "Packages.gz"):
        relative = "main/binary-amd64/" + filename
        path = regular(dist / relative)
        if expected.get(relative) != (digest(path), path.stat().st_size):
            raise ValueError("Signed index checksum mismatch: " + relative)
    packages = dist / "main/binary-amd64/Packages"
    if gzip.decompress((packages.parent / "Packages.gz").read_bytes()) != packages.read_bytes():
        raise ValueError("Compressed index differs")
    rows = {}
    for paragraph in packages.read_text().strip().split("\n\n"):
        if not paragraph.strip():
            continue
        fields = {}
        for line in paragraph.splitlines():
            if line and not line[0].isspace():
                k, v = line.split(": ", 1)
                if k in fields:
                    raise ValueError("Duplicate package metadata field")
                fields[k] = v
        name, version, arch = fields["Package"], fields["Version"], fields["Architecture"]
        relative = f"pool/preview/{name}_{version}_{arch}.deb"
        if fields["Filename"] != relative or not re.fullmatch(r"pool/preview/[A-Za-z0-9.+~_-]+\.deb", relative):
            raise ValueError("Unsafe or unexpected package path")
        path = regular(site / relative)
        if (fields["SHA256"], int(fields["Size"])) != (digest(path), path.stat().st_size):
            raise ValueError("Package bytes differ from signed index: " + relative)
        if identity(path) != (name, version, arch):
            raise ValueError("Package metadata differs from index")
        if (name, version) in rows:
            raise ValueError("Duplicate package version")
        rows[name, version] = path
    if {p.name for p in (site / "pool/preview").glob("*.deb")} != {p.name for p in rows.values()}:
        raise ValueError("Unindexed packages in Preview pool")
    return rows


def verify_bundle(directory, version):
    files = sorted(directory.glob("*.deb"))
    checksums = {}
    for line in regular(directory / "SHA256SUMS").read_text().splitlines():
        sha, filename = line.split(None, 1)
        filename = filename.lstrip("*").removeprefix("./")
        if filename in checksums or not re.fullmatch(r"[a-f0-9]{64}", sha):
            raise ValueError("Invalid bundle checksums")
        checksums[filename] = sha
    found = {}
    for path in files:
        regular(path)
        name, ver, arch = identity(path)
        if ver != version or name in found or checksums.get(path.name) != digest(path):
            raise ValueError("Bundle has inconsistent package versions or bytes")
        found[name] = path
    if set(found) != NAMES or set(checksums) != {p.name for p in files}:
        raise ValueError("Exactly six checksummed packages are required")
    subprocess.run([sys.executable, "-I", str(Path(__file__).resolve().parents[1] /
                   "build-tools/validate-upgrade.py"), str(directory), version], check=True)
    return found


def prepare(site, directory, version, pin, initialize=False):
    bundle = verify_bundle(directory, version)
    verify_key(site / "aether-release.gpg", pin)
    current = {} if initialize else verify_site(site, pin)
    if initialize and (site / "dists/preview").exists():
        raise ValueError("Cannot initialize an existing Preview archive")
    for (_, old) in current:
        if subprocess.run(["dpkg", "--compare-versions", old, "gt", version]).returncode == 0:
            raise ValueError("Refusing to publish an older release")
    matching = {name for name, old in current if old == version}
    if matching and matching != NAMES:
        raise ValueError("Partial coordinated release already exists")
    with tempfile.TemporaryDirectory() as temp:
        selected = Path(temp)
        for name, path in bundle.items():
            # A rerun refreshes signed metadata but never replaces an existing version.
            original = current.get((name, version))
            if original:
                if digest(original) != digest(path):
                    print(f"Retaining published bytes for {name} {version}; bump VERSION for changes")
                path = original
            import shutil
            shutil.copyfile(path, selected / path.name)
        subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("make-repository.py")),
                        str(site), CHANNEL, str(selected), pin], check=True)
    result = verify_site(site, pin)
    if not NAMES <= {name for name, ver in result if ver == version}:
        raise ValueError("New release missing after signing")
    for identity_, original in current.items():
        if identity_ not in result or result[identity_] != original:
            raise ValueError("Existing package disappeared")
    print("Signed Preview index and every indexed package verified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("packages", type=Path)
    parser.add_argument("version")
    parser.add_argument("--fingerprint", default=PIN)
    parser.add_argument("--initialize-test", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    a = parser.parse_args()
    if a.initialize_test and a.fingerprint == PIN:
        parser.error("Test initialization must use a disposable key")
    if not re.fullmatch(r"[0-9A-F]{40}", a.fingerprint):
        parser.error("Invalid fingerprint")
    site = a.site.resolve()
    try:
        if a.verify_only:
            rows = verify_site(site, a.fingerprint)
            print(f"Verified {len(rows)} signed package entries")
        else:
            prepare(site, a.packages.resolve(), a.version, a.fingerprint, a.initialize_test)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print("OTA validation failed: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
