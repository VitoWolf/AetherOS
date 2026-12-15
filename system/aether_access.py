"""Explicit, per-account personal-computer permissions and local account setup.

SPDX-License-Identifier: GPL-3.0-or-later
No daemon, password cache, arbitrary command, user-selected target UID or shell.
Only a root-owned opt-in for the initiating administrator changes authorization.
"""
from __future__ import annotations

import configparser
import grp
import json
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import sys

RULES = Path("/etc/polkit-1/rules.d")
PAM = Path("/etc/pam.d")
SDDM = Path("/etc/sddm.conf.d/90-aether-personal.conf")
USERNAME = re.compile(r"[a-z_][a-z0-9_-]{0,31}\Z")
SCOPE = ["Aggiornamenti e ripristino Aether", "Profili energetici",
         "Installazione e aggiornamento di applicazioni tramite PackageKit",
         "Reti e connessioni", "Montaggio ed espulsione dei dischi"]
# Literal action IDs, deliberately excluding generic pkexec, arbitrary systemd
# units, unsigned packages, repartitioning, accounts and remote administration.
ACTIONS = (
    "org.aetheros.system.refresh", "org.aetheros.system.upgrade",
    "org.aetheros.system.snapshot", "org.aetheros.system.remove-snapshot",
    "org.aetheros.system.clean-cache", "org.aetheros.system.set-automation",
    "org.aetheros.system.upgrade-aether", "org.aetheros.system.rollback-aether",
    "org.aetheros.system.set-access", "org.aetheros.system.set-password",
    "org.aetheros.power.apply",
    "org.freedesktop.packagekit.system-sources-refresh",
    "org.freedesktop.packagekit.package-install",
    "org.freedesktop.packagekit.package-remove",
    "org.freedesktop.packagekit.system-update",
    "org.freedesktop.NetworkManager.enable-disable-network",
    "org.freedesktop.NetworkManager.enable-disable-wifi",
    "org.freedesktop.NetworkManager.enable-disable-wwan",
    "org.freedesktop.NetworkManager.network-control",
    "org.freedesktop.NetworkManager.wifi.scan",
    "org.freedesktop.NetworkManager.settings.modify.own",
    "org.freedesktop.NetworkManager.settings.modify.system",
    "org.freedesktop.udisks2.filesystem-mount",
    "org.freedesktop.udisks2.filesystem-mount-system",
    "org.freedesktop.udisks2.eject-media",
    "org.freedesktop.udisks2.power-off-drive",
)


def identity(core, privileged=False):
    if privileged:
        core.require_root()
        value = os.environ.get("PKEXEC_UID", "")
        if not re.fullmatch(r"[0-9]{1,10}", value):
            raise core.SystemError("Apri questa impostazione dalla tua sessione Aether con pkexec.")
        uid = int(value)
    else:
        uid = os.getuid()
        if uid == 0 and os.environ.get("PKEXEC_UID", "").isdigit():
            uid = int(os.environ["PKEXEC_UID"])
    try:
        account = pwd.getpwuid(uid)
    except KeyError as exc:
        raise core.SystemError("L'account corrente non è disponibile.") from exc
    if uid < 1000 or not USERNAME.fullmatch(account.pw_name):
        raise core.SystemError("Serve un account personale locale, diverso da root.")
    return account


def is_admin(account):
    try:
        group = grp.getgrnam("sudo")
        return group.gr_gid == account.pw_gid or account.pw_name in group.gr_mem
    except KeyError:
        return False


def active_local(core, uid):
    sessions = core.run(["/usr/bin/loginctl", "show-user", str(uid), "--property=Sessions", "--value"], timeout=5)
    if sessions.returncode:
        return False
    for session in sessions.stdout.split()[:32]:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", session):
            continue
        result = core.run(["/usr/bin/loginctl", "show-session", session, "--property=User",
                           "--property=Active", "--property=Remote", "--property=Class"], timeout=5)
        fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
        if (result.returncode == 0 and fields.get("User") == str(uid)
                and fields.get("Active") == "yes" and fields.get("Remote") == "no"
                and fields.get("Class") in ("user", "user-early")):
            return True
    return False


