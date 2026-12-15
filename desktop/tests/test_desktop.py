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

    def test_software_renderer_clamps_effects_without_changing_user_intent(self):
        for name in ('llvmpipe (LLVM 19, 256 bits)', 'softpipe', 'Software Rasterizer'):
            renderer = appearance.classify_renderer('Compositing Type: OpenGL\nOpenGL renderer string: ' + name)
            prefs = {'scheme': 'dark', 'effects': 'full'}
            state = appearance.effective_settings(prefs, 'performance', renderer)
            self.assertTrue(state['rendererFallback'])
            self.assertFalse(state['blurEnabled'])
            self.assertEqual(state['desktopTheme'], 'aether-solid')
            self.assertEqual(state['effects'], 'full')
            self.assertEqual(prefs, {'scheme': 'dark', 'effects': 'full'})
        for report in ('Compositing Type: QPainter', 'Compositing is not active'):
            self.assertTrue(appearance.classify_renderer(report)['software'])
        self.assertFalse(appearance.classify_renderer('OpenGL renderer string: Mesa Intel(R) Graphics')['software'])
        self.assertIsNone(appearance.classify_renderer('service unavailable'))

    def test_renderer_status_cache_does_not_apply_to_a_different_session(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / 'renderer.json'
            path.write_text(json.dumps({'session': 'old', 'software': True, 'name': 'llvmpipe'}))
            with mock.patch.object(appearance, 'renderer_cache_path', return_value=path), \
                 mock.patch.object(appearance, 'renderer_session', return_value='new'):
                self.assertEqual(appearance.read_renderer_cache()['name'], 'unknown')
            with mock.patch.object(appearance, 'renderer_cache_path', return_value=path), \
                 mock.patch.object(appearance, 'renderer_session', return_value='old'):
                self.assertTrue(appearance.read_renderer_cache()['software'])

    def test_unknown_renderer_uses_opaque_material_until_detected(self):
        state = appearance.effective_settings({'effects': 'full'}, 'performance',
                                              {'software': False, 'name': 'unknown'})
        self.assertFalse(state['blurEnabled'])
        self.assertEqual(state['desktopTheme'], 'aether-solid')
        self.assertEqual(state['materialReason'], 'renderer-unconfirmed')
        self.assertTrue(appearance.effective_settings({'effects': 'full'}, 'performance',
                         {'software': False, 'name': 'Intel GPU'})['blurEnabled'])

    def test_live_blur_is_unloaded_even_after_successful_reconfigure(self):
        calls = []
        states = iter(('true', '', 'false'))
        def fake_run(args, **kwargs):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, next(states), '')
        with mock.patch.object(appearance, 'execute', side_effect=fake_run):
            self.assertTrue(appearance.reconcile_blur('/usr/lib/qt6/bin/qdbus', False))
        self.assertEqual([x[-2].rsplit('.', 1)[-1] for x in calls],
                         ['isEffectLoaded', 'unloadEffect', 'isEffectLoaded'])

    def test_confirmed_hardware_can_load_blur_again(self):
        calls = []
        states = iter(('false', 'true', 'true'))
        def fake_run(args, **kwargs):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, next(states), '')
        with mock.patch.object(appearance, 'execute', side_effect=fake_run):
            self.assertTrue(appearance.reconcile_blur('/usr/lib/qt6/bin/qdbus', True))
        self.assertIn('org.kde.kwin.Effects.loadEffect', calls[1])

    def test_unavailable_effect_service_is_not_false_success(self):
        with mock.patch.object(appearance, 'execute', return_value=None):
            self.assertFalse(appearance.reconcile_blur('/usr/lib/qt6/bin/qdbus', False))

    def test_fresh_desktop_starts_with_safe_material(self):
        self.assertIn('blurEnabled=false', (BASE / 'skel/.config/kwinrc').read_text())
        self.assertIn('name=aether-solid', (BASE / 'skel/.config/plasmarc').read_text())

    def test_software_blur_removed_before_theme_operations(self):
        order = []
        with mock.patch.object(appearance, 'dbus_tool', return_value='/usr/bin/qdbus6'), \
             mock.patch.object(appearance, 'read_profile', return_value='efficiency'), \
             mock.patch.object(appearance, 'detect_renderer', return_value={'name':'llvmpipe','software':True}), \
             mock.patch.object(appearance, 'reconcile_blur', side_effect=lambda *a: order.append('blur') or True), \
             mock.patch.object(appearance, 'config', side_effect=lambda *a: order.append('config')), \
             mock.patch.object(appearance, 'execute', return_value=subprocess.CompletedProcess([],0,'','')), \
             mock.patch.object(appearance, 'read_desktop_setting', return_value=''):
            state = appearance.apply({'scheme':'light','effects':'auto'})
        self.assertEqual(order[0], 'blur')
        self.assertEqual(order[-1], 'blur')
        self.assertEqual(order.count('blur'), 2)
        self.assertTrue(state['blurEffectVerified'])

    def test_startup_has_bounded_budget_and_ordering(self):
        unit = (BASE / 'systemd/aether-appearance.service').read_text()
        migration = (BASE / 'systemd/aether-desktop-migration.service').read_text()
        self.assertIn('TimeoutStartSec=150', unit)
        self.assertIn('After=plasma-plasmashell.service aether-appearance.service', migration)
        self.assertIn('TimeoutStartSec=300', migration)

    def test_explicit_reduced_motion_survives_performance_profile(self):
        state = appearance.effective_settings({'effects': 'off', 'scheme': 'light'}, 'performance')
        self.assertEqual(state['animationDurationFactor'], 0)
        self.assertFalse(state['blurEnabled'])

    def test_corrupted_preferences_do_not_become_commands(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / 'appearance.json'
            path.write_text('{"scheme":"dark;touch /tmp/oops","effects":"arbitrary"}')
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'light', 'effects': 'auto', 'accent': 'scheme', 'wallpaper': '', 'layout': 'mac', 'dockMagnification': True, 'stageEnabled': False})
            path.write_text('[1,2,3]')
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'light', 'effects': 'auto', 'accent': 'scheme', 'wallpaper': '', 'layout': 'mac', 'dockMagnification': True, 'stageEnabled': False})
            path.write_text('broken')
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'light', 'effects': 'auto', 'accent': 'scheme', 'wallpaper': '', 'layout': 'mac', 'dockMagnification': True, 'stageEnabled': False})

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
        self.assertIn(['plasma-apply-colorscheme', 'AetherOLED'], invocations)
        self.assertFalse(state['blurEnabled'])
        self.assertTrue(any('blurEnabled' in command and command[-1] == 'false' for command in invocations))

    def test_opaque_fallback_is_applied_only_to_aether_themes(self):
        for original, expected in (("aether-glass", True), ("MyTheme", False)):
            calls = []
            with mock.patch.object(appearance, 'execute', side_effect=lambda argv, **kwargs: calls.append(argv)), \
                 mock.patch.object(appearance, 'read_profile', return_value='ultra'), \
                 mock.patch.object(appearance, 'dbus_tool', return_value=None), \
                 mock.patch.object(appearance, 'read_desktop_setting', return_value=original):
                state = appearance.apply({'scheme': 'dark', 'effects': 'full'})
            self.assertEqual(state['desktopTheme'], 'aether-solid')
            self.assertEqual(['plasma-apply-desktoptheme', 'aether-solid'] in calls, expected)

    def test_aether_decoration_tracks_palette_and_custom_decoration_is_preserved(self):
        for library, theme, expected in (("org.kde.kwin.aurorae", "__aurorae__svg__AetherDark", True),
                                         ("org.kde.kwin.aurorae", "__aurorae__svg__Personal", False),
                                         ("org.kde.breeze", "Breeze", False)):
            calls = []
            with mock.patch.object(appearance, 'execute', side_effect=lambda argv, **kwargs: calls.append(argv)), \
                 mock.patch.object(appearance, 'read_profile', return_value='efficiency'), \
                 mock.patch.object(appearance, 'dbus_tool', return_value=None), \
                 mock.patch.object(appearance, 'read_desktop_setting', side_effect=[library, theme, 'aether-glass', 'Aether.profile']):
                appearance.apply({'scheme': 'light', 'effects': 'auto'}, change_scheme=True)
            self.assertEqual(any('__aurorae__svg__AetherLight' in call for call in calls), expected)

    def test_dock_motion_is_independent_of_breeze_and_honors_reduction(self):
        state = appearance.effective_settings({'effects': 'auto', 'dockMagnification': True}, 'efficiency', {'software': True})
        self.assertEqual(state['animationDurationFactor'], 0)
        self.assertEqual(state['interactionDuration'], 90)
        self.assertTrue(state['dockMagnification'])
        for effects, profile in [('off', 'performance'), ('full', 'ultra')]:
            self.assertEqual(appearance.effective_settings({'effects': effects}, profile)['interactionDuration'], 0)

    def test_invalid_layout_and_boolean_preferences_are_not_interpreted(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / 'appearance.json'
            path.write_text('{"layout":"windows;touch /tmp/no", "dockMagnification":"false", "stageEnabled":"true"}')
            prefs = appearance.read_preferences(path)
            self.assertEqual(prefs['layout'], 'mac')
            self.assertTrue(prefs['dockMagnification'])
            self.assertFalse(prefs['stageEnabled'])

    def test_layout_timeout_terminates_its_child_process_group(self):
        import os
        import sys
        with tempfile.TemporaryDirectory() as temporary:
            child_pid = pathlib.Path(temporary) / 'child.pid'
            program = ('import subprocess,sys,time; '
                       'p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"]); '
                       'open(sys.argv[1],"w").write(str(p.pid)); time.sleep(60)')
            with self.assertRaisesRegex(RuntimeError, 'tempo disponibile'):
                appearance.execute_migration([sys.executable, '-c', program, str(child_pid)], timeout=.5)
            pid = int(child_pid.read_text())
            proc = pathlib.Path('/proc') / str(pid) / 'stat'
            if proc.exists():
                # An orphan may briefly be a zombie until PID 1 reaps it; it
                # must never continue running after the parent reports error.
                self.assertEqual(proc.read_text().split()[2], 'Z')

    def test_preferences_are_saved_atomically(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / 'aether' / 'appearance.json'
            with mock.patch.object(appearance, 'preferences_path', return_value=path):
                appearance.save_preferences({'scheme': 'light', 'effects': 'reduced'})
            self.assertEqual(appearance.read_preferences(path), {'scheme': 'light', 'effects': 'reduced', 'accent': 'scheme', 'wallpaper': '', 'layout': 'mac', 'dockMagnification': True, 'stageEnabled': False})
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

    def test_icon_overlay_keeps_breeze_symbolic_palette_support(self):
        theme = configparser.ConfigParser(interpolation=None)
        theme.read(BASE / 'share/icons/Aether/index.theme')
        self.assertTrue(theme.getboolean('Icon Theme', 'FollowsColorScheme'),
                        'fallback tray icons must follow the selected light/dark palette')
        self.assertIn('breeze', theme['Icon Theme']['Inherits'].split(','))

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
            self.assertEqual(kde['General']['ColorScheme'], 'AetherLight')
            self.assertEqual(kde['Icons']['Theme'], 'Aether')


if __name__ == '__main__':
    unittest.main(verbosity=2)
