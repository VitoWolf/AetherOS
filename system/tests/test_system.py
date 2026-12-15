import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

MODULE = Path(__file__).resolve().parents[1] / "aether_system.py"
SPEC = importlib.util.spec_from_file_location("aether_system", MODULE)
system = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(system)


class MaintenanceTests(unittest.TestCase):
    def test_live_snapshot_is_explicitly_unavailable(self):
        available, reason = system.snapshot_capability({"is_live": True, "root_filesystem": "overlay"})
        self.assertFalse(available)
        self.assertIn("Live", reason)

    def test_ext4_snapshot_is_not_faked(self):
        available, reason = system.snapshot_capability({"is_live": False, "root_filesystem": "ext4"})
        self.assertFalse(available)
        self.assertIn("not Btrfs", reason)

    def test_btrfs_tool_missing_is_reported(self):
        with mock.patch.object(Path, "is_file", return_value=False):
            available, reason = system.snapshot_capability({"is_live": False, "root_filesystem": "btrfs"})
            self.assertFalse(available)

    def test_update_parser_handles_upgraded_and_new_packages(self):
        text = "Inst curl [1.0] (2.0 Debian:13/stable [amd64])\nInst linux-image-new (6.12 Debian:13/stable [amd64])\nConf curl (2.0)\n"
        packages = system.parse_updates(text)
        self.assertEqual(len(packages), 2)
        self.assertEqual(packages[0], {"name": "curl", "installed": "1.0", "candidate": "2.0"})
        self.assertIsNone(packages[1]["installed"])

    def test_repository_authentication_is_never_bypassed(self):
        args = system.APT_BASE
        self.assertIn("APT::Get::AllowUnauthenticated=false", args)
        self.assertIn("Acquire::AllowInsecureRepositories=false", args)
        self.assertIn("Acquire::AllowDowngradeToInsecureRepositories=false", args)
        self.assertNotIn("--allow-unauthenticated", args)

    def test_non_root_cannot_run_mutations(self):
        with mock.patch.object(system.os, "geteuid", return_value=1000), mock.patch.object(system, "run") as command:
            for operation in (system.refresh, system.upgrade, system.snapshot, system.clean_cache,
                              lambda: system.remove_snapshot("aether-20261214T120000Z-0123abcd")):
                with self.assertRaises(system.SystemError):
                    operation()
            command.assert_not_called()

    def test_live_upgrade_is_refused_before_any_apt_change(self):
        with mock.patch.object(system, "require_root"), \
             mock.patch.object(system, "storage_status", return_value={"is_live": True}), \
             mock.patch.object(system, "apt_operation") as apt:
            with self.assertRaises(system.SystemError):
                system.upgrade()
            apt.assert_not_called()

    def test_snapshot_requires_actual_readonly_verification(self):
        storage = {"is_live": False, "root_filesystem": "btrfs", "available_gib": 10,
                   "root_source": "/dev/vda2", "root_subvolume": "/@"}
        with mock.patch.object(system, "require_root"), \
             mock.patch.object(system, "storage_status", return_value=storage), \
             mock.patch.object(system, "snapshot_capability", return_value=(True, "ok")), \
             mock.patch.object(system, "checked_directory"), \
             mock.patch.object(system, "run", side_effect=[subprocess.CompletedProcess([], 0, "", ""),
                                                         subprocess.CompletedProcess([], 0, "ro=false\n", "")]), \
             mock.patch.object(system, "atomic_write") as write:
            with self.assertRaises(system.SystemError):
                system.create_snapshot()
            write.assert_not_called()

    def test_successful_snapshot_is_readonly_and_has_no_fake_rollback(self):
        storage = {"is_live": False, "root_filesystem": "btrfs", "available_gib": 10,
                   "root_source": "/dev/vda2", "root_subvolume": "/@"}
        with mock.patch.object(system, "require_root"), \
             mock.patch.object(system, "storage_status", return_value=storage), \
             mock.patch.object(system, "snapshot_capability", return_value=(True, "ok")), \
             mock.patch.object(system, "checked_directory"), \
             mock.patch.object(system, "run", side_effect=[subprocess.CompletedProcess([], 0, "", ""),
                                                         subprocess.CompletedProcess([], 0, "ro=true\n", "")]) as commands, \
             mock.patch.object(system, "atomic_write") as write:
            result = system.create_snapshot()
            self.assertTrue(result["ok"])
            self.assertTrue(result["snapshot"]["read_only"])
            self.assertFalse(result["rollback_available"])
            self.assertTrue(system.SNAPSHOT_PATTERN.fullmatch(result["snapshot"]["id"]))
            self.assertEqual(commands.call_args_list[0].args[0][:5], ["/usr/bin/btrfs", "subvolume", "snapshot", "-r", "/"])
            write.assert_called_once()

    def test_snapshot_listing_ignores_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            snapshots = directory / "snapshots"
            snapshots.mkdir()
            legitimate = "aether-20261214T120000Z-0123abcd"
            (snapshots / legitimate).mkdir()
            (snapshots / "unrelated-data").mkdir()
            (snapshots / "aether-20261214T120001Z-deadbeef").symlink_to(directory, target_is_directory=True)
            state = directory / "state"
            state.mkdir()
            (state / (legitimate + ".json")).write_text(json.dumps({"read_only": True}))
            with mock.patch.object(system, "SNAPSHOT_DIR", snapshots), mock.patch.object(system, "STATE_DIR", state):
                values = system.snapshots()
                self.assertEqual([v["id"] for v in values], [legitimate])

    def test_snapshot_failure_does_not_write_success_manifest(self):
        storage = {"is_live": False, "root_filesystem": "btrfs", "available_gib": 10}
        with mock.patch.object(system, "require_root"), \
             mock.patch.object(system, "storage_status", return_value=storage), \
             mock.patch.object(system, "snapshot_capability", return_value=(True, "ok")), \
             mock.patch.object(system, "checked_directory"), \
             mock.patch.object(system, "run", return_value=subprocess.CompletedProcess([], 1, "", "disk full")), \
             mock.patch.object(system, "atomic_write") as write:
            with self.assertRaises(system.SystemError):
                system.create_snapshot()
            write.assert_not_called()

    def test_unprivileged_status_does_not_modify(self):
        with mock.patch.object(system, "storage_status", return_value={"is_live": True, "root_filesystem": "overlay"}), \
             mock.patch.object(system, "atomic_write") as write:
            state = system.status()
            self.assertFalse(state["snapshots"]["rollback_available"])
            self.assertFalse(state["updates"]["upgrade_allowed"])
            self.assertFalse(state["updates"]["aether_release_repository"])
            write.assert_not_called()

    def test_polkit_only_readonly_access_status_is_prompt_free_by_default(self):
        config = Path(__file__).resolve().parents[1] / "config"
        actions = []
        for policy in config.glob("*.policy"):
            root = ET.parse(policy).getroot()
            for action in root.findall("action"):
                defaults = action.find("defaults")
                self.assertEqual(defaults.findtext("allow_any"), "no")
                self.assertEqual(defaults.findtext("allow_inactive"), "no")
                expected = {"org.aetheros.system.access-status": "yes",
                            "org.aetheros.system.set-access": "auth_admin",
                            "org.aetheros.system.set-password": "auth_admin"}.get(action.attrib["id"], "auth_admin_keep")
                self.assertEqual(defaults.findtext("allow_active"), expected)
                annotations = {item.attrib["key"]: item.text for item in action.findall("annotate")}
                self.assertIn(annotations.get("org.freedesktop.policykit.exec.path"), ["/usr/bin/aether-power", "/usr/bin/aether-system"])
                self.assertIn(annotations.get("org.freedesktop.policykit.exec.argv1"), ["apply", "refresh", "upgrade", "snapshot", "clean-cache", "remove-snapshot",
                                                                                     "set-automation", "upgrade-aether", "rollback-aether",
                                                                                     "set-access", "set-password", "access"])
                if expected == "yes":
                    self.assertEqual(annotations["org.freedesktop.policykit.exec.path"], "/usr/bin/aether-system")
                    self.assertEqual(annotations["org.freedesktop.policykit.exec.argv1"], "access")
                actions.append(action.attrib["id"])
        self.assertEqual(len(actions), 12)

    def test_all_privileged_entry_points_use_isolated_python(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("aether_power.py", "aether_system.py", "aether_diagnostics.py"):
            self.assertEqual((root / name).read_text().splitlines()[0], "#!/usr/bin/python3 -I")


if __name__ == "__main__":
    unittest.main()
