#!/usr/bin/python3 -I
"""Aether maintenance: authenticated updates, capability checks and Btrfs snapshots.

SPDX-License-Identifier: GPL-3.0-or-later
No arbitrary command or privileged output-path arguments are accepted.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from typing import Any
from types import SimpleNamespace
from urllib.parse import urlsplit

VERSION = "1.0.0-rc.5"
SAFE_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C",
            "DEBIAN_FRONTEND": "noninteractive", "NEEDRESTART_MODE": "l"}
SNAPSHOT_DIR = Path("/.aether-snapshots")
STATE_DIR = Path("/var/lib/aether-system")
LOG_DIR = Path("/var/log/aether")
POWER_SUPPLY_DIR = Path("/sys/class/power_supply")
REBOOT_MARKER = Path("/run/reboot-required")
REBOOT_PACKAGES = Path("/run/reboot-required.pkgs")
REMOTE_STATE = Path("/etc/aether-update/remote.json")
REMOTE_SOURCE = Path("/etc/apt/sources.list.d/aether-release.sources")
REMOTE_KEY = Path("/usr/share/keyrings/aether-release.gpg")
SNAPSHOT_PATTERN = re.compile(r"aether-\d{8}T\d{6}Z-[0-9a-f]{8}\Z")
TRANSACTION_PATTERN = re.compile(r"txn-\d{8}T\d{6}Z-[0-9a-f]{8}\Z")
PACKAGE_PATTERN = re.compile(r"[a-z0-9][a-z0-9+.-]*(?::[a-z0-9][a-z0-9-]*)?\Z")
MAX_HISTORY = 40
MAX_RECORDED_PACKAGES = 200
MAX_JSON_BYTES = 2 * 1024 * 1024
MIN_BATTERY_PERCENT = 30
COMPONENTS = ("aether-release", "aether-runtime", "aether-desktop", "aether-control", "aether-power", "aether-update")
RELEASE_FILE = Path("/usr/share/aether/release.json")
APT_CACHE = Path("/var/cache/apt/archives")
RUNTIME_DIR = Path("/run/aether-system")
_AUTOMATION_MODULE = None
_ACCESS_MODULE = None


class SystemError(Exception):
    pass


def access_module():
    global _ACCESS_MODULE
    if _ACCESS_MODULE is None:
        source = (Path("/usr/lib/aether-system/aether_access.py") if Path(__file__).parent == Path("/usr/bin")
                  else Path(__file__).with_name("aether_access.py"))
        specification = importlib.util.spec_from_file_location("aether_access", source)
        _ACCESS_MODULE = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(_ACCESS_MODULE)
    return _ACCESS_MODULE


def automation_module():
    """Use a fixed package path under isolated Python, never PYTHONPATH/cwd."""
    global _AUTOMATION_MODULE
    if _AUTOMATION_MODULE is None:
        source = (Path("/usr/lib/aether-system/aether_automation.py") if Path(__file__).parent == Path("/usr/bin")
                  else Path(__file__).with_name("aether_automation.py"))
        specification = importlib.util.spec_from_file_location("aether_automation", source)
        _AUTOMATION_MODULE = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(_AUTOMATION_MODULE)
    return _AUTOMATION_MODULE


def automation_status():
    return automation_module().status(core_context())


def core_context():
    # importlib fixture loaders need not insert their module into sys.modules.
    return sys.modules.get(__name__) or SimpleNamespace(**globals())


def read(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def run(argv: list[str], timeout: float = 30) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              env=SAFE_ENV, stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemError(f"Cannot execute {Path(argv[0]).name}: {exc}") from exc


def require_root() -> None:
    if os.geteuid() != 0:
        raise SystemError("Administrator authentication is required. Run this operation through pkexec.")


def checked_directory(path: Path, create: bool = True) -> None:
    if not path.is_absolute():
        raise SystemError("An absolute system directory is required")
    current = Path("/")
    for part in path.parts[1:]:
        current /= part
        if not current.exists() and not current.is_symlink():
            if not create:
                raise SystemError(f"Missing directory: {current}")
            current.mkdir(mode=0o755)
        info = current.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise SystemError(f"Unsafe system directory: {current}")


def atomic_write(path: Path, data: str) -> None:
    checked_directory(path.parent)
    if path.is_symlink():
        raise SystemError(f"Refusing symbolic link: {path}")
    descriptor, temporary = tempfile.mkstemp(prefix=".aether-", dir=path.parent)
    try:
        os.fchmod(descriptor, 0o644)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)


@contextlib.contextmanager
def maintenance_lock():
    checked_directory(RUNTIME_DIR)
    descriptor = os.open(RUNTIME_DIR / "maintenance.lock",
                         os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise SystemError("Another Aether maintenance operation is already running") from exc
        yield
    finally:
        os.close(descriptor)


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def json_file(path: Path, default: Any = None) -> Any:
    """Bounded read, never following an attacker-controlled state-file symlink."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_JSON_BYTES:
                return default
            data = handle.read(MAX_JSON_BYTES + 1)
            if len(data) > MAX_JSON_BYTES:
                return default
        return json.loads(data)
    except (OSError, ValueError, UnicodeError):
        return default


def history(limit: int = MAX_HISTORY) -> dict[str, Any]:
    """Read-only bounded transaction history; never infer that an unfinished update succeeded."""
    document = json_file(STATE_DIR / "history.json", {})
    items = document.get("items", []) if isinstance(document, dict) else []
    if not isinstance(items, list):
        items = []
    accepted = []
    for entry in items[-MAX_HISTORY:]:
        if not isinstance(entry, dict) or not TRANSACTION_PATTERN.fullmatch(str(entry.get("id", ""))):
            continue
        if entry.get("operation") not in ("refresh", "upgrade", "snapshot", "remove-snapshot", "clean-cache"):
            continue
        if entry.get("status") not in ("running", "succeeded", "failed", "interrupted"):
            continue
        accepted.append(entry)
    limit = max(1, min(MAX_HISTORY, limit))
    return {"count": len(accepted), "items": list(reversed(accepted))[:limit], "limit": limit,
            "retention": MAX_HISTORY, "source": "Aether maintenance transactions"}


