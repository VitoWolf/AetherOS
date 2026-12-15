#!/usr/bin/env python3
"""Spaces contracts against fake D-Bus replies; no real user session is changed.
SPDX-License-Identifier: GPL-3.0-or-later
"""

import copy
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("workspaces", str(BASE / "bin/aether-workspaces"))
spec = importlib.util.spec_from_loader(loader.name, loader)
spaces = importlib.util.module_from_spec(spec)
loader.exec_module(spaces)


class FakeBus:
    def __init__(self):
        self.desktops = [[0, "id-work", "Lavoro"], [1, "id-personal", 'Personale: "idee", 🌿']]
        self.current = "id-work"
        self.services = [spaces.KWIN, spaces.ACCEL, spaces.RUNNER]
        self.activatable = []
        self.shortcuts = ["Overview", "Grid View", "Window Close"]
        self.supported = True
        self.loaded = True
        self.mutations = []
        self.discard_writes = False
        self.qdbus = "/usr/bin/qdbus6"

    def names(self, activatable=False):
        return list(self.activatable if activatable else self.services)

    def property(self, service, path, interface, name, signature):
        if (service, path, interface) != (spaces.KWIN, spaces.VD_PATH, spaces.VD_IFACE):
            raise AssertionError((service, path, interface))
        if name == "desktops":
            assert signature == "a(iss)"
            return copy.deepcopy(self.desktops)
        if name == "current":
            assert signature == "s"
            return self.current
        raise AssertionError(name)

    def method(self, service, path, interface, member, signature="", arguments=(), *, result=None, activate=False):
        if member == "isEffectSupported":
            self_assert = (service, path, interface, signature, arguments, result)
            assert self_assert == (spaces.KWIN, "/Effects", "org.kde.kwin.Effects", "s", ["overview"], "b")
            return self.supported
        if member == "isEffectLoaded":
            return self.loaded
        if member == "shortcutNames":
            return list(self.shortcuts)
        self.mutations.append((service, path, interface, member, signature, list(arguments), activate))
        if self.discard_writes:
            return
        if member == "createDesktop":
            position, name = arguments
            self.desktops.insert(position, [position, "id-new", name])
            for index, desktop in enumerate(self.desktops):
                desktop[0] = index
        elif member == "setDesktopName":
            for desktop in self.desktops:
                if desktop[1] == arguments[0]:
                    desktop[2] = arguments[1]
        elif member not in ("invokeShortcut", "display", "query"):
            raise AssertionError("Unexpected operation: " + member)

    def set_current(self, identifier):
        self.mutations.append(("set-current", identifier))
        if not self.discard_writes:
            self.current = identifier


