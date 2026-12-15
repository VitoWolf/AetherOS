"""Calamares integration for authenticated, offline Aether installation.

SPDX-License-Identifier: GPL-3.0-or-later
The running installer uses Calamares' actual rootMountPoint, never mount-output
grep heuristics. All subprocesses have fixed executables and argument vectors.
"""
from __future__ import annotations

import contextlib
import html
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

MEDIA = Path("/run/live/medium")
KEYRING = Path("/usr/share/keyrings/aether-media-keyring.gpg")
TARGET_MEDIA = "run/aether-install-media"
TARGET_SOURCE = "etc/apt/aether-offline.list"
AETHER_SOURCE = "etc/apt/sources.list.d/aether-release.sources"
AETHER_REMOTE = "etc/aether-update/remote.json"
AETHER_PUBLIC_KEY = "usr/share/keyrings/aether-release.gpg"
AETHER_REPOSITORY_URL = "https://vitowolf.github.io/AetherOS"
AETHER_REPOSITORY_FINGERPRINT = "1206944B41278832B3DF6568BA712D1AD1ABBC23"
ACCOUNT_MODE = Path("/etc/calamares/aether-account-mode.json")
USERS_CONF = Path("/etc/calamares/modules/users.conf")
ACCOUNT_STYLESHEET = Path("/etc/calamares/branding/aether/stylesheet.qss")
LIVE_PACKAGES = (
    "live-boot", "live-boot-initramfs-tools", "live-config", "live-config-systemd",
    "live-tools", "calamares", "calamares-settings-debian",
)
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
       "DEBIAN_FRONTEND": "noninteractive", "DEBCONF_NONINTERACTIVE_SEEN": "true"}
APT_SECURITY = ["-o", "APT::Get::AllowUnauthenticated=false",
                "-o", "Acquire::AllowInsecureRepositories=false",
                "-o", "Acquire::AllowDowngradeToInsecureRepositories=false",
                "-o", "APT::Install-Recommends=false",
                "-o", "Dpkg::Use-Pty=0"]


class InstallerError(Exception):
    pass


