#!/usr/bin/env python3
"""Package the verified RC3 upgrade with documentation and scoped evidence.

Usage: python3 -I build-tools/package-upgrade-delivery.py dist/rc3 OUTPUT.zip
The output is deterministic for the same inputs, source commit, and Python/zlib
version. No package is rebuilt and no existing output is replaced by default.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit
import zipfile
import zlib

BUNDLE = "Aether-OS-RC3-Aggiornamento"
RELEASE = "1.0.0-rc.3"
DEB_VERSION = "1.0.0~rc3"
REPOSITORY = "https://github.com/VitoWolf/AetherOS"
PACKAGES = {"aether-control", "aether-desktop", "aether-power", "aether-release",
            "aether-runtime", "aether-update"}
BUFFER = 1024 * 1024
MAX_EVIDENCE_FILE = 8 * 1024 * 1024
MAX_EVIDENCE_TOTAL = 64 * 1024 * 1024
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
LINK = re.compile(r"(?P<open>\]\()(?P<target>[^\s)]+)(?P<close>\))")

# An explicit allowlist keeps build trees, keys, ISO images and QA credentials out.
DOCUMENTS = (
    "docs/RC3-UPGRADE.it.md", "docs/RC3-COLLAUDO.it.md",
    "updates/GUIDA-PUBBLICAZIONE.md", "system/README.md", "system/API.md",
    "system/RECOVERY.md", "system/VALIDATION-RC3.md", "desktop/README.md",
    "desktop/VALIDATION-RC3.it.md", "apps/README.md", ".github/workflows/update-ci.yml",
)
ROOT_DOCUMENTS = {
    "LEGGIMI.md": "docs/RC3-UPGRADE.it.md",
    "COLLAUDO.md": "docs/RC3-COLLAUDO.it.md",
    "PUBBLICAZIONE.md": "updates/GUIDA-PUBBLICAZIONE.md",
}
NATIVE_EVIDENCE = (
    "validation.json", "ctest.log", "smoke-dark.log", "smoke-light.log", "smoke-oled.log",
    "overview-wide.png", "overview-narrow.png", "control-wide.png", "control-narrow.png",
    "updates-wide.png", "recovery-wide.png", "gaming-wide.png", "overview-wide-light.png",
    "control-narrow-light.png", "power-wide-oled.png", "overview-wide.log", "overview-narrow.log",
    "control-wide.log", "control-narrow.log", "updates-wide.log", "recovery-wide.log",
    "gaming-wide.log", "overview-wide-light.log", "control-narrow-light.log", "power-wide-oled.log",
)
EVIDENCE_GROUPS = (
    ("native", "App Qt reale con renderer software offscreen; nessuna certificazione di blur GPU o hardware.",
     tuple((f".build/evidence/native-rc3/{name}", f"native/{name}") for name in NATIVE_EVIDENCE)),
    ("desktop", "Runtime Plasma e lettore MPRIS della fixture; lo sfondo della cattura è opaco.",
     ((".build/desktop-runtime/result.json", "desktop/result.json"),
      (".build/desktop-runtime/quickcenter-dark.png", "desktop/quickcenter-dark.png"))),
    ("tests", "Log delle suite di componenti; non equivalgono a un upgrade completo della distribuzione.",
     tuple((f".build/evidence/{name}", name) for name in
           ("system-rc3-tests.log", "desktop-rc3-tests.log", "update-rc3-tests.log", "installer-rc3-tests.log"))),
    ("release-review", "Revisione dei pacchetti: contiene gli hash specifici degli archivi verificati.",
     ((".build/release-review/review.json", "release-review.json"),)),
    ("github", "Esito remoto per il commit indicato nel JSON; controllare la corrispondenza con SORGENTI.txt.",
     ((".build/evidence/github-rc3.json", "github-rc3.json"),)),
    ("vm", "Rapporto della prova in VM; il suo esito va letto esplicitamente e non certifica hardware fisico.",
     ((".build/evidence/vm-rc3.json", "vm-rc3.json"),
      (".build/evidence/vm-rc3-desktop.png", "vm-rc3-desktop.png"),
      (".build/evidence/vm-rc3-update.png", "vm-rc3-update.png"))),
    ("iso", "Rapporto della ISO; nessun esito di boot o installazione viene dedotto dal solo hash.",
     ((".build/evidence/iso-rc3.json", "iso-rc3.json"),)),
)
LAUNCHER = '''#!/bin/sh
# Open the authenticated installer in a terminal; no automatic reboot.
set -eu
bundle=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec /usr/bin/konsole --hold -e /usr/bin/pkexec /usr/bin/python3 -I "$bundle/install-upgrade.py"
'''


def command(args: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(args, cwd=cwd, env=ENV, text=True, capture_output=True,
                            stdin=subprocess.DEVNULL, timeout=120, check=False)
    if result.returncode:
        raise ValueError(f"Command failed ({result.returncode}): {' '.join(args)}\n"
                         + (result.stderr or result.stdout)[-8000:])
    return result.stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(BUFFER), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_file(path: Path, limit: int = 256 * 1024 * 1024) -> None:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        raise ValueError(f"Expected a regular file below {limit} bytes: {path}")


def copy_file(source: Path, target: Path, mode: int = 0o644, limit: int = 256 * 1024 * 1024) -> None:
    require_file(source, limit)
    before = source.stat()
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as original, target.open("xb") as output:
        shutil.copyfileobj(original, output, BUFFER)
    after = source.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError(f"An input changed while copying: {source}")
    target.chmod(mode)


def write_text(path: Path, value: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(value)
    path.chmod(mode)


def write_json(path: Path, value: object) -> None:
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def source_identity(repo: Path, override: str | None) -> dict:
    ref = override or "HEAD"
    if override is not None and not re.fullmatch(r"[0-9a-fA-F]{40}", override):
        raise ValueError("--source-commit requires the full 40-digit Git commit SHA")
    commit = command(["git", "rev-parse", "--verify", ref + "^{commit}"], repo).strip()
    # Requiring a local commit object prevents silently attributing files to an unknown SHA.
    epoch_text = os.environ.get("SOURCE_DATE_EPOCH") or command(
        ["git", "show", "-s", "--format=%ct", commit], repo).strip()
    try:
        epoch = int(epoch_text)
        if epoch < 0:
            raise ValueError()
        date = dt.datetime.fromtimestamp(max(epoch, 315532800), dt.timezone.utc)
    except (ValueError, OverflowError, OSError):
        raise ValueError("Invalid SOURCE_DATE_EPOCH or commit timestamp") from None
    if date.year > 2107:
        raise ValueError("ZIP timestamps must not exceed year 2107")
    changes = command(["git", "diff", "--name-only", commit, "--"], repo).splitlines()
    untracked = command(["git", "ls-files", "--others", "--exclude-standard"], repo).splitlines()
    return {"commit": commit, "repository": REPOSITORY, "url": REPOSITORY + "/tree/" + commit,
            "source_date_epoch": epoch, "worktree_differs_from_commit": bool(changes or untracked),
            "modified_or_untracked_paths": sorted(set(changes + untracked)),
            "override_used": override is not None}


def checksum_manifest(path: Path) -> dict[str, str]:
    require_file(path, 16384)
    result = {}
    for line in path.read_text().splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})[ \t]+\*?(?:\./)?([A-Za-z0-9.+~_-]+\.deb)", line)
        if not match or match[2] in result:
            raise ValueError("Invalid or duplicated package checksum entry")
        result[match[2]] = match[1].lower()
    return result


def package_inputs(repo: Path, source: Path, stage: Path) -> tuple[list[dict], dict]:
    expected = checksum_manifest(source / "SHA256SUMS")
    files = sorted(source.glob("*.deb"))
    if len(files) != 6 or set(expected) != {item.name for item in files}:
        raise ValueError("Exactly six DEBs and their six checksum entries are required")
    copied = stage / "packages"
    copy_file(source / "SHA256SUMS", copied / "SHA256SUMS")
    copy_file(source / "PACKAGE-VALIDATION.json", copied / "PACKAGE-VALIDATION.json")
    supplied_validation = json.loads((copied / "PACKAGE-VALIDATION.json").read_text())
    identities = []
    for path in files:
        destination = copied / path.name
        copy_file(path, destination)
        if sha256(destination) != expected[path.name]:
            raise ValueError("Package checksum mismatch: " + path.name)
        name, version, arch = command(["dpkg-deb", "-W",
            "--showformat=${Package}\t${Version}\t${Architecture}", str(destination)]).split("\t")
        if name not in PACKAGES or version != DEB_VERSION or arch != ("amd64" if name == "aether-control" else "all"):
            raise ValueError("Unexpected package identity: " + path.name)
        identities.append({"name": name, "version": version, "architecture": arch,
                           "file": path.name, "bytes": destination.stat().st_size, "sha256": expected[path.name]})
    if {item["name"] for item in identities} != PACKAGES:
        raise ValueError("A component is missing or duplicated")
    command(["/usr/bin/python3", "-I", str(repo / "build-tools/validate-upgrade.py"), str(copied), DEB_VERSION])
    verified = json.loads((copied / "PACKAGE-VALIDATION.json").read_text())
    if supplied_validation != verified:
        raise ValueError("PACKAGE-VALIDATION.json is stale; rerun the package validator before delivery")
    return identities, verified


def local_target(source: str, target: str) -> str | None:
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    if parsed.query or parsed.path.startswith("/"):
        raise ValueError("Unsupported local Markdown destination: " + target)
    relative = posixpath.normpath(posixpath.join(posixpath.dirname(source), unquote(parsed.path)))
    if relative == ".." or relative.startswith("../"):
        raise ValueError("Markdown destination escapes the delivery: " + target)
    return relative


def relocate_document(text: str, original: str, destination: str) -> str:
    def replace(match: re.Match) -> str:
        target = match["target"]
        relative = local_target(original, target)
        if relative is None:
            return match.group(0)
        fragment = urlsplit(target).fragment
        moved = posixpath.relpath(relative, posixpath.dirname(destination) or ".")
        return "](" + moved + ("#" + fragment if fragment else "") + ")"
    return LINK.sub(replace, text)


def copy_documentation(repo: Path, stage: Path) -> None:
    for name in DOCUMENTS:
        copy_file(repo / name, stage / name)
    for destination, original in ROOT_DOCUMENTS.items():
        content = (stage / original).read_text()
        write_text(stage / destination, relocate_document(content, original, destination))


def verify_document_links(stage: Path) -> None:
    for path in stage.rglob("*.md"):
        name = path.relative_to(stage).as_posix()
        for match in LINK.finditer(path.read_text()):
            target = local_target(name, match["target"])
            if target is not None and not (stage / target).is_file():
                raise ValueError(f"Broken document link in {name}: {match['target']}")


def copy_evidence(repo: Path, stage: Path, packages: list[dict]) -> list[dict]:
    entries, missing, total = [], [], 0
    package_hashes = {item["name"]: item["sha256"] for item in packages}
    for category, scope, paths in EVIDENCE_GROUPS:
        included = 0
        for source, target in paths:
            path = repo / source
            if not path.exists():
                continue
            require_file(path, MAX_EVIDENCE_FILE)
            total += path.stat().st_size
            if total > MAX_EVIDENCE_TOTAL:
                raise ValueError("Evidence exceeds the 64 MiB delivery limit")
            if category == "release-review":
                review = json.loads(path.read_text())
                reviewed = {row["name"]: row["sha256"] for row in review.get("packages", [])}
                if reviewed != package_hashes:
                    missing.append({"category": category, "reason": "Previous review hashes differ from the current DEBs"})
                    continue
            copy_file(path, stage / "evidence" / target, limit=MAX_EVIDENCE_FILE)
            entries.append({"file": target, "source": source, "category": category, "scope": scope})
            included += 1
        if not included and not any(item["category"] == category for item in missing):
            missing.append({"category": category, "reason": "No evidence file was available"})
    write_json(stage / "evidence/index.json", {"files": entries, "not_included": missing})
    lines = ["# Evidenze incluse nel bundle", "",
             "Questi file conservano le osservazioni delle prove indicate. Leggere gli esiti e",
             "il commit di ciascun rapporto: la presenza di un file non equivale a un test superato.", "",
             "I percorsi `.build/` nei rapporti indicano la directory di lavoro originale;",
             "la tabella seguente li collega alle copie presenti nell'archivio.", "",
             "| Copia nel bundle | Origine | Ambito |", "|---|---|---|"]
    for item in entries:
        lines.append(f"| [{item['file']}]({item['file']}) | `{item['source']}` | {item['scope']} |")
    if missing:
        lines += ["", "## Evidenze non incluse", ""]
        lines += [f"- `{item['category']}`: {item['reason']}." for item in missing]
    lines += ["", "Non sono inclusi script con credenziali QA, console seriali, chiavi private, SDK o immagini ISO.", ""]
    write_text(stage / "evidence/README.md", "\n".join(lines))
    return missing


def manifest(stage: Path) -> dict:
    rows = []
    for path in sorted(stage.rglob("*")):
        if path.is_file():
            rows.append({"path": path.relative_to(stage).as_posix(), "bytes": path.stat().st_size,
                         "sha256": sha256(path), "mode": format(stat.S_IMODE(path.stat().st_mode), "04o")})
    value = {"schema_version": 1, "algorithm": "sha256", "excluded": ["FILE-MANIFEST.json"], "files": rows}
    write_json(stage / "FILE-MANIFEST.json", value)
    return value


def write_archive(stage: Path, output: Path, epoch: int) -> None:
    date = dt.datetime.fromtimestamp(max(epoch, 315532800), dt.timezone.utc)
    timestamp = (date.year, date.month, date.day, date.hour, date.minute, date.second // 2 * 2)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, strict_timestamps=True) as archive:
        for path in sorted(stage.rglob("*")):
            if not path.is_file():
                continue
            name = BUNDLE + "/" + path.relative_to(stage).as_posix()
            info = zipfile.ZipInfo(name, date_time=timestamp)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | stat.S_IMODE(path.stat().st_mode)) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            with path.open("rb") as source, archive.open(info, "w") as target:
                shutil.copyfileobj(source, target, BUFFER)


def verify_archive(path: Path, expected: dict, temporary: Path) -> int:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        allowed = {BUNDLE + "/" + row["path"] for row in expected["files"]}
        allowed.add(BUNDLE + "/FILE-MANIFEST.json")
        if len(names) != len(set(names)) or set(names) != allowed:
            raise ValueError("ZIP inventory does not match the delivery manifest")
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC verification failed")
        stored = json.loads(archive.read(BUNDLE + "/FILE-MANIFEST.json"))
        if stored != expected:
            raise ValueError("ZIP manifest differs from the verified staging manifest")
        for row in expected["files"]:
            digest = hashlib.sha256()
            name = BUNDLE + "/" + row["path"]
            with archive.open(name) as stream:
                for chunk in iter(lambda: stream.read(BUFFER), b""):
                    digest.update(chunk)
            info = archive.getinfo(name)
            if digest.hexdigest() != row["sha256"] or info.file_size != row["bytes"]:
                raise ValueError("ZIP content verification failed: " + row["path"])
            if stat.S_IMODE(info.external_attr >> 16) != int(row["mode"], 8):
                raise ValueError("ZIP executable mode was lost: " + row["path"])
        # Verify the actual installer and DEBs extracted from the final archive.
        targets = [name for name in names if name == BUNDLE + "/install-upgrade.py" or name.startswith(BUNDLE + "/packages/")]
        for name in targets:
            archive.extract(name, temporary)
    command(["/usr/bin/python3", "-I", str(temporary / BUNDLE / "install-upgrade.py"), "--check"])
    return len(names)


def build(repo: Path, packages: Path, output: Path, *, replace: bool, commit: str | None) -> dict:
    repo = repo.resolve(strict=True)
    packages = packages.resolve(strict=True)
    output = Path(os.path.abspath(output))
    if output.suffix.lower() != ".zip":
        raise ValueError("The delivery output must have a .zip extension")
    if output.is_symlink() or (output.exists() and not output.is_file()):
        raise ValueError("Refusing a symbolic link or non-file output")
    if output.exists() and not replace:
        raise FileExistsError("Output exists; pass --replace explicitly to replace it")
    if (repo / "VERSION").read_text().strip() != RELEASE:
        raise ValueError("This delivery recipe is for Aether OS " + RELEASE)
    source = source_identity(repo, commit)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aether-upgrade-delivery-", dir=output.parent) as work:
        work = Path(work)
        stage = work / BUNDLE
        stage.mkdir()
        identities, validation = package_inputs(repo, packages, stage)
        for original, destination in (
                ("updates/install-upgrade.py", "install-upgrade.py"),
                ("updates/Publish-RC3.sh", "Pubblica-RC3.sh"),
                ("updates/publish.sh", "publication/publish.sh"),
                ("updates/make-repository.py", "publication/make-repository.py")):
            copy_file(repo / original, stage / destination, 0o755)
        copy_file(repo / "LICENSE", stage / "LICENSE")
        copy_file(repo / "VERSION", stage / "VERSION")
        write_text(stage / "Apri-Aggiornamento.sh", LAUNCHER, 0o755)
        copy_documentation(repo, stage)
        omitted = copy_evidence(repo, stage, identities)
        write_json(stage / "PROVENIENZA.json", {
            "schema_version": 1, "release": RELEASE, "package_version": DEB_VERSION,
            "source": source, "packages": identities, "payload_files": validation["payload_files"],
            "runtime_dependencies_included": False,
            "runtime_dependency_installation": "APT uses the installed system's configured signed repositories",
            "omitted_evidence": omitted,
            "archive_format": {"python": sys.version.split()[0], "zlib": zlib.ZLIB_VERSION,
                               "timestamps": "SOURCE_DATE_EPOCH or the referenced commit time"},
        })
        identity_note = ("La copia di lavoro contiene modifiche rispetto al commit; vedere PROVENIENZA.json.\n"
                         if source["worktree_differs_from_commit"] else "La copia di lavoro corrisponde al commit indicato.\n")
        write_text(stage / "SORGENTI.txt", f"Aether OS {RELEASE}\n{source['url']}\nCommit: {source['commit']}\n" + identity_note)
        verify_document_links(stage)
        expected = manifest(stage)
        archive = work / "delivery.zip"
        write_archive(stage, archive, source["source_date_epoch"])
        count = verify_archive(archive, expected, work / "verification")
        result = {"output": str(output), "bytes": archive.stat().st_size, "sha256": sha256(archive),
                  "files": count, "source_commit": source["commit"], "package_count": len(identities),
                  "verification": "ZIP CRC, per-file SHA256/modes and extracted installer --check passed"}
        with archive.open("rb") as stream:
            os.fsync(stream.fileno())
        if replace:
            if output.is_symlink() or (output.exists() and not output.is_file()):
                raise ValueError("Output changed to a symbolic link or non-file during packaging")
            os.replace(archive, output)
        else:
            # Same-filesystem hard-link publication atomically refuses a racing output.
            os.link(archive, output)
        output.chmod(0o644)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", type=Path, help="Directory with six verified DEBs and their manifests")
    parser.add_argument("output", type=Path, help="Destination ZIP; must not exist unless --replace is supplied")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--source-commit", help="Full Git SHA, available locally; defaults to HEAD")
    parser.add_argument("--replace", action="store_true", help="Atomically replace an existing ZIP after verification")
    args = parser.parse_args()
    try:
        result = build(args.repo, args.packages, args.output, replace=args.replace, commit=args.source_commit)
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile, json.JSONDecodeError) as error:
        print("Delivery packaging failed: " + str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
