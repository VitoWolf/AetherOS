#!/usr/bin/env python3
"""Enroll a new image in the pinned public Preview repository, without signing keys."""
# SPDX-License-Identifier: GPL-3.0-or-later
import argparse
import datetime as dt
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE = "https://vitowolf.github.io/AetherOS"
PIN = "1206944B41278832B3DF6568BA712D1AD1ABBC23"
CHANNEL = "preview"
MAX_METADATA = 1024 * 1024
MAX_INDEX = 16 * 1024 * 1024
COMPONENTS = {"aether-release", "aether-runtime", "aether-power", "aether-desktop",
              "aether-control", "aether-update"}
PUBLIC_FILES = ("usr/share/keyrings/aether-release.gpg",
                "etc/apt/sources.list.d/aether-release.sources", "etc/aether-update/remote.json")
SAFE_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C.UTF-8"}


class EnrollmentError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        raise EnrollmentError("The pinned public repository must not redirect its downloads")


def download(relative, limit):
    if relative not in ("aether-release.gpg", "dists/preview/InRelease",
                        "dists/preview/main/binary-amd64/Packages"):
        raise EnrollmentError("Unsupported public repository path")
    url = BASE + "/" + relative
    request = Request(url, headers={"User-Agent": "Aether-ISO-public-enrollment",
                                   "Cache-Control": "no-cache"})
    with build_opener(NoRedirect()).open(request, timeout=30) as response:
        actual = urlsplit(response.geturl())
        expected = urlsplit(url)
        if actual != expected or actual.scheme != "https":
            raise EnrollmentError("Unexpected public repository download URL")
        data = response.read(limit + 1)
    if not data or len(data) > limit:
        raise EnrollmentError("Empty or oversized public repository response")
    return data


def command(arguments):
    return subprocess.run(arguments, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, timeout=30, stdin=subprocess.DEVNULL, env=SAFE_ENV)


def verify_public_key(path, home):
    result = command(["gpg", "--batch", "--no-options", "--homedir", str(home),
                      "--with-colons", "--show-keys", str(path)])
    primary_count, fingerprints, waiting, invalid = 0, [], False, False
    for line in result.stdout.splitlines():
        row = line.split(":")
        if row[0] == "pub":
            primary_count += 1
            waiting = True
            invalid |= len(row) < 10 or row[1] in ("r", "e", "d")
        elif row[0] in ("sub", "sec", "ssb"):
            waiting = False
            invalid |= row[0] in ("sec", "ssb")
        elif row[0] == "fpr" and waiting:
            fingerprints.append(row[9] if len(row) > 9 else "")
            waiting = False
    if invalid or primary_count != 1 or fingerprints != [PIN]:
        raise EnrollmentError("The public key does not match the pinned, valid Aether signing key")


def metadata_fields(text):
    result, current = {}, None
    for line in text.splitlines():
        if line.startswith((" ", "\t")):
            if current is None:
                raise EnrollmentError("Unexpected metadata continuation")
            result[current] += "\n" + line
        else:
            key, separator, value = line.partition(":")
            if not separator or not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", key) or key in result:
                raise EnrollmentError("Invalid or duplicated repository metadata field")
            result[key] = value.strip()
            current = key
    return result


def parse_release(text, at=None):
    fields = metadata_fields(text.strip())
    expected = {"Origin": "Aether OS", "Label": "Aether OS", "Suite": CHANNEL,
                "Codename": CHANNEL, "Architectures": "amd64", "Components": "main"}
    if any(fields.get(key) != value for key, value in expected.items()):
        raise EnrollmentError("The signed Release does not identify the expected Aether Preview repository")
    now = at or dt.datetime.now(dt.timezone.utc)
    try:
        created = parsedate_to_datetime(fields["Date"])
        expiry = parsedate_to_datetime(fields["Valid-Until"])
        if (created.tzinfo is None or expiry.tzinfo is None
                or created > now + dt.timedelta(minutes=15) or expiry <= now
                or expiry <= created or expiry - created > dt.timedelta(days=180)):
            raise ValueError("Invalid lifetime")
    except (KeyError, ValueError, TypeError) as error:
        raise EnrollmentError("The signed Release is expired, future-dated or lacks a valid lifetime") from error
    checksums = {}
    for line in fields.get("SHA256", "").splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if (len(parts) != 3 or not re.fullmatch(r"[0-9a-f]{64}", parts[0])
                or not parts[1].isdigit() or parts[2] in checksums):
            raise EnrollmentError("Invalid or duplicated signed index checksum")
        checksums[parts[2]] = (parts[0], int(parts[1]))
    identity = checksums.get("main/binary-amd64/Packages")
    if identity is None or not 1 <= identity[1] <= MAX_INDEX:
        raise EnrollmentError("The signed amd64 package index is missing or oversized")
    return identity, created.isoformat(), expiry.isoformat()


def verify_index(data):
    versions = {}
    for paragraph in data.decode("utf-8").strip().split("\n\n"):
        if not paragraph.strip():
            continue
        item = metadata_fields(paragraph)
        name, version = item.get("Package"), item.get("Version", "")
        arch = "amd64" if name == "aether-control" else "all"
        if (name not in COMPONENTS or item.get("Architecture") != arch
                or not re.fullmatch(r"[0-9][A-Za-z0-9.+~_-]*", version)
                or item.get("Filename") != f"pool/{CHANNEL}/{name}_{version}_{arch}.deb"
                or not re.fullmatch(r"[0-9a-f]{64}", item.get("SHA256", ""))
                or not item.get("Size", "").isdigit() or not 1 <= int(item["Size"]) <= 256 * 1024 * 1024):
            raise EnrollmentError("Unexpected signed Aether package identity")
        identity = (name, version)
        if identity in versions:
            raise EnrollmentError("Duplicated signed Aether package version")
        versions[identity] = True
    if {name for name, _ in versions} != COMPONENTS:
        raise EnrollmentError("The signed index does not contain all six Aether components")
    return sorted({version for _, version in versions})


