#!/usr/bin/env python3
"""Render actual Aurorae chrome in an isolated Xvfb/KWin session.

No existing desktop, user profile or installed display manager is touched.
This exercises KWin's native decoration path; final Wayland/VM qualification
is a separate full-image test.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import subprocess
import tempfile
import time

project = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--sdk', type=Path, default=project / '.build/sdk')
p.add_argument('--binaries', type=Path, default=project / '.build/desktop-qa')
p.add_argument('--opengl', action='store_true', help='Exercise compositor-backed Aurorae via Mesa (default)')
p.add_argument('--software-qt', action='store_true', help='Exercise the unsupported pure Qt Quick software path; expected visual gate failure')
p.add_argument('--output', type=Path, default=project / '.build/desktop-decoration-rc4')
a = p.parse_args(); a.opengl = not a.software_qt; sdk = a.sdk.resolve(); lib = sdk / 'usr/lib/x86_64-linux-gnu'
out = a.output.resolve(); out.mkdir(parents=True, exist_ok=True)
test = Path(tempfile.mkdtemp(prefix='aether-kwin-rc4-'))
env = dict(os.environ, QT_PLUGIN_PATH=str(lib / 'qt6/plugins'), QML_IMPORT_PATH=str(lib / 'qt6/qml'),
           QT_QPA_PLATFORM='xcb', QT_QUICK_BACKEND='software', QT_QPA_PLATFORMTHEME='kde',
           XDG_DATA_DIRS=f'{project}/desktop/share:{sdk}/usr/share:/usr/share',
           XDG_CONFIG_DIRS=str(sdk / 'etc/xdg'), XDG_CURRENT_DESKTOP='KDE', KDE_SESSION_VERSION='6',
           XDG_SESSION_TYPE='x11', LIBGL_ALWAYS_SOFTWARE='1',
           XKB_CONFIG_ROOT=str(sdk / 'usr/share/X11/xkb'), DISPLAY='127.0.0.1:93',
           XAUTHORITY=str(test / 'Xauthority'))
for key, name in [('XDG_CONFIG_HOME','config'),('XDG_CACHE_HOME','cache'),('XDG_RUNTIME_DIR','runtime'),('XDG_DATA_HOME','data')]:
    (test / name).mkdir(mode=0o700); env[key] = str(test / name)
(test / 'config/kdeglobals').write_text((project / 'desktop/share/color-schemes/AetherLight.colors').read_text() + '\n[KDE]\nAnimationDurationFactor=0\nwidgetStyle=Breeze\n')
(test / 'config/kwinrc').write_text((project / 'desktop/skel/.config/kwinrc').read_text().replace('Enabled=true', 'Enabled=false', 1))
def field(value): return struct.pack('>H', len(value)) + value
(test / 'Xauthority').write_bytes(struct.pack('>H', 65535) + field(b'') + field(b'93') + field(b'MIT-MAGIC-COOKIE-1') + field(os.urandom(16)))
os.chmod(test / 'Xauthority', 0o600)
(test / 'dbus.conf').write_text('<busconfig><type>session</type><listen>tcp:host=127.0.0.1,bind=127.0.0.1,port=0</listen><auth>ANONYMOUS</auth><allow_anonymous/><policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
if a.opengl:
    env.pop('QT_QUICK_BACKEND', None)
    env['LIBGL_DRIVERS_PATH'] = str(lib / 'dri')
    env['QT_OPENGL'] = 'software'
    env['QT_RHI_BACKEND'] = 'opengl'
    (test / 'config/kwinrc').write_text((project / 'desktop/skel/.config/kwinrc').read_text())
streams, children = [], []
def command(path, *args):
    path = Path(path)
    if not path.is_absolute(): path = sdk / path
    return [str(lib / 'ld-linux-x86-64.so.2'), '--library-path', str(lib), str(path), *map(str,args)]
def launch(cmd, name):
    stream = (out / name).open('w'); streams.append(stream)
    process = subprocess.Popen(cmd, env=env, stdout=stream, stderr=subprocess.STDOUT)
    children.append(process); return process
try:
    xserver = launch(command('usr/bin/Xvfb', ':93', '-screen','0','1440x900x24','-listen','tcp','-nolisten','unix','-auth',test / 'Xauthority'), 'xvfb.log')
    time.sleep(.8)
    buslog = (out / 'dbus.log').open('w'); streams.append(buslog)
    bus = subprocess.Popen(command('usr/bin/dbus-daemon','--config-file='+str(test / 'dbus.conf'),'--nofork','--print-address=1'),env=env,stdout=subprocess.PIPE,stderr=buslog,text=True)
    children.append(bus); env['DBUS_SESSION_BUS_ADDRESS'] = bus.stdout.readline().strip()
    kwin = launch(command('usr/bin/kwin_x11','--replace'), 'kwin.log')
    ready = False
    for _ in range(30):
        query = subprocess.run(command('usr/lib/qt6/bin/qdbus','org.kde.KWin','/KWin','supportInformation'),env=env,capture_output=True,text=True,timeout=3)
        if query.returncode == 0:
            (out / 'support-information.txt').write_text(query.stdout); ready = True; break
        if kwin.poll() is not None: raise RuntimeError((out / 'kwin.log').read_text()[-5000:])
        time.sleep(.2)
    if not ready: raise RuntimeError('KWin did not become ready')
    window = launch(command(a.binaries.resolve() / 'window-fixture'), 'window.log')
    time.sleep(2)
    subprocess.run(command(a.binaries.resolve() / 'capture-screen', out / 'aurorae-light.png'),env=env,capture_output=True,text=True,check=True,timeout=5)
    pixels = subprocess.run(command(a.binaries.resolve() / 'capture-screen', '--verify-traffic-lights', out / 'aurorae-light.png'), env=env, capture_output=True, text=True, timeout=5)
    (out / 'pixel-verification.log').write_text(pixels.stdout + pixels.stderr)
    if pixels.returncode:
        (out / 'result.json').write_text(json.dumps({'decoration': 'VISUAL FAIL', 'reason': 'Actual traffic-light artwork was not rendered', 'runtime': 'pure Qt Quick software backend' if not a.opengl else 'Mesa OpenGL'}) + '\n')
        raise RuntimeError('Actual Aurorae button artwork was not rendered')
    if window.poll() is not None or kwin.poll() is not None: raise RuntimeError('Native window or compositor exited')
    log = (out / 'kwin.log').read_text()
    if 'Aurorae' not in query.stdout and 'aurorae' not in query.stdout: raise RuntimeError('KWin did not identify Aurorae decoration')
    result = {'decoration':'PASS','runtime':'KWin 6.3.6 X11 / Xvfb, ' + ('Mesa OpenGL' if a.opengl else 'compositor disabled, software Qt Quick'), 'scope':'Actual native window and selected Aurorae SVG chrome; no physical GPU or final Wayland qualification'}
    (out / 'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
finally:
    for child in reversed(children):
        if child.poll() is None: child.terminate()
    for child in reversed(children):
        try: child.wait(timeout=2)
        except subprocess.TimeoutExpired: child.kill(); child.wait(timeout=2)
    for stream in streams: stream.close()
    shutil.rmtree(test)