def save_transaction(record: dict[str, Any]) -> None:
    checked_directory(STATE_DIR)
    entries = list(reversed(history()["items"]))
    entries = [item for item in entries if item["id"] != record["id"]]
    # Holding the maintenance lock proves that an older running record has no
    # cooperating writer. Keep its failure evidence instead of erasing it.
    for item in entries:
        if item["status"] == "running":
            item.update(status="interrupted", finished_at_utc=now_utc(),
                        error="Previous operation ended without a completion record; check package state.")
    entries.append(record)
    entries = entries[-MAX_HISTORY:]
    while True:
        encoded = json.dumps({"schema_version": 1, "items": entries}, indent=2, allow_nan=False) + "\n"
        if len(encoded.encode("utf-8")) <= MAX_JSON_BYTES:
            break
        if len(entries) <= 1:
            raise SystemError("Maintenance transaction exceeds its size limit")
        entries.pop(0)
    atomic_write(STATE_DIR / "history.json", encoded)


@contextlib.contextmanager
def transaction(operation: str):
    record = {"id": "txn-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8],
              "operation": operation, "status": "running", "started_at_utc": now_utc(),
              "finished_at_utc": None, "aether_version": VERSION,
              "boot_id": read(Path("/proc/sys/kernel/random/boot_id")),
              "package_count": 0, "packages": [], "snapshot_id": None,
              "phase": "preflight"}
    save_transaction(record)
    try:
        yield record
    except BaseException as exc:
        detail = str(exc)[-2000:] or type(exc).__name__
        # History is readable by the local UI. APT errors can echo private
        # repository URLs; do not repeat them in public transaction history.
        if str(exc).startswith("APT failed"):
            match = re.match(r"APT failed \(exit (-?[0-9]+)\)", str(exc))
            detail = (match.group(0) if match else "APT operation failed") + ". See the administrator maintenance log."
        elif str(exc).startswith("APT simulation failed"):
            detail = "APT simulation failed. Recheck updates for the detailed dependency error."
        record.update(status="interrupted" if isinstance(exc, KeyboardInterrupt) else "failed",
                      finished_at_utc=now_utc(), error=detail)
        try:
            save_transaction(record)
        except (SystemError, OSError) as history_error:
            print("Aether could not record the failed operation: " + str(history_error), file=sys.stderr)
        raise
    else:
        record.update(status="succeeded", phase="complete", finished_at_utc=now_utc())
        save_transaction(record)


def progress(phase: str, message: str, percent: float | None = None,
             source: str = "aether", package: str | None = None) -> None:
    """Machine-readable progress on stderr; stdout remains one final JSON value."""
    event = {"schema_version": 1, "type": "progress" if percent is not None else "phase",
             "phase": phase, "percent": percent, "source": source, "message": message[:1000]}
    if package:
        event["package"] = package[:160]
    try:
        print("AETHER_PROGRESS " + json.dumps(event, ensure_ascii=False, allow_nan=False), file=sys.stderr, flush=True)
    except (OSError, ValueError):
        # A detached UI must not interrupt dpkg just because its progress pipe closed.
        pass


def battery_preflight() -> dict[str, Any]:
    capacities = []
    energy = []
    battery_statuses = []
    online = []
    count = 0
    for path in POWER_SUPPLY_DIR.glob("*"):
        if read(path / "scope") == "Device":
            continue
        if read(path / "type") != "Battery":
            value = read(path / "online")
            if value in ("0", "1"):
                online.append(value == "1")
            continue
        if read(path / "present", "1") == "0":
            continue
        count += 1
        battery_statuses.append(read(path / "status"))
        try:
            value = float(read(path / "capacity"))
            if math.isfinite(value) and 0 <= value <= 100:
                capacities.append(value)
        except ValueError:
            pass
        try:
            current, full = float(read(path / "energy_now")), float(read(path / "energy_full"))
            if math.isfinite(current) and math.isfinite(full) and 0 <= current <= full and full > 0:
                energy.append((current, full))
        except ValueError:
            pass
    percent = None
    if count and len(energy) == count:
        percent = round(100 * sum(e[0] for e in energy) / sum(e[1] for e in energy), 1)
    elif count and len(capacities) == count:
        percent = min(capacities)  # Conservative when pack capacities are unknown.
    source = ("ac" if any(online) else "battery" if (online and count) or "Discharging" in battery_statuses else
              "ac" if "Charging" in battery_statuses else "unknown")
    return {"present": count > 0, "percent": percent, "power_source": source}


def preflight(storage: dict[str, Any] | None = None, audit: bool = False) -> dict[str, Any]:
    storage = storage or storage_status()
    battery = battery_preflight()
    blockers, warnings = [], []
    if storage.get("is_live"):
        blockers.append("System upgrades are disabled in the temporary Live session. Install first.")
    available = storage.get("available_gib")
    if available is None or available < 2:
        blockers.append("At least 2 GiB of available root space is required before upgrading.")
    if battery["present"] and battery["power_source"] != "ac":
        if battery["percent"] is not None and battery["percent"] < MIN_BATTERY_PERCENT:
            blockers.append("Connect the charger: battery charge is below 30%.")
        else:
            warnings.append("Connect the charger for a long system update.")
    if battery["present"] and battery["percent"] is None:
        warnings.append("Battery charge is unavailable; confirm the power supply before updating.")
    package_database_checked = False
    if audit and not blockers:
        result = run(["/usr/bin/dpkg", "--audit"], 30)
        package_database_checked = True
        if result.returncode or result.stdout.strip():
            blockers.append("The package database needs attention: " + (result.stdout or result.stderr)[-1500:].strip())
    return {"allowed": not blockers, "blockers": blockers, "warnings": warnings,
            "available_gib": available, "battery": battery,
            "minimum_battery_percent": MIN_BATTERY_PERCENT,
            "package_database_checked": package_database_checked}


