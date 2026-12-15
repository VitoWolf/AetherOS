#!/usr/bin/python3 -I
"""Recover a verified Aether package transaction without touching user data.

This module is deliberately self-contained. A root-owned copy is saved before
the first dpkg mutation so that recovery still works if a damaged or older
aether-power package no longer provides the current maintenance program.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path("/var/lib/aether-system/recovery")
RUNTIME = Path("/run/aether-system")
COMPONENTS = ("aether-release", "aether-runtime", "aether-desktop", "aether-control", "aether-power", "aether-update")
ID_PATTERN = re.compile(r"ota-\d{8}T\d{6}Z-[0-9a-f]{8}\Z")
VERSION_PATTERN = re.compile(r"[A-Za-z0-9.+:~\-]{1,160}\Z")
SAFE_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C",
            "DEBIAN_FRONTEND": "noninteractive", "NEEDRESTART_MODE": "l"}
APT_BASE = ["/usr/bin/apt-get", "-o", "Dpkg::Use-Pty=0", "-o", "APT::Get::AllowUnauthenticated=false",
            "-o", "Acquire::AllowInsecureRepositories=false", "-o", "Acquire::AllowDowngradeToInsecureRepositories=false",
            "-o", "Dpkg::Options::=--force-confold", "-o", "APT::Install-Recommends=false"]
MAX_ARCHIVE = 256 * 1024 * 1024
MAX_CACHE_SET = 768 * 1024 * 1024
MAX_ATTEMPTS = 2
ACTIVE_STATES = ("prepared", "installing", "succeeded", "restoring", "restored", "failed")


class RecoveryError(RuntimeError):
    pass


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def checked_directory(path: Path, create=False):
    if not path.is_absolute():
        raise RecoveryError("Recovery requires an absolute system path")
    current = Path("/")
    for part in path.parts[1:]:
        current /= part
        if create and not current.exists() and not current.is_symlink():
            current.mkdir(mode=0o755)
            sync_directory(current.parent)
        info = current.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise RecoveryError("Unsafe recovery directory")


def sync_directory(path: Path):
    """Persist directory entries before a receipt can claim recoverability."""
    checked_directory(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def read_safe(path: Path, limit: int):
    checked_directory(path.parent)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022
                or info.st_nlink != 1 or info.st_size > limit):
            raise RecoveryError("Unsafe or oversized recovery file")
        data = handle.read(limit + 1)
        if len(data) > limit:
            raise RecoveryError("Recovery file exceeds its limit")
        return data


def atomic_bytes(path: Path, data: bytes, mode=0o644):
    checked_directory(path.parent, create=True)
    if path.is_symlink():
        raise RecoveryError("Refusing a symbolic recovery file")
    descriptor, temporary = tempfile.mkstemp(prefix=".aether-", dir=path.parent)
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        sync_directory(path.parent)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)


def save(record):
    record["updated_at_utc"] = now()
    data = (json.dumps(record, indent=2, allow_nan=False) + "\n").encode()
    if len(data) > 1024 * 1024:
        raise RecoveryError("Recovery receipt exceeds its limit")
    atomic_bytes(ROOT / "active.json", data)


def load():
    try:
        record = json.loads(read_safe(ROOT / "active.json", 1024 * 1024))
    except FileNotFoundError:
        return None
    except (ValueError, UnicodeError) as error:
        raise RecoveryError("Invalid recovery receipt") from error
    validate_record(record)
    return record


def validate_record(record):
    if (not isinstance(record, dict) or record.get("schema_version") != 1 or
            not ID_PATTERN.fullmatch(str(record.get("id", ""))) or record.get("state") not in ACTIVE_STATES or
            not isinstance(record.get("attempts"), int) or isinstance(record.get("attempts"), bool) or
            not 0 <= record["attempts"] <= MAX_ATTEMPTS):
        raise RecoveryError("Invalid recovery receipt identity or state")
    versions = {}
    for group in ("before", "after"):
        entries = record.get(group)
        if not isinstance(entries, list) or len(entries) != len(COMPONENTS):
            raise RecoveryError("A recovery receipt requires all six Aether packages")
        seen, group_versions = set(), set()
        for item in entries:
            if not isinstance(item, dict):
                raise RecoveryError("Invalid recovery archive record")
            name, version = item.get("name"), item.get("version")
            if name not in COMPONENTS or name in seen or not isinstance(version, str) or not VERSION_PATTERN.fullmatch(version):
                raise RecoveryError("Invalid or duplicated recovery component")
            expected_arch = "amd64" if name == "aether-control" else "all"
            if (item.get("architecture") != expected_arch or item.get("file") != f"{record['id']}/{group}/{name}.deb" or
                    not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256", ""))) or
                    type(item.get("size")) is not int or not 1 <= item["size"] <= MAX_ARCHIVE):
                raise RecoveryError("Invalid recovery archive path, identity or checksum")
            seen.add(name)
            group_versions.add(version)
        if len(group_versions) != 1:
            raise RecoveryError("Mixed Aether component versions cannot be recovered automatically")
        versions[group] = next(iter(group_versions))
    if record.get("from_version") != versions["before"] or record.get("to_version") != versions["after"]:
        raise RecoveryError("Recovery versions do not match their archive records")
    if record["from_version"] == record["to_version"]:
        raise RecoveryError("A recovery transaction must change the Aether version")
    if not re.fullmatch(r"[0-9a-f]{64}", str(record.get("desktop_recovery_sha256", ""))):
        raise RecoveryError("The retained desktop recovery helper is not recorded")


def run(argv, timeout=30):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL, env=SAFE_ENV, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise RecoveryError("Cannot execute the package recovery check") from error


def component_state():
    response = run(["/usr/bin/dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${db:Status-Status}\n", "--", *COMPONENTS])
    result = {}
    for line in response.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) == 3 and fields[0].split(":", 1)[0] in COMPONENTS:
            name = fields[0].split(":", 1)[0]
            if name in result:
                raise RecoveryError("Ambiguous installed Aether package architecture")
            result[name] = {"version": fields[1], "status": fields[2]}
    return result


def matches(installed, entries):
    return all(installed.get(item["name"], {}) == {"version": item["version"], "status": "installed"}
               for item in entries)


def ensure_known_state(installed, record):
    old = {item["name"]: item["version"] for item in record["before"]}
    new = {item["name"]: item["version"] for item in record["after"]}
    allowed = ("installed", "unpacked", "half-configured", "half-installed", "triggers-pending", "triggers-awaited")
    if any(name not in installed or installed[name]["version"] not in (old[name], new[name])
           or installed[name]["status"] not in allowed for name in COMPONENTS):
        raise RecoveryError("Installed components changed outside this transaction; automatic rollback is blocked")


def verify_archives(record, group):
    validate_record(record)
    paths = []
    graph = {}
    for item in record[group]:
        path = ROOT / item["file"]
        data = read_safe(path, MAX_ARCHIVE)
        if len(data) != item["size"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise RecoveryError("A recovery archive failed its checksum; no package was changed")
        response = run(["/usr/bin/dpkg-deb", "--field", str(path)])
        fields = {}
        for line in response.stdout.splitlines():
            if line.startswith((" ", "\t")):
                continue
            key, separator, value = line.partition(":")
            if separator:
                if key in fields:
                    raise RecoveryError("Duplicate Debian package metadata")
                fields[key] = value.strip()
        if response.returncode or any(fields.get(k) != item[v] for k, v in
                                      (("Package", "name"), ("Version", "version"), ("Architecture", "architecture"))):
            raise RecoveryError("A recovery archive does not match its signed package identity")
        dependencies = fields.get("Pre-Depends", "") + "," + fields.get("Depends", "")
        edges = []
        for clause in dependencies.split(","):
            if "aether-" not in clause:
                continue
            match = re.fullmatch(r"\s*(aether-[a-z-]+)\s*\(\s*=\s*([^ )]+)\s*\)\s*", clause)
            if not match or match[1] not in COMPONENTS or match[2] != item["version"]:
                raise RecoveryError("Aether recovery dependencies are not an exact coordinated version")
            edges.append(match[1])
        graph[item["name"]] = edges
        paths.append(path)
    visiting, visited = set(), set()

    def visit(name):
        if name in visiting:
            raise RecoveryError("Cyclic Aether recovery dependencies")
        if name not in visited:
            visiting.add(name)
            for other in graph[name]:
                visit(other)
            visiting.remove(name)
            visited.add(name)

    for name in COMPONENTS:
        visit(name)
    return paths


def canonical_archive_name(item):
    # Aether's signed repository explicitly excludes Debian epoch filenames.
    if ":" in item["version"]:
        raise RecoveryError("Epoch-bearing Aether cache filenames are unsupported")
    return f"{item['name']}_{item['version']}_{item['architecture']}.deb"


def validate_apt_cache_directory(cache, expected=None, *, remove_stale=False):
    """Only this transaction's bounded APT scratch files may be retained/pruned."""
    checked_directory(cache)
    entries = list(cache.iterdir())
    if len(entries) > 16:
        raise RecoveryError("Unexpected private APT cache contents")
    try:
        apt_uid = pwd.getpwnam("_apt").pw_uid
    except KeyError:
        apt_uid = 0
    total, changed = 0, False
    for path in entries:
        info = path.lstat()
        if path.name == "partial":
            if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, apt_uid) or info.st_mode & 0o022
                    or next(path.iterdir(), None) is not None):
                raise RecoveryError("Unexpected partial private APT cache")
            continue
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1 or info.st_mode & 0o022
                or info.st_size > MAX_ARCHIVE):
            raise RecoveryError("Unsafe private APT cache file")
        if re.fullmatch(r"\.aether-[a-z0-9_]{8}", path.name):
            if remove_stale:
                path.unlink()  # A root-owned unfinished atomic cache copy only.
                changed = True
            continue
        if path.name == "lock" and info.st_size == 0:
            continue
        match = re.fullmatch(r"(aether-[a-z-]+)_([A-Za-z0-9.+~\-]{1,160})_(all|amd64)\.deb", path.name)
        if (not match or match[1] not in COMPONENTS or match[3] != ("amd64" if match[1] == "aether-control" else "all")
                or expected is not None and path.name not in expected):
            raise RecoveryError("Unexpected archive in the private APT cache")
        total += info.st_size
    if total > MAX_CACHE_SET:
        raise RecoveryError("The private APT cache exceeds its size limit")
    if changed:
        sync_directory(cache)


