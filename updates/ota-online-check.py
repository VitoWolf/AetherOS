#!/usr/bin/env python3
"""Verify the exact deployed Preview archive, including all six release DEBs."""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

BASE = "https://vitowolf.github.io/AetherOS/"
spec = importlib.util.spec_from_file_location("ota_stage", Path(__file__).with_name("ota-stage.py"))
ota = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ota)


def download(name, target, limit, attempt):
    # A query parameter avoids stale edge caches after a successful Pages deployment.
    nonce = re.sub(r"[^0-9]", "", os.environ.get("GITHUB_RUN_ID", "0")) or "0"
    url = BASE + name + f"?aether-check={nonce}-{attempt}"
    request = Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "Aether-OTA-CI"})
    digest = hashlib.sha256()
    size = 0
    with urlopen(request, timeout=30) as response, target.open("wb") as stream:
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.hostname != "vitowolf.github.io":
            raise ValueError("Unexpected deployment redirect")
        for chunk in iter(lambda: response.read(65536), b""):
            size += len(chunk)
            if size > limit:
                raise ValueError("Unexpected response size: " + name)
            digest.update(chunk)
            stream.write(chunk)
    return digest.hexdigest(), size


def check(directory, expected_hash, version, attempt):
    key = directory / "key.gpg"
    download("aether-release.gpg", key, 1024 * 1024, attempt)
    ota.verify_key(key, ota.PIN)
    signed = directory / "InRelease"
    got, _ = download("dists/preview/InRelease", signed, 1024 * 1024, attempt)
    if got != expected_hash:
        raise ValueError("Pages has not served the expected signed Release yet")
    release = directory / "Release"
    release.unlink(missing_ok=True)
    subprocess.run(["gpgv", "--keyring", str(key), "--output", str(release), str(signed)], check=True)
    if "Suite: preview\n" not in release.read_text():
        raise ValueError("Incorrect signed channel")
    hashes = {}
    in_hashes = False
    for line in release.read_text().splitlines():
        if line == "SHA256:":
            in_hashes = True
            continue
        if not in_hashes:
            continue
        if not line.startswith(" "):
            break
        sha, size, name = line.split()
        hashes[name] = (sha, int(size))
    package_index = directory / "Packages"
    name = "main/binary-amd64/Packages"
    if download("dists/preview/" + name, package_index, 16 * 1024 * 1024, attempt) != hashes[name]:
        raise ValueError("Published Packages index checksum mismatch")
    found = set()
    for paragraph in package_index.read_text().strip().split("\n\n"):
        fields = {}
        for line in paragraph.splitlines():
            if line and not line[0].isspace():
                k, v = line.split(": ", 1)
                fields[k] = v
        if fields.get("Version") != version:
            continue
        name, arch = fields["Package"], fields["Architecture"]
        if name not in ota.NAMES or arch != ota.ARCH[name] or name in found:
            raise ValueError("Unexpected or duplicate current package")
        filename = f"{name}_{version}_{arch}.deb"
        relative = "pool/preview/" + filename
        if fields["Filename"] != relative or not re.fullmatch(r"pool/preview/[A-Za-z0-9.+~_-]+\.deb", relative):
            raise ValueError("Invalid public package path")
        target = directory / filename
        if download(relative, target, 256 * 1024 * 1024, attempt) != (fields["SHA256"], int(fields["Size"])):
            raise ValueError("Published package bytes mismatch: " + filename)
        if ota.identity(target) != (name, version, arch):
            raise ValueError("Published package identity mismatch")
        found.add(name)
    if found != ota.NAMES:
        raise ValueError("Not all six current packages are publicly available")
    print("PUBLIC OTA PASS: signed InRelease, index, and six exact package downloads verified.")


def main():
    expected = os.environ.get("EXPECTED_RELEASE_HASH", "")
    version = os.environ.get("EXPECTED_VERSION", "")
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or not re.fullmatch(r"[A-Za-z0-9.+~_-]+", version):
        raise SystemExit("Missing or invalid expected release identity")
    for attempt in range(1, 13):
        try:
            with tempfile.TemporaryDirectory() as temp:
                check(Path(temp), expected, version, attempt)
            return
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            print(f"Public verification {attempt}/12: {error}", flush=True)
            if attempt < 12:
                time.sleep(10)
    raise SystemExit("PUBLIC OTA NOT VERIFIED")


if __name__ == "__main__":
    main()