def component_versions(names: tuple[str, ...] | list[str] = COMPONENTS) -> list[dict[str, Any]]:
    names = [name for name in names if PACKAGE_PATTERN.fullmatch(name)]
    found = {}
    for start in range(0, len(names), 150):
        try:
            result = run(["/usr/bin/dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${db:Status-Status}\n", "--"] + names[start:start + 150], 10)
            for line in result.stdout.splitlines():
                fields = line.split("\t")
                if len(fields) == 3 and PACKAGE_PATTERN.fullmatch(fields[0]):
                    found[fields[0]] = {"name": fields[0], "version": fields[1][:160], "status": fields[2][:40]}
        except SystemError:
            break
    answer = []
    for name in names:
        item = found.get(name)
        if item is None and ":" not in name:
            matches = [v for k, v in found.items() if k.split(":")[0] == name]
            if len(matches) == 1:
                item = dict(matches[0], name=name)
        answer.append(item or {"name": name, "version": None, "status": "unavailable"})
    return answer


def release_status() -> dict[str, Any]:
    values = {}
    for line in read(Path("/etc/os-release")).splitlines():
        key, sep, value = line.partition("=")
        if sep and key in ("NAME", "ID", "VERSION_ID"):
            values[key.lower()] = value.strip().strip('"')[:160]
    release = json_file(RELEASE_FILE, {})
    if not isinstance(release, dict):
        release = {}
    # The installed release manifest describes Aether; /etc/os-release remains
    # available even on an installation that deliberately retains base branding.
    installed = {key: value[:160] for key, value in release.items()
                 if key in ("version", "name", "base", "channel") and isinstance(value, str)}
    if installed.get("version"):
        values["version_id"] = installed["version"]
        values["name"] = installed.get("name", "Aether OS")
    return {"os": values, "manifest": installed, "components": component_versions(),
            "running_kernel": os.uname().release}


def remote_repository() -> dict[str, Any] | None:
    """Report consistent enrollment only; APT still verifies the actual signatures."""
    value = json_file(REMOTE_STATE)
    if not isinstance(value, dict) or not REMOTE_KEY.is_file() or REMOTE_KEY.is_symlink() or REMOTE_SOURCE.is_symlink():
        return None
    url, channel = value.get("url"), value.get("channel")
    fingerprint = value.get("fingerprint", "")
    if not isinstance(url, str) or not isinstance(fingerprint, str):
        return None
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or
            parsed.query or parsed.fragment or not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]+)?(?:/[A-Za-z0-9._/-]*)?", url) or
            channel not in ("stable", "preview", "developer") or not re.fullmatch(r"(?:[A-Fa-f0-9]{40}|[A-Fa-f0-9]{64})", fingerprint)):
        return None
    fields = {}
    for line in read(REMOTE_SOURCE).splitlines():
        key, sep, item = line.partition(":")
        if sep and not line.startswith((" ", "\t", "#")):
            if key.lower() in fields:
                return None
            fields[key.lower()] = item.strip()
    required = {"types": "deb", "uris": url.rstrip("/"), "suites": channel,
                "components": "main", "signed-by": str(REMOTE_KEY)}
    if any(fields.get(k) != v for k, v in required.items()):
        return None
    if fields.get("enabled", "yes").lower() != "yes" or any(fields.get(k, "no").lower() == "yes" for k in ("trusted", "allow-insecure", "allow-weak", "allow-downgrade-to-insecure")):
        return None
    return {"url": url.rstrip("/"), "channel": channel, "fingerprint": fingerprint.upper(),
            "signature_verification": "APT verifies Release signatures during refresh"}


def classify_restart(packages: list[dict[str, Any]] | list[str]) -> dict[str, Any]:
    candidates = [p if isinstance(p, str) else p.get("name", "") for p in packages if isinstance(p, (str, dict))]
    names = sorted({n for n in candidates if isinstance(n, str) and PACKAGE_PATTERN.fullmatch(n)})
    reboot = [n for n in names if n.split(":")[0].startswith(("linux-image-", "nvidia-kernel-", "nvidia-driver", "firmware-", "intel-microcode", "amd64-microcode")) or n.split(":")[0] in ("libc6", "systemd", "libsystemd0")]
    session = [n for n in names if n.split(":")[0].startswith(("kwin", "plasma-", "libkwin", "libegl", "libglx", "libgl1-mesa", "mesa-vulkan", "sddm", "xserver-", "aether-desktop"))]
    level = "reboot" if reboot else "session" if session else "app" if names else "none"
    reasons = (["A kernel, firmware, graphics driver or core runtime package changed; reboot is recommended."] if reboot else
               ["Desktop or graphics-session components changed; sign out and back in when convenient."] if session else
               ["Updated applications may need to be closed and reopened."] if names else [])
    return {"level": level, "required": None, "recommended": bool(names), "reasons": reasons,
            "packages": names[:MAX_RECORDED_PACKAGES], "running_kernel": os.uname().release,
            "automatic_restart": False}


