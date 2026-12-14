#!/usr/bin/env python3
"""Validate the risks in Aether's desktop integration, without a display server.
SPDX-License-Identifier: GPL-3.0-or-later
"""

import configparser
import importlib.machinery
import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

BASE = pathlib.Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('appearance', str(BASE / 'bin/aether-appearance'))
spec = importlib.util.spec_from_loader(loader.name, loader)
appearance = importlib.util.module_from_spec(spec)
loader.exec_module(appearance)


class EnergyPolicyTests(unittest.TestCase):
    def test_ultra_cannot_be_overridden_by_a_full_effects_preference(self):
        for requested in appearance.EFFECTS:
            state = appearance.effective_settings({'effects': requested, 'scheme': 'dark'}, 'ultra')
            self.assertFalse(state['blurEnabled'])
            self.assertEqual(state['animationDurationFactor'], 0)
            self.assertFalse(state['backgroundContrastEnabled'])

    def test_explicit_reduced_motion_survives_performance_profile(self):
        state = appearance.effective_settings({'effects': 'off', 'scheme': 'light'}, 'performance')
        self.assertEqual(state['animationDurationFactor'], 0)
        self.assertFalse(state['blurEnabled'])

    def test_corrupted_preferences_do_not_become_commands(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / 'appearance.json'
            path.write_text('{"scheme":"dark;touch /tmp/oops","effects":"arbitrary"}')
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'dark', 'effects': 'auto', 'accent': 'wallpaper', 'wallpaper': ''})
            path.write_text('[1,2,3]')
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'dark', 'effects': 'auto', 'accent': 'wallpaper', 'wallpaper': ''})
            path.write_text('broken')
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'dark', 'effects': 'auto', 'accent': 'wallpaper', 'wallpaper': ''})

    def test_theme_change_uses_only_fixed_argv(self):
        invocations = []
        def fake_run(args, **kwargs):
            invocations.append(args)
            self.assertNotIn('shell', kwargs)
            return subprocess.CompletedProcess(args, 0, '', '')
        with mock.patch.object(appearance.subprocess, 'run', side_effect=fake_run), \
             mock.patch.object(appearance, 'dbus_tool', return_value='/usr/bin/qdbus6'), \
             mock.patch.object(appearance, 'read_profile', return_value='ultra'):
            state = appearance.apply({'scheme': 'oled', 'effects': 'full'}, change_scheme=True)
        self.assertEqual(invocations[0], ['plasma-apply-colorscheme', 'AetherOLED'])
        self.assertFalse(state['blurEnabled'])
        self.assertTrue(any('blurEnabled' in command and command[-1] == 'false' for command in invocations))

    def test_preferences_are_saved_atomically(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / 'aether' / 'appearance.json'
            with mock.patch.object(appearance, 'preferences_path', return_value=path):
                appearance.save_preferences({'scheme': 'light', 'effects': 'reduced'})
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'light', 'effects': 'reduced', 'accent': 'wallpaper', 'wallpaper': ''})
            self.assertEqual([p.name for p in path.parent.iterdir()], ['appearance.json'])