def load_access():
    source = (Path("/usr/lib/aether-system/aether_access.py") if Path(__file__).parent == Path("/usr/share/calamares/aether")
              else Path(__file__).resolve().parents[2] / "system/aether_access.py")
    spec = importlib.util.spec_from_file_location("aether_access", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def account_settings(mode):
    if mode not in ("password", "passwordless"):
        raise InstallerError("Modalità di accesso non valida.")
    # Calamares 3.3.14 permits an empty password with minLength 0. Zero maxLength
    # is ignored upstream; empty-only is enforced by the profile UI plus the
    # pre-partition check, without ever decoding or logging the password.
    return {"doAutologin": mode == "passwordless", "setRootPassword": False,
            "passwordRequirements": {"minLength": 0 if mode == "passwordless" else 4,
                                     "maxLength": 128},
            "allowWeakPasswords": False, "allowWeakPasswordsDefault": False}


def account_styles(mode):
    account_settings(mode)
    if mode == "passwordless":
        return '''
/* AETHER ACCOUNT MODE */
QLineEdit#textBoxUserPassword, QLineEdit#textBoxUserVerifiedPassword {
    qproperty-enabled: false; qproperty-placeholderText: "Non richiesta";
    qproperty-toolTip: "Hai scelto l'accesso senza password per questo PC personale.";
    background: #e9edf5; color: #78859b;
}
QCheckBox#checkBoxDoAutoLogin { qproperty-enabled: false; }
QLabel#password_label_2 { qproperty-text: "Accesso senza password. Potrai aggiungerne una in Aether Control."; }
'''
    return '''
/* AETHER ACCOUNT MODE */
QLineEdit#textBoxUserPassword, QLineEdit#textBoxUserVerifiedPassword {
    qproperty-toolTip: "Scegli da 4 a 128 caratteri e ripeti la stessa password.";
}
QLabel#password_label_2 { qproperty-text: "Scegli una password di almeno 4 caratteri."; }
'''


def configure_account_mode(mode):
    settings = account_settings(mode)
    if os.geteuid() != 0:
        raise InstallerError("La configurazione del programma richiede l'avvio autorizzato.")
    for path in (USERS_CONF, ACCOUNT_MODE, ACCOUNT_STYLESHEET):
        if path.is_symlink() or not path.is_file() or path.stat().st_uid != 0 or path.stat().st_mode & 0o022:
            raise InstallerError("La configurazione del programma di installazione non è valida.")
    users = json.loads(USERS_CONF.read_text())
    users.update(settings)
    stylesheet = ACCOUNT_STYLESHEET.read_text().split("/* AETHER ACCOUNT MODE */")[0].rstrip()
    ACCOUNT_STYLESHEET.write_text(stylesheet + "\n" + account_styles(mode))
    USERS_CONF.write_text(json.dumps(users, ensure_ascii=False, indent=2) + "\n")
    ACCOUNT_MODE.write_text(json.dumps({"schema": 1, "mode": mode}) + "\n")


def account_preflight(storage):
    if ACCOUNT_MODE.is_symlink() or not ACCOUNT_MODE.is_file():
        raise InstallerError("Avvia il programma dalla voce Installa Aether OS.")
    info = ACCOUNT_MODE.stat()
    if info.st_uid != 0 or info.st_mode & 0o022 or info.st_size > 1024:
        raise InstallerError("Configurazione dell'accesso non valida.")
    mode = json.loads(ACCOUNT_MODE.read_text()).get("mode")
    account_settings(mode)
    user = storage.value("username")
    if mode == "passwordless":
        if not isinstance(user, str) or not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
            raise InstallerError("Per l'accesso senza password scegli un nome utente semplice, con lettere minuscole e numeri.")
        if storage.value("autoLoginUser") != user:
            raise InstallerError("Hai scelto l'accesso senza password: nella pagina Utenti mantieni selezionato l'accesso automatico.")
        # Calamares String::obscure preserves an empty string. Compare only to
        # empty: no plaintext, decoding, output or password field in a log.
        if storage.value("password") != "":
            raise InstallerError("Hai scelto l'accesso senza password: lascia vuoti i campi della password.")
    storage.insert("aetherAccountMode", mode)


def configure_target_account(root, user, mode):
    account_settings(mode)
    if mode == "password":
        return  # Calamares owns ordinary credentials and the chosen autologin.
    access = load_access()
    if not isinstance(user, str) or not access.USERNAME.fullmatch(user):
        raise InstallerError("Account dell'installazione non valido.")
    records = [line.split(":") for line in target(root, "etc/passwd").read_text().splitlines()]
    records = [row for row in records if len(row) == 7 and row[0] == user]
    if len(records) != 1 or not records[0][2].isdigit() or int(records[0][2]) < 1000:
        raise InstallerError("Calamares non ha creato l'account personale atteso.")
    uid, gid = int(records[0][2]), int(records[0][3])
    groups = [line.split(":") for line in target(root, "etc/group").read_text().splitlines()]
    if not any(len(row) == 4 and row[0] == "sudo" and
               (str(gid) == row[2] or user in row[3].split(",")) for row in groups):
        raise InstallerError("L'account personale deve appartenere al gruppo amministratori.")
    changes = []
    vendor_hashes = {}
    for service in ("sddm", "kde"):
        relative = f"etc/pam.d/{service}"
        local = target(root, relative)
        source = local if local.exists() else target(root, f"usr/lib/pam.d/{service}")
        original = source.read_text()
        if source != local:
            vendor_hashes[service] = hashlib.sha256(original.encode()).hexdigest()
        changes.append((relative, access.local_pam_text(original, user, uid, True)))
    import configparser
    sddm = configparser.ConfigParser(interpolation=None)
    sddm.read_string(target(root, "etc/sddm.conf").read_text())
    if sddm.get("Autologin", "User", fallback="").strip() != user:
        raise InstallerError("Il login automatico non è stato configurato correttamente.")
    home = records[0][5]
    if home != f"/home/{user}":
        raise InstallerError("Percorso della cartella personale inatteso.")
    for relative in (f"home/{user}", f"home/{user}/.config", f"home/{user}/.config/kscreenlockerrc"):
        if (root / relative).is_symlink():
            raise InstallerError("La configurazione personale contiene un collegamento inatteso.")
    # Replace Calamares' hash-of-empty with an unusable password: remote PAM/SSH
    # and sudo get no empty-password bypass. Only the two local services above
    # permit this exact name AND UID; personal polkit grants selected actions.
    chroot(root, ["/usr/sbin/usermod", "--password", "!", user])
    for relative, content in changes:
        write(root, relative, content)
    write(root, f"etc/polkit-1/rules.d/40-aether-personal-{uid}.rules", access.render_rule(user, uid))
    write(root, f"var/lib/aether-system/access/{uid}.json", json.dumps({
        "schema": 1, "mode": "personal", "user": user, "uid": uid,
        "passwordless_local": True, "pam_vendor_hashes": vendor_hashes,
        "source": "installer-explicit-choice"}, indent=2) + "\n")
    write(root, "etc/sddm.conf.d/90-aether-personal.conf",
          f"[Autologin]\nUser={user}\nSession=plasma.desktop\nRelogin=true\n")
    relative = home.lstrip("/") + "/.config/kscreenlockerrc"
    write(root, relative, "[Daemon]\nAutolock=false\nLockOnResume=false\n", 0o600)
    path = target(root, relative)
    os.chown(path.parent, uid, gid)
    os.chown(path, uid, gid)


def configure_target_graphics(root, user, selected=None):
    """Carry the Live compatibility selection into a fresh installation only."""
    import configparser
    import io
    if selected is None:
        marker = Path("/run/aether-graphics-session")
        selected = marker.read_text().strip() if marker.is_file() else "plasma.desktop"
    if selected != "plasmax11.desktop":
        return
    if not isinstance(user, str) or not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
        raise InstallerError("Invalid user for graphical compatibility configuration")
    if not target(root, "usr/share/xsessions/plasmax11.desktop").is_file():
        raise InstallerError("The selected X11 compatibility session is missing")
    for relative in ("etc/sddm.conf", "etc/sddm.conf.d/90-aether-personal.conf"):
        path = target(root, relative)
        if not path.is_file():
            continue
        config = configparser.ConfigParser(interpolation=None)
        config.optionxform = str
        config.read_string(path.read_text())
        if config.get("Autologin", "User", fallback="") == user:
            config.set("Autologin", "Session", selected)
            output = io.StringIO()
            config.write(output)
            write(root, relative, output.getvalue())
    # SDDM's remembered session selects the compatibility session at a normal
    # password-based login as well; no autologin is enabled by this helper.
    state = target(root, "var/lib/sddm/state.conf")
    if state.parent.is_dir():
        config = configparser.ConfigParser(interpolation=None)
        config.optionxform = str
        if state.is_file():
            config.read_string(state.read_text())
        if not config.has_section("Last"):
            config.add_section("Last")
        config.set("Last", "Session", "/usr/share/xsessions/" + selected)
        output = io.StringIO()
        config.write(output)
        owner = state.stat() if state.is_file() else state.parent.stat()
        write(root, "var/lib/sddm/state.conf", output.getvalue())
        os.chown(state, owner.st_uid, owner.st_gid)
    spec = importlib.util.spec_from_file_location("live_graphics_policy", Path(__file__).with_name("live-setup.py"))
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    write(root, policy.PLASMA_COMPAT_PATH, policy.PLASMA_COMPAT_UNIT)
    for filename, group, key, value in policy.safe_graphics_commands(Path("/home") / user):
        chroot(root, ["/usr/sbin/runuser", "-u", user, "--", "/usr/bin/kwriteconfig6",
                      "--file", f"/home/{user}/.config/{filename}", "--group", group, "--key", key, value])


def command(args: list[str], timeout: int = 600, input_text: str | None = None,
            check: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(args, input=input_text, text=True, capture_output=True,
                                env=ENV, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InstallerError(f"{Path(args[0]).name} could not complete: {exc}") from exc
    if check and result.returncode:
        detail = (result.stdout + "\n" + result.stderr).strip()[-6000:]
        raise InstallerError(f"{Path(args[0]).name} failed (exit {result.returncode}):\n{detail}")
    return result


def validate_root(value: str) -> Path:
    if not isinstance(value, str) or not value.startswith("/"):
        raise InstallerError("Calamares did not provide an absolute installation root")
    root = Path(value)
    if root.is_symlink() or root.resolve() == Path("/") or len(root.resolve().parts) < 3:
        raise InstallerError("Refusing an unsafe installation root")
    root = root.resolve()
    if not root.is_mount() or not (root / "etc/debian_version").is_file():
        raise InstallerError("The installation root is not a mounted Debian target")
    return root


def target(root: Path, relative: str, final_symlink: bool = False) -> Path:
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise InstallerError("Unsafe relative installation path")
    destination = root / rel
    resolved_parent = destination.parent.resolve()
    if resolved_parent != root and root not in resolved_parent.parents:
        raise InstallerError("An installation path escapes the mounted target")
    if destination.is_symlink() and not final_symlink:
        raise InstallerError(f"Refusing a symbolic-link destination: {relative}")
    return destination


def write(root: Path, relative: str, content: str, mode: int = 0o644) -> None:
    destination = target(root, relative)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content, encoding="utf-8")
    destination.chmod(mode)


def chroot(root: Path, args: list[str], timeout: int = 600, input_text: str | None = None,
           check: bool = True) -> subprocess.CompletedProcess[str]:
    return command(["/usr/sbin/chroot", str(root)] + args, timeout, input_text, check)


def firmware_packages(firmware: str, platform_bits: str = "64") -> list[str]:
    if firmware not in ("efi", "bios"):
        raise InstallerError("Unknown firmware boot mode")
    if firmware == "efi":
        if platform_bits.strip() != "64":
            raise InstallerError("This image supports x86-64 UEFI. 32-bit UEFI needs a different bootloader image.")
        return ["grub-efi-amd64"]
    return ["grub-pc"]


def source_line(medium: Path, keyring: Path) -> str:
    # These are fixed absolute paths in production. URI quoting also permits an
    # isolated build-time test path without interpolating it into shell code.
    if not medium.is_absolute() or not keyring.is_absolute() or " " in str(keyring):
        raise InstallerError("Invalid offline repository path")
    return f"deb [arch=amd64 signed-by={keyring}] {medium.as_uri()} trixie main\n"


def verify_repository(medium: Path, keyring: Path, firmware: str,
                      platform_bits: str = "64", temporary_parent: Path = Path("/run")) -> None:
    if not (medium / "dists/trixie/InRelease").is_file():
        raise InstallerError("The installation medium does not contain its signed offline repository")
    if not keyring.is_file() or keyring.stat().st_size == 0:
        raise InstallerError("The pinned installation-media public key is missing")
    boot_packages = firmware_packages(firmware, platform_bits)
    # APT validates the pinned InRelease signature and the package index hashes.
    # A separate state/cache directory leaves the running system's APT state intact.
    with tempfile.TemporaryDirectory(prefix="aether-installer-verify-", dir=temporary_parent) as name:
        directory = Path(name)
        directory.chmod(0o755)
        for relative in ("lists/partial", "cache/archives/partial", "empty-sources"):
            (directory / relative).mkdir(parents=True, exist_ok=True)
        sources = directory / "media.list"
        sources.write_text(source_line(medium, keyring), encoding="utf-8")
        args = ["/usr/bin/apt-get"] + APT_SECURITY + [
            "-o", f"Dir::Etc::sourcelist={sources}",
            "-o", f"Dir::Etc::sourceparts={directory / 'empty-sources'}",
            "-o", f"Dir::State::lists={directory / 'lists'}",
            "-o", f"Dir::Cache={directory / 'cache'}",
            "-o", f"Dir::Cache::archives={directory / 'cache/archives'}",
            "-o", "APT::Get::List-Cleanup=0",
        ]
        command(args + ["update", "--error-on=any"], timeout=180)
        simulation = command(args + ["--simulate", "install"] + boot_packages, timeout=120)
        unexpected = planned_removals(simulation.stdout) - {"grub-pc", "grub-efi-amd64", "grub-efi"}
        if unexpected:
            raise InstallerError("Offline bootloader installation would unexpectedly remove: " + ", ".join(sorted(unexpected)))


def verify_runtime_tools() -> None:
    # Calamares' hwclock job uses /sbin/hwclock in the unpacked image. Debian 13
    # ships it in util-linux-extra; --version does not read or modify the RTC.
    clock = Path("/sbin/hwclock")
    if not clock.is_file() or not os.access(clock, os.X_OK):
        raise InstallerError("The image is missing executable /sbin/hwclock (Debian util-linux-extra)")
    command([str(clock), "--version"], timeout=10)


def planned_removals(output: str) -> set[str]:
    return set(re.findall(r"^(?:Remv|Purg)\s+(\S+)", output, flags=re.MULTILINE))


def local_apt(root: Path, arguments: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return chroot(root, ["/usr/bin/apt-get"] + APT_SECURITY + [
        "-o", "Dir::Etc::sourcelist=/etc/apt/aether-offline.list",
        "-o", "Dir::Etc::sourceparts=-",
        "-o", "APT::Get::List-Cleanup=0",
    ] + arguments, timeout=timeout)


def bind_media(root: Path, medium: Path = MEDIA) -> None:
    destination = target(root, TARGET_MEDIA)
    destination.mkdir(parents=True, exist_ok=True)
    if destination.is_mount():
        raise InstallerError("The target already has an installation-media mount; inspect the previous installation attempt")
    command(["/usr/bin/mount", "--bind", str(medium), str(destination)])
    try:
        command(["/usr/bin/mount", "-o", "remount,bind,ro", str(destination)])
        key = target(root, "usr/share/keyrings/aether-media-keyring.gpg")
        if not key.is_file() or key.stat().st_size == 0:
            raise InstallerError("The extracted image is missing its pinned offline repository key")
        write(root, TARGET_SOURCE,
              source_line(Path("/run/aether-install-media"), KEYRING))
        local_apt(root, ["update", "--error-on=any"], timeout=180)
    except Exception:
        with contextlib.suppress(InstallerError):
            unbind_media(root)
        raise


def unbind_media(root: Path) -> None:
    destination = target(root, TARGET_MEDIA)
    if destination.is_mount():
        command(["/usr/bin/umount", str(destination)])
    target(root, TARGET_SOURCE).unlink(missing_ok=True)
    if destination.exists():
        destination.rmdir()


def boot_packages(root: Path, firmware: str, partitions: list[dict], platform_bits: str = "64") -> None:
    packages = firmware_packages(firmware, platform_bits)
    # Package postinst scripts must not guess a disk or change NVRAM before the
    # official Calamares bootloader job uses the user's partition choice.
    seeds = ("grub-pc grub-pc/install_devices multiselect\n"
             "grub-pc grub-pc/install_devices_empty boolean true\n"
             "grub-pc grub-pc/install_devices_failed boolean false\n"
             "grub-efi-amd64 grub2/update_nvram boolean false\n"
             "grub-efi-amd64 grub2/force_efi_extra_removable boolean false\n")
    chroot(root, ["/usr/bin/debconf-set-selections"], input_text=seeds)
    # This applies to every new initramfs, including those carrying encryption keys.
    write(root, "etc/initramfs-tools/conf.d/zz-aether-permissions", "UMASK=0077\n")
    if any(p.get("luksMapperName") for p in partitions):
        installed = chroot(root, ["/usr/bin/dpkg-query", "-W", "-f=${db:Status-Abbrev} ${binary:Package}\n",
                                 "cryptsetup", "cryptsetup-initramfs", "keyutils"], check=False)
        for required in ("cryptsetup", "cryptsetup-initramfs", "keyutils"):
            if not re.search(r"^ii\s+" + re.escape(required) + r"(?::\S+)?$", installed.stdout, re.MULTILINE):
                raise InstallerError(f"Encrypted installation requires {required} in the Live image")
    local_apt(root, ["--assume-yes", "install"] + packages)


def remove_live_components(root: Path) -> None:
    query = chroot(root, ["/usr/bin/dpkg-query", "-W", "-f=${db:Status-Abbrev}\t${binary:Package}\n"] + list(LIVE_PACKAGES), check=False)
    installed = []
    for line in query.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[0].strip() in ("ii", "rc") and parts[1] in LIVE_PACKAGES:
            installed.append(parts[1])
    if installed:
        simulation = local_apt(root, ["--simulate", "--purge", "remove"] + installed)
        unexpected = planned_removals(simulation.stdout) - set(LIVE_PACKAGES)
        if unexpected:
            raise InstallerError("Removing Live packages would remove unrelated software: " + ", ".join(sorted(unexpected)))
        # No autoremove: dependencies required by a custom native app must not be
        # guessed away by a generic package cleanup during installation.
        local_apt(root, ["--assume-yes", "--purge", "remove"] + installed)
    files = (
        "usr/bin/aether-installer", "usr/share/applications/org.aetheros.Installer.desktop",
        "usr/share/applications/calamares.desktop", "usr/share/applications/calamares-install-debian.desktop",
        "etc/xdg/autostart/calamares-desktop-icon.desktop",
        "etc/xdg/autostart/aether-live-desktop.desktop",
        "usr/libexec/aether/live-desktop", "usr/libexec/aether/installer-launch",
        "usr/share/polkit-1/actions/org.aetheros.installer.policy",
        "usr/lib/systemd/system/aether-live-smoke.service", "usr/libexec/aether/live-smoke",
        "usr/lib/live/config/0990-aether-session",
        "etc/systemd/system/graphical.target.wants/aether-live-smoke.service",
    )
    for relative in files:
        target(root, relative, final_symlink=True).unlink(missing_ok=True)
    for relative in ("etc/calamares", "etc/live", "usr/share/calamares/aether"):
        path = target(root, relative)
        if path.is_dir():
            shutil.rmtree(path)
    # No live accounts are copied by unpackfs: it extracts the immutable image,
    # not the running Live overlay. Do not delete the user's chosen account.


DEBIAN_SOURCES = """# Aether OS uses Debian's signed package archives.
Types: deb
URIs: https://deb.debian.org/debian
Suites: trixie trixie-updates
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg

Types: deb
URIs: https://deb.debian.org/debian-security
Suites: trixie-security
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
"""


def verified_aether_source(root: Path) -> str | None:
    """Retain only the image's complete, pinned public Aether enrollment.

    Older images may contain none of these files. A partial enrollment or a
    changed source/key is an error before repository cleanup, not a silently
    retained third-party source or an apparently enrolled but inactive updater.
    """
    paths = [target(root, name) for name in (AETHER_SOURCE, AETHER_REMOTE, AETHER_PUBLIC_KEY)]
    if not any(path.exists() for path in paths):
        return None
    if not all(path.is_file() for path in paths):
        raise InstallerError("The image has an incomplete Aether repository enrollment")
    contents = []
    for path, limit in zip(paths, (16384, 16384, 1024 * 1024)):
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                    or info.st_mode & 0o022 or info.st_nlink != 1):
                raise InstallerError("Unsafe Aether repository enrollment file: " + path.name)
            value = stream.read(limit + 1)
        if not value or len(value) > limit:
            raise InstallerError("Invalid Aether repository enrollment file: " + path.name)
        contents.append(value)
    try:
        remote = json.loads(contents[1])
    except (ValueError, UnicodeError) as error:
        raise InstallerError("Invalid Aether repository metadata") from error
    if (not isinstance(remote, dict) or remote.get("channel") not in ("preview", "stable")
            or remote != {"url": AETHER_REPOSITORY_URL, "channel": remote.get("channel"),
                          "fingerprint": AETHER_REPOSITORY_FINGERPRINT}):
        raise InstallerError("The image's Aether repository metadata does not match its pinned trust")
    expected = ("Types: deb\nURIs: " + AETHER_REPOSITORY_URL
                + "\nSuites: " + remote["channel"]
                + "\nComponents: main\nArchitectures: amd64\n"
                "Signed-By: /usr/share/keyrings/aether-release.gpg\n")
    if contents[0] != expected.encode("utf-8"):
        raise InstallerError("The image's Aether APT source differs from its verified enrollment")
    runtime = target(root, "run")
    runtime.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aether-enrollment-", dir=runtime) as name:
        directory = Path(name)
        key = directory / "public.gpg"
        key.write_bytes(contents[2])
        output = command(["/usr/bin/gpg", "--batch", "--no-options", "--homedir", str(directory),
                          "--with-colons", "--show-keys", str(key)], timeout=30).stdout
    fingerprints = []
    primary = False
    primary_count = 0
    invalid_key = False
    for line in output.splitlines():
        fields = line.split(":")
        if fields[0] == "pub":
            primary = True
            primary_count += 1
            invalid_key |= len(fields) > 1 and fields[1] in ("r", "e", "d")
        elif fields[0] in ("sub", "sec", "ssb"):
            primary = False
            invalid_key |= fields[0] in ("sec", "ssb")
        elif fields[0] == "fpr" and primary:
            fingerprints.append(fields[9] if len(fields) > 9 else "")
            primary = False
    if invalid_key or primary_count != 1 or fingerprints != [AETHER_REPOSITORY_FINGERPRINT]:
        raise InstallerError("The image's Aether public key does not match its pinned fingerprint")
    return expected


def finalize(root: Path, firmware: str, bootloader: dict | None) -> None:
    aether_source = verified_aether_source(root)
    # Record the disk Calamares actually used, so future grub-pc upgrades know
    # the correct target. No disk is inferred from mount text or enumeration.
    if firmware != "efi" and bootloader and bootloader.get("installPath"):
        disk = str(bootloader["installPath"])
        if not re.fullmatch(r"/dev/[A-Za-z0-9_./-]+", disk) or ".." in Path(disk).parts:
            raise InstallerError("Invalid BIOS bootloader target")
        try:
            if not stat.S_ISBLK(os.stat(disk).st_mode):
                raise InstallerError("The BIOS bootloader target is not a block device")
        except OSError as exc:
            raise InstallerError(f"Cannot verify the BIOS bootloader target: {exc}") from exc
        chroot(root, ["/usr/bin/debconf-set-selections"], input_text=
               f"grub-pc grub-pc/install_devices multiselect {disk}\n"
               "grub-pc grub-pc/install_devices_empty boolean false\n")
    elif firmware == "efi":
        chroot(root, ["/usr/bin/debconf-set-selections"], input_text=
               "grub-efi-amd64 grub2/update_nvram boolean true\n")
    unbind_media(root)
    source_directory = target(root, "etc/apt/sources.list.d")
    source_directory.mkdir(parents=True, exist_ok=True)
    for old in list(source_directory.glob("*.list")) + list(source_directory.glob("*.sources")):
        if old.is_symlink():
            raise InstallerError("Unexpected symlink in target repository configuration")
        old.unlink()
    write(root, "etc/apt/sources.list", "# Debian sources are configured in sources.list.d/debian.sources.\n")
    write(root, "etc/apt/sources.list.d/debian.sources", DEBIAN_SOURCES)
    if aether_source is not None:
        write(root, AETHER_SOURCE, aether_source)
    # These lists refer to a removable medium and must not advertise stale
    # offline packages after installation. No network refresh is attempted.
    lists = target(root, "var/lib/apt/lists")
    if lists.is_dir():
        for entry in lists.iterdir():
            if entry.is_file() and entry.name != "lock":
                entry.unlink()
    write(root, "usr/share/aether/installation.json", json.dumps({
        "installer": "Calamares 3.3.14", "offline": True,
        "media_repository_signature_checked": True,
        "aether_repository_preserved": aether_source is not None,
        "firmware": firmware, "physical_hardware_certified": False,
    }, indent=2) + "\n")


def run_phase(phase: str):
    """Calamares module entry point. Returns None or (summary, details)."""
    import libcalamares
    root = None
    try:
        if os.geteuid() != 0:
            raise InstallerError("The installation operation requires administrator privileges")
        firmware = libcalamares.globalstorage.value("firmwareType") or "bios"
        platform = Path("/sys/firmware/efi/fw_platform_size")
        bits = platform.read_text().strip() if platform.exists() else "64"
        if phase == "preflight":
            account_preflight(libcalamares.globalstorage)
            verify_runtime_tools()
            if not MEDIA.is_mount() or not (MEDIA / "live/filesystem.squashfs").is_file():
                raise InstallerError("Aether Live installation media is not mounted at /run/live/medium")
            verify_repository(MEDIA, KEYRING, firmware, bits)
            libcalamares.globalstorage.insert("aetherOfflineVerified", True)
            return None
        root = validate_root(libcalamares.globalstorage.value("rootMountPoint"))
        if not libcalamares.globalstorage.value("aetherOfflineVerified"):
            raise InstallerError("The installation media has not passed the pre-partition verification")
        if phase == "prepare":
            bind_media(root)
        elif phase == "bootpackages":
            boot_packages(root, firmware, libcalamares.globalstorage.value("partitions") or [], bits)
        elif phase == "cleanup":
            configure_target_account(root, libcalamares.globalstorage.value("username"),
                                     libcalamares.globalstorage.value("aetherAccountMode"))
            configure_target_graphics(root, libcalamares.globalstorage.value("username"))
            remove_live_components(root)
        elif phase == "finalize":
            finalize(root, firmware, libcalamares.globalstorage.value("bootLoader"))
        else:
            raise InstallerError("Unknown Aether installer phase")
        return None
    except Exception as exc:
        # On an error leave partitions/data intact but release our private bind
        # mount where possible. Calamares can then report the actual failed job.
        if root is not None:
            with contextlib.suppress(Exception):
                unbind_media(root)
        return ("Aether installation could not continue", "<pre>" + html.escape(str(exc)) + "</pre>")