class ProtocolTests(unittest.TestCase):
    def test_busctl_property_and_method_shapes_are_different(self):
        data = [[0, "a", 'Name: "]},\n🌿'], [1, "b", "Second"]]
        self.assertEqual(spaces.decode_reply(json.dumps({"type": "a(iss)", "data": data}), "a(iss)"), data)
        self.assertTrue(spaces.decode_reply('{"type":"b","data":[true]}', "b", method=True))
        self.assertEqual(spaces.decode_reply('{"type":"as","data":[["Overview","Grid View"]]}', "as", method=True), ["Overview", "Grid View"])

    def test_invalid_json_and_wrong_types_are_rejected(self):
        examples = [("not json", "b", False), ('{"type":"s","data":true}', "b", False),
                    ('{"type":"b","data":"true"}', "b", False), ('{"type":"as","data":[5]}', "as", False),
                    ('{"type":"b","data":[true,false]}', "b", True)]
        for raw, signature, method in examples:
            with self.subTest(raw=raw), self.assertRaises(spaces.SpacesError):
                spaces.decode_reply(raw, signature, method=method)

    def test_desktops_reject_duplicates_positions_and_bad_id(self):
        examples = [[], [[0, "a", "one"], [1, "a", "two"]], [[0, "a", "one"], [0, "b", "two"]],
                    [[True, "a", "one"]], [[1, "a", "one"]], [[0, "--bad\n", "one"]],
                    [[0, "a", 123]], [[0, "a"]]]
        for data in examples:
            with self.subTest(data=data), self.assertRaises(spaces.SpacesError):
                spaces.parse_desktops(data)

    def test_unicode_and_delimiters_are_preserved_exactly(self):
        name = 'Creatività "[Structure: 42, \\"; $(touch nope)\n\t🪷'
        self.assertEqual(spaces.parse_desktops([[0, "{uuid-1}", name]])[0]["name"], name)

    def test_structured_reads_use_busctl_but_void_commands_can_use_qdbus(self):
        calls = []
        def fake_run(argv, env):
            calls.append(argv)
            return '{"type":"s","data":"id-work"}' if "get-property" in argv else ""
        bus = spaces.SessionBus(env={"DBUS_SESSION_BUS_ADDRESS": "unix:path=/fake"},
                                runner=fake_run, busctl="/usr/bin/busctl", qdbus="/usr/bin/qdbus6")
        self.assertEqual(bus.property(spaces.KWIN, spaces.VD_PATH, spaces.VD_IFACE, "current", "s"), "id-work")
        name = 'Work; $(danger) `command` "notes"'
        bus.method(spaces.KWIN, spaces.VD_PATH, spaces.VD_IFACE, "setDesktopName", "ss", ["id-work", name])
        self.assertEqual(calls[-1], ["/usr/bin/qdbus6", spaces.KWIN, spaces.VD_PATH, spaces.VD_IFACE + ".setDesktopName", "id-work", name])
        self.assertIn("--auto-start=no", calls[0])

    def test_busctl_fallback_preserves_signature_and_single_string_argument(self):
        calls = []
        bus = spaces.SessionBus(env={"DBUS_SESSION_BUS_ADDRESS": "unix:path=/fake"},
                                runner=lambda argv, env: calls.append(argv) or "", busctl="/bin/busctl", qdbus="")
        bus.method(spaces.KWIN, spaces.VD_PATH, spaces.VD_IFACE, "createDesktop", "us", [2, "Un nome completo"])
        self.assertEqual(calls[0][-3:], ["us", "2", "Un nome completo"])
        bus.set_current("id-work")
        self.assertEqual(calls[-1][-4:], [spaces.VD_IFACE, "current", "s", "id-work"])

    def test_only_explicit_krunner_activation_uses_auto_start(self):
        calls = []
        bus = spaces.SessionBus(env={"DBUS_SESSION_BUS_ADDRESS": "unix:path=/fake"},
                                runner=lambda argv, env: calls.append(argv) or "", busctl="/bin/busctl", qdbus="/bin/qdbus6")
        bus.method(spaces.RUNNER, "/App", "org.kde.krunner.App", "query", "s", ["hello"], activate=True)
        self.assertEqual(calls[0][0], "/bin/busctl")
        self.assertIn("--auto-start=yes", calls[0])

    def test_session_is_never_autolaunched(self):
        for env in ({}, {"XDG_RUNTIME_DIR": "relative"}, {"DBUS_SESSION_BUS_ADDRESS": "autolaunch:"}):
            with self.subTest(env=env), self.assertRaises(spaces.SpacesError) as caught:
                spaces.session_environment(env)
            self.assertEqual(caught.exception.code, "session_unavailable")

    def test_qtchooser_failure_is_not_treated_as_a_working_qdbus(self):
        def find(name):
            return "/bin/qtchooser" if name == "qdbus" else None
        with mock.patch.object(spaces.shutil, "which", side_effect=find), \
             mock.patch.object(spaces.os, "access", side_effect=lambda path, _: path == "/bin/qtchooser"):
            self.assertIsNone(spaces.find_qdbus({}, runner=mock.Mock(side_effect=spaces.SpacesError("dbus_error", "invalid Qt"))))

    def test_qdbus6_is_selected_when_its_help_confirms_compatibility(self):
        with mock.patch.object(spaces.shutil, "which", side_effect=lambda name: "/bin/qdbus6" if name == "qdbus6" else None), \
             mock.patch.object(spaces.os, "access", return_value=True):
            self.assertEqual(spaces.find_qdbus({}, lambda argv, env: "Usage: qdbus [--literal] [servicename]"), "/bin/qdbus6")

    def test_subprocess_uses_argv_no_shell_and_timeout(self):
        completed = subprocess.CompletedProcess([], 0, "ok\n", "")
        with mock.patch.object(spaces.subprocess, "run", return_value=completed) as execute:
            self.assertEqual(spaces.run(["busctl", "a; b"], {}), "ok")
        self.assertEqual(execute.call_args.args[0], ["busctl", "a; b"])
        self.assertFalse(execute.call_args.kwargs["shell"])
        self.assertEqual(execute.call_args.kwargs["timeout"], 4)

    def test_subprocess_failures_do_not_expose_unrestricted_stderr(self):
        cases = [subprocess.TimeoutExpired(["busctl"], 4), OSError("private detail")]
        for error in cases:
            with mock.patch.object(spaces.subprocess, "run", side_effect=error), self.assertRaises(spaces.SpacesError):
                spaces.run(["busctl"], {})
        with mock.patch.object(spaces.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "secret-address")), \
             self.assertRaises(spaces.SpacesError) as caught:
            spaces.run(["busctl"], {})
        self.assertNotIn("secret-address", str(caught.exception))


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.bus = FakeBus()
        self.manager = spaces.Workspaces(self.bus, sleeper=lambda _: None)

    def test_default_overview_uses_registered_action_not_effect_loading(self):
        result = self.manager.overview()
        self.assertTrue(result["requested"])
        self.assertFalse(result["renderVerified"])
        self.assertEqual(self.bus.mutations[-1], (spaces.ACCEL, spaces.ACCEL_PATH, spaces.ACCEL_IFACE,
                                               "invokeShortcut", "s", ["Overview"], False))

    def test_grid_is_only_available_if_action_exists_and_effect_is_loaded(self):
        self.bus.shortcuts.remove("Grid View")
        with self.assertRaises(spaces.SpacesError):
            self.manager.overview(grid=True)
        self.assertEqual(self.bus.mutations, [])
        self.bus.shortcuts.append("Grid View")
        self.bus.loaded = False
        with self.assertRaises(spaces.SpacesError):
            self.manager.overview()
        self.assertEqual(self.bus.mutations, [])

    def test_supported_grid_invokes_plasma6_action(self):
        self.manager.overview(grid=True)
        self.assertEqual(self.bus.mutations[-1][5], ["Grid View"])

    def test_readonly_status_never_mutates_session(self):
        self.manager.require_kwin()
        snapshot = self.manager.snapshot()
        self.assertTrue(snapshot[0]["current"])
        self.assertTrue(self.manager.capabilities()["overview"]["available"])
        self.assertEqual(self.bus.mutations, [])

    def test_missing_kwin_is_reported(self):
        self.bus.services.remove(spaces.KWIN)
        with self.assertRaises(spaces.SpacesError) as caught:
            self.manager.require_kwin()
        self.assertEqual(caught.exception.code, "kwin_unavailable")

    def test_switch_uses_id_not_assumed_native_index(self):
        result = self.manager.switch("2")
        self.assertTrue(result["changed"])
        self.assertEqual(result["desktop"]["id"], "id-personal")
        self.assertEqual(self.bus.mutations, [("set-current", "id-personal")])
        self.assertFalse(self.manager.switch("id-personal")["changed"])
        self.assertEqual(len(self.bus.mutations), 1)

    def test_invalid_selector_never_changes_session(self):
        for selector in ("0", "3", "-1", "1;anything", "9" * 5000, "١"):
            with self.subTest(selector=selector), self.assertRaises(spaces.SpacesError):
                self.manager.switch(selector)
        self.assertEqual(self.bus.mutations, [])

    def test_create_name_is_one_argument_and_position_is_converted_once(self):
        name = 'Creatività; $(echo nope) "A"'
        result = self.manager.create(name, position=2)
        self.assertEqual(result["desktop"]["index"], 2)
        self.assertEqual(result["desktop"]["name"], name)
        self.assertEqual(self.bus.mutations[-1][4:6], ("us", [1, name]))
        self.assertEqual(self.bus.current, "id-work")

    def test_create_default_appends_without_switching_current(self):
        result = self.manager.create("Nuovo")
        self.assertEqual(result["desktop"]["index"], 3)
        self.assertFalse(result["desktop"]["current"])

    def test_create_limit_and_invalid_positions_do_not_write(self):
        for position in (-1, 0, 4, True):
            with self.subTest(position=position), self.assertRaises(spaces.SpacesError):
                self.manager.create("New", position)
        self.bus.desktops = [[index, f"id-{index}", f"Name {index}"] for index in range(spaces.MAX_CREATE_DESKTOPS)]
        self.bus.current = "id-0"
        with self.assertRaises(spaces.SpacesError) as caught:
            self.manager.create("Too many")
        self.assertEqual(caught.exception.code, "limit_reached")
        self.assertEqual(self.bus.mutations, [])

    def test_rename_verifies_result_and_same_name_is_noop(self):
        self.assertTrue(self.manager.rename("id-work", "Studio")["changed"])
        self.assertFalse(self.manager.rename("1", "Studio")["changed"])
        self.assertEqual(len(self.bus.mutations), 1)
        self.assertEqual(self.bus.mutations[0][3:6], ("setDesktopName", "ss", ["id-work", "Studio"]))

    def test_invalid_names_are_rejected_before_any_write(self):
        for name in ("", "  ", "x" * 81, "a\x00b", "a\nb", "\nName"):
            with self.subTest(name=name), self.assertRaises(spaces.SpacesError):
                self.manager.rename("1", name)
        self.assertEqual(self.bus.mutations, [])

    def test_unconfirmed_mutation_is_not_retried(self):
        self.bus.discard_writes = True
        with self.assertRaises(spaces.SpacesError) as caught:
            self.manager.create("New")
        self.assertEqual(caught.exception.code, "not_confirmed")
        self.assertEqual(len(self.bus.mutations), 1)

    def test_missing_current_desktop_is_not_fabricated(self):
        self.bus.current = "id-missing"
        with self.assertRaises(spaces.SpacesError) as caught:
            self.manager.snapshot()
        self.assertEqual(caught.exception.code, "state_changed")

    def test_spotlight_can_activate_registered_krunner_but_does_not_execute_query(self):
        self.bus.services.remove(spaces.RUNNER)
        self.bus.activatable.append(spaces.RUNNER)
        query = "firefox; echo nothing"
        self.manager.spotlight(query)
        self.assertEqual(self.bus.mutations[-1], (spaces.RUNNER, "/App", "org.kde.krunner.App", "query", "s", [query], True))

    def test_cli_status_json_and_default_command(self):
        with mock.patch.object(spaces, "SessionBus", return_value=self.bus), \
             mock.patch.object(spaces.os, "geteuid", return_value=1000), \
             mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(spaces.main(["status", "--json"]), 0)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["schemaVersion"], 1)
            self.assertTrue(payload["available"])
            output.seek(0)
            output.truncate()
            self.assertEqual(spaces.main(["--json"]), 0)
            self.assertEqual(json.loads(output.getvalue())["command"], "overview")

    def test_cli_root_actions_are_rejected_before_contacting_dbus(self):
        with mock.patch.object(spaces, "SessionBus") as connect, \
             mock.patch.object(spaces.os, "geteuid", return_value=0), \
             mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(spaces.main(["create", "Name", "--json"]), 1)
        connect.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())["error"]["code"], "root_not_allowed")

    def test_cli_missing_session_json_is_honest(self):
        with mock.patch.object(spaces, "SessionBus", side_effect=spaces.SpacesError("session_unavailable", "No session")), \
             mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(spaces.main(["status", "--json"]), 1)
        payload = json.loads(output.getvalue())
        self.assertFalse(payload["ok"])
        self.assertFalse(payload["available"])
        self.assertNotIn("desktops", payload)


if __name__ == "__main__":
    unittest.main()