def owned_text(core, path, missing=""):
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return missing
    try:
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_mode & 0o022 or info.st_nlink != 1 or info.st_size > 65536):
            raise core.SystemError("Configurazione degli accessi non valida: proprietà o permessi inattesi.")
        with os.fdopen(descriptor, "r", encoding="utf-8") as handle:
            descriptor = -1
            return handle.read(65537)
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def paths(core, uid):
    return core.STATE_DIR / "access" / f"{uid}.json", RULES / f"40-aether-personal-{uid}.rules"


def read_state(core, path):
    raw = owned_text(core, path)
    if not raw:
        return {}
    try:
        state = json.loads(raw)
        if (not isinstance(state, dict) or state.get("schema") != 1
                or not isinstance(state.get("uid"), int) or state["uid"] < 1000
                or not isinstance(state.get("user"), str) or not USERNAME.fullmatch(state["user"])
                or state.get("mode", "standard") not in ("standard", "personal")
                or not isinstance(state.get("passwordless_local", False), bool)):
            raise ValueError()
        return state
    except (ValueError, TypeError):
        raise core.SystemError("Le informazioni delle autorizzazioni non sono valide.") from None


def render_rule(user, uid):
    if not USERNAME.fullmatch(user) or not isinstance(uid, int) or uid < 1000:
        raise ValueError("Invalid personal account")
    return ("// Aether: explicit personal-computer opt-in. No password or secret.\n"
            "polkit.addRule(function(action, subject) {\n"
            f"    if (subject.user !== {json.dumps(user)} || !subject.local || !subject.active ||\n"
            "            !subject.isInGroup('sudo')) return polkit.Result.NOT_HANDLED;\n"
            f"    var allowed = {json.dumps(list(ACTIONS))};\n"
            "    if (allowed.indexOf(action.id) === -1) return polkit.Result.NOT_HANDLED;\n"
            "    try {\n"
            "        if (polkit.spawn(['/usr/bin/id', '-u', "
            f"{json.dumps(user)}]).trim() === '{uid}') return polkit.Result.YES;\n"
            "    } catch (error) {}\n"
            "    return polkit.Result.NOT_HANDLED;\n"
            "});\n")


def password_state(core, user):
    result = core.run(["/usr/bin/passwd", "--status", user], timeout=5)
    values = result.stdout.split()
    return ({"P": "set", "NP": "unset", "L": "locked"}.get(values[1], "unknown")
            if result.returncode == 0 and len(values) >= 2 and values[0] == user else "unknown")


def autologin(core, user):
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    candidates = sorted(Path("/usr/lib/sddm/sddm.conf.d").glob("*.conf"))
    candidates += sorted(Path("/etc/sddm.conf.d").glob("*.conf")) + [Path("/etc/sddm.conf")]
    for path in candidates:
        text = owned_text(core, path)
        if text:
            try:
                parser.read_string(text)
            except configparser.Error:
                return False
    return parser.get("Autologin", "User", fallback="").strip() == user


def status(core, account=None):
    account = account or identity(core)
    state_path, rule_path = paths(core, account.pw_uid)
    state = read_state(core, state_path)
    personal = (state.get("mode") == "personal" and state.get("uid") == account.pw_uid
                and state.get("user") == account.pw_name
                and owned_text(core, rule_path) == render_rule(account.pw_name, account.pw_uid))
    return {"ok": True, "mode": "personal" if personal else "standard", "personal": personal,
            "available": is_admin(account) and active_local(core, account.pw_uid),
            "uid": account.pw_uid, "user": account.pw_name, "scope": SCOPE,
            "password_state": password_state(core, account.pw_name),
            "autologin": autologin(core, account.pw_name),
            "passwordless_local": bool(state.get("passwordless_local", False)) and personal,
            "message": ("PC personale: le operazioni indicate non richiedono più la password da questa sessione locale attiva."
                        if personal else "Standard: le operazioni amministrative richiedono l'autenticazione, con una breve memoria di polkit.")}


def checked_caller(core):
    account = identity(core, privileged=True)
    if not is_admin(account) or not active_local(core, account.pw_uid):
        raise core.SystemError("Questa impostazione richiede l'amministratore nella sessione locale attiva.")
    return account


