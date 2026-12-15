#!/usr/bin/env python3
"""Exercise the shipped RC4 shell with real Plasma/Kicker models.

Uses an extracted Debian 13 SDK, a local-only D-Bus fixture and disposable XDG
configuration. Only temporary copies receive screenshot instrumentation. This
checks real installed-application discovery, filtering and harmless launching,
light/dark rendering and native control availability; it is not hardware QA.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time

project = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--sdk', type=Path, default=project / '.build/sdk')
parser.add_argument('--output', type=Path, default=project / '.build/desktop-runtime-rc4')
args = parser.parse_args()
sdk = args.sdk.resolve()
lib = sdk / 'usr/lib/x86_64-linux-gnu'
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
test = Path(tempfile.mkdtemp(prefix='aether-rc4-desktop-'))
env = dict(os.environ, QT_PLUGIN_PATH=str(lib / 'qt6/plugins'),
           QML_IMPORT_PATH=str(lib / 'qt6/qml'), QT_QPA_PLATFORM='offscreen',
           QT_QUICK_BACKEND='software', QT_QPA_PLATFORMTHEME='kde',
           XDG_DATA_DIRS=f'{project}/desktop/share:{sdk}/usr/share:/usr/share',
           XDG_CONFIG_DIRS=str(sdk / 'etc/xdg'), XDG_MENU_PREFIX='plasma-',
           XDG_CURRENT_DESKTOP='KDE', KDE_SESSION_VERSION='6')
for key, name in [('XDG_CONFIG_HOME', 'config'), ('XDG_CACHE_HOME', 'cache'),
                  ('XDG_DATA_HOME', 'data'), ('XDG_RUNTIME_DIR', 'runtime')]:
    (test / name).mkdir(mode=0o700)
    env[key] = str(test / name)
(test / 'config/plasmarc').write_text('[Theme]\nname=aether-glass\n')
(test / 'data/applications').mkdir()
entries = [('Control', 'Impostazioni', 'aether-control'), ('Power', 'Energia', 'aether-power'),
           ('Appearance', 'Aspetto', 'aether-appearance'), ('Update', 'Aggiornamenti', 'aether-update'),
           ('Recovery', 'Ripristino', 'aether-recovery'), ('Gaming', 'Gaming', 'aether-gaming'),
           ('Files', 'File', 'aether-files'), ('Welcome', 'Benvenuto', 'aether')]
for ident, title, icon in entries:
    (test / 'data/applications' / f'org.aetheros.{ident}.desktop').write_text(
        '[Desktop Entry]\nType=Application\nName=Aether ' + title + '\nComment=Harmless QA fixture\n'
        'Categories=Utility;\nExec=/usr/bin/touch ' + str(test / 'launcher-called') + '\nIcon=' + icon + '\n')
(test / 'data/applications/org.aetheros.LaunchpadProbe.desktop').write_text(
    '[Desktop Entry]\nType=Application\nName=Aether Launchpad Probe\nCategories=Utility;\n'
    'Exec=/usr/bin/touch ' + str(test / 'search-launch-called') + '\nIcon=aether\n')
conf = test / 'dbus.conf'
conf.write_text('<busconfig><type>session</type><listen>tcp:host=127.0.0.1,bind=127.0.0.1,port=0</listen>'
                '<auth>ANONYMOUS</auth><allow_anonymous/><policy context="default">'
                '<allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
children, streams = [], []

def cmd(path, *arguments):
    return [str(lib / 'ld-linux-x86-64.so.2'), '--library-path', str(lib), str(sdk / path), *map(str, arguments)]

def launch(command, logfile):
    stream = (out / logfile).open('w')
    streams.append(stream)
    process = subprocess.Popen(command, env=env, stdout=stream, stderr=subprocess.STDOUT)
    children.append(process)
    return process

def wait_for(process, logfile, marker, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        text = (out / logfile).read_text()
        if marker in text:
            time.sleep(.15)
            return text
        if process.poll() is not None:
            raise RuntimeError(f'{logfile}: process ended: {text[-4000:]}')
        time.sleep(.1)
    raise RuntimeError(f'{logfile}: missing {marker}: {(out / logfile).read_text()[-4000:]}')

def stop(process):
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)

def instrument(plugin, palette, content, width, height):
    probe = test / f'{plugin}-{palette}.probe'
    shutil.copytree(project / 'desktop/share/plasma/plasmoids' / plugin, probe)
    metadata = json.loads((probe / 'metadata.json').read_text())
    metadata['KPlugin']['Id'] = probe.name
    (probe / 'metadata.json').write_text(json.dumps(metadata))
    main = probe / 'contents/ui/main.qml'
    src = main.read_text().replace('import QtQuick\n', 'import QtQuick\nimport QtQuick.Window\n', 1)
    src = src.replace('preferredRepresentation: compactRepresentation', 'preferredRepresentation: fullRepresentation')
    src = src.replace('active: root.expanded', 'active: true')
    src = src.rstrip()[:-1] + f'''
    Component.onCompleted: Qt.callLater(function() {{
        root.expanded = true;
        if (root.Window.window) {{ root.Window.window.width = {width}; root.Window.window.height = {height}; }}
    }})
}}\n'''
    main.write_text(src)
    popup = probe / 'contents/ui' / ('Launchpad.qml' if 'launchpad' in plugin else 'QuickCenter.qml')
    src = popup.read_text()
    popup.write_text(src.rstrip()[:-1] + content + '\n}\n')
    return probe

try:
    buslog = (out / 'dbus.log').open('w'); streams.append(buslog)
    bus = subprocess.Popen(cmd('usr/bin/dbus-daemon', '--config-file=' + str(conf), '--nofork', '--print-address=1'),
                           env=env, stdout=subprocess.PIPE, stderr=buslog, text=True)
    children.append(bus)
    env['DBUS_SESSION_BUS_ADDRESS'] = bus.stdout.readline().strip()
    if not env['DBUS_SESSION_BUS_ADDRESS'].startswith('tcp:'):
        raise RuntimeError('Isolated D-Bus unavailable')
    subprocess.run(cmd('usr/bin/kbuildsycoca6', '--noincremental'), env=env, capture_output=True, timeout=15, check=True)
    results = []
    for palette in ('light', 'dark'):
        colors = (project / f'desktop/share/color-schemes/Aether{palette.title()}.colors').read_text()
        (test / 'config/kdeglobals').write_text(colors + '\n[Icons]\nTheme=Aether\n')
        imagefile = json.dumps(str(out / f'quickcenter-{palette}.png'))
        quick = instrument('org.aetheros.quickcenter', palette, '''
    Rectangle { anchors.fill: parent; color: Kirigami.Theme.backgroundColor; z: -100 }
    Timer { interval: 1200; running: true; repeat: false; onTriggered: {
        console.info("RC4_QUICKCENTER_APPS", applications.count);
        console.info("RC4_NATIVE_LOADERS", connectivity.status, brightness.status, audio.status);
        console.info("RC4_QUICKCENTER_LAUNCH", applications.trigger(0, "", null));
        center.grabToImage(function(image) { console.info("RC4_QUICKCENTER_CAPTURE", image.saveToFile(''' + imagefile + ''')); });
    }}
''', 480, 720)
        logfile = f'quickcenter-{palette}.log'
        process = launch(cmd('usr/bin/plasmawindowed', quick), logfile)
        log = wait_for(process, logfile, 'RC4_QUICKCENTER_CAPTURE true')
        stop(process)
        for expected in ('RC4_QUICKCENTER_APPS 6', 'RC4_NATIVE_LOADERS 1 1 1', 'RC4_QUICKCENTER_LAUNCH true'):
            if expected not in log:
                raise RuntimeError(f'{logfile}: {expected}: {log[-5000:]}')
        if not (test / 'launcher-called').exists():
            raise RuntimeError('Native launcher did not execute fixture')
        imagefile = json.dumps(str(out / f'launchpad-{palette}.png'))
        searchfile = json.dumps(str(out / f'launchpad-search-{palette}.png'))
        launchpad = instrument('org.aetheros.launchpad', palette, '''
    Rectangle { anchors.fill: parent; color: Kirigami.Theme.backgroundColor; z: -100 }
    property int probeStage: 0
    Timer { interval: 600; running: true; repeat: true; onTriggered: {
        if (launchpad.probeStage === 0) {
            console.info("RC4_CATALOGUE", catalogue.count, filtered.count);
            if (filtered.count < 9) return;
            launchpad.section = 1;
            launchpad.probeStage = 1;
        } else if (launchpad.probeStage === 1) {
            console.info("RC4_AETHER_APPS", filtered.count);
            launchpad.grabToImage(function(image) { console.info("RC4_LAUNCHPAD_CAPTURE", image.saveToFile(''' + imagefile + '''));
                launchpad.section = 0;
                search.text = "launchpad probe";
                launchpad.probeStage = 2;
            });
            launchpad.probeStage = -1;
        } else if (launchpad.probeStage === 2) {
            console.info("RC4_SEARCH_RESULTS", filtered.count);
            if (filtered.count !== 1) { stop(); return; }
            launchpad.grabToImage(function(image) { console.info("RC4_SEARCH_CAPTURE", image.saveToFile(''' + searchfile + ''')); });
            launchpad.launch(0);
            console.info("RC4_SEARCH_LAUNCH_REQUESTED");
            stop();
        }
    }}
''', 760, 700)
        logfile = f'launchpad-{palette}.log'
        process = launch(cmd('usr/bin/plasmawindowed', launchpad), logfile)
        log = wait_for(process, logfile, 'RC4_SEARCH_LAUNCH_REQUESTED')
        time.sleep(.4)
        stop(process)
        for expected in ('RC4_AETHER_APPS 8', 'RC4_LAUNCHPAD_CAPTURE true', 'RC4_SEARCH_RESULTS 1', 'RC4_SEARCH_CAPTURE true'):
            if expected not in (out / logfile).read_text():
                raise RuntimeError(f'{logfile}: {expected}: {(out / logfile).read_text()[-5000:]}')
        if not (test / 'search-launch-called').exists():
            raise RuntimeError('Filtered installed-application launch did not execute fixture')
        results.append({'palette': palette, 'quickCenter': 'PASS', 'nativeControlPluginsLoaded': 3,
                        'aetherApplications': 8, 'installedCatalogue': 'PASS', 'filteredSearch': 'PASS',
                        'filteredLaunchExecuted': True})
        (test / 'search-launch-called').unlink()
    summary = {'results': results, 'runtime': 'Debian 13, Plasma 6.3.6, Qt 6.8.2, offscreen software renderer',
               'limits': 'Local desktop fixtures, no physical hardware or full compositor qualification'}
    (out / 'result.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
finally:
    for process in reversed(children):
        stop(process)
    for stream in streams:
        stream.close()
    shutil.rmtree(test)
