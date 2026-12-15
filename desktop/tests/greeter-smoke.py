#!/usr/bin/env python3
"""Render the production Aether theme in SDDM's real, non-authenticating test mode.

This never starts an SDDM daemon, authenticates to the host or invokes host power
operations. Screenshot instrumentation exists only in a disposable theme copy.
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
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--sdk', type=Path, default=project / '.build/sdk')
p.add_argument('--output', type=Path, default=project / '.build/desktop-greeter-rc4')
a = p.parse_args()
sdk = a.sdk.resolve(); lib = sdk / 'usr/lib/x86_64-linux-gnu'
out = a.output.resolve(); out.mkdir(parents=True, exist_ok=True)
test = Path(tempfile.mkdtemp(prefix='aether-sddm-test-'))
env = dict(os.environ, QT_PLUGIN_PATH=str(lib / 'qt6/plugins'), QML_IMPORT_PATH=str(lib / 'qt6/qml'),
           QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software', QT_QUICK_CONTROLS_STYLE='Basic',
           XDG_DATA_DIRS=f'{sdk}/usr/share:/usr/share', XDG_CONFIG_HOME=str(test / 'config'),
           XDG_CACHE_HOME=str(test / 'cache'), XDG_RUNTIME_DIR=str(test / 'runtime'))
for folder in ('config','cache','runtime'):
    (test / folder).mkdir(mode=0o700)
shutil.copytree(project / 'desktop/share/sddm/themes/aether', test / 'theme')
source = (test / 'theme/Main.qml').read_text()
source = source.rstrip()[:-1] + '''
    Component.onCompleted: Qt.callLater(function() {
        screen.Window.window.width = 1280;
        screen.Window.window.height = 800;
    })
    Timer { interval: 1200; running: true; repeat: false; onTriggered: {
        console.info("AETHER_SDDM_READY", username.count, sessions.count, keyboard.layouts.length);
        screen.grabToImage(function(image) { console.info("AETHER_SDDM_CAPTURE", image.saveToFile(''' + json.dumps(str(out / 'greeter.png')) + ''')); });
    }}
}\n'''
source = source.replace('/usr/share/wallpapers/Aether', str(project / 'desktop/share/wallpapers/Aether')).replace('/usr/share/icons/hicolor/scalable/apps/aether.svg', str(project / 'desktop/share/icons/hicolor/scalable/apps/aether.svg'))
(test / 'theme/Main.qml').write_text(source)
(test / 'theme/theme.conf').write_text('[General]\nbackground=' + str(project / 'desktop/share/wallpapers/Aether/contents/images/3840x2160.svg') + '\nlogo=' + str(project / 'desktop/share/icons/hicolor/scalable/apps/aether.svg') + '\n')
process = None
try:
    with (out / 'greeter.log').open('w') as stream:
        command = [str(lib / 'ld-linux-x86-64.so.2'), '--library-path', str(lib), str(sdk / 'usr/bin/sddm-greeter-qt6'), '--test-mode', '--theme', str(test / 'theme')]
        process = subprocess.Popen(command, env=env, stdout=stream, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            text = (out / 'greeter.log').read_text()
            if 'AETHER_SDDM_CAPTURE true' in text:
                break
            if process.poll() is not None:
                raise RuntimeError(text[-5000:])
            time.sleep(.15)
        else:
            raise RuntimeError((out / 'greeter.log').read_text()[-5000:])
    result = {'greeter': 'PASS', 'runtime': 'Real SDDM 0.21 test mode, Qt 6.8.2, software renderer',
              'scope': 'Theme, real SDDM user/session/keyboard models and render; no host authentication or power action'}
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
finally:
    if process and process.poll() is None:
        process.terminate()
        try: process.wait(timeout=2)
        except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=2)
    shutil.rmtree(test)