def restart_status(records: dict[str, Any] | None = None) -> dict[str, Any]:
    records = records or history()
    boot = read(Path("/proc/sys/kernel/random/boot_id"))
    packages = []
    incomplete = False
    recorded_restarts = []
    verified_this_boot = False
    for item in records["items"]:
        if item.get("boot_id") != boot or item.get("operation") != "upgrade":
            continue
        if item.get("status") == "succeeded" and item.get("packages_verified"):
            verified_this_boot = True
            recorded = item.get("packages", [])
            if isinstance(recorded, list):
                packages.extend(recorded)
            if isinstance(item.get("restart"), dict):
                recorded_restarts.append(item["restart"])
        elif item.get("status") in ("failed", "interrupted", "running", "succeeded"):
            incomplete = True
    result = classify_restart(packages)
    if not verified_this_boot:
        result.update(level="unknown", reasons=["No verified Aether upgrade transaction is recorded for this boot; restart requirements of changes made by other tools are unknown."])
    ranks = {"none": 0, "app": 1, "session": 2, "reboot": 3}
    # A very large upgrade's displayed package list is truncated. Preserve its
    # already computed recommendation, which considered the full package set.
    for saved in recorded_restarts:
        level = saved.get("level")
        if level in ranks and ranks[level] > ranks.get(result["level"], -1):
            result.update(level=level, recommended=True)
            reasons = saved.get("reasons", [])
            if isinstance(reasons, list):
                result["reasons"].extend(reason[:1000] for reason in reasons[:5] if isinstance(reason, str))
    if REBOOT_MARKER.is_file():
        result.update(level="reboot", required=True, recommended=True)
        result["reasons"].append("The system has written /run/reboot-required.")
        result["packages"] = sorted(set(result["packages"] + [p for p in read(REBOOT_PACKAGES).splitlines() if PACKAGE_PATTERN.fullmatch(p)]))[:MAX_RECORDED_PACKAGES]
    if incomplete:
        result["reasons"].append("A package operation has not completed successfully; review its history before restarting.")
        if result["level"] == "none":
            result["level"] = "unknown"
    result["certainty"] = "system-marker" if result["required"] else "known-Aether-transactions-only"
    return result


def root_mount() -> dict[str, Any]:
    try:
        result = run(["/usr/bin/findmnt", "--json", "--output", "TARGET,FSTYPE,SOURCE,FSROOT", "--target", "/"], 5)
        mounts = json.loads(result.stdout).get("filesystems", []) if result.returncode == 0 else []
        if mounts:
            return mounts[0]
    except (SystemError, ValueError, TypeError, IndexError):
        pass
    return {"target": "/", "fstype": "unknown", "source": None, "fsroot": None}


def storage_status() -> dict[str, Any]:
    mount = root_mount()
    usage = os.statvfs("/")
    total = usage.f_blocks * usage.f_frsize
    available = usage.f_bavail * usage.f_frsize
    free = usage.f_bfree * usage.f_frsize
    live = ("boot=live" in read(Path("/proc/cmdline")).split() or
            Path("/run/live/medium").exists() or mount.get("fstype") in ("overlay", "squashfs"))
    return {
        "root_filesystem": mount.get("fstype"), "root_source": mount.get("source"),
        "root_subvolume": mount.get("fsroot"), "is_live": live,
        "total_gib": round(total / 2**30, 2), "available_gib": round(available / 2**30, 2),
        "used_gib": round((total - free) / 2**30, 2),
    }


def snapshot_capability(storage: dict[str, Any]) -> tuple[bool, str]:
    if storage["is_live"]:
        return False, "The Live session uses a temporary overlay; install on Btrfs to create system snapshots"
    if storage["root_filesystem"] != "btrfs":
        return False, "Root is not Btrfs. File backups remain available, but a Btrfs snapshot is unavailable"
    if not Path("/usr/bin/btrfs").is_file():
        return False, "btrfs-progs is not installed"
    return True, "Read-only root snapshots are available; automatic boot rollback is not implemented"


def snapshots() -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    if SNAPSHOT_DIR.is_symlink() or not SNAPSHOT_DIR.is_dir():
        return result
    try:
        entries = sorted(SNAPSHOT_DIR.iterdir(), key=lambda p: p.name, reverse=True)
    except OSError:
        return result
    for path in entries:
        if not SNAPSHOT_PATTERN.fullmatch(path.name) or path.is_symlink() or not path.is_dir():
            continue
        manifest_path = STATE_DIR / (path.name + ".json")
        manifest = json_file(manifest_path, {})
        if not isinstance(manifest, dict):
            manifest = {}
        result.append({"id": path.name, "path": str(path),
                       "created_at_utc": manifest.get("created_at_utc"),
                       "aether_version": manifest.get("aether_version"),
                       "read_only": manifest.get("read_only"),
                       "purpose": manifest.get("purpose", "manual")})
    return result


def secure_boot_status() -> bool | None:
    variables = list(Path("/sys/firmware/efi/efivars").glob("SecureBoot-*"))
    if not variables:
        return None
    try:
        data = variables[0].read_bytes()
        return data[4] == 1 if len(data) >= 5 else None
    except OSError:
        return None


def status() -> dict[str, Any]:
    storage = storage_status()
    supported, reason = snapshot_capability(storage)
    apt_stamp = Path("/var/lib/apt/periodic/update-success-stamp")
    last_refresh = None
    try:
        last_refresh = dt.datetime.fromtimestamp(apt_stamp.stat().st_mtime, dt.timezone.utc).isoformat()
    except OSError:
        pass
    entries = snapshots()
    records = history()
    readiness = preflight(storage)
    remote = remote_repository()
    automation = automation_status()
    return {
        "schema_version": 1, "version": VERSION, "storage": storage,
        "release": release_status(), "restart": restart_status(records),
        "automation": automation, "recovery": automation["recovery"],
        "history": dict(records, items=records["items"][:8], limit=8), "preflight": readiness,
        "snapshots": {"supported": supported, "reason": reason, "count": len(entries),
                      "items": entries, "rollback_available": False,
                      "recovery_method": "Manual recovery from Live media; see the installed recovery guide"},
        "updates": {"backend": "apt", "available": Path("/usr/bin/apt-get").is_file(),
                    "upgrade_allowed": readiness["allowed"], "last_refresh_utc": last_refresh,
                    "authentication_checks_disabled": False,
                    "aether_release_repository": remote is not None, "repository": remote,
                    "scope": "Installed APT packages and enrolled Aether release repository" if remote else
                             "Installed APT packages; no verified Aether release enrollment was found"},
        "security": {"secure_boot": secure_boot_status(),
                     "kernel_lockdown": read(Path("/sys/kernel/security/lockdown")) or None},
    }


