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
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import uuid
from typing import Any

VERSION = "1.0.0-rc.1"
SAFE_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C",
            "DEBIAN_FRONTEND": "noninteractive", "NEEDRESTART_MODE": "a"}
SNAPSHOT_DIR = Path("/.aether-snapshots")
STATE_DIR = Path("/var/lib/aether-system")
SNAPSHOT_PATTERN = re.compile(r"aether-\d{8}T\d{6}Z-[0-9a-f]{8}\Z")


class SystemError(Exception):
    pass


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
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)


@contextlib.contextmanager
def maintenance_lock():
    checked_directory(Path("/run/aether-system"))
    descriptor = os.open("/run/aether-system/maintenance.lock",
                         os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise SystemError("Another Aether maintenance operation is already running") from exc
        yield
    finally:
        os.close(descriptor)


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
        manifest: dict[str, Any] = {}
        try:
            if not manifest_path.is_symlink():
                manifest = json.loads(read(manifest_path, "{}"))
                if not isinstance(manifest, dict):
                    manifest = {}
        except (ValueError, TypeError):
            pass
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
    return {
        "schema_version": 1, "version": VERSION, "storage": storage,
        "snapshots": {"supported": supported, "reason": reason, "count": len(entries),
                      "items": entries, "rollback_available": False,
                      "recovery_method": "Manual recovery from Live media; see the installed recovery guide"},
        "updates": {"backend": "apt", "available": Path("/usr/bin/apt-get").is_file(),
                    "upgrade_allowed": not storage["is_live"], "last_refresh_utc": last_refresh,
                    "authentication_checks_disabled": False,
                    "aether_release_repository": False,
                    "scope": "Installed APT packages; no Aether OTA release server is configured"},
        "security": {"secure_boot": secure_boot_status(),
                     "kernel_lockdown": read(Path("/sys/kernel/security/lockdown")) or None},
    }


def parse_updates(text: str) -> list[dict[str, str | None]]:
    packages = []
    for line in text.splitlines():
        match = re.match(r"^Inst\s+(\S+)(?:\s+\[([^]]+)\])?\s+\((\S+)", line)
        if match:
            packages.append({"name": match.group(1), "installed": match.group(2), "candidate": match.group(3)})
    return packages


def check_updates() -> dict[str, Any]:
    result = run(["/usr/bin/apt-get", "--simulate", "-o", "Debug::NoLocking=1", "--with-new-pkgs", "upgrade"], 120)
    if result.returncode:
        raise SystemError("APT simulation failed: " + (result.stderr or result.stdout)[-2500:].strip())
    packages = parse_updates(result.stdout)
    return {"ok": True, "count": len(packages), "packages": packages,
            "source": "Local APT indexes", "refreshed": False,
            "message": "Refresh indexes before relying on this result; checking does not download or install packages"}


APT_BASE = ["/usr/bin/apt-get", "-o", "Dpkg::Use-Pty=0",
            "-o", "APT::Get::AllowUnauthenticated=false",
            "-o", "Acquire::AllowInsecureRepositories=false",
            "-o", "Acquire::AllowDowngradeToInsecureRepositories=false",
            "-o", "Dpkg::Options::=--force-confold"]


def apt_operation(arguments: list[str]) -> str:
    result = run(APT_BASE + arguments, 7200)
    log = (result.stdout + "\n" + result.stderr).strip()
    checked_directory(Path("/var/log/aether"))
    logfile = Path("/var/log/aether/maintenance.log")
    if logfile.is_symlink():
        raise SystemError("Unsafe maintenance log path")
    descriptor = os.open(logfile, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(f"\n[{dt.datetime.now(dt.timezone.utc).isoformat()}] {' '.join(arguments)}\n{log}\n")
    if result.returncode:
        raise SystemError(f"APT failed (exit {result.returncode}): {log[-3500:]}")
    return log[-2500:]


def refresh() -> dict[str, Any]:
    require_root()
    with maintenance_lock():
        output = apt_operation(["update", "--error-on=any"])
        # APT does not consistently update this stamp when invoked by a custom frontend.
        atomic_write(Path("/var/lib/apt/periodic/update-success-stamp"), "")
    return {"ok": True, "operation": "refresh", "message": "Repository indexes refreshed", "output": output}


def create_snapshot(purpose: str = "manual") -> dict[str, Any]:
    """Called under the maintenance lock. No restore/delete path is exposed."""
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
    with maintenance_lock():
        return create_snapshot()


def upgrade() -> dict[str, Any]:
    require_root()
    storage = storage_status()
    if storage["is_live"]:
        raise SystemError("System upgrades are disabled in the temporary Live session. Install first.")
    if storage["available_gib"] < 2:
        raise SystemError("Less than 2 GiB available; make space before upgrading")
    with maintenance_lock():
        apt_operation(["update", "--error-on=any"])
        atomic_write(Path("/var/lib/apt/periodic/update-success-stamp"), "")
        pending = check_updates()
        if not pending["packages"]:
            return {"ok": True, "operation": "upgrade", "upgraded": 0, "snapshot": None,
                    "message": "Installed packages are already current"}
        snap = create_snapshot("pre-upgrade")["snapshot"] if snapshot_capability(storage)[0] else None
        output = apt_operation(["--assume-yes", "--no-remove", "--with-new-pkgs", "upgrade"])
    kernel_changed = any(p["name"].startswith(("linux-image", "linux-headers")) for p in pending["packages"])
    return {"ok": True, "operation": "upgrade", "upgraded": pending["count"], "snapshot": snap,
            "reboot_required": True if Path("/run/reboot-required").exists() else None,
            "reboot_recommended": kernel_changed, "output": output,
            "message": "Package upgrade completed. Kernel or driver updates may require a reboot."}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aether system maintenance")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "storage", "snapshots", "check-updates", "refresh", "upgrade", "snapshot"):
        sub.add_parser(name).add_argument("--json", action="store_true", help="JSON output (also the default)")
    args = parser.parse_args(argv)
    try:
        operations = {"status": status, "storage": storage_status, "snapshots": snapshots,
                      "check-updates": check_updates, "refresh": refresh,
                      "upgrade": upgrade, "snapshot": snapshot}
        value = operations[args.command]()
        if args.command == "snapshots":
            value = {"items": value, "rollback_available": False}
        print(json.dumps(value, indent=2, allow_nan=False))
        return 0
    except (SystemError, OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, allow_nan=False))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"ok": False, "error": "Cancelled; any package operation already started must be checked"}))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