def prepare_apt_cache(record, group):
    """Give --no-download real canonical cache entries, never remote acquisition.

    APT 3's local-file acquisition is skipped by --no-download. Without an
    already present canonical archive it can pass a basename to dpkg instead
    of the original absolute path. Verified independent copies resolve that
    path while preserving the explicit offline boundary. Originals remain the
    durable authority and are never hardlinked into an APT-owned scratch area.
    """
    paths = verify_archives(record, group)
    if sum(item["size"] for key in ("before", "after") for item in record[key]) > MAX_CACHE_SET:
        raise RecoveryError("The coordinated cache set exceeds its size limit")
    cache = ROOT / record["id"] / "apt-cache"
    checked_directory(cache, create=True)
    allowed = {canonical_archive_name(item) for key in ("before", "after") for item in record[key]}
    validate_apt_cache_directory(cache, allowed, remove_stale=True)
    additional = sum(item["size"] for item in record[group] if not (cache / canonical_archive_name(item)).exists())
    if additional and shutil.disk_usage(cache).free < additional + 32 * 1024**2:
        raise RecoveryError("Insufficient space to reconstruct the private verified APT cache")
    for item, original in zip(record[group], paths):
        destination = cache / canonical_archive_name(item)
        if destination.exists() or destination.is_symlink():
            data = read_safe(destination, MAX_ARCHIVE)
            if len(data) != item["size"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise RecoveryError("A private APT cache copy failed its signed checksum")
        else:
            data = read_safe(original, MAX_ARCHIVE)
            if len(data) != item["size"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise RecoveryError("A recovery archive changed while preparing the private APT cache")
            atomic_bytes(destination, data)
    return paths, ["-o", "Dir::Cache::archives=" + str(cache) + "/"]


def ensure_component_only_simulation(text, expected):
    """APT simulation is an additional gate, never a substitute for --no-remove."""
    changed = {}
    for line in text.splitlines():
        if line.startswith(("Remv ", "Purg ")):
            raise RecoveryError("Recovery would remove a package; refusing")
        if line.startswith("Inst "):
            match = re.match(r"^Inst\s+(\S+)(?:\s+\[[^]]+\])?\s+\((\S+)", line)
            if not match or match[1] not in expected or match[2] != expected[match[1]]:
                raise RecoveryError("APT would change a package outside this Aether transaction")
            changed[match[1]] = match[2]
        elif line.startswith("Conf "):
            name = line.split()[1]
            if name not in expected:
                raise RecoveryError("APT would configure a package outside this Aether transaction")
    return changed


def verify_dpkg_clean():
    response = run(["/usr/bin/dpkg", "--audit"], 30)
    if response.returncode or response.stdout.strip():
        raise RecoveryError("Package verification still reports an incomplete transaction")


def finish_platform_rollback(record):
    """Repair exact generated branding when an old release cannot do so itself.

    Never restart the display manager or alter custom administrator settings.
    The user session helper separately repairs only Aether-owned Plasma widgets.
    """
    original = (b'[Theme]\nCurrent=breeze\nCursorTheme=breeze_cursors\n'
                b'[General]\nNumlock=none\n[Autologin]\nSession=plasma.desktop\nRelogin=false\n')
    updated = original.replace(b'Current=breeze\n', b'Current=aether\n')
    adjustments = []

    def content(path, limit):
        try:
            return read_safe(path, limit)
        except (OSError, RecoveryError):
            return None  # Missing, linked or customized local files stay untouched.

    greeter = Path('/etc/sddm.conf.d/10-aether.conf')
    if (not Path('/usr/share/sddm/themes/aether/Main.qml').is_file()
            and content(greeter, 4096) == updated):
        atomic_bytes(greeter, original)
        adjustments.append('original-greeter-restored')
    old = record['from_version'].replace('~rc', '-rc.')
    new = record['to_version'].replace('~rc', '-rc.')
    if all(re.fullmatch(r'[0-9][A-Za-z0-9.+~\-]{0,63}', version) for version in (old, new)):
        issue = Path('/etc/issue')
        suffix = ' — based on Debian 13\\n\\l\n'
        if content(issue, 4096) == ('Aether OS ' + new + suffix).encode():
            atomic_bytes(issue, ('Aether OS ' + old + suffix).encode())
            adjustments.append('console-release-restored')
    record['platform_adjustments'] = adjustments


def pause_automatic_install():
    """A rolled-back update must not be reinstalled by the next timer firing."""
    settings_path = ROOT.parent / "automation.json"
    try:
        settings = json.loads(read_safe(settings_path, 64 * 1024))
    except (OSError, ValueError, RecoveryError):
        return
    if not isinstance(settings, dict):
        return  # Invalid settings are already interpreted as opt-out by the client.
    if settings.get("mode") == "install":
        settings.update(mode="off", paused_after_recovery=True)
        atomic_bytes(settings_path, (json.dumps(settings, indent=2) + "\n").encode())
        if Path("/run/systemd/system").is_dir():
            run(["/usr/bin/systemctl", "disable", "--now", "aether-auto-update.timer"], 30)


def package_operation(arguments, timeout=900):
    """Private bounded log; a timeout terminates the child group before retrying."""
    checked_directory(ROOT)
    descriptor = os.open(ROOT / "recovery.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    info = os.fstat(descriptor)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1:
        os.close(descriptor)
        raise RecoveryError("Unsafe recovery log")
    os.fchmod(descriptor, 0o600)
    process = None
    try:
        with os.fdopen(descriptor, "wb", buffering=0) as log:
            process = subprocess.Popen(APT_BASE + arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, env=SAFE_ENV, start_new_session=True)
            try:
                deadline, written = time.monotonic() + timeout, 0
                with selectors.DefaultSelector() as streams:
                    streams.register(process.stdout, selectors.EVENT_READ)
                    while streams.get_map():
                        if time.monotonic() > deadline:
                            raise subprocess.TimeoutExpired("APT recovery", timeout)
                        for key, _ in streams.select(timeout=0.5):
                            block = os.read(key.fd, 16384)
                            if not block:
                                streams.unregister(key.fileobj)
                                continue
                            keep = block[:max(0, 8 * 1024 * 1024 - written)]
                            log.write(keep)
                            written += len(keep)
                code = process.wait(timeout=10)
            except subprocess.TimeoutExpired as error:
                for sig, duration in ((signal.SIGINT, 20), (signal.SIGTERM, 10), (signal.SIGKILL, 5)):
                    if process.poll() is not None:
                        break
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(process.pid, sig)
                    with contextlib.suppress(subprocess.TimeoutExpired):
                        process.wait(timeout=duration)
                raise RecoveryError("Package recovery exceeded its time limit; inspect the administrator recovery log") from error
        if code:
            raise RecoveryError(f"Package recovery failed (exit {code}); inspect the administrator recovery log")
    except OSError as error:
        raise RecoveryError("Cannot start package recovery") from error
    finally:
        if process is not None:
            if process.poll() is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)
                with contextlib.suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=10)
                if process.poll() is None:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            if process.stdout:
                process.stdout.close()


@contextlib.contextmanager
def maintenance_lock():
    checked_directory(RUNTIME, create=True)
    descriptor = os.open(RUNTIME / "maintenance.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1:
            raise RecoveryError("Unsafe maintenance lock")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RecoveryError("Another Aether maintenance operation is already running") from error
        yield
    finally:
        os.close(descriptor)


def restore(record, *, manual=False):
    """Caller holds the shared maintenance lock and the shutdown inhibitor."""
    if os.geteuid() != 0:
        raise RecoveryError("Administrator authentication is required")
    validate_record(record)
    if manual:
        if record["state"] not in ("succeeded", "failed", "installing", "restoring"):
            raise RecoveryError("No completed Aether transaction is available for manual rollback")
    elif record["state"] not in ("installing", "restoring"):
        return {"ok": True, "state": record["state"], "changed": False}
    if record["attempts"] >= MAX_ATTEMPTS:
        raise RecoveryError("The recovery attempt limit was reached; review the administrator recovery log")
    installed = component_state()
    ensure_known_state(installed, record)
    # A power failure can occur after apt succeeded but before its receipt was
    # committed. Confirm the complete new package state instead of reverting it.
    if not manual and record["state"] == "installing" and matches(installed, record["after"]):
        verify_dpkg_clean()
        record.update(state="succeeded", reason="Installed target versions verified after an interrupted receipt write")
        save(record)
        return {"ok": True, "state": "succeeded", "changed": False}
    if matches(installed, record["before"]):
        verify_dpkg_clean()
        finish_platform_rollback(record)
        record.update(state="restored", reason="Previous Aether versions verified; personal files were not restored or deleted")
        save(record)
        pause_automatic_install()
        return {"ok": True, "state": "restored", "changed": False}
    paths, cache_options = prepare_apt_cache(record, "before")
    session_helper = read_safe(ROOT / "desktop-session.py", 256 * 1024)
    if hashlib.sha256(session_helper).hexdigest() != record["desktop_recovery_sha256"]:
        raise RecoveryError("The retained desktop recovery helper failed its checksum")
    expected = {item["name"]: item["version"] for item in record["before"]}
    arguments = [*cache_options, "--no-download", "--no-remove", "--allow-downgrades", "--reinstall", "install", *map(str, paths)]
    simulation = run(APT_BASE + ["--simulate", *arguments], 120)
    if simulation.returncode:
        raise RecoveryError("APT cannot safely resolve the cached rollback; no recovery package was changed")
    ensure_component_only_simulation(simulation.stdout, expected)
    record.update(state="restoring", attempts=record["attempts"] + 1,
                  reason="Restoring the verified previous Aether component packages")
    save(record)
    pause_automatic_install()
    try:
        package_operation(["--assume-yes", *arguments])
        if not matches(component_state(), record["before"]):
            raise RecoveryError("Previous Aether package versions could not be verified after recovery")
        verify_dpkg_clean()
        finish_platform_rollback(record)
    except BaseException as error:
        record.update(state="failed", reason=str(error)[:1000], recovery_failed=True)
        save(record)
        raise
    record.update(state="restored", recovery_failed=False,
                  reason="Previous Aether packages restored and verified; user files and saved preferences retained")
    save(record)
    return {"ok": True, "state": "restored", "changed": True, "from_version": record["to_version"],
            "restored_version": record["from_version"], "automatic_restart": False}


def boot_reconcile():
    if os.geteuid() != 0:
        raise RecoveryError("Administrator authentication is required")
    with maintenance_lock():
        record = load()
        if not record or record["state"] not in ("installing", "restoring"):
            return {"ok": True, "state": record["state"] if record else "none", "changed": False}
        try:
            return restore(record)
        except RecoveryError as error:
            # Fail once and expose the reason. Never reboot or loop at boot.
            record.update(state="failed", reason=str(error)[:1000], recovery_failed=True)
            save(record)
            raise


if __name__ == "__main__":
    try:
        if sys.argv[1:] != ["--boot"]:
            raise RecoveryError("Only the fixed boot reconciliation action is accepted")
        print(json.dumps(boot_reconcile(), allow_nan=False))
    except (RecoveryError, OSError, ValueError) as error:
        print(json.dumps({"ok": False, "error": str(error)}))
        raise SystemExit(1)
