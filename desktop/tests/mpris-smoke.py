#!/usr/bin/python3
"""Run the actual Island QML against a real D-Bus fixture on a nested display.

Only the temporary test copy receives probe callbacks. Production QML has no
test timers, fixture data or instrumentation. Run inside the Debian build root.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import json
import os
import pathlib
import shutil
import struct
import subprocess
import time

BASE = pathlib.Path('/aether-source/desktop')
OUTPUT = BASE / '.reference'
TEST = pathlib.Path('/tmp/aether-mpris-smoke')
TEST.mkdir(parents=True, exist_ok=True)
OUTPUT.mkdir(exist_ok=True)
for part in ('config', 'data', 'cache', 'runtime'):
    (TEST / part).mkdir(mode=0o700, exist_ok=True)
env = dict(os.environ, XDG_CONFIG_HOME=str(TEST / 'config'), XDG_DATA_HOME=str(TEST / 'data'),
           XDG_CACHE_HOME=str(TEST / 'cache'), XDG_RUNTIME_DIR=str(TEST / 'runtime'),
           XDG_CURRENT_DESKTOP='KDE', KDE_SESSION_VERSION='6', QT_QPA_PLATFORM='xcb',
           QT_QUICK_BACKEND='software', DISPLAY='127.0.0.1:93', XAUTHORITY=str(TEST / 'Xauthority'))
shutil.copytree('/etc/skel/.config', TEST / 'config', dirs_exist_ok=True)

def field(data):
    return struct.pack('>H', len(data)) + data

(TEST / 'Xauthority').write_bytes(struct.pack('>H', 65535) + field(b'') + field(b'93') +
                                  field(b'MIT-MAGIC-COOKIE-1') + field(os.urandom(16)))
(TEST / 'Xauthority').chmod(0o600)
(TEST / 'dbus.conf').write_text('''<busconfig><type>session</type>
<listen>tcp:host=127.0.0.1,bind=127.0.0.1,port=0</listen><auth>ANONYMOUS</auth><allow_anonymous/>
<policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy>
</busconfig>''')

probe = OUTPUT / 'org.aetheros.island.probe'
shutil.copytree(BASE / 'share/plasma/plasmoids/org.aetheros.island', probe, dirs_exist_ok=True)
metadata = json.loads((probe / 'metadata.json').read_text())
metadata['KPlugin']['Id'] = probe.name
(probe / 'metadata.json').write_text(json.dumps(metadata))
source = (probe / 'contents/ui/main.qml').read_text()
instrumentation = '''
    property int smokeStage: 0
    onHasMediaChanged: Qt.callLater(advanceSmoke)
    onTrackTitleChanged: Qt.callLater(advanceSmoke)
    onPlaybackStatusChanged: Qt.callLater(advanceSmoke)
    function advanceSmoke() {
        if (!root.player || !root.hasMedia) return;
        if (smokeStage === 0 && root.trackTitle === "Aether test track" && root.canToggle) {
            console.info("ISLAND_METADATA_OK", root.artistName);
            root.expanded = true;
            smokeStage = 1;
            root.togglePlayback();
        } else if (smokeStage === 1 && !root.playing) {
            smokeStage = 2;
            root.togglePlayback();
        } else if (smokeStage === 2 && root.playing) {
            smokeStage = 3;
            root.player.Next();
        } else if (smokeStage === 3 && root.trackTitle === "Aether next track") {
            smokeStage = 4;
            root.player.Previous();
        } else if (smokeStage === 4 && root.trackTitle === "Aether test track") {
            smokeStage = 5;
            root.player.Raise();
            console.info("ISLAND_MPRIS_SMOKE_OK");
        }
    }
'''
(probe / 'contents/ui/main.qml').write_text(source.rstrip()[:-1] + instrumentation + '\n}\n')
children = []
logs = []

def launch(args, name, **kwargs):
    stream = (OUTPUT / name).open('w')
    logs.append(stream)
    child = subprocess.Popen(args, env=env, stdout=stream, stderr=subprocess.STDOUT, **kwargs)
    children.append(child)
    return child

try:
    launch(['Xvfb', ':93', '-screen', '0', '900x640x24', '-listen', 'tcp', '-nolisten', 'unix',
            '-auth', str(TEST / 'Xauthority')], 'mpris-xvfb.log')
    bus_log = (OUTPUT / 'mpris-dbus.log').open('w')
    logs.append(bus_log)
    bus = subprocess.Popen(['dbus-daemon', '--config-file=' + str(TEST / 'dbus.conf'), '--nofork', '--print-address=1'],
                           stdout=subprocess.PIPE, stderr=bus_log, env=env, text=True)
    children.append(bus)
    address = bus.stdout.readline().strip()
    if not address.startswith('tcp:host=127.0.0.1,'):
        raise RuntimeError('No local test bus was started')
    env['DBUS_SESSION_BUS_ADDRESS'] = address
    time.sleep(1)
    launch(['/usr/bin/python3', str(BASE / 'tests/mock_mpris.py')], 'mpris-actions.jsonl')
    launch(['plasmawindowed', str(probe)], 'mpris-widget.log')
    success = False
    for _ in range(25):
        if 'ISLAND_MPRIS_SMOKE_OK' in (OUTPUT / 'mpris-widget.log').read_text():
            success = True
            break
        time.sleep(1)
    if not success:
        raise RuntimeError('Island did not complete metadata/transport checks; inspect mpris-widget.log')
    time.sleep(.5)
    actions = [json.loads(line)['method'] for line in (OUTPUT / 'mpris-actions.jsonl').read_text().splitlines() if line.startswith('{')]
    if actions != ['Pause', 'Play', 'Next', 'Previous', 'Raise']:
        raise RuntimeError('Unexpected MPRIS calls: ' + repr(actions))
    capture = OUTPUT / 'capture-screen'
    if capture.is_file():
        subprocess.run([str(capture), str(OUTPUT / 'island-mpris-smoke.png')], env=env, check=True, timeout=5)
    print(json.dumps({'result': 'PASS', 'widget': 'Aether Island', 'transportCalls': actions,
                      'runtime': 'Plasma 6.3 / real MPRIS D-Bus fixture',
                      'scope': 'metadata and transport API; not a physical audio output test'}))
finally:
    for child in reversed(children):
        if child.poll() is None:
            child.terminate()
    for child in reversed(children):
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
    for stream in logs:
        stream.close()