def parse_updates(text: str) -> list[dict[str, str | None]]:
    packages = []
    for line in text.splitlines():
        match = re.match(r"^Inst\s+(\S+)(?:\s+\[([^]]+)\])?\s+\((\S+)", line)
        if match and PACKAGE_PATTERN.fullmatch(match.group(1)):
            packages.append({"name": match.group(1), "installed": match.group(2), "candidate": match.group(3)})
    return packages


def archive_sizes(packages: list[dict[str, Any]]) -> dict[str, Any]:
    """Use signed local package-index sizes; distinguish archive size from network use."""
    queries = []
    for package in packages:
        version = package.get("candidate", "")
        if PACKAGE_PATTERN.fullmatch(package["name"]) and isinstance(version, str) and re.fullmatch(r"[A-Za-z0-9.+:~\-]+", version):
            queries.append(package["name"] + "=" + version)
    sizes: dict[tuple[str, str, str], int] = {}
    for start in range(0, len(queries), 100):
        try:
            response = run(["/usr/bin/apt-cache", "show", "--no-all-versions", "--"] + queries[start:start + 100], 30)
        except SystemError:
            break
        for paragraph in response.stdout.split("\n\n"):
            fields = {}
            for line in paragraph.splitlines():
                if line.startswith((" ", "\t")):
                    continue
                key, sep, value = line.partition(":")
                if sep and key in ("Package", "Version", "Architecture", "Size"):
                    fields[key] = value.strip()
            if all(key in fields for key in ("Package", "Version", "Architecture", "Size")) and fields["Size"].isdigit():
                sizes[(fields["Package"], fields["Version"], fields["Architecture"])] = int(fields["Size"])
    complete = True
    total = 0
    for package in packages:
        name, _, architecture = package["name"].partition(":")
        matches = [size for (candidate, version, arch), size in sizes.items()
                   if candidate == name and version == package["candidate"] and (not architecture or architecture == arch)]
        size = matches[0] if matches and len(set(matches)) == 1 else None
        package["download_bytes"] = size
        if size is None:
            complete = False
        else:
            total += size
    return {"download_bytes": total if complete else None, "download_size_kind": "archive-size-before-cache",
            "download_required_bytes": None,
            "download_size_note": "Package archive sizes from local APT indexes; cached packages may reduce the actual download."}


def check_updates() -> dict[str, Any]:
    result = run(["/usr/bin/apt-get", "--simulate", "-o", "Debug::NoLocking=1", "--with-new-pkgs", "upgrade"], 120)
    if result.returncode:
        raise SystemError("APT simulation failed: " + (result.stderr or result.stdout)[-2500:].strip())
    packages = parse_updates(result.stdout)
    return {"ok": True, "count": len(packages), "packages": packages,
            **archive_sizes(packages), "restart": restart_status(),
            "source": "Local APT indexes", "refreshed": False,
            "message": "Refresh indexes before relying on this result; checking does not download or install packages"}


APT_BASE = ["/usr/bin/apt-get", "-o", "Dpkg::Use-Pty=0",
            "-o", "APT::Get::AllowUnauthenticated=false",
            "-o", "Acquire::AllowInsecureRepositories=false",
            "-o", "Acquire::AllowDowngradeToInsecureRepositories=false",
            "-o", "Dpkg::Options::=--force-confold"]


def parse_apt_progress(line: str) -> dict[str, Any] | None:
    # APT's dedicated descriptor carries pmstatus and dlstatus. Percentages are
    # meaningful only within that APT phase, never as an invented overall timer.
    fields = line.split(":", 3)
    if len(fields) != 4 or fields[0] not in ("pmstatus", "dlstatus"):
        return None
    try:
        percent = float(fields[2])
    except ValueError:
        return None
    if not math.isfinite(percent) or not 0 <= percent <= 100:
        return None
    event = {"phase": "download" if fields[0] == "dlstatus" else "install",
             "message": fields[3][:1000], "percent": percent, "source": "APT::Status-Fd"}
    if fields[0] == "pmstatus" and PACKAGE_PATTERN.fullmatch(fields[1]):
        event["package"] = fields[1]
    return event


def stop_process(process: subprocess.Popen) -> None:
    """Forward an interrupt to APT and its children, then wait for a bounded exit."""
    if process.poll() is not None:
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGINT)
    try:
        process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)