class PackagingTests(unittest.TestCase):
    def test_zero_animation_mitigation_is_seeded_and_preserves_profile_blur(self):
        with tempfile.TemporaryDirectory() as temporary:
            subprocess.run(['sh', str(BASE / 'install-desktop.sh'), temporary], check=True,
                           stdout=subprocess.DEVNULL)
            root = pathlib.Path(temporary)
            kde = configparser.ConfigParser(interpolation=None)
            kde.read(root / 'etc/skel/.config/kdeglobals')
            self.assertEqual(kde.getfloat('KDE', 'AnimationDurationFactor'), 0)
            defaults = configparser.ConfigParser(interpolation=None)
            defaults.read(root / 'usr/share/plasma/look-and-feel/org.aetheros.glass.desktop/contents/defaults')
            self.assertEqual(defaults.getfloat('kdeglobals][KDE', 'AnimationDurationFactor'), 0)
        expected_strength = {
            'ultra': {'auto': 0, 'full': 0, 'reduced': 0, 'off': 0},
            'efficiency': {'auto': 3, 'full': 3, 'reduced': 2, 'off': 0},
            'balanced': {'auto': 5, 'full': 5, 'reduced': 2, 'off': 0},
            'performance': {'auto': 5, 'full': 5, 'reduced': 2, 'off': 0},
        }
        for profile, effects in expected_strength.items():
            for requested, strength in effects.items():
                with self.subTest(profile=profile, effects=requested):
                    state = appearance.effective_settings({'effects': requested, 'scheme': 'dark'}, profile)
                    self.assertEqual(state['animationDurationFactor'], 0)
                    self.assertEqual(state['blurStrength'], strength)
                    self.assertEqual(state['blurEnabled'], strength > 0)
                    self.assertFalse(state['backgroundContrastEnabled'])
                    self.assertEqual(state['scheme'], 'dark')
                    self.assertEqual(state['profile'], profile)
                    self.assertEqual(state['effects'], requested)

    def test_svg_artwork_has_unique_ids_and_no_external_payloads(self):
        for path in (BASE / 'share').rglob('*.svg'):
            with self.subTest(path=path):
                document = ET.parse(path)
                ids = [node.attrib['id'] for node in document.iter() if 'id' in node.attrib]
                self.assertEqual(len(ids), len(set(ids)))
                for node in document.iter():
                    self.assertNotIn(node.tag.split('}')[-1], ('script', 'foreignObject', 'animate', 'animateTransform'))
                    for attr, value in node.attrib.items():
                        if attr.split('}')[-1] == 'href':
                            self.assertTrue(value.startswith('#'))

    def test_nine_slice_glass_contains_the_blur_mask(self):
        expected = {'center', 'top', 'bottom', 'left', 'right', 'topleft', 'topright', 'bottomleft', 'bottomright'}
        for path in (BASE / 'share/plasma/desktoptheme').rglob('*.svg'):
            ids = {node.attrib.get('id') for node in ET.parse(path).iter()}
            self.assertTrue(expected.issubset(ids), str(path))
            self.assertTrue({'mask-' + name for name in expected}.issubset(ids), str(path))

    def test_plasma_manifests_match_installation_ids(self):
        for root, structure in (('look-and-feel', 'Plasma/LookAndFeel'), ('plasmoids', 'Plasma/Applet'),
                                ('desktoptheme', 'Plasma/Theme')):
            for path in (BASE / 'share/plasma' / root).glob('*/metadata.json'):
                data = json.loads(path.read_text())
                self.assertEqual(data['KPlugin']['Id'], path.parent.name)
                self.assertEqual(data['KPackageStructure'], structure)
                self.assertEqual(data['X-Plasma-API-Minimum-Version'], '6.0')

    def test_the_plasma_widget_does_not_poll_or_spawn_shells(self):
        qml = (BASE / 'share/plasma/plasmoids/org.aetheros.island/contents/ui/main.qml').read_text()
        self.assertIn('Mpris.Mpris2Model', qml)
        for forbidden in ('Timer {', 'DataSource {', 'XMLHttpRequest', 'ProcessRunner', 'loops: Animation.Infinite'):
            self.assertNotIn(forbidden, qml)

    def test_quick_center_is_lazy_and_uses_native_launchers(self):
        folder = BASE / 'share/plasma/plasmoids/org.aetheros.quickcenter/contents/ui'
        main = (folder / 'main.qml').read_text()
        popup = (folder / 'QuickCenter.qml').read_text()
        self.assertIn('active: root.expanded', main)
        self.assertIn('Kicker.FavoritesModel', popup)
        self.assertIn('KCMUtils.KCMLauncher.openSystemSettings', popup)
        for forbidden in ('Timer {', 'DataSource {', 'XMLHttpRequest', 'ProcessRunner', 'loops: Animation.Infinite'):
            self.assertNotIn(forbidden, main + popup)

    def test_installer_does_not_allow_running_host_root(self):
        result = subprocess.run(['sh', str(BASE / 'install-desktop.sh'), '/'], capture_output=True)
        self.assertEqual(result.returncode, 2)

    def test_full_install_into_empty_image(self):
        with tempfile.TemporaryDirectory() as temporary:
            subprocess.run(['sh', str(BASE / 'install-desktop.sh'), temporary], check=True,
                           stdout=subprocess.DEVNULL)
            root = pathlib.Path(temporary)
            self.assertTrue((root / 'usr/bin/aether-appearance').stat().st_mode & 0o111)
            self.assertTrue((root / 'usr/bin/aether-desktop-migrate').stat().st_mode & 0o111)
            self.assertTrue((root / 'usr/lib/systemd/user/aether-appearance.path').is_file())
            self.assertTrue((root / 'usr/lib/systemd/user/aether-desktop-migration.service').is_file())
            self.assertFalse((root / 'etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc').exists())
            kde = configparser.ConfigParser(interpolation=None)
            kde.read(root / 'etc/skel/.config/kdeglobals')
            self.assertEqual(kde['KDE']['LookAndFeelPackage'], 'org.aetheros.glass.desktop')
            self.assertEqual(kde['General']['ColorScheme'], 'AetherDark')
            self.assertEqual(kde['Icons']['Theme'], 'Aether')


if __name__ == '__main__':
    unittest.main(verbosity=2)
