"""Installer guard tests, run without modifying disks, partitions or host APT."""
import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("aether_installer", HERE / "aether_installer.py")
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)
CONFIG_SPEC = importlib.util.spec_from_file_location("configure_installer", HERE.parent / "configure-installer.py")
configure = importlib.util.module_from_spec(CONFIG_SPEC)
CONFIG_SPEC.loader.exec_module(configure)


class InstallerGuards(unittest.TestCase):
    def test_missing_hwclock_is_rejected_without_running_a_command(self):
        with mock.patch.object(installer.Path, "is_file", return_value=False), \
             mock.patch.object(installer, "command") as command:
            with self.assertRaises(installer.InstallerError):
                installer.verify_runtime_tools()
            command.assert_not_called()

    def test_nonexecutable_hwclock_is_rejected(self):
        with mock.patch.object(installer.Path, "is_file", return_value=True), \
             mock.patch.object(installer.os, "access", return_value=False), \
             mock.patch.object(installer, "command") as command:
            with self.assertRaises(installer.InstallerError):
                installer.verify_runtime_tools()
            command.assert_not_called()

    def test_hwclock_preflight_only_requests_version_and_propagates_loader_failure(self):
        with mock.patch.object(installer.Path, "is_file", return_value=True), \
             mock.patch.object(installer.os, "access", return_value=True), \
             mock.patch.object(installer, "command") as command:
            installer.verify_runtime_tools()
            command.assert_called_once_with(["/sbin/hwclock", "--version"], timeout=10)
            command.side_effect = installer.InstallerError("loader failed")
            with self.assertRaises(installer.InstallerError):
                installer.verify_runtime_tools()

    def test_running_system_root_is_rejected(self):
        for value in ("/", "//", "/tmp/..", "relative", "", None):
            with self.assertRaises(installer.InstallerError):
                installer.validate_root(value)

    def test_unmounted_directory_is_not_an_installation_target(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "etc").mkdir()
            (root / "etc/debian_version").write_text("13")
            with self.assertRaises(installer.InstallerError):
                installer.validate_root(str(root))

    def test_target_root_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "link").symlink_to(root, target_is_directory=True)
            with self.assertRaises(installer.InstallerError):
                installer.validate_root(str(root / "link"))

    def test_relative_target_paths_cannot_escape(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for value in ("/etc/passwd", "../etc/passwd", "etc/../../passwd"):
                with self.assertRaises(installer.InstallerError):
                    installer.target(root, value)

    def test_parent_symlink_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "etc").symlink_to("/etc", target_is_directory=True)
            with self.assertRaises(installer.InstallerError):
                installer.target(root, "etc/apt/sources.list")

    def test_final_symlink_can_only_be_unlinked_explicitly(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "link").symlink_to("/etc/passwd")
            with self.assertRaises(installer.InstallerError):
                installer.target(root, "link")
            self.assertEqual(installer.target(root, "link", final_symlink=True), root / "link")

    def test_efi_and_bios_packages_are_explicit(self):
        self.assertEqual(installer.firmware_packages("bios"), ["grub-pc"])
        self.assertEqual(installer.firmware_packages("efi"), ["grub-efi-amd64"])
        with self.assertRaises(installer.InstallerError):
            installer.firmware_packages("efi", "32")
        with self.assertRaises(installer.InstallerError):
            installer.firmware_packages("guess")

    def test_offline_source_is_pinned_and_has_no_trust_bypass(self):
        source = installer.source_line(Path("/run/live/medium"), installer.KEYRING)
        self.assertIn("signed-by=/usr/share/keyrings/aether-media-keyring.gpg", source)
        self.assertIn("file:///run/live/medium", source)
        self.assertNotIn("trusted=yes", source)
        self.assertNotIn("http:", source)

    def test_missing_signed_repo_fails_before_apt(self):
        with tempfile.TemporaryDirectory() as name, mock.patch.object(installer, "command") as command:
            with self.assertRaises(installer.InstallerError):
                installer.verify_repository(Path(name), installer.KEYRING, "bios", temporary_parent=Path(name))
            command.assert_not_called()

    def test_preflight_apt_state_is_private_and_install_is_only_simulated(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            (directory / "dists/trixie").mkdir(parents=True)
            (directory / "dists/trixie/InRelease").write_text("signed-fixture")
            key = directory / "public.gpg"
            key.write_text("key-fixture")
            complete = subprocess.CompletedProcess([], 0, "Inst grub-pc (2.12 Aether [amd64])\n", "")
            with mock.patch.object(installer, "command", return_value=complete) as command:
                installer.verify_repository(directory, key, "bios", temporary_parent=directory)
                self.assertEqual(command.call_count, 2)
                update, simulation = [call.args[0] for call in command.call_args_list]
                self.assertIn("update", update)
                self.assertIn("--simulate", simulation)
                self.assertIn("install", simulation)
                self.assertTrue(any("Dir::State::lists=" in arg for arg in update))
                self.assertTrue(any("Dir::Etc::sourceparts=" in arg and "empty-sources" in arg for arg in update))
                self.assertNotIn("--assume-yes", simulation)

    def test_preflight_rejects_unexpected_dependency_removal(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            (directory / "dists/trixie").mkdir(parents=True)
            (directory / "dists/trixie/InRelease").write_text("signed-fixture")
            key = directory / "public.gpg"
            key.write_text("key-fixture")
            complete = subprocess.CompletedProcess([], 0, "Remv systemd [1.0]\n", "")
            with mock.patch.object(installer, "command", return_value=complete):
                with self.assertRaises(installer.InstallerError):
                    installer.verify_repository(directory, key, "bios", temporary_parent=directory)

    def test_local_apt_never_uses_online_source_parts(self):
        with mock.patch.object(installer, "chroot") as chroot:
            installer.local_apt(Path("/tmp/test-root"), ["update"])
            args = chroot.call_args.args[1]
            self.assertIn("Dir::Etc::sourceparts=-", args)
            self.assertIn("Dir::Etc::sourcelist=/etc/apt/aether-offline.list", args)
            self.assertIn("APT::Get::AllowUnauthenticated=false", args)

    def test_grub_postinst_is_preseeded_before_installing_package(self):
        with mock.patch.object(installer, "chroot") as chroot, \
             mock.patch.object(installer, "write"), \
             mock.patch.object(installer, "local_apt") as apt:
            installer.boot_packages(Path("/tmp/test-root"), "bios", [])
            self.assertIn("install_devices_empty boolean true", chroot.call_args.kwargs["input_text"])
            self.assertEqual(apt.call_args.args[1], ["--assume-yes", "install", "grub-pc"])

    def test_live_package_purge_rejects_desktop_removal(self):
        query = subprocess.CompletedProcess([], 0, "ii \tlive-config\n", "")
        simulation = subprocess.CompletedProcess([], 0, "Remv plasma-workspace [6.3]\n", "")
        with mock.patch.object(installer, "chroot", return_value=query), \
             mock.patch.object(installer, "local_apt", return_value=simulation) as apt:
            with self.assertRaises(installer.InstallerError):
                installer.remove_live_components(Path("/tmp/test-root"))
            apt.assert_called_once()
            self.assertIn("--simulate", apt.call_args.args[1])

    def test_final_sources_have_only_official_signed_https_archives(self):
        self.assertIn("https://deb.debian.org/debian", installer.DEBIAN_SOURCES)
        self.assertIn("Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg", installer.DEBIAN_SOURCES)
        self.assertNotIn("trusted=yes", installer.DEBIAN_SOURCES)
        self.assertNotIn("file:", installer.DEBIAN_SOURCES)

    def test_subprocess_never_interpolates_a_shell(self):
        with mock.patch.object(installer.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as process:
            installer.command(["/usr/bin/apt-get", "--simulate", "install", "grub-pc"])
            self.assertNotIn("shell", process.call_args.kwargs)
            self.assertEqual(process.call_args.kwargs["env"], installer.ENV)


class RepositoryFinalizationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.original_fstat = os.fstat

    def tearDown(self):
        self.temporary.cleanup()

    def root_owned(self, descriptor):
        fields = list(self.original_fstat(descriptor))
        fields[4] = 0
        fields[5] = 0
        return os.stat_result(fields)

    def enrolled(self):
        source = ("Types: deb\nURIs: https://vitowolf.github.io/AetherOS\n"
                  "Suites: preview\nComponents: main\nArchitectures: amd64\n"
                  "Signed-By: /usr/share/keyrings/aether-release.gpg\n")
        remote = {"url": "https://vitowolf.github.io/AetherOS", "channel": "preview",
                  "fingerprint": "1206944B41278832B3DF6568BA712D1AD1ABBC23"}
        installer.write(self.root, installer.AETHER_SOURCE, source)
        installer.write(self.root, installer.AETHER_REMOTE, json.dumps(remote) + "\n")
        installer.write(self.root, installer.AETHER_PUBLIC_KEY, "public-key-fixture\n")
        return source

    def key_output(self, fingerprint=None):
        fingerprint = fingerprint or installer.AETHER_REPOSITORY_FINGERPRINT
        return subprocess.CompletedProcess([], 0, "pub:-:255:22:fixture::::::::\nfpr:::::::::"
                                           + fingerprint + ":\n", "")

    def test_finalize_preserves_verified_aether_source_and_removes_live_sources(self):
        source = self.enrolled()
        installer.write(self.root, "etc/apt/sources.list.d/live-fixture.sources", "Types: deb\nURIs: file:/run/live/medium\n")
        installer.write(self.root, "etc/apt/sources.list.d/unrecognized.list", "deb https://unrecognized.invalid stable main\n")
        installer.write(self.root, installer.TARGET_SOURCE, "temporary offline source\n")
        original = {name: (self.root / name).read_bytes()
                    for name in (installer.AETHER_REMOTE, installer.AETHER_PUBLIC_KEY)}
        with mock.patch.object(installer.os, "fstat", side_effect=self.root_owned), \
             mock.patch.object(installer, "command", return_value=self.key_output()) as command, \
             mock.patch.object(installer, "chroot"):
            installer.finalize(self.root, "efi", None)
        self.assertEqual((self.root / installer.AETHER_SOURCE).read_text(), source)
        self.assertEqual((self.root / "etc/apt/sources.list.d/debian.sources").read_text(), installer.DEBIAN_SOURCES)
        self.assertEqual({path.name for path in (self.root / "etc/apt/sources.list.d").iterdir()},
                         {"aether-release.sources", "debian.sources"})
        self.assertFalse((self.root / installer.TARGET_SOURCE).exists())
        for name, data in original.items():
            self.assertEqual((self.root / name).read_bytes(), data)
        self.assertTrue(json.loads((self.root / "usr/share/aether/installation.json").read_text())["aether_repository_preserved"])
        self.assertIn("--show-keys", command.call_args.args[0])
        self.assertNotIn("--import", command.call_args.args[0])

    def test_mismatched_source_metadata_or_key_fails_before_repository_cleanup(self):
        for scenario in ("source", "metadata", "key", "partial"):
            with self.subTest(scenario=scenario):
                self.enrolled()
                path = self.root / installer.AETHER_SOURCE
                if scenario == "source":
                    path.write_text(path.read_text().replace("https://vitowolf.github.io/AetherOS", "https://unrecognized.invalid"))
                elif scenario == "metadata":
                    metadata = self.root / installer.AETHER_REMOTE
                    metadata.write_text(metadata.read_text().replace("preview", "unrecognized"))
                elif scenario == "partial":
                    (self.root / installer.AETHER_PUBLIC_KEY).unlink()
                before = path.read_bytes()
                output = self.key_output("0" * 40) if scenario == "key" else self.key_output()
                with mock.patch.object(installer.os, "fstat", side_effect=self.root_owned), \
                     mock.patch.object(installer, "command", return_value=output), \
                     mock.patch.object(installer, "unbind_media") as unbind:
                    with self.assertRaises(installer.InstallerError):
                        installer.finalize(self.root, "efi", None)
                    unbind.assert_not_called()
                self.assertEqual(path.read_bytes(), before)
                self.assertFalse((self.root / "etc/apt/sources.list.d/debian.sources").exists())

    def test_symlink_or_writable_enrollment_is_rejected(self):
        self.enrolled()
        source = self.root / installer.AETHER_SOURCE
        original = source.with_name("original.source")
        source.rename(original)
        source.symlink_to(original)
        with self.assertRaises(installer.InstallerError):
            installer.verified_aether_source(self.root)
        source.unlink()
        original.rename(source)
        source.chmod(0o666)
        with mock.patch.object(installer.os, "fstat", side_effect=self.root_owned):
            with self.assertRaises(installer.InstallerError):
                installer.verified_aether_source(self.root)
        self.assertTrue(source.is_file())

    def test_images_without_aether_enrollment_keep_the_official_debian_path(self):
        with mock.patch.object(installer, "command") as command, \
             mock.patch.object(installer, "chroot"):
            installer.finalize(self.root, "efi", None)
        command.assert_not_called()
        self.assertFalse((self.root / installer.AETHER_SOURCE).exists())
        self.assertEqual((self.root / "etc/apt/sources.list.d/debian.sources").read_text(), installer.DEBIAN_SOURCES)
        self.assertFalse(json.loads((self.root / "usr/share/aether/installation.json").read_text())["aether_repository_preserved"])


class ConfigurationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name)
        (cls.root / "etc").mkdir()
        (cls.root / "etc/debian_version").write_text("13")
        configure.configure(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def conf(self, name):
        return json.loads((self.root / "etc/calamares" / name).read_text())

    def test_validation_precedes_partition_write(self):
        conf = self.conf("settings.conf")
        sequence = conf["sequence"][1]["exec"]
        self.assertLess(sequence.index("aether-preflight"), sequence.index("partition"))
        self.assertTrue(conf["prompt-install"])
        self.assertFalse(conf["dont-chroot"])

    def test_partitioning_has_no_preselected_destructive_action(self):
        conf = self.conf("modules/partition.conf")
        self.assertEqual(conf["initialPartitioningChoice"], "none")
        self.assertTrue(conf["allowManualPartitioning"])

    def test_btrfs_layout_matches_snapshot_expectations(self):
        partition = self.conf("modules/partition.conf")
        mount = self.conf("modules/mount.conf")
        self.assertEqual(partition["defaultFileSystemType"], "btrfs")
        self.assertIn("ext4", partition["availableFileSystemTypes"])
        mapping = {entry["mountPoint"]: entry["subvolume"] for entry in mount["btrfsSubvolumes"]}
        self.assertEqual(mapping["/"], "/@")
        self.assertEqual(mapping["/home"], "/@home")
        self.assertNotIn("/usr", mapping)

    def test_live_cleanup_precedes_final_initramfs(self):
        sequence = self.conf("settings.conf")["sequence"][1]["exec"]
        self.assertLess(sequence.index("aether-cleanup"), sequence.index("initramfs"))
        self.assertLess(sequence.index("aether-finalize"), sequence.index("umount"))
        self.assertNotIn("sources-media-unmount", sequence)
        self.assertNotIn("packages", sequence)

    def test_passwords_min4_and_no_default_autologin(self):
        conf = self.conf("modules/users.conf")
        self.assertEqual(conf["passwordRequirements"]["minLength"], 4)
        self.assertFalse(conf["allowWeakPasswords"])
        self.assertFalse(conf["doAutologin"])
        self.assertFalse(conf["setRootPassword"])
        self.assertIn("sudo", conf["defaultGroups"])

    def test_new_python_wrappers_compile(self):
        wrappers = list((self.root / "usr/lib/calamares/modules").glob("aether-*/main.py"))
        self.assertEqual(len(wrappers), 5)
        for wrapper in wrappers:
            compile(wrapper.read_text(), str(wrapper), "exec")

    def test_no_automatic_reboot_or_log_upload(self):
        self.assertFalse(self.conf("modules/finished.conf")["restartNowChecked"])
        self.assertEqual(self.conf("branding/aether/branding.desc")["uploadServer"]["type"], "none")
        self.assertFalse((self.root / "etc/xdg/autostart/calamares-desktop-icon.desktop").exists())
        self.assertFalse((self.root / "usr/share/applications/calamares.desktop").exists())

    def test_configure_removes_only_legacy_stub_and_preserves_debian_diversion(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "etc").mkdir()
            (root / "etc/debian_version").write_text("13")
            directory = root / "usr/share/applications"
            directory.mkdir(parents=True)
            desktop = directory / "calamares.desktop"
            original = directory / "calamares.desktop.orig"
            original.write_bytes(b"Debian-owned original fixture\n")
            desktop.write_bytes(configure.LEGACY_CALAMARES_STUB)
            database = root / "var/lib/dpkg/diversions"
            database.parent.mkdir(parents=True)
            diversion = "\n".join(configure.CALAMARES_DIVERSION) + "\n"
            database.write_text(diversion)
            for attempt in range(2):
                configure.configure(root)
                self.assertFalse(desktop.exists(), f"Configuration run {attempt} recreated the diverted path")
                self.assertEqual(original.read_bytes(), b"Debian-owned original fixture\n")
                self.assertEqual(database.read_text(), diversion)
                self.assertTrue((directory / "org.aetheros.Installer.desktop").is_file())

    def test_configure_refuses_foreign_or_unverifiable_diversion_before_writes(self):
        scenarios = ("foreign-stub", "foreign-owner", "foreign-target", "missing-original",
                     "symlink-original", "symlink-stub", "missing-database", "malformed-database")
        for scenario in scenarios:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                (root / "etc").mkdir()
                (root / "etc/debian_version").write_text("13")
                directory = root / "usr/share/applications"
                directory.mkdir(parents=True)
                desktop = directory / "calamares.desktop"
                original = directory / "calamares.desktop.orig"
                original.write_bytes(b"Debian original fixture\n")
                desktop.write_bytes(configure.LEGACY_CALAMARES_STUB)
                database = root / "var/lib/dpkg/diversions"
                database.parent.mkdir(parents=True)
                record = list(configure.CALAMARES_DIVERSION)
                if scenario == "foreign-owner":
                    record[2] = "another-package"
                elif scenario == "foreign-target":
                    record[1] = "/usr/share/applications/unrelated.desktop"
                database.write_text("\n".join(record) + "\n")
                if scenario == "foreign-stub":
                    desktop.write_bytes(b"Unrelated administrator desktop entry\n")
                elif scenario == "missing-original":
                    original.unlink()
                elif scenario == "symlink-original":
                    original.unlink()
                    original.symlink_to(desktop)
                elif scenario == "symlink-stub":
                    desktop.unlink()
                    desktop.symlink_to(original)
                elif scenario == "missing-database":
                    database.unlink()
                elif scenario == "malformed-database":
                    database.write_text("incomplete\n")
                before = desktop.read_bytes()
                with self.assertRaises(ValueError):
                    configure.configure(root)
                self.assertTrue(desktop.exists())
                self.assertEqual(desktop.read_bytes(), before)
                self.assertFalse((root / "etc/calamares/settings.conf").exists())

    def test_launcher_inhibits_for_child_lifetime_and_cleans_up_on_every_exit(self):
        # Execute the generated shell launcher, replacing only fixed external
        # paths with harmless fixtures. No host session, root GUI or D-Bus is used.
        original = (self.root / "usr/bin/aether-installer").read_text()
        self.assertEqual(original, (HERE / "aether-installer").read_text())
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            live = directory / "live-medium"
            live.mkdir()
            events = directory / "events.jsonl"
            fixture = """#!/usr/bin/python3
import json, os, pathlib, subprocess, sys
name = pathlib.Path(sys.argv[0]).name
with open(os.environ['AETHER_TEST_EVENTS'], 'a') as log:
    log.write(json.dumps([name, sys.argv[1:]]) + '\\n')
if name == 'systemd-inhibit':
    code = int(os.environ['AETHER_TEST_INHIBIT_EXIT'])
    if not code:
        code = subprocess.run(sys.argv[5:]).returncode
        with open(os.environ['AETHER_TEST_EVENTS'], 'a') as log:
            log.write(json.dumps(['inhibitor-released', []]) + '\\n')
    sys.exit(code)
if name == 'pkexec':
    sys.exit(subprocess.run(sys.argv[1:]).returncode)
if name == 'installer-launch':
    sys.exit(int(os.environ['AETHER_TEST_CALAMARES_EXIT']))
"""
            for command in ("systemd-inhibit", "pkexec", "installer-launch", "xhost"):
                path = directory / command
                path.write_text(fixture)
                path.chmod(0o755)
            rewritten = original.replace("/run/live/medium", shlex.quote(str(live)))
            for command in ("systemd-inhibit", "pkexec"):
                rewritten = rewritten.replace("/usr/bin/" + command, shlex.quote(str(directory / command)))
            rewritten = rewritten.replace("/usr/libexec/aether/installer-launch", shlex.quote(str(directory / "installer-launch")))
            launcher = directory / "launcher"
            launcher.write_text(rewritten)
            for child_exit, lock_exit in ((0, 0), (42, 0), (0, 77)):
                with self.subTest(child_exit=child_exit, lock_exit=lock_exit):
                    events.unlink(missing_ok=True)
                    environment = dict(os.environ, PATH=str(directory) + ":/usr/bin:/bin", DISPLAY=":fixture",
                                       AETHER_TEST_EVENTS=str(events), AETHER_TEST_CALAMARES_EXIT=str(child_exit),
                                       AETHER_TEST_INHIBIT_EXIT=str(lock_exit))
                    result = subprocess.run(["/bin/sh", str(launcher), "--account-mode", "password"], env=environment,
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, lock_exit or child_exit, result.stderr)
                    calls = [json.loads(line) for line in events.read_text().splitlines()]
                    self.assertEqual(calls[0], ["xhost", ["+si:localuser:root"]])
                    self.assertEqual(calls[-1], ["xhost", ["-si:localuser:root"]])
                    self.assertEqual(calls[1], ["systemd-inhibit", [
                        "--what=idle:sleep:shutdown", "--mode=block", "--who=Aether Installer",
                        "--why=Installazione di Aether OS in corso",
                        str(directory / "pkexec"), str(directory / "installer-launch"), "password"]])
                    if lock_exit:
                        self.assertEqual(len(calls), 3, "Calamares must not run without the inhibitor")
                    else:
                        self.assertEqual([call[0] for call in calls],
                                         ["xhost", "systemd-inhibit", "pkexec", "installer-launch",
                                          "inhibitor-released", "xhost"])


if __name__ == "__main__":
    unittest.main()