def authenticate(directory, fetch=download, at=None):
    key, signed, release = directory / "public.gpg", directory / "InRelease", directory / "Release"
    key.write_bytes(fetch("aether-release.gpg", MAX_METADATA))
    signed.write_bytes(fetch("dists/preview/InRelease", MAX_METADATA))
    verify_public_key(key, directory)
    result = command(["gpgv", "--homedir", str(directory), "--status-fd", "1",
                      "--keyring", str(key), "--output", str(release), str(signed)])
    valid, invalid = [], False
    rejected = {"BADSIG", "ERRSIG", "EXPSIG", "EXPKEYSIG", "REVKEYSIG", "KEYEXPIRED",
                "SIGEXPIRED", "NO_PUBKEY", "FAILURE", "NODATA"}
    for line in result.stdout.splitlines():
        if not line.startswith("[GNUPG:] "):
            continue
        fields = line.removeprefix("[GNUPG:] ").split()
        if fields:
            invalid |= fields[0] in rejected
            if fields[0] == "VALIDSIG" and len(fields) >= 10:
                valid.append(fields[1] == PIN or fields[-1] == PIN)
    if invalid or valid != [True] or not release.is_file():
        raise EnrollmentError("The signed Release was not verified against the pinned fingerprint")
    identity, created, expiry = parse_release(release.read_text(encoding="utf-8"), at=at)
    index = fetch("dists/preview/main/binary-amd64/Packages", MAX_INDEX)
    if (hashlib.sha256(index).hexdigest(), len(index)) != identity:
        raise EnrollmentError("The downloaded package index differs from its signed checksum")
    versions = verify_index(index)
    proof = {"schema_version": 1, "repository": BASE, "channel": CHANNEL, "fingerprint": PIN,
             "public_key_sha256": hashlib.sha256(key.read_bytes()).hexdigest(),
             "inrelease_sha256": hashlib.sha256(signed.read_bytes()).hexdigest(),
             "index_sha256": identity[0], "release_date": created, "valid_until": expiry,
             "verified_at": (at or dt.datetime.now(dt.timezone.utc)).isoformat(),
             "indexed_versions": versions, "scope": "public-key-and-signed-index",
             "package_payloads_verified": False, "automatic_updates_enabled": False,
             "aether_private_key_used": False}
    return key.read_bytes(), signed.read_bytes(), proof


def image_path(root, relative):
    path = root
    for part in Path(relative).parts:
        path /= part
        if path.is_symlink():
            raise EnrollmentError("Refusing a symbolic link in an image enrollment path")
    if path.exists():
        raise EnrollmentError("Refusing to overwrite an existing image enrollment file")
    return path


def validate_root(root):
    if not root.is_absolute() or root.is_symlink() or root.resolve() == Path("/"):
        raise EnrollmentError("An absolute, dedicated image rootfs is required")
    root = root.resolve(strict=True)
    if (root / "etc/debian_version").read_text().strip().split(".")[0] != "13":
        raise EnrollmentError("The image must be Debian 13")
    marker = root / "usr/share/aether/build/native-build-complete"
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[.-][A-Za-z0-9.-]+)?", marker.read_text().strip()):
        raise EnrollmentError("The image's native build has not completed")
    if not (root / "usr/bin/aether-control").is_file():
        raise EnrollmentError("The image is missing its compiled native application")
    return root


def enroll(root, key, proof):
    root = validate_root(root)
    source = (f"Types: deb\nURIs: {BASE}\nSuites: {CHANNEL}\nComponents: main\n"
              "Architectures: amd64\nSigned-By: /usr/share/keyrings/aether-release.gpg\n").encode()
    remote = (json.dumps({"url": BASE, "channel": CHANNEL, "fingerprint": PIN}) + "\n").encode()
    receipt = (json.dumps(proof, indent=2) + "\n").encode()
    payloads = list(zip(PUBLIC_FILES, (key, source, remote)))
    payloads.append(("usr/share/aether/build/ota-enrollment.json", receipt))
    destinations = [(image_path(root, name), data) for name, data in payloads]
    created = []
    try:
        for path, data in destinations:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o644)
            created.append(path)
            with os.fdopen(fd, "wb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise EnrollmentError("Unexpected image enrollment file type")
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
                os.fchmod(stream.fileno(), 0o644)
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rootfs", type=Path, nargs="?")
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--check-online", action="store_true", help="Verify only; never modify a system")
    args = parser.parse_args()
    if args.check_online and args.rootfs is not None:
        parser.error("--check-online cannot be combined with a rootfs")
    if not args.check_online and (args.rootfs is None or os.geteuid() != 0):
        parser.error("Enrollment requires root and an absolute dedicated image rootfs")
    if args.rootfs is not None:
        validate_root(args.rootfs)
    try:
        with tempfile.TemporaryDirectory(prefix="aether-image-public-") as name:
            key, signed, proof = authenticate(Path(name))
        if args.rootfs is not None:
            enroll(args.rootfs, key, proof)
        if args.evidence is not None:
            args.evidence.mkdir(parents=True, exist_ok=True)
            (args.evidence / "ota-enrollment.json").write_text(json.dumps(proof, indent=2) + "\n")
            (args.evidence / "ota-public.gpg").write_bytes(key)
            (args.evidence / "ota-InRelease").write_bytes(signed)
        print("Public OTA enrollment verified: pinned key, current signed Preview Release and package index.")
        return 0
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError) as error:
        print("Public OTA enrollment failed: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
