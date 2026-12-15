"""Per-user authorization and password regressions; no host accounts modified."""
import contextlib
import ctypes
import ctypes.util
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import pwd
import shutil
import socket
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("aether_access", SOURCE / "aether_access.py")
access = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(access)


class AccessError(RuntimeError):
    pass


class AuthorizationPolicy(unittest.TestCase):
    def evaluate(self, changes=None, action="org.aetheros.system.refresh", resolved_uid="1000", failure=False):
        node = shutil.which("node") or shutil.which("nodejs")
        if node is None:
            self.skipTest("JavaScript execution requires node (also tested in the RC5 SDK)")
        data = {"rule": access.render_rule("vito", 1000), "subject": dict(
            user="vito", local=True, active=True, admin=True), "action": action,
            "resolved_uid": resolved_uid, "failure": failure}
        data["subject"].update(changes or {})
        code = """
const vm = require('vm'), fs = require('fs');
const data = JSON.parse(fs.readFileSync(0,'utf8')); let rule, spawned = [];
const polkit = {Result:{YES:'yes',NOT_HANDLED:null},addRule:f=>rule=f,
 spawn:argv=>{spawned.push(argv);if(data.failure)throw Error('NSS failure');return data.resolved_uid+'\\n';}};
vm.runInNewContext(data.rule,{polkit});
data.subject.isInGroup=name=>name==='sudo'&&data.subject.admin;
process.stdout.write(JSON.stringify({result:rule({id:data.action},data.subject),spawned}));
"""
        result = subprocess.run([node, "-e", code], input=json.dumps(data), text=True,
                                capture_output=True, check=True, timeout=10)
        return json.loads(result.stdout)

    def test_exact_local_active_admin_uid_is_allowed(self):
        result = self.evaluate()
        self.assertEqual(result["result"], "yes")
        self.assertEqual(result["spawned"], [["/usr/bin/id", "-u", "vito"]])

    def test_remote_inactive_other_user_and_nonadmin_are_not_granted(self):
        for change in ({"local": False}, {"active": False}, {"user": "other"}, {"admin": False}):
            with self.subTest(change=change):
                result = self.evaluate(change)
                self.assertIsNone(result["result"])
                self.assertEqual(result["spawned"], [])

    def test_uid_reuse_and_nss_failure_fail_closed(self):
        self.assertIsNone(self.evaluate(resolved_uid="1001")["result"])
        self.assertIsNone(self.evaluate(failure=True)["result"])

    def test_arbitrary_shell_unsigned_packages_and_unrelated_actions_remain_unhandled(self):
        for action in ("org.freedesktop.policykit.exec", "org.freedesktop.systemd1.manage-units",
                       "org.freedesktop.packagekit.package-install-untrusted",
                       "org.freedesktop.accounts.user-administration",
                       "org.aetheros.system.refresh.evil"):
            with self.subTest(action=action):
                self.assertIsNone(self.evaluate(action=action)["result"])

    def test_rule_input_cannot_inject_javascript_or_use_system_uid(self):
        for user, uid in (("vito'; bad();", 1000), ("root", 0), ("vito", "1000"), ("../vito", 1000)):
            with self.assertRaises(ValueError):
                access.render_rule(user, uid)


