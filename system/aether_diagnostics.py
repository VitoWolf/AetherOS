#!/usr/bin/python3 -I
"""Export an intentionally small local hardware/power report; no resident agent.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

SAFE_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"}


def read(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def command(args, timeout=30):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                                env=SAFE_ENV, stdin=subprocess.DEVNULL, check=False)
        if result.returncode:
            return {"error": (result.stderr or result.stdout)[-2000:], "exit_code": result.returncode}
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}


def redact_maintenance(value):
    """Keep useful transaction outcomes without exporting APT output or private URLs."""
    if not isinstance(value, dict):
        return value
    result = dict(value)
    if isinstance(result.get("updates"), dict):
        result["updates"] = dict(result["updates"])
        repository = result["updates"].get("repository")
        if isinstance(repository, dict):
            result["updates"]["repository"] = {key: item for key, item in repository.items() if key != "url"}
    if isinstance(result.get("history"), dict):
        result["history"] = dict(result["history"])
        allowed = {"id", "operation", "status", "started_at_utc", "finished_at_utc", "phase",
                   "package_count", "packages_verified", "snapshot_id", "aether_version"}
        result["history"]["items"] = [{key: item for key, item in entry.items() if key in allowed}
                                       for entry in result["history"].get("items", []) if isinstance(entry, dict)]
        result["history"]["details_redacted"] = True
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export Aether hardware diagnostics without serials or network identifiers")
    parser.add_argument("--output", type=Path, help="New report file, never overwritten")
    parser.add_argument("--benchmark", type=int, default=0, metavar="SECONDS", help="Optional 5–3600 second power measurement")
    args = parser.parse_args(argv)
    if args.benchmark and not 5 <= args.benchmark <= 3600:
        parser.error("--benchmark must be between 5 and 3600 seconds")
    report = {
        "schema_version": 1, "aether_version": "1.0.0-rc.3",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "hardware": {"vendor": read("/sys/class/dmi/id/sys_vendor"),
                     "model": read("/sys/class/dmi/id/product_name"),
                     "kernel": os.uname().release, "architecture": os.uname().machine},
        "power": command(["/usr/bin/aether-power", "doctor", "--json"]),
        "system": redact_maintenance(command(["/usr/bin/aether-system", "status", "--json"])),
        "physical_validation": {
            "suspend_resume": "not_run", "wifi_bluetooth": "not_run", "video_decode": "not_run",
            "audio": "not_run", "trackpad": "not_run", "external_displays": "not_run",
            "battery_runtime": "not_run", "installer_on_real_disk": "not_run"},
        "privacy": "Includes hardware model, filesystem metadata, Aether component versions and redacted maintenance outcomes. Maintenance output, repository URLs and boot IDs are omitted. No device serials, MAC/IP addresses, SSIDs or personal files are requested. Review before sharing.",
    }
    if args.benchmark:
        report["benchmark"] = command(["/usr/bin/aether-power", "benchmark", "--duration", str(args.benchmark)], args.benchmark + 30)
    encoded = json.dumps(report, indent=2, allow_nan=False) + "\n"
    try:
        if args.output:
            if os.geteuid() == 0:
                raise PermissionError("Export reports as the normal user, without sudo or pkexec")
            descriptor = os.open(args.output.expanduser(), os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(encoded)
        print(encoded, end="")
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
