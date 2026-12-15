#!/usr/bin/python3 -I
"""Configure only the ephemeral, verified Live boot, never an installed PC."""
# SPDX-License-Identifier: GPL-3.0-or-later
import configparser
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys


def select_graphics_session(cmdline, drm=Path("/sys/class/drm")):
    """Conservative X11 fallback when no physical DRM render device exists."""
    options = cmdline.split()
    if "aether.session=x11" in options:
        return "plasmax11.desktop"
    if "aether.session=wayland" in options:
        return "plasma.desktop"
    # A DRM render node is not proof of hardware acceleration. QEMU virtio
    # exposes device/driver as virtio-pci on some kernels; unknown transport
    # drivers must not be mistaken for a physical graphics driver.
    physical = {"i915", "xe", "amdgpu", "radeon", "nouveau", "nvidia", "nvidia-drm"}
    for node in drm.glob("renderD*"):
        driver = node / "device/driver"
        if driver.is_symlink():
            try:
                name = driver.resolve(strict=True).name
            except (OSError, RuntimeError):
                continue
            if name in physical:
                return "plasma.desktop"
    return "plasmax11.desktop"


# Scope the CPU-only Qt Quick scene graph to Plasma itself. No global
# environment changes, no effect on hardware-accelerated applications.
PLASMA_COMPAT_PATH = "etc/systemd/user/plasma-plasmashell.service.d/90-aether-software-rendering.conf"
PLASMA_COMPAT_UNIT = "[Service]\nEnvironment=QT_QUICK_BACKEND=software\nEnvironment=QSG_RENDER_LOOP=basic\n"


def safe_graphics_commands(home):
    # Avoid the Wayland DRM + software GL compositor path that crashed Plasma.
    # Preserve the Aether panels and applications, but use opaque materials.
    return [
        ["kwinrc", "Compositing", "Enabled", "false"],
        ["kwinrc", "Plugins", "blurEnabled", "false"],
        ["kwinrc", "Plugins", "contrastEnabled", "false"],
        ["kwinrc", "org.kde.kdecoration2", "library", "org.kde.breeze"],
        ["kwinrc", "org.kde.kdecoration2", "theme", "Breeze"],
        ["plasmarc", "Theme", "name", "aether-solid"],
    ]


def main():
    medium = Path("/run/live/medium")
    if (os.geteuid() != 0 or len(sys.argv) != 2 or not medium.is_mount()
            or not (medium / "live/filesystem.squashfs").is_file()
            or "boot=live" not in Path("/proc/cmdline").read_text().split()):
        raise RuntimeError("Live setup is restricted to the booted Aether Live image")
    user = sys.argv[1]
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
        raise RuntimeError("Invalid Live account")
    account = pwd.getpwnam(user)
    if account.pw_uid < 1000:
        raise RuntimeError("Live account must not be a system account")
    # Extensionless installed executable: use an explicit loader.
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader("aether_system", SourceFileLoader("aether_system", "/usr/bin/aether-system"))
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    access = core.access_module()
    if not access.is_admin(account):
        raise RuntimeError("The Live account is not an administrator")
    vendor_hashes = {}
    for service in ("sddm", "kde"):
        path = Path("/etc/pam.d") / service
        content, vendor = access.local_pam_source(core, service)
        if vendor:
            vendor_hashes[service] = hashlib.sha256(content.encode()).hexdigest()
        core.atomic_write(path, access.local_pam_text(content, user, account.pw_uid, True))
    # No public default password to remember. The ephemeral Live system does
    # not run sshd; its per-service local login and signed installer are usable.
    subprocess.run(["/usr/bin/passwd", "--delete", user], env=core.SAFE_ENV,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=15, check=True)
    state, rule = access.paths(core, account.pw_uid)
    core.atomic_write(state, json.dumps({"schema": 1, "uid": account.pw_uid, "user": user,
                                        "mode": "personal", "passwordless_local": True, "pam_vendor_hashes": vendor_hashes,
                                        "source": "ephemeral-live-session"}, indent=2) + "\n")
    core.atomic_write(rule, access.render_rule(user, account.pw_uid))
    installer_rule = (
        "// Ephemeral Live overlay only. Not copied to the installed system.\n"
        "polkit.addRule(function(action, subject) {\n"
        "    if (action.id === 'org.aetheros.installer.launch' && subject.local && subject.active &&\n"
        f"        subject.user === {json.dumps(user)} && subject.isInGroup('sudo')) {{\n"
        "        try {\n"
        f"            if (polkit.spawn(['/usr/bin/id', '-u', {json.dumps(user)}]).trim() === '{account.pw_uid}') return polkit.Result.YES;\n"
        "        } catch (error) {}\n"
        "    }\n"
        "    return polkit.Result.NOT_HANDLED;\n"
        "});\n")
    core.atomic_write(Path("/etc/polkit-1/rules.d/39-aether-live-installer.rules"), installer_rule)
    session = select_graphics_session(Path("/proc/cmdline").read_text())
    session_path = Path("/usr/share/xsessions" if session == "plasmax11.desktop" else "/usr/share/wayland-sessions") / session
    if not session_path.is_file():
        raise RuntimeError("The selected Plasma session is missing: " + session)
    core.atomic_write(Path("/run/aether-graphics-session"), session + "\n")
    print("AETHER_GRAPHICS_SELECTION " + session, flush=True)
    sddm_path = Path("/etc/sddm.conf")
    original = access.owned_text(core, sddm_path)
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    config.read_string(original)
    if config.get("Autologin", "User", fallback="").strip() == user:
        config.set("Autologin", "Session", session)
        config.set("Autologin", "Relogin", "true")
        import io
        output = io.StringIO()
        config.write(output)
        core.atomic_write(sddm_path, output.getvalue())
    home = Path(account.pw_dir)
    if home != Path("/home") / user or home.is_symlink():
        raise RuntimeError("Invalid Live home")
    directory = home / ".config"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink():
        raise RuntimeError("Invalid Live configuration path")
    screenlock = directory / "kscreenlockerrc"
    if screenlock.is_symlink():
        raise RuntimeError("Invalid Live screen lock path")
    screenlock.write_text("[Daemon]\nAutolock=false\nLockOnResume=false\n")
    screenlock.chmod(0o600)
    os.chown(directory, account.pw_uid, account.pw_gid)
    os.chown(screenlock, account.pw_uid, account.pw_gid)
    if session == "plasmax11.desktop":
        # Set the backend before SDDM starts the user manager and shell.
        core.atomic_write(Path("/") / PLASMA_COMPAT_PATH, PLASMA_COMPAT_UNIT)
        for filename, group, key, value in safe_graphics_commands(home):
            subprocess.run(["/usr/sbin/runuser", "-u", user, "--", "/usr/bin/kwriteconfig6",
                            "--file", str(directory / filename), "--group", group, "--key", key, value],
                           env=core.SAFE_ENV, stdin=subprocess.DEVNULL, timeout=15, check=True)


if __name__ == "__main__":
    main()
