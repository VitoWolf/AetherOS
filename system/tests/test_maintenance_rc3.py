"""RC3 failure-path tests, including a real subprocess and dedicated APT status pipe."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location("maintenance_rc3", Path(__file__).resolve().parents[1] / "aether_system.py")
system = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(system)


class ProgressTests(unittest.TestCase):
    def test_only_real_status_records_produce_bounded_phase_percentages(self):
        value = system.parse_apt_progress("pmstatus:libc6:42.5:Configuring: additional detail")
        self.assertEqual(value["percent"], 42.5)
        self.assertEqual(value["phase"], "install")
        self.assertEqual(value["message"], "Configuring: additional detail")
        self.assertEqual(system.parse_apt_progress("dlstatus:123:9.25:Downloading")["phase"], "download")
        for line in ("pmstatus:curl:nan:test", "pmstatus:curl:inf:test", "pmstatus:curl:101:test",
                     "pmstatus:curl:-1:test", "progress 80", "pmerror:curl:20:failed", "pmstatus:curl:2"):
            self.assertIsNone(system.parse_apt_progress(line))

    def test_real_child_pipe_does_not_trust_progress_in_package_output(self):
        program = """import os,sys
fd=int(next(x.split('=',1)[1] for x in sys.argv if x.startswith('APT::Status-Fd=')))
print('pmstatus:fake:99:Not a trusted status record', flush=True)
os.write(fd,b'dlstatus:10:25.5:Downloading archives\\n')
os.write(fd,b'pmstatus:curl:75:Configuring curl\\n')
print('Package configuration completed', flush=True)
"""
        with tempfile.TemporaryDirectory() as temporary, \
             mock.patch.object(system, "LOG_DIR", Path(temporary)), \
             mock.patch.object(system, "checked_directory"), \
             mock.patch.object(system, "APT_BASE", [sys.executable, "-I", "-c", program]), \
             contextlib.redirect_stderr(io.StringIO()) as events:
            output = system.apt_operation(["upgrade"])
            values = [json.loads(line.removeprefix("AETHER_PROGRESS ")) for line in events.getvalue().splitlines()]
            self.assertEqual([item["percent"] for item in values], [25.5, 75.0])
            self.assertEqual([item["phase"] for item in values], ["download", "install"])
            self.assertTrue(all(item["source"] == "APT::Status-Fd" for item in values))
            self.assertIn("configuration completed", output)
            self.assertIn("exit=0", (Path(temporary) / "maintenance.log").read_text())

    def test_failed_real_child_retains_output_and_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as temporary, \
             mock.patch.object(system, "LOG_DIR", Path(temporary)), \
             mock.patch.object(system, "checked_directory"), \
             mock.patch.object(system, "APT_BASE", [sys.executable, "-I", "-c", "import sys; print('configuration failed'); sys.exit(37)"]):
            with self.assertRaisesRegex(system.SystemError, "exit 37.*configuration failed"):
                system.apt_operation(["upgrade"])
            self.assertIn("exit=37", (Path(temporary) / "maintenance.log").read_text())

    def test_log_symlink_is_refused_before_spawning(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            target = directory / "personal-file"
            target.write_text("keep")
            (directory / "maintenance.log").symlink_to(target)
            with mock.patch.object(system, "LOG_DIR", directory), \
                 mock.patch.object(system, "checked_directory"), mock.patch.object(system.subprocess, "Popen") as launch:
                with self.assertRaises(system.SystemError):
                    system.apt_operation(["clean"])
                launch.assert_not_called()
            self.assertEqual(target.read_text(), "keep")

    def test_timeout_is_failure_and_reaps_the_child(self):
        with tempfile.TemporaryDirectory() as temporary, \
             mock.patch.object(system, "LOG_DIR", Path(temporary)), \
             mock.patch.object(system, "checked_directory"), \
             mock.patch.object(system, "APT_BASE", [sys.executable, "-I", "-c", "import time; time.sleep(20)"]):
            with self.assertRaisesRegex(system.SystemError, "time limit"):
                system.apt_operation(["upgrade"], timeout=0.01)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name)
        self.patches = [mock.patch.object(system, "STATE_DIR", self.path), mock.patch.object(system, "checked_directory")]
        for patch in self.patches:
            patch.start()

    def tearDown(self):
        for patch in reversed(self.patches):
            patch.stop()
        self.temporary.cleanup()

    def test_failure_is_persisted_without_a_success_record(self):
        with self.assertRaisesRegex(system.SystemError, "disk full"):
            with system.transaction("upgrade") as record:
                record["phase"] = "install"
                raise system.SystemError("disk full")
        items = system.history()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], "failed")
        self.assertEqual(items[0]["phase"], "install")
        self.assertEqual(items[0]["error"], "disk full")
        self.assertIsNotNone(items[0]["finished_at_utc"])

    def test_new_operation_marks_abandoned_writer_interrupted(self):
        old = {"id": "txn-20261214T000000Z-00000001", "operation": "upgrade", "status": "running"}
        system.save_transaction(old)
        with system.transaction("refresh"):
            pass
        items = system.history()["items"]
        self.assertEqual(items[0]["status"], "succeeded")
        self.assertEqual(items[1]["status"], "interrupted")
        self.assertIn("check package state", items[1]["error"])

    def test_keyboard_interrupt_is_not_reported_as_success(self):
        with self.assertRaises(KeyboardInterrupt):
            with system.transaction("upgrade"):
                raise KeyboardInterrupt()
        self.assertEqual(system.history()["items"][0]["status"], "interrupted")

    def test_public_history_does_not_expose_private_apt_error_urls(self):
        with self.assertRaises(system.SystemError):
            with system.transaction("upgrade"):
                raise system.SystemError("APT failed (exit 100): https://secret.example/repo?token=private")
        result = system.history()["items"][0]
        self.assertIn("exit 100", result["error"])
        self.assertNotIn("secret", json.dumps(result))
        self.assertNotIn("private", json.dumps(result))

    def test_history_retention_and_view_limit_are_enforced(self):
        for index in range(45):
            system.save_transaction({"id": f"txn-20261214T000000Z-{index:08x}", "operation": "refresh", "status": "succeeded"})
        document = system.history(limit=8)
        self.assertEqual(document["count"], 40)
        self.assertEqual(len(document["items"]), 8)
        self.assertTrue(document["items"][0]["id"].endswith("0000002c"))

    def test_malformed_and_symlinked_history_is_not_followed(self):
        path = self.path / "history.json"
        path.write_text('{"items": [null, "bad", {"id": "../../tmp", "status": "succeeded"}]}')
        self.assertEqual(system.history()["items"], [])
        path.unlink()
        target = self.path / "outside"
        target.write_text('{"items": [{"id":"txn-20261214T000000Z-00000001","operation":"upgrade","status":"succeeded"}]}')
        path.symlink_to(target)
        self.assertEqual(system.history()["items"], [])

    def test_cooperating_mutations_use_one_nonblocking_lock(self):
        with mock.patch.object(system, "RUNTIME_DIR", self.path):
            with system.maintenance_lock():
                with self.assertRaisesRegex(system.SystemError, "already running"):
                    with system.maintenance_lock():
                        self.fail("second operation obtained the lock")


class PreflightAndRestartTests(unittest.TestCase):
    def setUp(self):
        self.storage = {"is_live": False, "available_gib": 20, "root_filesystem": "ext4"}

    def test_low_battery_blocks_before_package_audit(self):
        with mock.patch.object(system, "battery_preflight", return_value={"present": True, "percent": 12, "power_source": "battery"}), \
             mock.patch.object(system, "run") as execute:
            result = system.preflight(self.storage, audit=True)
            self.assertFalse(result["allowed"])
            self.assertIn("charger", " ".join(result["blockers"]))
            execute.assert_not_called()

    def test_mains_allows_low_charge_and_dpkg_audit_failure_blocks(self):
        with mock.patch.object(system, "battery_preflight", return_value={"present": True, "percent": 12, "power_source": "ac"}), \
             mock.patch.object(system, "run", return_value=subprocess.CompletedProcess([], 0, "curl is unpacked but not configured\n", "")):
            self.assertTrue(system.preflight(self.storage)["allowed"])
            value = system.preflight(self.storage, audit=True)
            self.assertFalse(value["allowed"])
            self.assertTrue(value["package_database_checked"])

    def test_battery_preflight_ignores_peripherals_and_weights_system_packs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, fields in {"BAT0": {"type": "Battery", "energy_now": 10, "energy_full": 20, "status": "Discharging"},
                                 "BAT1": {"type": "Battery", "energy_now": 10, "energy_full": 80, "status": "Discharging"},
                                 "mouse": {"type": "Battery", "scope": "Device", "capacity": 0},
                                 "AC": {"type": "Mains", "online": 0}}.items():
                (root / name).mkdir()
                for key, value in fields.items():
                    (root / name / key).write_text(str(value))
            with mock.patch.object(system, "POWER_SUPPLY_DIR", root):
                self.assertEqual(system.battery_preflight(), {"present": True, "percent": 20.0, "power_source": "battery"})

    def test_restart_classification_does_not_claim_required_without_marker(self):
        for packages, level in ((["curl"], "app"), (["aether-desktop"], "session"), (["linux-image-6.12-amd64"], "reboot"),
                                (["systemd"], "reboot"), (["linux-headers-6.12-amd64"], "app"), ([], "none")):
            result = system.classify_restart(packages)
            self.assertEqual(result["level"], level)
            self.assertIsNone(result["required"])
            self.assertFalse(result["automatic_restart"])

    def test_system_reboot_marker_overrides_unknown_and_old_boot_history(self):
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "reboot-required"
            packages = Path(temporary) / "reboot-required.pkgs"
            marker.touch()
            packages.write_text("linux-image-6.12-amd64\n../../invalid\n")
            with mock.patch.object(system, "REBOOT_MARKER", marker), mock.patch.object(system, "REBOOT_PACKAGES", packages):
                result = system.restart_status({"items": []})
                self.assertTrue(result["required"])
                self.assertEqual(result["certainty"], "system-marker")
                self.assertEqual(result["packages"], ["linux-image-6.12-amd64"])

    def test_no_verified_update_this_boot_does_not_invent_restart_certainty(self):
        with mock.patch.object(system, "REBOOT_MARKER", Path("/nonexistent-aether-test-marker")):
            for records in ({"items": []}, {"items": [{"operation": "upgrade", "status": "succeeded", "packages_verified": True,
                            "boot_id": "an-earlier-boot", "packages": [{"name": "aether-desktop"}]}]}):
                result = system.restart_status(records)
                self.assertEqual(result["level"], "unknown")
                self.assertIsNone(result["required"])
                self.assertEqual(result["certainty"], "known-Aether-transactions-only")

    def test_verified_no_change_upgrade_reports_only_known_transaction_scope(self):
        boot = system.read(Path("/proc/sys/kernel/random/boot_id"))
        with mock.patch.object(system, "REBOOT_MARKER", Path("/nonexistent-aether-test-marker")):
            result = system.restart_status({"items": [{"operation": "upgrade", "status": "succeeded", "packages_verified": True,
                                          "boot_id": boot, "packages": []}]})
            self.assertEqual(result["level"], "none")
            self.assertIsNone(result["required"])

    def test_failed_update_is_unknown_and_truncated_success_keeps_reboot_advice(self):
        boot = system.read(Path("/proc/sys/kernel/random/boot_id"))
        with mock.patch.object(system, "REBOOT_MARKER", Path("/nonexistent-aether-test-marker")):
            result = system.restart_status({"items": [{"operation": "upgrade", "status": "failed", "boot_id": boot}]})
            self.assertEqual(result["level"], "unknown")
            self.assertIsNone(result["required"])
            result = system.restart_status({"items": [{"operation": "upgrade", "status": "succeeded", "boot_id": boot,
                "packages_verified": True, "packages": [{"name": "curl"}],
                "restart": {"level": "reboot", "reasons": ["Kernel updated outside the retained package list"]}}]})
            self.assertEqual(result["level"], "reboot")


class UpgradeAndRecoveryTests(unittest.TestCase):
    def prepare_upgrade(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        storage = {"is_live": False, "root_filesystem": "ext4", "available_gib": 20}
        readiness = {"allowed": True, "blockers": [], "warnings": []}
        record = {"id": "txn-20261214T000000Z-00000001"}
        for name, replacement in (("require_root", mock.Mock()), ("storage_status", mock.Mock(return_value=storage)),
                                  ("preflight", mock.Mock(return_value=readiness)),
                                  ("maintenance_lock", mock.Mock(side_effect=contextlib.nullcontext)),
                                  ("transaction", mock.Mock(return_value=contextlib.nullcontext(record))),
                                  ("update_inhibitor", mock.Mock(return_value=contextlib.nullcontext({"active": True}))),
                                  ("save_transaction", mock.Mock()), ("atomic_write", mock.Mock()),
                                  ("progress", mock.Mock()), ("restart_status", mock.Mock(return_value=system.classify_restart(["curl"]))),
                                  ("check_updates", mock.Mock(return_value={"count": 1, "packages": [{"name": "curl", "installed": "1", "candidate": "2"}]}))):
            stack.enter_context(mock.patch.object(system, name, replacement))
        return stack, record

    def test_upgrade_verifies_real_installed_versions_after_apt_success(self):
        stack, record = self.prepare_upgrade()
        execute = stack.enter_context(mock.patch.object(system, "apt_operation", return_value="done"))
        stack.enter_context(mock.patch.object(system, "component_versions", return_value=[{"name": "curl", "version": "2", "status": "installed"}]))
        result = system.upgrade()
        self.assertEqual(result["upgraded"], 1)
        self.assertTrue(record["packages_verified"])
        self.assertEqual(execute.call_count, 2)
        self.assertIn("--no-remove", execute.call_args.args[0])
        self.assertFalse(result["restart"]["automatic_restart"])

    def test_successful_apt_exit_with_wrong_versions_is_still_failure(self):
        stack, record = self.prepare_upgrade()
        stack.enter_context(mock.patch.object(system, "apt_operation", return_value="done"))
        stack.enter_context(mock.patch.object(system, "component_versions", return_value=[{"name": "curl", "version": "1", "status": "installed"}]))
        with self.assertRaisesRegex(system.SystemError, "could not be verified"):
            system.upgrade()
        self.assertFalse(record["packages_verified"])
        self.assertEqual(record["verification_failures"], ["curl"])

    def test_snapshot_failure_prevents_package_installation(self):
        stack, _ = self.prepare_upgrade()
        execute = stack.enter_context(mock.patch.object(system, "apt_operation", return_value="indexes refreshed"))
        stack.enter_context(mock.patch.object(system, "snapshot_capability", return_value=(True, "available")))
        stack.enter_context(mock.patch.object(system, "create_snapshot", side_effect=system.SystemError("snapshot failed")))
        with self.assertRaisesRegex(system.SystemError, "snapshot failed"):
            system.upgrade()
        execute.assert_called_once_with(["update", "--error-on=any"])

    def test_archive_sizes_are_version_specific_and_unknown_is_null(self):
        packages = [{"name": "curl", "candidate": "2"}, {"name": "libc6:amd64", "candidate": "9"}]
        output = "Package: curl\nVersion: 1\nArchitecture: amd64\nSize: 9999\n\nPackage: curl\nVersion: 2\nArchitecture: amd64\nSize: 800\n\nPackage: libc6\nVersion: 9\nArchitecture: amd64\nSize: 1200\n"
        with mock.patch.object(system, "run", return_value=subprocess.CompletedProcess([], 0, output, "")):
            sizes = system.archive_sizes(packages)
            self.assertEqual(sizes["download_bytes"], 2000)
            self.assertEqual(sizes["download_size_kind"], "archive-size-before-cache")
            self.assertIsNone(sizes["download_required_bytes"])
            self.assertEqual([item["download_bytes"] for item in packages], [800, 1200])
        with mock.patch.object(system, "run", return_value=subprocess.CompletedProcess([], 1, "", "unavailable")):
            self.assertIsNone(system.archive_sizes(packages)["download_bytes"])

    def test_snapshot_manifest_cannot_point_to_an_unrelated_path(self):
        identifier = "aether-20261214T120000Z-0123abcd"
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            snapshots, state = directory / "snapshots", directory / "state"
            (snapshots / identifier).mkdir(parents=True)
            state.mkdir()
            manifest = state / (identifier + ".json")
            manifest.write_text(json.dumps({"id": identifier, "path": "/home", "read_only": True}))
            with mock.patch.object(system, "SNAPSHOT_DIR", snapshots), mock.patch.object(system, "STATE_DIR", state), \
                 mock.patch.object(system, "run") as execute:
                with self.assertRaisesRegex(system.SystemError, "manifest"):
                    system.verified_snapshot(identifier)
                for invalid in ("../home", "/", "aether-20261214T120000Z-0123abcd/../../home"):
                    with self.assertRaises(system.SystemError):
                        system.verified_snapshot(invalid)
                execute.assert_not_called()

    def test_failed_btrfs_delete_retains_manifest(self):
        identifier = "aether-20261214T120000Z-0123abcd"
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            manifest = state / (identifier + ".json")
            manifest.write_text("keep ownership evidence")
            with mock.patch.object(system, "STATE_DIR", state), mock.patch.object(system, "require_root"), \
                 mock.patch.object(system, "maintenance_lock", return_value=contextlib.nullcontext()), \
                 mock.patch.object(system, "transaction", return_value=contextlib.nullcontext({})), \
                 mock.patch.object(system, "save_transaction"), mock.patch.object(system, "progress"), \
                 mock.patch.object(system, "verified_snapshot", return_value={"path": "/.aether-snapshots/" + identifier}), \
                 mock.patch.object(system, "run", return_value=subprocess.CompletedProcess([], 1, "", "busy")):
                with self.assertRaisesRegex(system.SystemError, "busy"):
                    system.remove_snapshot(identifier)
            self.assertEqual(manifest.read_text(), "keep ownership evidence")

    def test_cache_size_ignores_symlinks_and_lock_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary) / "archives"
            (cache / "partial").mkdir(parents=True)
            (cache / "one.deb").write_bytes(b"abc")
            (cache / "partial" / "two.deb").write_bytes(b"de")
            (cache / "lock").write_bytes(b"lock state")
            outside = Path(temporary) / "personal"
            outside.write_bytes(b"personal data")
            (cache / "escape.deb").symlink_to(outside)
            with mock.patch.object(system, "APT_CACHE", cache):
                self.assertEqual(system.cache_bytes(), 5)
            self.assertEqual(outside.read_bytes(), b"personal data")


if __name__ == "__main__":
    unittest.main()
