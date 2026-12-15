#!/usr/bin/env python3
"""Install the Aether Calamares configuration into a prepared Debian image.

The .conf/.desc files are JSON, which is valid YAML 1.2 accepted by Calamares.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import json
import os
from pathlib import Path
import shutil


LEGACY_CALAMARES_STUB = b"[Desktop Entry]\nType=Application\nName=System installer\nHidden=true\n"
CALAMARES_DIVERSION = ("/usr/share/applications/calamares.desktop",
                      "/usr/share/applications/calamares.desktop.orig", "calamares-settings-debian")


def remove_legacy_calamares_stub(root):
    """Remove only Aether's old placeholder that obstructs Debian's postrm."""
    root = Path(root)
    if not root.is_absolute() or root.is_symlink() or root.resolve() == Path("/"):
        raise ValueError("An absolute prepared Debian image root is required")
    root = root.resolve()
    if not (root / "etc/debian_version").is_file():
        raise ValueError("The target is not a prepared Debian image")
    paths = [root / item.lstrip("/") for item in CALAMARES_DIVERSION[:2]]
    paths.append(root / "var/lib/dpkg/diversions")
    for path in paths:
        if path.is_symlink() or not path.parent.resolve().is_relative_to(root):
            raise ValueError("Refusing a symlink or escaping Calamares diversion path")
    desktop, original, database = paths
    if not desktop.exists():
        return False
    if not desktop.is_file() or desktop.read_bytes() != LEGACY_CALAMARES_STUB:
        raise ValueError("Foreign calamares.desktop: refusing to remove or overwrite it")
    if not original.is_file() or not database.is_file():
        raise ValueError("The regular diverted original and dpkg diversion database are required")
    lines = database.read_text(encoding="utf-8").splitlines()
    if len(lines) % 3:
        raise ValueError("Malformed dpkg diversion database")
    records = [tuple(lines[i:i + 3]) for i in range(0, len(lines), 3)
               if lines[i] == CALAMARES_DIVERSION[0]]
    if records != [CALAMARES_DIVERSION]:
        raise ValueError("Calamares diversion owner or target differs from Debian's expected record")
    desktop.unlink()
    return True


def put(root, relative, content, mode=0o644):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(mode)


def config(root, name, value):
    put(root, "etc/calamares/" + name, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def configure(root):
    source = Path(__file__).resolve().parent / "installer"
    root = Path(root).resolve()
    if root == Path("/") or not (root / "etc/debian_version").is_file():
        raise ValueError("Supply the prepared image root; the build host root is forbidden")
    # Debian already hides its upstream entry with a package-owned diversion.
    # An older Aether stub at the diverted path prevented that package's postrm
    # from restoring the original during target cleanup. Check before any writes.
    remove_legacy_calamares_stub(root)
    project = source.parent.parent
    version_file = project / "VERSION"
    version = version_file.read_text().strip() if version_file.exists() else "1.0.0-rc.1"
    settings = {
        "modules-search": ["local", "/usr/lib/calamares/modules"],
        "oem-setup": False, "disable-cancel": False, "disable-cancel-during-exec": False,
        "quit-at-end": False, "prompt-install": True, "dont-chroot": False,
        "branding": "aether",
        "sequence": [
            {"show": ["welcome", "locale", "keyboard", "partition", "users", "summary"]},
            {"exec": ["aether-preflight", "partition", "mount", "unpackfs", "luksbootkeyfile",
                      "machineid", "fstab", "locale", "keyboard", "localecfg", "users",
                      "displaymanager", "networkcfg", "hwclock", "services-systemd",
                      "aether-offline", "aether-bootpackages", "aether-cleanup", "grubcfg", "bootloader",
                      "plymouthcfg", "initramfscfg", "initramfs", "aether-finalize", "umount"]},
            {"show": ["finished"]},
        ],
    }
    config(root, "settings.conf", settings)
    config(root, "modules/welcome.conf", {
        "showSupportUrl": False, "showKnownIssuesUrl": False, "showReleaseNotesUrl": False,
        "requirements": {"requiredStorage": 20, "requiredRam": 1.5,
                         "check": ["storage", "ram", "power", "root"],
                         "required": ["storage", "ram", "root"]},
    })
    # Calamares 3.3.14 defaults to America/New_York without this module config.
    # Its LocaleConfiguration derives it_IT formats from Rome's country (IT),
    # independently of the selected UI language. Keep both editable by users;
    # there is no supported separate default-format key to force here. Omitting
    # geoip disables network lookup entirely and makes offline startup stable.
    config(root, "modules/locale.conf", {
        "region": "Europe", "zone": "Rome", "useSystemTimezone": False,
        "adjustLiveTimezone": False,
    })
    config(root, "modules/partition.conf", {
        "efi": {"mountPoint": "/boot/efi", "recommendedSize": "600MiB", "minimumSize": "300MiB", "label": "EFI"},
        "defaultFileSystemType": "btrfs", "availableFileSystemTypes": ["btrfs", "ext4"],
        "userSwapChoices": ["small", "none", "suspend"], "initialSwapChoice": "small",
        "initialPartitioningChoice": "none", "allowManualPartitioning": True,
        "alwaysShowPartitionLabels": True, "drawNestedPartitions": True,
        "luksGeneration": "luks1",
    })
    config(root, "modules/mount.conf", {
        "extraMounts": [
            {"device": "proc", "fs": "proc", "mountPoint": "/proc"},
            {"device": "sys", "fs": "sysfs", "mountPoint": "/sys"},
            {"device": "/dev", "mountPoint": "/dev", "options": ["bind"]},
            {"device": "tmpfs", "fs": "tmpfs", "mountPoint": "/run"},
            {"device": "/run/udev", "mountPoint": "/run/udev", "options": ["bind"]},
            {"device": "/dev/pts", "mountPoint": "/dev/pts", "options": ["bind"]},
            {"device": "efivarfs", "fs": "efivarfs", "mountPoint": "/sys/firmware/efi/efivars", "efi": True},
        ],
        "btrfsSubvolumes": [
            {"mountPoint": "/", "subvolume": "/@"},
            {"mountPoint": "/home", "subvolume": "/@home"},
            {"mountPoint": "/var/cache", "subvolume": "/@cache"},
            {"mountPoint": "/var/log", "subvolume": "/@log"},
        ],
        "btrfsSwapSubvol": "/@swap",
        "mountOptions": [
            {"filesystem": "default", "options": ["defaults", "noatime"]},
            {"filesystem": "efi", "options": ["defaults", "umask=0077"]},
            {"filesystem": "btrfs", "options": ["defaults", "noatime", "compress=zstd:1"], "ssdOptions": ["discard=async"]},
            {"filesystem": "btrfs_swap", "options": ["defaults", "noatime"]},
        ],
    })
    config(root, "modules/fstab.conf", {"crypttabOptions": "luks,keyscript=/bin/cat",
                                           "tmpOptions": {"default": {"tmpfs": False, "options": ""}}})
    config(root, "modules/users.conf", {
        "defaultGroups": ["sudo", "audio", "video", "plugdev", "netdev", "lpadmin", "scanner", "bluetooth"],
        "setRootPassword": False, "doAutologin": False,
        "passwordRequirements": {"minLength": 4, "maxLength": 128},
        "allowWeakPasswords": False, "allowWeakPasswordsDefault": False,
        "user": {"shell": "/bin/bash", "home_permissions": "0700"},
    })
    config(root, "aether-account-mode.json", {"schema": 1, "mode": "password"})
    config(root, "modules/displaymanager.conf", {
        "displaymanagers": ["sddm"], "basicSetup": False,
        "defaultDesktopEnvironment": {"executable": "startplasma-wayland", "desktopFile": "plasma"},
    })
    config(root, "modules/unpackfs.conf", {"unpack": [{"source": "/run/live/medium/live/filesystem.squashfs", "sourcefs": "squashfs", "destination": ""}]})
    config(root, "modules/bootloader.conf", {
        "efiBootLoader": "grub", "grubInstall": "grub-install", "grubMkconfig": "grub-mkconfig",
        "grubCfg": "/boot/grub/grub.cfg", "grubProbe": "grub-probe", "efiBootMgr": "efibootmgr",
        "efiBootloaderId": "Aether", "installEFIFallback": True,
    })
    config(root, "modules/grubcfg.conf", {
        "overwrite": True, "prefer_grub_d": False, "keep_distributor": False,
        "kernel_params": ["quiet"], "always_use_defaults": True,
        "defaults": {"GRUB_TIMEOUT": 5, "GRUB_DEFAULT": "0", "GRUB_TIMEOUT_STYLE": "menu",
                     "GRUB_DISABLE_RECOVERY": False, "GRUB_DISABLE_OS_PROBER": "true"},
    })
    config(root, "modules/initramfs.conf", {"kernel": "all", "be_unsafe": False})
    config(root, "modules/machineid.conf", {"systemd": True, "dbus": True, "symlink": True,
                                                "entropy-copy": True, "entropy-files": ["/var/lib/systemd/random-seed"]})
    config(root, "modules/finished.conf", {"restartNowEnabled": True, "restartNowChecked": False,
                                              "restartNowCommand": "systemctl -i reboot"})
    phases = {
        "aether-preflight": ("preflight", "Verifica del supporto di installazione"),
        "aether-offline": ("prepare", "Preparazione dei pacchetti locali"),
        "aether-bootpackages": ("bootpackages", "Preparazione del sistema di avvio"),
        "aether-cleanup": ("cleanup", "Configurazione del sistema installato"),
        "aether-finalize": ("finalize", "Completamento dell'installazione"),
    }
    for name, (phase, title) in phases.items():
        directory = "usr/lib/calamares/modules/" + name
        put(root, directory + "/module.desc", json.dumps({"type": "job", "name": name, "interface": "python", "script": "main.py"}, indent=2) + "\n")
        put(root, directory + "/main.py",
            "# SPDX-License-Identifier: GPL-3.0-or-later\n"
            "import importlib.util\n"
            "_spec = importlib.util.spec_from_file_location('aether_installer', '/usr/share/calamares/aether/installer.py')\n"
            "_impl = importlib.util.module_from_spec(_spec)\n"
            "_spec.loader.exec_module(_impl)\n"
            "def pretty_name():\n    return " + repr(title) + "\n"
            "def run():\n    return _impl.run_phase(" + repr(phase) + ")\n")
    put(root, "usr/share/calamares/aether/installer.py", (source / "aether_installer.py").read_text())
    for filename in ("account-choice.py", "live-setup.py"):
        put(root, "usr/share/calamares/aether/" + filename, (source / filename).read_text())
    for filename in ("installer-launch", "live-desktop"):
        put(root, "usr/libexec/aether/" + filename, (source / filename).read_text(), 0o755)
    put(root, "usr/share/polkit-1/actions/org.aetheros.installer.policy", (source / "org.aetheros.installer.policy").read_text())
    branding = {
        "componentName": "aether", "welcomeStyleCalamares": False, "welcomeExpandingLogo": True,
        "windowExpanding": "normal", "windowSize": "1080px,720px", "windowPlacement": "center",
        "sidebar": "widget", "navigation": "widget",
        "strings": {"productName": "Aether OS", "shortProductName": "Aether",
                    "version": version, "shortVersion": version,
                    "versionedName": "Aether OS " + version,
                    "shortVersionedName": "Aether " + version,
                    "bootloaderEntryName": "Aether OS", "productUrl": "https://www.debian.org/",
                    "supportUrl": "", "knownIssuesUrl": "", "releaseNotesUrl": "", "donateUrl": ""},
        "images": {"productLogo": "aether.svg", "productIcon": "aether.svg", "productWelcome": "welcome.svg"},
        "style": {"SidebarBackground": "#e9edf5", "SidebarText": "#50586b", "SidebarTextCurrent": "#171a25", "SidebarBackgroundCurrent": "#d8e8fd"},
        "slideshow": "show.qml", "slideshowAPI": 2, "uploadServer": {"type": "none"},
    }
    config(root, "branding/aether/branding.desc", branding)
    for filename in ("show.qml", "stylesheet.qss", "welcome.svg", "indicator-check.svg"):
        put(root, "etc/calamares/branding/aether/" + filename, (source / filename).read_text())
    logo = project / "desktop/share/icons/hicolor/scalable/apps/aether.svg"
    put(root, "etc/calamares/branding/aether/aether.svg", logo.read_text())
    put(root, "usr/bin/aether-installer", (source / "aether-installer").read_text(), 0o755)
    # Compatibility with the already-integrated Debian launcher name.
    put(root, "usr/bin/calamares-install-debian", "#!/bin/sh\nexec /usr/bin/aether-installer \"$@\"\n", 0o755)
    put(root, "usr/share/applications/org.aetheros.Installer.desktop",
        "[Desktop Entry]\nType=Application\nName=Install Aether OS\nName[it]=Installa Aether OS\n"
        "Comment=Installazione guidata sul disco, dopo la tua conferma\nExec=/usr/bin/aether-installer\n"
        "TryExec=/usr/bin/aether-installer\nIcon=aether\nTerminal=false\nStartupNotify=true\nCategories=System;\n")
    # Leave calamares.desktop absent: calamares-settings-debian owns its diversion.
    # Only suppress the compatibility name; Aether supplies the visible entry.
    put(root, "usr/share/applications/calamares-install-debian.desktop",
        "[Desktop Entry]\nType=Application\nName=System installer\nHidden=true\n")
    autostart = root / "etc/xdg/autostart/calamares-desktop-icon.desktop"
    autostart.unlink(missing_ok=True)
    put(root, "etc/xdg/autostart/aether-live-desktop.desktop",
        "[Desktop Entry]\nType=Application\nName=Aether Live installer shortcut\n"
        "Exec=/usr/libexec/aether/live-desktop\nTryExec=/usr/libexec/aether/live-desktop\n"
        "OnlyShowIn=KDE;\nNoDisplay=true\nX-KDE-autostart-phase=2\n")
    print("Aether Calamares configuration installed. Media signature and offline dependency preflight enabled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rootfs", type=Path)
    parser.add_argument("--remove-legacy-desktop-only", action="store_true",
                        help="Only remove the exact old Aether stub after checking Debian's diversion")
    args = parser.parse_args()
    if args.remove_legacy_desktop_only:
        changed = remove_legacy_calamares_stub(args.rootfs)
        print("Removed the verified legacy Aether desktop stub." if changed else "No legacy Aether desktop stub present.")
    else:
        configure(args.rootfs)