class AccountState(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.account = pwd.struct_passwd(("vito", "x", 1000, 1000, "Vito", "/home/vito", "/bin/bash"))
        self.core = SimpleNamespace(STATE_DIR=self.root / "state", SystemError=AccessError,
            SAFE_ENV={"PATH": "/usr/bin:/bin"}, require_root=lambda: None,
            checked_directory=lambda p: p.mkdir(parents=True, exist_ok=True),
            maintenance_lock=contextlib.nullcontext, run=mock.Mock())
        def atomic(path, content):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
            path.chmod(0o644)
        self.core.atomic_write = atomic
        original_fstat = os.fstat
        def root_fstat(fd):
            fields = list(original_fstat(fd))
            fields[4] = 0
            fields[5] = 0
            return os.stat_result(fields)
        for patch in (mock.patch.object(access, "RULES", self.root / "rules"),
                      mock.patch.object(access, "PAM", self.root / "pam"),
                      mock.patch.object(access, "VENDOR_PAM", self.root / "vendor-pam"),
                      mock.patch.object(access.os, "fstat", side_effect=root_fstat),
                      mock.patch.object(access, "checked_caller", return_value=self.account),
                      mock.patch.object(access, "active_local", return_value=True),
                      mock.patch.object(access, "is_admin", return_value=True),
                      mock.patch.object(access, "password_state", return_value="set"),
                      mock.patch.object(access, "autologin", return_value=False)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_default_does_not_enable_and_personal_revoke_is_per_user(self):
        self.assertEqual(access.status(self.core, self.account)["mode"], "standard")
        self.assertFalse(self.core.STATE_DIR.exists())
        result = access.set_mode(self.core, "personal")
        self.assertTrue(result["personal"])
        state, rule = access.paths(self.core, 1000)
        other = access.RULES / "40-aether-personal-1001.rules"
        other.write_text("other-account-choice")
        result = access.set_mode(self.core, "standard")
        self.assertEqual(result["mode"], "standard")
        self.assertFalse(rule.exists())
        self.assertEqual(other.read_text(), "other-account-choice")
        self.assertEqual(json.loads(state.read_text())["mode"], "standard")

    def test_state_without_exact_rule_or_identity_never_claims_personal(self):
        access.set_mode(self.core, "personal")
        state, rule = access.paths(self.core, 1000)
        rule.write_text("// incomplete rule")
        self.assertFalse(access.status(self.core, self.account)["personal"])
        rule.write_text(access.render_rule("vito", 1000))
        data = json.loads(state.read_text())
        data["user"] = "old-user"
        state.write_text(json.dumps(data))
        self.assertFalse(access.status(self.core, self.account)["personal"])

    def test_readonly_status_uses_own_pkexec_identity_and_preserves_every_file(self):
        access.set_mode(self.core, "personal")
        before = {str(path): path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        with mock.patch.object(access, "identity", return_value=self.account) as identity, \
             mock.patch.object(self.core, "atomic_write", wraps=self.core.atomic_write) as write:
            result = access.query_status(self.core)
        identity.assert_called_once_with(self.core, privileged=True)
        write.assert_not_called()
        self.assertEqual(result["uid"], self.account.pw_uid)
        self.assertTrue(result["personal"])
        self.assertEqual(before, {str(path): path.read_bytes() for path in self.root.rglob("*") if path.is_file()})

    def test_readonly_status_for_nonadmin_never_enables_access_and_inactive_is_rejected(self):
        with mock.patch.object(access, "identity", return_value=self.account), \
             mock.patch.object(access, "is_admin", return_value=False):
            result = access.query_status(self.core)
        self.assertFalse(result["available"])
        self.assertEqual(result["mode"], "standard")
        self.assertFalse(self.core.STATE_DIR.exists())
        with mock.patch.object(access, "identity", return_value=self.account), \
             mock.patch.object(access, "active_local", return_value=False), \
             mock.patch.object(access, "owned_text") as read:
            with self.assertRaisesRegex(AccessError, "sessione locale attiva"):
                access.query_status(self.core)
        read.assert_not_called()

    def test_revocation_without_password_cannot_strand_account(self):
        access.set_mode(self.core, "personal")
        with mock.patch.object(access, "password_state", return_value="locked"):
            with self.assertRaisesRegex(AccessError, "Imposta prima"):
                access.set_mode(self.core, "standard")
        self.assertTrue(access.status(self.core, self.account)["personal"])

    def test_persistent_choice_survives_component_reinstallation(self):
        image = self.root / "image"
        (image / "etc").mkdir(parents=True)
        for relative, content in (("var/lib/aether-system/access/1000.json", '{"mode":"personal"}'),
                                  ("etc/polkit-1/rules.d/40-aether-personal-1000.rules", "existing-opt-in")):
            path = image / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        for _ in range(2):
            subprocess.run(["/bin/sh", str(SOURCE / "install-system.sh"), str(image)],
                           capture_output=True, text=True, check=True, timeout=20)
        self.assertEqual((image / "var/lib/aether-system/access/1000.json").read_text(), '{"mode":"personal"}')
        self.assertEqual((image / "etc/polkit-1/rules.d/40-aether-personal-1000.rules").read_text(), "existing-opt-in")

    def test_untrusted_or_linked_state_is_rejected(self):
        access.set_mode(self.core, "personal")
        state, _ = access.paths(self.core, 1000)
        state.chmod(0o666)
        with self.assertRaises(AccessError):
            access.status(self.core, self.account)
        state.chmod(0o644)
        linked = state.with_suffix(".copy")
        os.link(state, linked)
        with self.assertRaises(AccessError):
            access.status(self.core, self.account)
        linked.unlink()
        content = state.read_text()
        state.unlink()
        linked.write_text(content)
        state.symlink_to(linked)
        with self.assertRaises(OSError):
            access.status(self.core, self.account)

    def test_password_is_stdin_only_and_restores_local_auth_for_exact_account(self):
        access.set_mode(self.core, "personal")
        state, _ = access.paths(self.core, 1000)
        saved = json.loads(state.read_text())
        saved["passwordless_local"] = True
        state.write_text(json.dumps(saved))
        access.PAM.mkdir()
        for name in ("sddm", "kde"):
            (access.PAM / name).write_text(access.local_pam_text("@include common-auth\n", "vito", 1000, True))
        with mock.patch.object(access.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            result = access.set_password(self.core, io.StringIO(json.dumps({"password": "abcd"})))
        self.assertEqual(run.call_args.args[0], ["/usr/sbin/chpasswd", "--crypt-method", "YESCRYPT"])
        self.assertEqual(run.call_args.kwargs["input"], "vito:abcd\n")
        self.assertEqual(run.call_args.kwargs["stdout"], subprocess.DEVNULL)
        self.assertEqual(run.call_args.kwargs["stderr"], subprocess.DEVNULL)
        self.assertNotIn("abcd", json.dumps(result))
        self.assertFalse(result["passwordless_local"])
        self.assertTrue(result["personal"])
        self.assertEqual((access.PAM / "sddm").read_text(), "@include common-auth\n")

    def test_bad_password_requests_never_spawn_or_expose_input(self):
        for payload in ('{"password":"abc"}', '{"password":"ab\\ncd"}', '{"password":12345}',
                        '{"password":"abcd","uid":0}', 'secret-not-json', 'x' * 4097):
            with self.subTest(payload_length=len(payload)), mock.patch.object(access.subprocess, "run") as run:
                with self.assertRaises((ValueError, AccessError)) as caught:
                    access.set_password(self.core, io.StringIO(payload))
                self.assertNotIn("secret-not-json", str(caught.exception))
                run.assert_not_called()

    def test_password_change_removes_only_unmodified_vendor_pam_overrides(self):
        access.set_mode(self.core, "personal")
        state, _ = access.paths(self.core, 1000)
        saved = json.loads(state.read_text())
        original = "@include common-auth\n"
        saved.update(passwordless_local=True, pam_vendor_hashes={
            name: hashlib.sha256(original.encode()).hexdigest() for name in ("sddm", "kde")})
        state.write_text(json.dumps(saved))
        access.PAM.mkdir()
        access.VENDOR_PAM.mkdir()
        for name in ("sddm", "kde"):
            (access.VENDOR_PAM / name).write_text(original + "# new vendor revision\n")
            content = access.local_pam_text(original, "vito", 1000, True)
            if name == "sddm":
                content += "# administrator change\n"
            (access.PAM / name).write_text(content)
        with mock.patch.object(access.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
            access.set_password(self.core, io.StringIO(json.dumps({"password": "abcd"})))
        self.assertFalse((access.PAM / "kde").exists())
        self.assertEqual((access.PAM / "sddm").read_text(), original + "# administrator change\n")
        self.assertIn("new vendor revision", (access.VENDOR_PAM / "kde").read_text())

    def test_vendor_pam_is_used_only_when_no_local_override_exists(self):
        access.VENDOR_PAM.mkdir()
        (access.VENDOR_PAM / "kde").write_text("@include common-auth\n")
        self.assertEqual(access.local_pam_source(self.core, "kde"), ("@include common-auth\n", True))
        access.PAM.mkdir()
        (access.PAM / "kde").write_text("# local setting\n@include common-auth\n")
        self.assertEqual(access.local_pam_source(self.core, "kde"), ("# local setting\n@include common-auth\n", False))

    def passwordless_fixture(self, vendor=False):
        access.set_mode(self.core, "personal")
        state, _ = access.paths(self.core, 1000)
        saved = json.loads(state.read_text())
        saved["passwordless_local"] = True
        original = "@include common-auth\n"
        if vendor:
            access.VENDOR_PAM.mkdir()
            saved["pam_vendor_hashes"] = {name: hashlib.sha256(original.encode()).hexdigest()
                                         for name in ("sddm", "kde")}
        state.write_text(json.dumps(saved))
        access.PAM.mkdir()
        for name in ("sddm", "kde"):
            if vendor:
                (access.VENDOR_PAM / name).write_text(original)
            (access.PAM / name).write_text(access.local_pam_text(original, "vito", 1000, True))
        return state

    def test_failed_pam_write_restores_both_services_before_any_password_change(self):
        state = self.passwordless_fixture()
        originals = {name: (access.PAM / name).read_text() for name in ("sddm", "kde")}
        atomic = self.core.atomic_write
        def fail_second_change(path, content):
            if path == access.PAM / "kde" and "Aether local passwordless" not in content:
                raise OSError("simulated full filesystem")
            atomic(path, content)
        self.core.atomic_write = fail_second_change
        with mock.patch.object(access.subprocess, "run") as run:
            with self.assertRaisesRegex(AccessError, "Accesso locale ripristinato"):
                access.set_password(self.core, io.StringIO('{"password":"abcd"}'))
            run.assert_not_called()
        for name, content in originals.items():
            self.assertEqual((access.PAM / name).read_text(), content)
        self.assertTrue(json.loads(state.read_text())["passwordless_local"])

    def test_failed_password_change_restores_passwordless_access_if_still_locked(self):
        self.passwordless_fixture()
        with mock.patch.object(access.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)), \
             mock.patch.object(access, "password_state", return_value="locked"):
            with self.assertRaisesRegex(AccessError, "non concluso"):
                access.set_password(self.core, io.StringIO('{"password":"abcd"}'))
            report = access.status(self.core, self.account)
        self.assertTrue(report["passwordless_local"])
        self.assertFalse(report["access_repair_required"])
        for name in ("sddm", "kde"):
            self.assertIn(access.pam_line("vito", 1000), (access.PAM / name).read_text())

    def test_timeout_after_password_changed_never_restores_a_password_bypass(self):
        self.passwordless_fixture()
        def time_out(argv, **kwargs):
            for name in ("sddm", "kde"):
                self.assertNotIn(access.pam_line("vito", 1000), (access.PAM / name).read_text())
            raise subprocess.TimeoutExpired(argv, 30)
        with mock.patch.object(access.subprocess, "run", side_effect=time_out):
            with self.assertRaisesRegex(AccessError, "non concluso"):
                access.set_password(self.core, io.StringIO('{"password":"abcd"}'))
        report = access.status(self.core, self.account)
        self.assertFalse(report["passwordless_local"])
        self.assertTrue(report["access_repair_required"])
        self.assertEqual(report["password_state"], "set")

    def test_failed_state_save_has_no_bypass_and_retry_handles_removed_vendor_override(self):
        state = self.passwordless_fixture(vendor=True)
        atomic = self.core.atomic_write
        def fail_state(path, content):
            if path == state:
                raise OSError("simulated read-only state directory")
            atomic(path, content)
        self.core.atomic_write = fail_state
        with mock.patch.object(access.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
            with self.assertRaisesRegex(AccessError, "password è aggiornata"):
                access.set_password(self.core, io.StringIO('{"password":"abcd"}'))
            report = access.status(self.core, self.account)
            self.assertFalse(report["passwordless_local"])
            self.assertTrue(report["access_repair_required"])
            self.assertFalse((access.PAM / "kde").exists())
            self.core.atomic_write = atomic
            report = access.set_password(self.core, io.StringIO('{"password":"abcd"}'))
        self.assertFalse(report["passwordless_local"])
        self.assertFalse(report["access_repair_required"])


class CallerValidation(unittest.TestCase):
    def test_policy_query_and_setters_require_privilege_before_identity_or_input(self):
        core = SimpleNamespace(SystemError=AccessError, require_root=mock.Mock(side_effect=AccessError("root required")))
        with mock.patch.object(access.pwd, "getpwuid") as lookup:
            with self.assertRaises(AccessError):
                access.query_status(core)
            with self.assertRaises(AccessError):
                access.set_mode(core, "personal")
            with self.assertRaises(AccessError):
                access.set_password(core, io.StringIO('{"password":"abcd"}'))
            lookup.assert_not_called()

    def test_caller_cannot_select_another_uid_via_arguments_or_missing_pkexec(self):
        core = SimpleNamespace(SystemError=AccessError, require_root=lambda: None)
        for value in ("", "-1", "1;id", "0", "999"):
            with mock.patch.dict(os.environ, {"PKEXEC_UID": value}), self.assertRaises(AccessError):
                access.identity(core, privileged=True)

    def test_login_session_gate_requires_local_active_real_user(self):
        for active, remote, klass, expected in (("yes", "no", "user", True), ("yes", "yes", "user", False),
                                                ("no", "no", "user", False), ("yes", "no", "greeter", False)):
            with self.subTest(active=active, remote=remote, klass=klass):
                core = SimpleNamespace(run=mock.Mock(side_effect=[
                    subprocess.CompletedProcess([], 0, "1\n", ""),
                    subprocess.CompletedProcess([], 0, f"User=1000\nActive={active}\nRemote={remote}\nClass={klass}\n", "")]))
                self.assertEqual(access.active_local(core, 1000), expected)

    def test_local_pam_fragment_is_uid_and_name_specific_and_reversible(self):
        original = "auth requisite pam_nologin.so\n@include common-auth\n@include common-account\n"
        changed = access.local_pam_text(original, "vito", 1000, True)
        self.assertLess(changed.index("pam_nologin"), changed.index("pam_succeed_if"))
        self.assertIn("uid = 1000 user = vito", changed)
        self.assertEqual(access.local_pam_text(changed, "vito", 1000, False), original)
        self.assertEqual(access.local_pam_text(changed, "other", 1001, False), changed)
        with self.assertRaises(ValueError):
            access.local_pam_text("unexpected-custom-pam", "vito", 1000, True)


class RealPamFixtures(unittest.TestCase):
    def test_uid_scoped_local_passwordless_login_and_negative_controls(self):
        """Use libpam with a private confdir: no /etc PAM files or users change."""
        # Debian libpam audits authentication. Sandboxes denying audit_open()
        # return PAM_SYSTEM_ERR even for pam_permit, before reporting the result.
        # The test runs normally in the installed VM and CI with this capability.
        try:
            socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, 9).close()  # NETLINK_AUDIT
        except PermissionError:
            self.skipTest("Kernel sandbox denies NETLINK_AUDIT; real PAM stack must be tested in the VM")
        try:
            pam = ctypes.CDLL(ctypes.util.find_library("pam") or "libpam.so.0")
        except OSError:
            self.skipTest("libpam is required; executed in the Debian RC5 SDK")
        if not hasattr(pam, "pam_start_confdir"):
            self.skipTest("Private PAM confdir support is required")
        try:
            account = pwd.getpwnam("nobody")
        except KeyError:
            self.skipTest("An existing unprivileged nobody account is required")
        if account.pw_uid < 1000:
            self.skipTest("This system uses a system-range nobody UID")
        callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
                                         ctypes.c_void_p, ctypes.c_void_p)
        class Conversation(ctypes.Structure):
            _fields_ = [("conv", callback_type), ("data", ctypes.c_void_p)]
        callback = callback_type(lambda *args: 19)  # No password supplied at all.
        conversation = Conversation(callback, None)
        pam.pam_start_confdir.argtypes = [ctypes.c_char_p, ctypes.c_char_p,
                                          ctypes.POINTER(Conversation), ctypes.c_char_p,
                                          ctypes.POINTER(ctypes.c_void_p)]
        pam.pam_authenticate.argtypes = [ctypes.c_void_p, ctypes.c_int]
        pam.pam_end.argtypes = [ctypes.c_void_p, ctypes.c_int]
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            for service, fragment, user, expected in (
                    ("local", access.pam_line(account.pw_name, account.pw_uid), account.pw_name, True),
                    ("other_uid", access.pam_line(account.pw_name, account.pw_uid - 1), account.pw_name, False),
                    ("other_name", access.pam_line("another", account.pw_uid), account.pw_name, False),
                    ("remote", "", account.pw_name, False),
                    ("root", access.pam_line(account.pw_name, account.pw_uid), "root", False)):
                with self.subTest(service=service):
                    (directory / service).write_text(
                        "auth requisite pam_succeed_if.so quiet user != root\n" + fragment +
                        "auth required pam_deny.so\naccount required pam_permit.so\n")
                    handle = ctypes.c_void_p()
                    result = pam.pam_start_confdir(service.encode(), user.encode(),
                                                  ctypes.byref(conversation), str(directory).encode(),
                                                  ctypes.byref(handle))
                    self.assertEqual(result, 0)
                    try:
                        authenticated = pam.pam_authenticate(handle, 0)
                        self.assertEqual(authenticated == 0, expected,
                                         f"PAM returned {authenticated} for {service}")
                    finally:
                        pam.pam_end(handle, 0)


if __name__ == "__main__":
    unittest.main()
