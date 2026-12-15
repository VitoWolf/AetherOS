#!/usr/bin/python3
"""Read-only boot diagnostics. Enabled only by aether.smoke=1 in the boot menu."""
import json
import os
import pathlib
import shutil
import subprocess
import time


def command(args):
    result = subprocess.run(args, text=True, capture_output=True, timeout=20)
    return {"exit": result.returncode, "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip()[:1200]}


def main():
    if "aether.smoke=1" not in pathlib.Path("/proc/cmdline").read_text().split():
        return
    checks = {}
    for service in ("NetworkManager", "sddm", "dbus", "aether-power"):
        checks[service] = command(["systemctl", "is-active", service])
    checks["dpkg_audit"] = command(["dpkg", "--audit"])
    checks["power"] = command(["aether-power", "status", "--json"])
    checks["maintenance"] = command(["aether-system", "status", "--json"])
    for name in ("aether-control", "aether-terminal", "systemsettings", "calamares",
                 "kwin_wayland", "plasmashell", "firefox-esr", "konsole"):
        checks["binary_" + name] = bool(shutil.which(name))
    files_entry = pathlib.Path("/usr/share/applications/org.aetheros.Files.desktop")
    checks["aether_files_launcher"] = (files_entry.is_file()
        and "Exec=/usr/bin/aether-control --app files %U" in files_entry.read_text())
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if subprocess.run(["pgrep", "-x", "plasmashell"], capture_output=True).returncode == 0:
            checks["desktop_process"] = True
            break
        time.sleep(2)
    else:
        checks["desktop_process"] = False
    checks["kernel"] = os.uname().release
    checks["mode"] = "UEFI" if pathlib.Path("/sys/firmware/efi").is_dir() else "BIOS"
    checks["live"] = pathlib.Path("/run/live/medium/live/filesystem.squashfs").is_file()
    checks["physical_battery_test"] = "not performed"
    checks["installed_disk_test"] = "separate test required"
    payload = json.dumps(checks, ensure_ascii=False, sort_keys=True)
    pathlib.Path("/run/aether-smoke.json").write_text(payload + "\n")
    print("AETHER_SMOKE " + payload, flush=True)
    # Serial output is useful for CI; no shell, network access or disk writes.
    try:
        with open("/dev/ttyS0", "w") as serial:
            serial.write("\nAETHER_SMOKE " + payload + "\n")
    except OSError:
        pass


if __name__ == "__main__":
    main()