def set_mode(core, mode):
    if mode not in ("standard", "personal"):
        raise core.SystemError("Modalità di accesso non valida.")
    account = checked_caller(core)
    with core.maintenance_lock():
        state_path, rule_path = paths(core, account.pw_uid)
        state = read_state(core, state_path)
        if state and (state.get("uid") != account.pw_uid or state.get("user") != account.pw_name):
            state = {}  # Reused UID/name never inherits another account's opt-in.
        owned_text(core, rule_path)
        if mode == "standard" and password_state(core, account.pw_name) != "set":
            raise core.SystemError("Imposta prima una password di almeno 4 caratteri; poi puoi scegliere Standard.")
        core.checked_directory(RULES)
        state.update({"schema": 1, "uid": account.pw_uid, "user": account.pw_name, "mode": mode})
        if mode == "personal":
            core.atomic_write(state_path, json.dumps(state, indent=2) + "\n")
            core.atomic_write(rule_path, render_rule(account.pw_name, account.pw_uid))
        else:
            rule_path.unlink(missing_ok=True)
            core.atomic_write(state_path, json.dumps(state, indent=2) + "\n")
    return status(core, account)


def pam_line(user, uid):
    if not USERNAME.fullmatch(user) or not isinstance(uid, int) or uid < 1000:
        raise ValueError("Invalid local account")
    return (f"# Aether local passwordless UID {uid}\n"
            f"auth [success=done default=ignore] pam_succeed_if.so quiet uid = {uid} user = {user}\n")


def local_pam_text(original, user, uid, enable):
    """Change only the opt-in line before Debian's shared auth include.

    Shared PAM, sudo, sshd, polkit and every other account are left untouched.
    The user and UID must both match: username or UID reuse cannot inherit it.
    """
    fragment = pam_line(user, uid)
    text = original.replace(fragment, "")
    if not enable:
        return text
    anchor = "@include common-auth"
    if text.count(anchor) != 1:
        raise ValueError("La configurazione PAM locale non corrisponde a Debian 13.")
    return text.replace(anchor, fragment + anchor)


def validate_password(value):
    if not isinstance(value, str) or not 4 <= len(value) <= 128:
        raise ValueError("Scegli una password da 4 a 128 caratteri.")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("La password non può contenere interruzioni di riga o caratteri di controllo.")
    return value


def set_password(core, stream=None):
    account = checked_caller(core)
    stream = stream or sys.stdin
    # Bound input; QProcess closes its pipe. Never echo input, argv, exceptions
    # from JSON parsing, child stdout/stderr, or a shadow hash.
    payload = stream.read(4097)
    try:
        data = json.loads(payload) if len(payload) <= 4096 else None
        if not isinstance(data, dict) or set(data) != {"password"}:
            raise ValueError()
    except (ValueError, TypeError):
        raise core.SystemError("La richiesta della nuova password non è valida.") from None
    password = validate_password(data["password"])
    with core.maintenance_lock():
        state_path, _ = paths(core, account.pw_uid)
        state = read_state(core, state_path)
        if state and (state.get("uid") != account.pw_uid or state.get("user") != account.pw_name):
            raise core.SystemError("Le informazioni dell'account non corrispondono: password non modificata.")
        changes = []
        if state.get("passwordless_local"):
            for name in ("sddm", "kde"):
                path = PAM / name
                original = owned_text(core, path)
                if not original:
                    raise core.SystemError("Configurazione di accesso locale mancante; password non modificata.")
                changes.append((path, local_pam_text(original, account.pw_name, account.pw_uid, False)))
        try:
            result = subprocess.run(["/usr/sbin/chpasswd", "--crypt-method", "YESCRYPT"],
                                    input=account.pw_name + ":" + password + "\n", text=True,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=30, check=False, env=core.SAFE_ENV)
        except (OSError, subprocess.TimeoutExpired):
            raise core.SystemError("Non è stato possibile aggiornare la password. Riprova.") from None
        if result.returncode:
            raise core.SystemError("La password non è stata aggiornata. Riprova.")
        for path, content in changes:
            core.atomic_write(path, content)
        state.update({"schema": 1, "uid": account.pw_uid, "user": account.pw_name,
                      "passwordless_local": False})
        core.atomic_write(state_path, json.dumps(state, indent=2) + "\n")
    result = status(core, account)
    result["message"] = "Password aggiornata. La modalità delle autorizzazioni e il login automatico conservano la tua scelta."
    return result
