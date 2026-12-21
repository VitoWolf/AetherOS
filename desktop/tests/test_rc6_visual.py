#!/usr/bin/env python3
"""Static guardrails for RC6 visual components; runtime screenshot QA remains mandatory."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLASMOIDS = ROOT / "share/plasma/plasmoids"

class RC6VisualTests(unittest.TestCase):
    def read(self, name):
        return (PLASMOIDS / name / "contents/ui/main.qml").read_text()

    def test_dock_has_distinct_layout_and_real_magnification(self):
        dock = self.read("org.aetheros.dock")
        self.assertIn('Plasmoid.configuration.layout === "windows"', dock)
        self.assertIn("radius: root.windowsLayout ? 8 : 29", dock)
        self.assertIn("task.influence * 22", dock)
        self.assertIn("Behavior on width", dock)
        self.assertIn("root.activate(task.index, task.model", dock)
        self.assertIn("Flickable.HorizontalFlick", dock)

    def test_stock_pins_have_shipped_aether_icon_fallbacks(self):
        dock = self.read("org.aetheros.dock")
        self.assertIn("source: root.iconForTask(task.model)", dock)
        self.assertIn("if (!data.IsLauncher) return data.decoration", dock)
        for launcher, icon in (
            ("org.aetheros.files.desktop", "aether-files"),
            ("org.aetheros.terminal.desktop", "aether-terminal"),
            ("org.kde.gwenview.desktop", "aether-gallery"),
            ("org.kde.discover.desktop", "aether-store"),
            ("org.aetheros.control.desktop", "aether-control")
        ):
            self.assertIn('url.includes("' + launcher + '")) return "' + icon + '"', dock)
            self.assertTrue((ROOT / "share/icons/hicolor/scalable/apps" / (icon + ".svg")).is_file())

    def test_active_app_top_bar_unboxed(self):
        active = self.read("org.aetheros.activeapp")
        self.assertIn("id: activeLabel", active)
        self.assertNotIn("Rectangle {", active)
        self.assertIn("font.weight: Font.Bold", active)
        self.assertIn("TaskManager.TasksModel", active)

    def test_control_center_uses_real_native_actions(self):
        center = (PLASMOIDS / "org.aetheros.quickcenter" / "contents/ui/QuickCenter.qml").read_text()
        self.assertIn("stageAction.trigger(", center)
        self.assertIn('openSystemSettings("kcm_kscreen")', center)
        self.assertIn("implicitHeight: 96", center)
        self.assertIn('source: "Connectivity.qml"', center)
        self.assertIn('source: "AudioControl.qml"', center)

if __name__ == "__main__":
    unittest.main()
