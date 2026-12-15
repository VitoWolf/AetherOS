#!/usr/bin/python3 -I
"""Opt-in Aether updates and authenticated, bounded package recovery.

No resident process, automatic restart, unsigned source or arbitrary command
argument is exposed. Debian/kernel upgrades remain explicit maintenance tasks.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import contextlib
import datetime as dt
from email.utils import parsedate_to_datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import tarfile
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import uuid

MODES = ("off", "check", "download", "install")
IDLE_MINUTES = 15
CONFIG = Path("/var/lib/aether-system/automation.json")
LAST_RUN = Path("/var/lib/aether-system/automation-last.json")
RECOVERY_UNIT = Path("/etc/systemd/system/aether-update-recover.service")
TIMER = "aether-auto-update.timer"
MAX_INDEX = 8 * 1024 * 1024
MAX_RELEASE = 1024 * 1024
GUARD_SOURCE = Path(__file__).with_name("aether_recovery.py")
DESKTOP_RECOVERY_MEMBER = "usr/libexec/aether-desktop-recovery-session"
RECOVERY_FILES = ("etc/systemd/system/aether-update-recover.service",
                  "etc/udev/rules.d/80-aether-recovery.rules",
                  "etc/xdg/autostart/aether-recovery-session.desktop")
_spec = importlib.util.spec_from_file_location("aether_package_recovery", GUARD_SOURCE)
recovery = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(recovery)


def persisted(path, default):
    try:
        value = json.loads(recovery.read_safe(path, 1024 * 1024))
        return value if isinstance(value, dict) else default
    except (OSError, ValueError, recovery.RecoveryError):
        return default


def configuration():
    value = persisted(CONFIG, {})
    mode = value.get("mode", "off")
    return {"schema_version": 1, "mode": mode if mode in MODES else "off",
            "conditions": {"ac_only": True, "unmetered_only": True, "idle_minutes": IDLE_MINUTES},
            "scope": "aether-components", "automatic_restart": False}


def recovery_status():
    try:
        record = recovery.load()
        if record:
            state = record["state"]
            files_present = all((recovery.ROOT / item["file"]).is_file() and
                                not (recovery.ROOT / item["file"]).is_symlink() for item in record["before"])
            known_state, reason = True, record.get("reason", "")
            try:
                recovery.ensure_known_state(recovery.component_state(), record)
            except recovery.RecoveryError:
                known_state = False
                reason = "Installed Aether packages changed outside the retained transaction; rollback is unavailable"
            return {"scope": "aether-package-transaction", "state": state,
                    "available": state in ("succeeded", "failed", "installing", "restoring") and files_present and known_state and record["attempts"] < recovery.MAX_ATTEMPTS,
                    "automatic_available": state in ("prepared", "installing", "restoring") and files_present and known_state,
                    "from_version": record["from_version"], "to_version": record["to_version"],
                    "reason": reason, "updated_at_utc": record.get("updated_at_utc"),
                    "verification": "All checksums and package identities are rechecked before a restore",
                    "full_system_rollback": False, "automatic_restart": False}
    except (OSError, ValueError, recovery.RecoveryError):
        return {"scope": "aether-package-transaction", "state": "unavailable", "available": False,
                "automatic_available": False, "reason": "Recovery receipt is missing, unsafe or invalid",
                "full_system_rollback": False, "automatic_restart": False}
    return {"scope": "aether-package-transaction", "state": "none", "available": False,
            "automatic_available": False,
            "reason": "A protected Aether update will prepare verified previous packages before installing",
            "full_system_rollback": False, "automatic_restart": False}


def status(core):
    config = configuration()
    available = not core.storage_status().get("is_live") and all(Path(p).is_file() for p in
            ("/usr/bin/apt-get", "/usr/bin/gpgv", "/usr/bin/dpkg-deb")) and core.remote_repository() is not None
    return {**config, "enabled": config["mode"] != "off", "available": available,
            "reason": "Ready for signed Aether component updates" if available else
                      "An installed system, APT, gpgv and an enrolled signed Aether repository are required",
            "last_run": persisted(LAST_RUN, {}), "recovery": recovery_status(),
            "schedule": "Twice daily, with randomized delay; skipped conditions are retried at the next scheduled check",
            "debian_updates": "Manual system updates remain available in Aether Control"}


def set_mode(core, mode):
    core.require_root()
    if mode not in MODES:
        raise core.SystemError("Unsupported automatic update mode")
    if mode != "off" and not status(core)["available"]:
        raise core.SystemError(status(core)["reason"])
    if not Path("/run/systemd/system").is_dir():
        raise core.SystemError("The installed systemd service manager is required to change automatic updates")
    with core.maintenance_lock():
        previous = configuration()
        current = dict(previous, mode=mode, changed_at_utc=core.now_utc())
        recovery.atomic_bytes(CONFIG, (json.dumps(current, indent=2) + "\n").encode())
        response = core.run(["/usr/bin/systemctl", "disable" if mode == "off" else "enable", "--now", TIMER], 30)
        if response.returncode:
            recovery.atomic_bytes(CONFIG, (json.dumps(previous, indent=2) + "\n").encode())
            # Keep the stored opt-in and service state aligned as far as the
            # administrator's systemd policy permits. Never hide the failure.
            core.run(["/usr/bin/systemctl", "disable" if previous["mode"] == "off" else "enable", "--now", TIMER], 30)
            raise core.SystemError("Cannot apply the automatic-update timer; the previous setting was restored")
    return {"ok": True, "operation": "set-automation", **status(core)}


def download_response(url):
    if urlsplit(url).scheme != "https":
        raise recovery.RecoveryError("Signed Aether updates require HTTPS")
    try:
        response = urlopen(Request(url, headers={"User-Agent": "Aether-Update/1.0", "Cache-Control": "no-cache"}), timeout=30)
        if urlsplit(response.geturl()).scheme != "https" or urlsplit(response.geturl()).hostname != urlsplit(url).hostname:
            response.close()
            raise recovery.RecoveryError("An update download redirected outside its enrolled HTTPS host")
        return response
    except (OSError, ValueError) as error:
        raise recovery.RecoveryError("The enrolled update server could not be reached securely") from error


def fetch_bytes(url, limit):
    with download_response(url) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise recovery.RecoveryError("An update index exceeded its download limit")
    return data


def fetch_archive(url, destination, size, sha256):
    recovery.checked_directory(destination.parent, create=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".download-", dir=destination.parent)
    try:
        total, digest = 0, hashlib.sha256()
        with os.fdopen(descriptor, "wb") as handle, download_response(url) as response:
            while True:
                block = response.read(128 * 1024)
                if not block:
                    break
                total += len(block)
                if total > size or total > recovery.MAX_ARCHIVE:
                    raise recovery.RecoveryError("An Aether archive exceeded its signed size")
                handle.write(block)
                digest.update(block)
            os.fchmod(handle.fileno(), 0o644)
            handle.flush()
            os.fsync(handle.fileno())
        if total != size or digest.hexdigest() != sha256:
            raise recovery.RecoveryError("An Aether download failed its signed SHA256 verification")
        if destination.is_symlink():
            raise recovery.RecoveryError("Refusing a symbolic archive destination")
        os.replace(temporary, destination)
        recovery.sync_directory(destination.parent)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)


def archive_members(archive, wanted):
    """Read only fixed regular payload members; never extract a tar path."""
    result, total, count = {}, 0, 0
    process = subprocess.Popen(["/usr/bin/dpkg-deb", "--fsys-tarfile", str(archive)],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               stdin=subprocess.DEVNULL, env=recovery.SAFE_ENV)
    try:
        with tarfile.open(fileobj=process.stdout, mode="r|") as stream:
            for member in stream:
                count += 1
                total += max(0, member.size)
                if count > 10000 or total > 512 * 1024 * 1024:
                    raise recovery.RecoveryError("The signed recovery package payload exceeds its extraction limit")
                name = member.name.removeprefix("./")
                if name not in wanted:
                    continue
                if not member.isfile() or member.size > 256 * 1024 or name in result:
                    raise recovery.RecoveryError("A recovery payload member is not a unique bounded regular file")
                handle = stream.extractfile(member)
                if handle is None:
                    raise recovery.RecoveryError("Cannot read the signed recovery helper")
                result[name] = handle.read(256 * 1024 + 1)
        if process.wait(timeout=10) != 0 or set(result) != set(wanted):
            raise recovery.RecoveryError("The signed candidate is missing a required recovery component")
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as error:
        raise recovery.RecoveryError("Cannot read the signed candidate recovery components") from error
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        process.stdout.close()
    return result


def fields(text):
    result, current = {}, None
    for line in text.splitlines():
        if line.startswith((" ", "\t")):
            if not current:
                raise recovery.RecoveryError("Malformed signed repository metadata")
            result[current] += "\n" + line
        else:
            key, separator, value = line.partition(":")
            if not separator or key in result:
                raise recovery.RecoveryError("Invalid or duplicated signed repository field")
            result[key] = value.strip()
            current = key
    return result


def parse_release(text, channel, at=None):
    release = fields(text.strip())
    if any(release.get(k) != v for k, v in (("Origin", "Aether OS"), ("Suite", channel),
                                          ("Codename", channel), ("Components", "main"))):
        raise recovery.RecoveryError("The signed repository does not match the enrolled Aether channel")
    now = at or dt.datetime.now(dt.timezone.utc)
    try:
        created = parsedate_to_datetime(release["Date"])
        expiry = parsedate_to_datetime(release["Valid-Until"])
        if (created.tzinfo is None or expiry.tzinfo is None or created > now + dt.timedelta(minutes=15)
                or expiry <= now or expiry <= created or expiry - created > dt.timedelta(days=180)):
            raise ValueError("Invalid release lifetime")
    except (KeyError, ValueError, TypeError) as error:
        raise recovery.RecoveryError("The signed update index is expired, future-dated or missing its validity period") from error
    accepted = []
    for line in release.get("SHA256", "").splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 3 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]) or not parts[1].isdigit():
            raise recovery.RecoveryError("Malformed signed index checksum")
        if parts[2] == "main/binary-amd64/Packages":
            accepted.append((parts[0], int(parts[1]), parts[2]))
    if len(accepted) != 1 or not 1 <= accepted[0][1] <= MAX_INDEX:
        raise recovery.RecoveryError("The signed amd64 package index is missing or oversized")
    return accepted[0]


def parse_index(data, channel):
    try:
        text = data.decode("utf-8")
    except UnicodeError as error:
        raise recovery.RecoveryError("The signed package index is not UTF-8") from error
    packages = {}
    for paragraph in text.strip().split("\n\n"):
        if not paragraph.strip():
            continue
        item = fields(paragraph)
        name, version = item.get("Package"), item.get("Version", "")
        if name not in recovery.COMPONENTS:
            continue
        arch = "amd64" if name == "aether-control" else "all"
        if (item.get("Architecture") != arch or not recovery.VERSION_PATTERN.fullmatch(version) or
                not re.fullmatch(r"[0-9a-f]{64}", item.get("SHA256", "")) or not item.get("Size", "").isdigit() or
                not 1 <= int(item["Size"]) <= recovery.MAX_ARCHIVE):
            raise recovery.RecoveryError("Invalid signed Aether package identity or size")
        filename = item.get("Filename", "")
        # Debian epochs use ':' in Version but cannot appear in this repository's
        # immutable file names. Reject rather than invent a transformed path.
        if filename != f"pool/{channel}/{name}_{version}_{arch}.deb" or ":" in filename:
            raise recovery.RecoveryError("An Aether package path is not a canonical repository archive")
        if (name, version) in packages:
            raise recovery.RecoveryError("Ambiguous duplicate Aether package version")
        packages[(name, version)] = {"name": name, "version": version, "architecture": arch,
                                      "sha256": item["SHA256"], "size": int(item["Size"]), "filename": filename}
    return packages


def fetch_index(core):
    enrolled = core.remote_repository()
    if not enrolled:
        raise recovery.RecoveryError("The Aether signed repository is not enrolled")
    # Refuse writable keys/configuration even if their text superficially matches.
    for path in (core.REMOTE_SOURCE, core.REMOTE_STATE, core.REMOTE_KEY):
        recovery.read_safe(path, MAX_RELEASE)
    base, channel = enrolled["url"], enrolled["channel"]
    data = fetch_bytes(base + f"/dists/{channel}/InRelease", MAX_RELEASE)
    recovery.checked_directory(recovery.ROOT, create=True)
    with tempfile.TemporaryDirectory(prefix=".verify-", dir=recovery.ROOT) as temporary:
        directory = Path(temporary)
        signed, plain = directory / "InRelease", directory / "Release"
        signed.write_bytes(data)
        result = core.run(["/usr/bin/gpgv", "--homedir", str(directory), "--keyring", str(core.REMOTE_KEY),
                           "--status-fd", "1", "--output", str(plain), str(signed)], 30)
        valid = []
        invalid = False
        # A dedicated status stream cannot be confused with human diagnostics
        # containing a signing key's user-controlled display name.
        for line in result.stdout.splitlines():
            parts = line.split()
            if parts[:2] == ["[GNUPG:]", "VALIDSIG"]:
                valid.extend([parts[2], parts[-1]])
            if len(parts) > 1 and parts[0] == "[GNUPG:]" and parts[1] in (
                    "BADSIG", "ERRSIG", "EXPSIG", "EXPKEYSIG", "REVKEYSIG", "KEYEXPIRED", "SIGEXPIRED"):
                invalid = True
        if result.returncode or invalid or enrolled["fingerprint"] not in valid or not plain.is_file():
            raise recovery.RecoveryError("The Aether repository signature did not match the enrolled signing key")
        release_text = plain.read_text("utf-8")
    digest, size, filename = parse_release(release_text, channel)
    index = fetch_bytes(base + f"/dists/{channel}/" + filename, MAX_INDEX)
    if len(index) != size or hashlib.sha256(index).hexdigest() != digest:
        raise recovery.RecoveryError("The Aether package index failed its signed checksum")
    return {"repository": enrolled, "release_sha256": hashlib.sha256(data).hexdigest(),
            "packages": parse_index(index, channel), "checked_at_utc": core.now_utc()}


def release_plan(core, index):
    installed = recovery.component_state()
    if len(installed) != len(recovery.COMPONENTS) or any(x["status"] != "installed" for x in installed.values()):
        raise recovery.RecoveryError("All six Aether components must be fully installed before a protected update")
    previous = {x["version"] for x in installed.values()}
    if len(previous) != 1:
        raise recovery.RecoveryError("Installed Aether components have mixed versions; use manual system maintenance first")
    old = previous.pop()
    candidates = set.intersection(*({version for name, version in index["packages"] if name == component}
                                    for component in recovery.COMPONENTS))
    candidate = old
    for version in sorted(candidates):
        comparison = core.run(["/usr/bin/dpkg", "--compare-versions", version, "gt", candidate], 5)
        if comparison.returncode == 0:
            candidate = version
        elif comparison.returncode != 1:
            raise recovery.RecoveryError("Invalid Debian version in signed repository")
    old_available = all((name, old) in index["packages"] for name in recovery.COMPONENTS)
    return {"installed_version": old, "candidate_version": candidate, "available": candidate != old,
            "rollback_ready_to_download": old_available,
            "rollback_reason": ("Verified previous packages are available" if old_available else
                       "The signed repository no longer contains all installed versions; protected installation is blocked")}


def save_last(core, state, reason, **extra):
    value = {"schema_version": 1, "status": state, "reason": reason,
             "checked_at_utc": core.now_utc(), **extra}
    recovery.atomic_bytes(LAST_RUN, (json.dumps(value, indent=2) + "\n").encode())
    return value


def automatic_conditions(core):
    reasons = []
    battery = core.battery_preflight()
    if battery["present"] and battery["power_source"] != "ac":
        reasons.append("Waiting for the charger")
    network_values = {}
    for key in ("State", "Connectivity", "Metered"):
        network = core.run(["/usr/bin/busctl", "--system", "get-property", "org.freedesktop.NetworkManager",
                            "/org/freedesktop/NetworkManager", "org.freedesktop.NetworkManager", key], 5)
        if not network.returncode and re.fullmatch(r"u [0-9]+\s*", network.stdout):
            network_values[key] = int(network.stdout.split()[1])
    if network_values.get("State") != 70 or network_values.get("Connectivity") != 4:
        reasons.append("Waiting for a connection with confirmed Internet access")
    if network_values.get("Metered") not in (2, 4):
        reasons.append("Waiting for an unmetered connection")
    # logind aggregates local and remote sessions. Missing/unknown idle data is
    # deliberately a reason to postpone, not permission to disturb a session.
    idle = core.run(["/usr/bin/busctl", "--system", "get-property", "org.freedesktop.login1",
                     "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "IdleHint"], 5)
    since = core.run(["/usr/bin/busctl", "--system", "get-property", "org.freedesktop.login1",
                      "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "IdleSinceHintMonotonic"], 5)
    elapsed = None
    if since.returncode == 0 and re.fullmatch(r"t [0-9]+\s*", since.stdout):
        elapsed = time.monotonic() - int(since.stdout.split()[1]) / 1_000_000
    if idle.returncode or idle.stdout.strip() != "b true" or elapsed is None or elapsed < IDLE_MINUTES * 60:
        reasons.append("Waiting for 15 minutes of inactivity")
    readiness = core.preflight(audit=True)
    reasons.extend(readiness["blockers"])
    return {"allowed": not reasons, "reasons": reasons, "battery": battery,
            "idle_seconds": round(elapsed) if elapsed is not None else None}


def prepare(core, index, plan):
    if not plan["available"]:
        return None
    if not plan["rollback_ready_to_download"]:
        raise recovery.RecoveryError(plan["rollback_reason"])
    current = recovery.load()
    if current and current["state"] in ("installing", "restoring", "failed"):
        raise recovery.RecoveryError("Review the previous incomplete recovery transaction before starting another update")
    if (current and current["state"] == "prepared" and current["from_version"] == plan["installed_version"] and
            current["to_version"] == plan["candidate_version"] and current.get("release_sha256") == index["release_sha256"]):
        recovery.verify_archives(current, "before")
        recovery.verify_archives(current, "after")
        return current
    identifier = "ota-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    record = {"schema_version": 1, "id": identifier, "state": "prepared", "attempts": 0,
              "from_version": plan["installed_version"], "to_version": plan["candidate_version"],
              "repository": index["repository"], "release_sha256": index["release_sha256"],
              "reason": "Verified new and previous archives prepared; no packages changed",
              "created_at_utc": core.now_utc(), "before": [], "after": []}
    total = sum(index["packages"][(name, version)]["size"]
                for version in (plan["installed_version"], plan["candidate_version"]) for name in recovery.COMPONENTS)
    if total > recovery.MAX_CACHE_SET or shutil.disk_usage(recovery.ROOT).free < total * 2 + 2 * 1024**3:
        raise recovery.RecoveryError("Insufficient space for verified new packages and rollback archives")
    stage = recovery.ROOT / identifier
    if stage.exists() or stage.is_symlink():
        raise recovery.RecoveryError("The new recovery cache identifier already exists")
    recovery.checked_directory(stage, create=True)
    try:
        for group, version in (("before", plan["installed_version"]), ("after", plan["candidate_version"])):
            for name in recovery.COMPONENTS:
                item = index["packages"][(name, version)]
                relative = f"{identifier}/{group}/{name}.deb"
                core.progress("download", "Downloading verified " + ("previous" if group == "before" else "new") + " Aether package", package=name)
                fetch_archive(index["repository"]["url"] + "/" + item["filename"], recovery.ROOT / relative, item["size"], item["sha256"])
                record[group].append({k: item[k] for k in ("name", "version", "architecture", "sha256", "size") } | {"file": relative})
        desktop_helper = archive_members(stage / "after/aether-desktop.deb", {DESKTOP_RECOVERY_MEMBER})[DESKTOP_RECOVERY_MEMBER]
        record["desktop_recovery_sha256"] = hashlib.sha256(desktop_helper).hexdigest()
        recovery.verify_archives(record, "before")
        recovery.verify_archives(record, "after")
        # The independent guard is recovery state, not dpkg payload: a downgrade
        # can remove aether-system without removing the retained runner.
        guard = recovery.read_safe(GUARD_SOURCE, 256 * 1024)
        bootstrap = archive_members(stage / "after/aether-power.deb", set(RECOVERY_FILES))
        for member, content in bootstrap.items():
            destination = Path("/") / member
            if not destination.exists() and not destination.is_symlink():
                recovery.atomic_bytes(destination, content)
            else:
                if recovery.read_safe(destination, 256 * 1024) != content:
                    raise recovery.RecoveryError("Local recovery service configuration differs from the signed candidate; administrator review is required")
        if not RECOVERY_UNIT.is_file() or RECOVERY_UNIT.is_symlink():
            raise recovery.RecoveryError("The persistent recovery service is unavailable")
        recovery.read_safe(RECOVERY_UNIT, 32 * 1024)
        if Path("/run/systemd/system").is_dir():
            reloaded = core.run(["/usr/bin/systemctl", "daemon-reload"], 30)
            if reloaded.returncode:
                raise recovery.RecoveryError("Cannot load the persistent recovery service")
            reload_rules = core.run(["/usr/bin/udevadm", "control", "--reload"], 30)
            if reload_rules.returncode:
                raise recovery.RecoveryError("Cannot activate AC reconnect recovery; installation is blocked")
            enabled = core.run(["/usr/bin/systemctl", "enable", "aether-update-recover.service"], 30)
            if enabled.returncode:
                raise recovery.RecoveryError("Cannot arm boot reconciliation; installation is blocked")
        recovery.atomic_bytes(recovery.ROOT / "guard.py", guard)
        recovery.atomic_bytes(recovery.ROOT / "desktop-session.py", desktop_helper, mode=0o755)
        recovery.save(record)
    except BaseException:
        # A dropped network connection must not accumulate full abandoned
        # package sets twice every day. Delete only this newly created cache.
        with contextlib.suppress(OSError, recovery.RecoveryError):
            remove_owned_cache(stage)
        raise
    prune_old_receipts(identifier, current["id"] if current else None)
    return record


def prune_old_receipts(keep, previous):
    """Keep the active and preceding package set; only remove owned cache dirs."""
    for path in recovery.ROOT.iterdir():
        if path.name in (keep, previous) or not recovery.ID_PATTERN.fullmatch(path.name):
            continue
        try:
            remove_owned_cache(path)
        except (OSError, recovery.RecoveryError):
            continue


def remove_owned_cache(path):
    if path.parent != recovery.ROOT or not recovery.ID_PATTERN.fullmatch(path.name):
        raise recovery.RecoveryError("Invalid recovery cache path")
    recovery.checked_directory(path)
    entries = list(path.iterdir())
    if any(p.name not in ("before", "after", "apt-cache") or p.is_symlink() or not p.is_dir() for p in entries):
        raise recovery.RecoveryError("Unexpected recovery cache content")
    for group in entries:
        if group.name == "apt-cache":
            recovery.validate_apt_cache_directory(group)
            continue
        recovery.checked_directory(group)
        for archive in group.iterdir():
            info = archive.lstat()
            if (archive.name not in {name + ".deb" for name in recovery.COMPONENTS}
                    or not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1):
                raise recovery.RecoveryError("Unowned recovery cache content")
    shutil.rmtree(path)


def install_prepared(core, record, *, automatic=False):
    if automatic:
        conditions = automatic_conditions(core)
        if not conditions["allowed"]:
            return {"ok": True, "operation": "upgrade-aether", "upgraded": 0, "postponed": True,
                    "message": "; ".join(conditions["reasons"])}
    readiness = core.preflight(audit=True)
    if not readiness["allowed"]:
        raise recovery.RecoveryError(" ".join(readiness["blockers"]))
    if not recovery.matches(recovery.component_state(), record["before"]):
        raise recovery.RecoveryError("The installed Aether release changed while preparing the update")
    before_paths, cache_options = recovery.prepare_apt_cache(record, "before")
    paths, _ = recovery.prepare_apt_cache(record, "after")
    if shutil.disk_usage(recovery.ROOT).free < 2 * 1024**3:
        raise recovery.RecoveryError("At least 2 GiB must remain after preparing the private APT cache")
    expected = {item["name"]: item["version"] for item in record["after"]}
    arguments = [*cache_options, "--no-download", "--no-remove", "--no-install-recommends", "install", *map(str, paths)]
    simulation = core.run(core.APT_BASE + ["--simulate", *arguments], 120)
    if simulation.returncode:
        raise recovery.RecoveryError("New dependencies or a package conflict require a manual system update first")
    changed = recovery.ensure_component_only_simulation(simulation.stdout, expected)
    if set(changed) != set(recovery.COMPONENTS):
        raise recovery.RecoveryError("APT did not resolve exactly the six requested Aether component upgrades")
    # Resolve the reverse operation while the current system is still intact.
    reverse = core.run(core.APT_BASE + [*cache_options, "--simulate", "--no-download", "--no-remove", "--no-install-recommends",
                       "--reinstall", "install", *map(str, before_paths)], 120)
    if reverse.returncode:
        raise recovery.RecoveryError("The previous Aether package set cannot be safely reinstalled")
    recovery.ensure_component_only_simulation(reverse.stdout, {item["name"]: item["version"] for item in record["before"]})
    with core.transaction("upgrade") as history:
        packages = [{"name": name, "installed": record["from_version"], "candidate": record["to_version"]}
                    for name in recovery.COMPONENTS]
        history.update(scope="aether-components", package_count=6, packages=packages,
                       recovery_id=record["id"], packages_verified=False, phase="install")
        core.save_transaction(history)
        record.update(state="installing", boot_id=core.read(Path("/proc/sys/kernel/random/boot_id")),
                      history_id=history["id"], reason="Installing an authenticated Aether release with previous packages retained")
        recovery.save(record)  # Durable BEFORE the first package mutation.
        core.progress("install", "Installing the six signed Aether component packages")
        try:
            core.apt_operation(["--assume-yes", *arguments])
            if not recovery.matches(recovery.component_state(), record["after"]):
                raise recovery.RecoveryError("The new Aether package versions were not verified")
            recovery.verify_dpkg_clean()
        except BaseException:
            core.progress("recovery", "The update did not complete; checking and restoring the previous Aether packages")
            try:
                result = recovery.restore(record)
                history["recovery"] = result
            except BaseException as error:
                record.update(state="failed", reason=str(error)[:1000], recovery_failed=True)
                recovery.save(record)
                history["recovery"] = {"ok": False, "reason": "Automatic recovery needs administrator review"}
            raise
        record.update(state="succeeded", reason="New Aether versions verified; previous package set is available for rollback")
        recovery.save(record)
        history.update(packages_verified=True, restart=core.classify_restart(packages))
    return {"ok": True, "operation": "upgrade-aether", "upgraded": 6,
            "version": record["to_version"], "transaction_id": history["id"], "recovery": recovery_status(),
            "restart": core.classify_restart(packages), "automatic_restart": False,
            "message": "Aether updated and verified. Sign out and back in when convenient to load the new desktop."}


def upgrade(core):
    core.require_root()
    try:
        with core.maintenance_lock(), core.update_inhibitor():
            readiness = core.preflight(audit=True)
            if not readiness["allowed"]:
                raise recovery.RecoveryError(" ".join(readiness["blockers"]))
            index = fetch_index(core)
            plan = release_plan(core, index)
            if not plan["available"]:
                return {"ok": True, "operation": "upgrade-aether", "upgraded": 0,
                        "message": "The installed Aether release is current", "plan": plan}
            record = prepare(core, index, plan)
            result = install_prepared(core, record)
            save_last(core, "installed", result["message"], **plan)
            return result
    except recovery.RecoveryError as error:
        raise core.SystemError(str(error)) from error


def rollback(core):
    core.require_root()
    try:
        with core.maintenance_lock(), core.update_inhibitor():
            storage = core.storage_status()
            if storage["is_live"]:
                raise recovery.RecoveryError("Package rollback is unavailable in a temporary Live session")
            record = recovery.load()
            if not record:
                raise recovery.RecoveryError("No verified previous Aether package transaction is available")
            result = recovery.restore(record, manual=True)
            save_last(core, "restored", "Previous Aether package versions verified; automatic installation is now off")
            settings = configuration()
            settings["mode"] = "off"
            recovery.atomic_bytes(CONFIG, (json.dumps(settings, indent=2) + "\n").encode())
            core.run(["/usr/bin/systemctl", "disable", "--now", TIMER], 30)
            return {**result, "operation": "rollback-aether", "message": "Previous Aether packages restored. Sign out and back in to reload the desktop."}
    except recovery.RecoveryError as error:
        raise core.SystemError(str(error)) from error


def automatic_run(core):
    core.require_root()
    config = configuration()
    if config["mode"] == "off":
        return {"ok": True, "status": "disabled", "changed": False}
    try:
        with core.maintenance_lock():
            conditions = automatic_conditions(core)
            if not conditions["allowed"]:
                return {"ok": True, **save_last(core, "postponed", "; ".join(conditions["reasons"]))}
            index = fetch_index(core)
            plan = release_plan(core, index)
            if not plan["available"]:
                return {"ok": True, **save_last(core, "current", "The installed Aether release is current", **plan)}
            if config["mode"] == "check":
                return {"ok": True, **save_last(core, "available", "A new signed Aether release is available", **plan)}
            record = prepare(core, index, plan)
            if config["mode"] == "download":
                return {"ok": True, **save_last(core, "downloaded", "Verified packages downloaded; installation waits for your action", **plan)}
            with core.update_inhibitor():
                result = install_prepared(core, record, automatic=True)
            state = "postponed" if result.get("postponed") else "installed"
            return {"ok": True, **save_last(core, state, result["message"], **plan)}
    except (recovery.RecoveryError, core.SystemError, OSError, ValueError) as error:
        # Error details from apt may contain private repository URLs. Public
        # status points to the root-only log instead of copying those details.
        reason = str(error)
        if reason.startswith("APT") or "http" in reason:
            reason = "The automatic update failed; inspect Aether maintenance history and the administrator log"
        save_last(core, "failed", reason[:1000])
        raise core.SystemError(reason[:1000]) from error
