"""Installer account profiles, rollback boundaries and local PAM fixtures."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("installer_accounts", HERE / "aether_installer.py")
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


GRAPHICS_SPEC = importlib.util.spec_from_file_location("live_graphics", HERE / "live-setup.py")
graphics = importlib.util.module_from_spec(GRAPHICS_SPEC)
GRAPHICS_SPEC.loader.exec_module(graphics)


class GraphicsPolicy(unittest.TestCase):
    def test_explicit_session_overrides_auto(self):
        with tempfile.TemporaryDirectory() as name:
            drm = Path(name)
            self.assertEqual(graphics.select_graphics_session("aether.session=wayland", drm), "plasma.desktop")
            self.assertEqual(graphics.select_graphics_session("aether.session=x11", drm), "plasmax11.desktop")

    def test_virtual_or_missing_render_node_selects_x11(self):
        with tempfile.TemporaryDirectory() as name:
            drm = Path(name)
            self.assertEqual(graphics.select_graphics_session("", drm), "plasmax11.desktop")
            driver = drm / "virtio_gpu"
            driver.mkdir()
            node = drm / "renderD128/device"
            node.mkdir(parents=True)
            (node / "driver").symlink_to(driver)
            self.assertEqual(graphics.select_graphics_session("", drm), "plasmax11.desktop")
            real = drm / "i915"
            real.mkdir()
            (node / "driver").unlink()
            (node / "driver").symlink_to(real)
            self.assertEqual(graphics.select_graphics_session("", drm), "plasma.desktop")

    def test_actual_qemu_transport_driver_uses_compatibility(self):
        with tempfile.TemporaryDirectory() as name:
            drm = Path(name)
            node = drm / "renderD128/device"
            node.mkdir(parents=True)
            link = node / "driver"
            for driver in ("virtio-pci", "virtio_gpu", "virtio-gpu", "qxl", "bochs", "vmwgfx", "vboxvideo", "unknown", "simpledrm"):
                with self.subTest(driver=driver):
                    actual = drm / driver
                    actual.mkdir()
                    link.symlink_to(actual)
                    self.assertEqual(graphics.select_graphics_session("", drm), "plasmax11.desktop")
                    link.unlink()
            link.symlink_to(drm / "i915")
            self.assertEqual(graphics.select_graphics_session("", drm), "plasmax11.desktop")

    def test_recognized_physical_driver_with_render_node_uses_wayland(self):
        with tempfile.TemporaryDirectory() as name:
            drm = Path(name)
            node = drm / "renderD128/device"
            node.mkdir(parents=True)
            link = node / "driver"
            for driver in ("i915", "xe", "amdgpu", "radeon", "nouveau", "nvidia", "nvidia-drm"):
                with self.subTest(driver=driver):
                    actual = drm / driver
                    actual.mkdir()
                    link.symlink_to(actual)
                    self.assertEqual(graphics.select_graphics_session("", drm), "plasma.desktop")
                    link.unlink()

    def test_software_scenegraph_is_scoped_to_plasmashell(self):
        self.assertEqual(graphics.PLASMA_COMPAT_PATH,
                         "etc/systemd/user/plasma-plasmashell.service.d/90-aether-software-rendering.conf")
        self.assertEqual(graphics.PLASMA_COMPAT_UNIT,
                         "[Service]\nEnvironment=QT_QUICK_BACKEND=software\nEnvironment=QSG_RENDER_LOOP=basic\n")

    def test_compatibility_policy_keeps_opaque_material(self):
        commands = graphics.safe_graphics_commands(Path("/home/vito"))
        self.assertIn(["kwinrc", "Compositing", "Enabled", "false"], commands)
        self.assertIn(["plasmarc", "Theme", "name", "aether-solid"], commands)


class AccountProfiles(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.mode = self.root / "account.json"
        self.mode.write_text(json.dumps({"mode": "passwordless"}))
        patch = mock.patch.object(installer, "ACCOUNT_MODE", self.mode)
        patch.start()
        self.addCleanup(patch.stop)
        original_stat = Path.stat
        def root_stat(path, *args, **kwargs):
            fields = list(original_stat(path, *args, **kwargs))
            fields[4] = 0
            fields[5] = 0
            return os.stat_result(fields)
        patch = mock.patch.object(Path, "stat", root_stat)
        patch.start()
        self.addCleanup(patch.stop)

    def storage(self, user="vito", auto="vito", password=""):
        values = {"username": user, "autoLoginUser": auto, "password": password}
        return SimpleNamespace(value=lambda key: values.get(key), insert=lambda key, value: values.update({key: value})), values

    def test_password_profile_has_4_character_minimum_without_pwquality_8_rule(self):
        conf = installer.account_settings("password")
        self.assertEqual(conf["passwordRequirements"], {"minLength": 4, "maxLength": 128})
        self.assertFalse(conf["allowWeakPasswords"])
        self.assertFalse(conf["setRootPassword"])
        self.assertFalse(conf["doAutologin"])

    def test_passwordless_profile_allows_empty_and_preflight_requires_exact_choice(self):
        conf = installer.account_settings("passwordless")
        self.assertEqual(conf["passwordRequirements"]["minLength"], 0)
        self.assertTrue(conf["doAutologin"])
        storage, values = self.storage()
        installer.account_preflight(storage)
        self.assertEqual(values["aetherAccountMode"], "passwordless")

    def test_passwordless_cannot_accept_hidden_nonempty_password_or_disable_autologin(self):
        for kwargs in ({"password": "obscured"}, {"password": None}, {"auto": None},
                       {"auto": "other"}, {"user": "root"}, {"user": "../vito"}):
            with self.subTest(kwargs=kwargs):
                storage, values = self.storage(**kwargs)
                with self.assertRaises(installer.InstallerError):
                    installer.account_preflight(storage)
                self.assertNotIn("aetherAccountMode", values)

    def test_changed_profile_keeps_password_fields_disabled_only_in_passwordless_mode(self):
        users = self.root / "users.conf"
        style = self.root / "style.qss"
        users.write_text(json.dumps({"defaultGroups": ["sudo"], **installer.account_settings("password")}))
        style.write_text("QWidget { color: black; }\n")
        with mock.patch.object(installer, "USERS_CONF", users), \
             mock.patch.object(installer, "ACCOUNT_STYLESHEET", style), \
             mock.patch.object(installer.os, "geteuid", return_value=0):
            installer.configure_account_mode("passwordless")
            self.assertIn("qproperty-enabled: false", style.read_text())
            self.assertEqual(json.loads(users.read_text())["passwordRequirements"]["minLength"], 0)
            installer.configure_account_mode("password")
            self.assertNotIn("qproperty-enabled: false", style.read_text())
            self.assertEqual(json.loads(users.read_text())["passwordRequirements"]["minLength"], 4)
            self.assertEqual(style.read_text().count("/* AETHER ACCOUNT MODE */"), 1)

    def test_mode_symlink_or_group_write_is_refused_before_partitioning(self):
        storage, _ = self.storage()
        self.mode.chmod(0o666)
        with self.assertRaises(installer.InstallerError):
            installer.account_preflight(storage)
        self.mode.chmod(0o644)
        saved = self.mode.with_suffix(".saved")
        self.mode.rename(saved)
        self.mode.symlink_to(saved)
        with self.assertRaises(installer.InstallerError):
            installer.account_preflight(storage)


class InstalledAccount(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for relative, content in {
            "etc/passwd": "root:x:0:0:root:/root:/bin/bash\nvito:x:1000:1000:Vito:/home/vito:/bin/bash\n",
            "etc/group": "sudo:x:27:vito\nvito:x:1000:\n",
            "etc/pam.d/sddm": "auth requisite pam_nologin.so\n@include common-auth\n@include common-account\n",
            "etc/pam.d/kde": "@include common-auth\n@include common-account\n",
            "etc/pam.d/common-auth": "original-shared-auth\n",
            "etc/pam.d/sshd": "original-remote-auth\n",
            "etc/pam.d/sudo": "original-sudo-auth\n",
            "etc/sddm.conf": "[Autologin]\nUser=vito\nSession=plasma.desktop\n",
            "etc/shadow": "must-not-be-read-or-written-by-the-helper\n",
        }.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    def test_graphics_compatibility_preserves_autologin_user_and_selects_x11(self):
        session = self.root / "usr/share/xsessions/plasmax11.desktop"
        session.parent.mkdir(parents=True)
        session.write_text("[Desktop Entry]\nName=Plasma X11\n")
        with mock.patch.object(installer, "chroot") as run:
            installer.configure_target_graphics(self.root, "vito", "plasmax11.desktop")
        self.assertIn("Session = plasmax11.desktop", (self.root / "etc/sddm.conf").read_text())
        self.assertIn("User = vito", (self.root / "etc/sddm.conf").read_text())
        self.assertEqual(run.call_count, 6)
        self.assertEqual((self.root / graphics.PLASMA_COMPAT_PATH).read_text(),
                         graphics.PLASMA_COMPAT_UNIT)

    def test_wayland_selection_does_not_change_fresh_installation(self):
        before = (self.root / "etc/sddm.conf").read_bytes()
        with mock.patch.object(installer, "chroot") as run:
            installer.configure_target_graphics(self.root, "vito", "plasma.desktop")
        run.assert_not_called()
        self.assertFalse((self.root / graphics.PLASMA_COMPAT_PATH).exists())
        self.assertEqual(before, (self.root / "etc/sddm.conf").read_bytes())

    def test_normal_installation_preserves_password_autologin_and_system_policy(self):
        before = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with mock.patch.object(installer, "chroot") as run:
            installer.configure_target_account(self.root, "vito", "password")
        after = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        run.assert_not_called()
        self.assertEqual(before, after)

    def test_passwordless_has_working_local_pam_and_persistent_per_uid_rule(self):
        with mock.patch.object(installer, "chroot") as run, mock.patch.object(installer.os, "chown"):
            installer.configure_target_account(self.root, "vito", "passwordless")
        run.assert_called_once_with(self.root, ["/usr/sbin/usermod", "--password", "!", "vito"])
        for service in ("sddm", "kde"):
            self.assertIn("uid = 1000 user = vito", (self.root / "etc/pam.d" / service).read_text())
        self.assertEqual((self.root / "etc/pam.d/common-auth").read_text(), "original-shared-auth\n")
        self.assertEqual((self.root / "etc/pam.d/sshd").read_text(), "original-remote-auth\n")
        self.assertEqual((self.root / "etc/pam.d/sudo").read_text(), "original-sudo-auth\n")
        state = json.loads((self.root / "var/lib/aether-system/access/1000.json").read_text())
        self.assertTrue(state["passwordless_local"])
        self.assertEqual(state["mode"], "personal")
        rule = (self.root / "etc/polkit-1/rules.d/40-aether-personal-1000.rules").read_text()
        self.assertIn("!subject.local || !subject.active", rule)
        self.assertIn("Autolock=false", (self.root / "home/vito/.config/kscreenlockerrc").read_text())

    def test_nonadmin_malformed_uid_unknown_account_or_custom_pam_fail_before_password_change(self):
        for relative, replacement in (("etc/group", "sudo:x:27:someoneelse\n"),
                                      ("etc/passwd", "vito:x:0:1000:Vito:/home/vito:/bin/bash\n"),
                                      ("etc/pam.d/sddm", "custom-stack-without-common-auth\n")):
            with self.subTest(relative=relative):
                path = self.root / relative
                before = path.read_text()
                path.write_text(replacement)
                with mock.patch.object(installer, "chroot") as run, self.assertRaises((ValueError, installer.InstallerError)):
                    installer.configure_target_account(self.root, "vito", "passwordless")
                run.assert_not_called()
                path.write_text(before)

    def test_debian13_kde_vendor_pam_is_overridden_without_modifying_package_file(self):
        local = self.root / "etc/pam.d/kde"
        vendor = self.root / "usr/lib/pam.d/kde"
        vendor.parent.mkdir(parents=True)
        original = local.read_text()
        local.rename(vendor)
        with mock.patch.object(installer, "chroot"), mock.patch.object(installer.os, "chown"):
            installer.configure_target_account(self.root, "vito", "passwordless")
        self.assertEqual(vendor.read_text(), original)
        self.assertIn("uid = 1000 user = vito", local.read_text())
        state = json.loads((self.root / "var/lib/aether-system/access/1000.json").read_text())
        self.assertEqual(len(state["pam_vendor_hashes"]["kde"]), 64)


class QtAccountProfile(unittest.TestCase):
    def test_calamares_widget_names_follow_profile_when_polished(self):
        try:
            from PyQt6.QtWidgets import QApplication, QCheckBox, QLineEdit, QLabel, QWidget
        except ImportError:
            self.skipTest("Qt profile UI execution requires the Debian RC5 SDK")
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        for mode, enabled in (("password", True), ("passwordless", False)):
            with self.subTest(mode=mode):
                root = QWidget()
                fields = []
                for name in ("textBoxUserPassword", "textBoxUserVerifiedPassword"):
                    field = QLineEdit(root)
                    field.setObjectName(name)
                    fields.append(field)
                auto = QCheckBox(root)
                auto.setObjectName("checkBoxDoAutoLogin")
                auto.setChecked(mode == "passwordless")
                label = QLabel(root)
                label.setObjectName("password_label_2")
                root.setStyleSheet(installer.account_styles(mode))
                root.show()
                app.processEvents()
                self.assertTrue(all(f.isEnabled() == enabled for f in fields))
                self.assertEqual(auto.isEnabled(), enabled)
                if mode == "passwordless":
                    self.assertTrue(auto.isChecked())
                    self.assertIn("senza password", label.text())
                root.close()


if __name__ == "__main__":
    unittest.main()