def apt_operation(arguments: list[str], timeout: float = 7200) -> str:
    """Stream actual APT progress separately from package output; bound log/memory."""
    checked_directory(LOG_DIR)
    logfile = LOG_DIR / "maintenance.log"
    if logfile.is_symlink():
        raise SystemError("Unsafe maintenance log path")
    maximum_log = 8 * 1024 * 1024
    if logfile.exists() and logfile.stat().st_size >= maximum_log:
        os.replace(logfile, LOG_DIR / "maintenance.log.1")
    descriptor = os.open(logfile, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    descriptor_info = os.fstat(descriptor)
    if not stat.S_ISREG(descriptor_info.st_mode) or descriptor_info.st_nlink != 1:
        os.close(descriptor)
        raise SystemError("Unsafe maintenance log file")
    os.fchmod(descriptor, 0o600)
    status_read, status_write = os.pipe()
    process = None
    tail = bytearray()
    progress_buffer = bytearray()
    bytes_written = 0
    try:
        with os.fdopen(descriptor, "ab", buffering=0) as logfile_handle:
            logfile_handle.write(f"\n[{now_utc()}] {' '.join(arguments)}\n".encode())
            process = subprocess.Popen(APT_BASE + ["-o", f"APT::Status-Fd={status_write}"] + arguments,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                       env=SAFE_ENV, pass_fds=(status_write,), start_new_session=True)
            os.close(status_write)
            status_write = -1
            deadline = time.monotonic() + timeout
            with selectors.DefaultSelector() as streams:
                streams.register(process.stdout, selectors.EVENT_READ, "output")
                streams.register(status_read, selectors.EVENT_READ, "progress")
                while streams.get_map():
                    if time.monotonic() > deadline:
                        raise SystemError("APT exceeded its time limit. Its package state must be reviewed before retrying.")
                    for key, _ in streams.select(timeout=0.25):
                        chunk = os.read(key.fd, 16384)
                        if not chunk:
                            streams.unregister(key.fileobj)
                            continue
                        if key.data == "output":
                            tail.extend(chunk)
                            del tail[:-16384]
                            if bytes_written < maximum_log:
                                keep = chunk[:maximum_log - bytes_written]
                                logfile_handle.write(keep)
                                bytes_written += len(keep)
                                if bytes_written == maximum_log:
                                    logfile_handle.write(b"\n[Aether: output log truncated at 8 MiB; APT continues.]\n")
                        else:
                            progress_buffer.extend(chunk)
                            while b"\n" in progress_buffer:
                                raw, _, remainder = progress_buffer.partition(b"\n")
                                progress_buffer = bytearray(remainder)
                                if len(raw) > 8192:
                                    continue
                                event = parse_apt_progress(raw.decode("utf-8", errors="replace"))
                                if event:
                                    progress(**event)
                            if len(progress_buffer) > 8192:
                                progress_buffer.clear()
                returncode = process.wait(timeout=10)
            logfile_handle.write(f"\n[{now_utc()}] exit={returncode}\n".encode())
        output = tail.decode("utf-8", errors="replace").strip()
        if returncode:
            raise SystemError(f"APT failed (exit {returncode}): {output[-3500:]}")
        return output[-2500:]
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemError("APT could not complete: " + str(exc)) from exc
    finally:
        if process is not None:
            stop_process(process)
            if process.stdout:
                process.stdout.close()
        os.close(status_read)
        if status_write >= 0:
            os.close(status_write)


@contextlib.contextmanager
def update_inhibitor():
    """Hold logind's blocking inhibitor only while a package operation is active."""
    if not Path("/run/systemd/system").is_dir():
        yield {"active": False, "reason": "No running systemd/logind instance"}
        return
    holder = None
    try:
        holder = subprocess.Popen([
            "/usr/bin/systemd-inhibit", "--what=idle:sleep:shutdown", "--mode=block",
            "--who=Aether Update", "--why=An authenticated package upgrade is in progress",
            "/usr/bin/python3", "-I", "-c",
            "import sys; sys.stdout.write('ready\\n'); sys.stdout.flush(); sys.stdin.buffer.read()"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=SAFE_ENV, start_new_session=True)
        with selectors.DefaultSelector() as selector:
            selector.register(holder.stdout, selectors.EVENT_READ)
            events = selector.select(timeout=5)
            if not events or os.read(holder.stdout.fileno(), 16) != b"ready\n":
                raise SystemError("Cannot protect the update from suspend/shutdown; check systemd-logind before retrying.")
        yield {"active": True, "scope": ["idle", "sleep", "shutdown"]}
    except OSError as exc:
        raise SystemError("Cannot acquire the update sleep inhibitor: " + str(exc)) from exc
    finally:
        if holder:
            if holder.stdin:
                holder.stdin.close()
            try:
                holder.wait(timeout=5)
            except subprocess.TimeoutExpired:
                stop_process(holder)
            if holder.stdout:
                holder.stdout.close()


def refresh() -> dict[str, Any]:
    require_root()
    with maintenance_lock(), transaction("refresh") as record:
        record["phase"] = "refresh"
        save_transaction(record)
        progress("refresh", "Refreshing authenticated repository indexes")
        output = apt_operation(["update", "--error-on=any"])
        # APT does not consistently update this stamp when invoked by a custom frontend.
        atomic_write(Path("/var/lib/apt/periodic/update-success-stamp"), "")
    progress("complete", "Repository indexes refreshed")
    return {"ok": True, "operation": "refresh", "transaction_id": record["id"],
            "message": "Repository indexes refreshed", "output": output}


def create_snapshot(purpose: str = "manual") -> dict[str, Any]:
    """Called under the maintenance lock; only a verified root-subvolume snapshot."""
    require_root()
    storage = storage_status()
    supported, reason = snapshot_capability(storage)
    if not supported:
        raise SystemError(reason)
    if storage["available_gib"] < 1:
        raise SystemError("Less than 1 GiB available; make space before creating a maintenance snapshot")
    checked_directory(SNAPSHOT_DIR)
    checked_directory(STATE_DIR)
    created = dt.datetime.now(dt.timezone.utc)
    identifier = "aether-" + created.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    if not SNAPSHOT_PATTERN.fullmatch(identifier):
        raise SystemError("Invalid generated snapshot identifier")
    destination = SNAPSHOT_DIR / identifier
    result = run(["/usr/bin/btrfs", "subvolume", "snapshot", "-r", "/", str(destination)], 120)
    if result.returncode:
        raise SystemError("Snapshot failed: " + (result.stderr or result.stdout)[-2500:].strip())
    # Verify the read-only property instead of assuming command success implies correctness.
    verification = run(["/usr/bin/btrfs", "property", "get", "-ts", str(destination), "ro"], 10)
    if verification.returncode or verification.stdout.strip() != "ro=true":
        raise SystemError(f"Snapshot exists at {destination}, but its read-only state could not be verified")
    manifest = {"id": identifier, "path": str(destination), "created_at_utc": created.isoformat(),
                "aether_version": VERSION, "read_only": True, "purpose": purpose,
                "root_source": storage["root_source"], "root_subvolume": storage["root_subvolume"],
                "includes": "Root subvolume only; nested subvolumes and separate /boot or EFI partitions are not included"}
    try:
        atomic_write(STATE_DIR / (identifier + ".json"), json.dumps(manifest, indent=2) + "\n")
    except (OSError, SystemError) as exc:
        raise SystemError(f"Snapshot created at {destination}, but writing its manifest failed: {exc}") from exc
    return {"ok": True, "operation": "snapshot", "snapshot": manifest,
            "rollback_available": False,
            "message": "Read-only snapshot created. It is not a full backup or an automatic boot rollback."}


def snapshot() -> dict[str, Any]:
    require_root()
    with maintenance_lock(), transaction("snapshot") as record:
        record["phase"] = "snapshot"
        save_transaction(record)
        progress("snapshot", "Creating and verifying a read-only Btrfs snapshot")
        result = create_snapshot()
        record["snapshot_id"] = result["snapshot"]["id"]
        result["transaction_id"] = record["id"]
    progress("complete", "Read-only snapshot created")
    return result


def verified_snapshot(identifier: str, privileged: bool = False) -> dict[str, Any]:
    if not SNAPSHOT_PATTERN.fullmatch(identifier):
        raise SystemError("Invalid Aether snapshot identifier")
    if privileged:
        checked_directory(SNAPSHOT_DIR, create=False)
        checked_directory(STATE_DIR, create=False)
    if SNAPSHOT_DIR.is_symlink() or STATE_DIR.is_symlink():
        raise SystemError("Unsafe snapshot directory")
    path = SNAPSHOT_DIR / identifier
    if path.is_symlink() or not path.is_dir():
        raise SystemError("Snapshot does not exist or is not an Aether snapshot directory")
    manifest = json_file(STATE_DIR / (identifier + ".json"))
    if not isinstance(manifest, dict) or manifest.get("id") != identifier or manifest.get("path") != str(path) or manifest.get("read_only") is not True:
        raise SystemError("The matching Aether snapshot ownership manifest is missing or invalid")
    if privileged:
        info = path.lstat()
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise SystemError("Snapshot ownership or permissions are unsafe")
        verification = run(["/usr/bin/btrfs", "property", "get", "-ts", str(path), "ro"], 10)
        if verification.returncode or verification.stdout.strip() != "ro=true":
            raise SystemError("Snapshot is not a verified read-only Btrfs subvolume; refusing removal")
    return manifest


def remove_snapshot(identifier: str) -> dict[str, Any]:
    require_root()
    with maintenance_lock(), transaction("remove-snapshot") as record:
        manifest = verified_snapshot(identifier, privileged=True)
        record.update(snapshot_id=identifier, phase="snapshot")
        save_transaction(record)
        progress("snapshot", "Removing the selected Aether snapshot")
        result = run(["/usr/bin/btrfs", "subvolume", "delete", "--", manifest["path"]], 120)
        if result.returncode:
            raise SystemError("Snapshot removal failed: " + (result.stderr or result.stdout)[-2000:].strip())
        # Do not erase the ownership evidence when Btrfs reports an error.
        (STATE_DIR / (identifier + ".json")).unlink()
    progress("complete", "Selected snapshot removed; Btrfs may reclaim blocks asynchronously")
    return {"ok": True, "operation": "remove-snapshot", "snapshot_id": identifier,
            "transaction_id": record["id"],
            "message": "Snapshot removed. Btrfs reclaims unreferenced blocks asynchronously."}


def recovery_plan(identifier: str) -> dict[str, Any]:
    manifest = verified_snapshot(identifier)
    return {"ok": True, "operation": "recovery-plan", "snapshot": manifest,
            "automatic_restore_available": False, "boot_rollback_available": False,
            "guide": "/usr/share/doc/aether-system/RECOVERY.md",
            "scope": "Only the root Btrfs subvolume; nested subvolumes, separate /boot and EFI partitions are excluded.",
            "steps": ["Back up personal files to a separate device before recovery.",
                      "Start compatible Live media and identify the installed root, boot and EFI partitions.",
                      "Mount the Btrfs top level and inspect the selected read-only snapshot and its package state.",
                      "Create a writable recovery subvolume without overwriting the existing root.",
                      "Reconcile fstab, kernel/initramfs and the bootloader before selecting the recovered root."],
            "message": "Manual recovery requires the actual partition layout. No bootloader or root is changed by this command."}


def cache_bytes() -> int | None:
    if APT_CACHE.is_symlink() or not APT_CACHE.is_dir():
        return None
    total = 0
    try:
        for directory in (APT_CACHE, APT_CACHE / "partial"):
            if directory.is_symlink() or not directory.is_dir():
                continue
            for path in directory.iterdir():
                info = path.lstat()
                if stat.S_ISREG(info.st_mode) and path.name != "lock":
                    total += info.st_size
    except OSError:
        return None
    return total


def clean_cache() -> dict[str, Any]:
    require_root()
    with maintenance_lock(), transaction("clean-cache") as record:
        record["phase"] = "clean-cache"
        save_transaction(record)
        before = cache_bytes()
        progress("clean-cache", "Cleaning only APT's downloaded package cache")
        output = apt_operation(["clean"])
        after = cache_bytes()
        released = max(0, before - after) if before is not None and after is not None else None
        record["released_cache_bytes"] = released
    progress("complete", "APT package cache cleaned")
    return {"ok": True, "operation": "clean-cache", "transaction_id": record["id"],
            "cache_bytes_before": before, "cache_bytes_after": after, "released_cache_bytes": released,
            "output": output, "message": "Downloaded APT archives cleaned. Installed packages and personal files are retained."}


def upgrade() -> dict[str, Any]:
    require_root()
    storage = storage_status()
    if storage["is_live"]:
        raise SystemError("System upgrades are disabled in the temporary Live session. Install first.")
    readiness = preflight(storage)
    if not readiness["allowed"]:
        raise SystemError(" ".join(readiness["blockers"]))
    with maintenance_lock(), transaction("upgrade") as record, update_inhibitor() as inhibitor:
        progress("preflight", "Checking package state, power supply and available space")
        readiness = preflight(storage, audit=True)
        record["preflight"] = readiness
        record["inhibitor"] = inhibitor
        if not readiness["allowed"]:
            raise SystemError(" ".join(readiness["blockers"]))
        record["phase"] = "refresh"
        save_transaction(record)
        progress("refresh", "Refreshing authenticated repository indexes")
        apt_operation(["update", "--error-on=any"])
        atomic_write(Path("/var/lib/apt/periodic/update-success-stamp"), "")
        record["phase"] = "check"
        save_transaction(record)
        progress("check", "Resolving the package upgrade with APT")
        pending = check_updates()
        record.update(package_count=pending["count"], packages=pending["packages"][:MAX_RECORDED_PACKAGES],
                      packages_truncated=len(pending["packages"]) > MAX_RECORDED_PACKAGES,
                      packages_verified=False)
        save_transaction(record)
        if not pending["packages"]:
            record.update(packages_verified=True, restart=classify_restart([]))
            result = {"ok": True, "operation": "upgrade", "upgraded": 0, "snapshot": None,
                      "message": "Installed packages are already current"}
        else:
            record["phase"] = "snapshot"
            save_transaction(record)
            snap = None
            if snapshot_capability(storage)[0]:
                progress("snapshot", "Creating and verifying the pre-upgrade snapshot")
                snap = create_snapshot("pre-upgrade")["snapshot"]
                record["snapshot_id"] = snap["id"]
            # The charger may have been disconnected while refreshing indexes.
            readiness = preflight(storage_status())
            if not readiness["allowed"]:
                raise SystemError(" ".join(readiness["blockers"]))
            record["phase"] = "install"
            save_transaction(record)
            progress("install", "APT is downloading and applying the resolved upgrade")
            output = apt_operation(["--assume-yes", "--no-remove", "--with-new-pkgs", "upgrade"])
            progress("verify", "Verifying the installed package versions")
            installed = {item["name"]: item for item in component_versions([item["name"] for item in pending["packages"]])}
            mismatches = [item["name"] for item in pending["packages"]
                          if installed.get(item["name"], {}).get("version") != item["candidate"] or
                          installed.get(item["name"], {}).get("status") != "installed"]
            if mismatches:
                record["verification_failures"] = mismatches[:MAX_RECORDED_PACKAGES]
                raise SystemError("APT exited successfully, but installed versions could not be verified: " + ", ".join(mismatches[:20]))
            record["packages_verified"] = True
            record["restart"] = classify_restart(pending["packages"])
            result = {"ok": True, "operation": "upgrade", "upgraded": pending["count"], "snapshot": snap,
                      "output": output, "message": "Package upgrade completed and installed versions verified. No automatic restart is performed."}
        result.update(transaction_id=record["id"], preflight=readiness)
    # Read the completed record so this boot's previous upgrades and the current
    # system reboot marker both contribute to the visible restart recommendation.
    restart = restart_status()
    result.update(restart=restart, reboot_required=restart["required"],
                  reboot_recommended=restart["level"] == "reboot")
    progress("complete", result["message"])
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aether system maintenance")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "storage", "snapshots", "check-updates", "refresh", "upgrade", "snapshot", "history", "preflight", "clean-cache",
                 "automation", "automation-run", "upgrade-aether", "rollback-aether", "access", "set-password"):
        sub.add_parser(name).add_argument("--json", action="store_true", help="JSON output (also the default)")
    auto = sub.add_parser("set-automation")
    auto.add_argument("mode", choices=("off", "check", "download", "install"))
    auto.add_argument("--json", action="store_true")
    access = sub.add_parser("set-access")
    access.add_argument("mode", choices=("standard", "personal"))
    access.add_argument("--json", action="store_true")
    for name in ("remove-snapshot", "recovery-plan"):
        command = sub.add_parser(name)
        command.add_argument("identifier")
        command.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        operations = {"status": status, "storage": storage_status, "snapshots": snapshots,
                      "check-updates": check_updates, "refresh": refresh,
                      "upgrade": upgrade, "snapshot": snapshot, "history": history,
                      "automation": automation_status,
                      "access": lambda: access_module().query_status(core_context()),
                      "set-access": lambda: access_module().set_mode(core_context(), args.mode),
                      "set-password": lambda: access_module().set_password(core_context()),
                      "set-automation": lambda: automation_module().set_mode(core_context(), args.mode),
                      "automation-run": lambda: automation_module().automatic_run(core_context()),
                      "upgrade-aether": lambda: automation_module().upgrade(core_context()),
                      "rollback-aether": lambda: automation_module().rollback(core_context()),
                      "preflight": lambda: preflight(audit=True), "clean-cache": clean_cache,
                      "remove-snapshot": lambda: remove_snapshot(args.identifier),
                      "recovery-plan": lambda: recovery_plan(args.identifier)}
        value = operations[args.command]()
        if args.command == "snapshots":
            value = {"items": value, "rollback_available": False}
        print(json.dumps(value, indent=2, allow_nan=False))
        return 0
    except (SystemError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, allow_nan=False))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"ok": False, "error": "Cancelled; any package operation already started must be checked"}))
        return 130


if __name__ == "__main__":
    def interrupted(signum, frame):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    raise SystemExit(main())
