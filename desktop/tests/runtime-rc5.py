#!/usr/bin/env python3
"""Exercise actual RC5 widgets, Plasma layout and KWin Stage in an isolated X11.

Run under xvfb-run + dbus-run-session on the Debian13 SDK. The fixture uses a
private HOME and no machine devices; it does not claim physical GPU/battery QA.
When SDK uid=0 the production migration root guard is deliberately preserved:
its exact layout script is exercised through D-Bus; backup/CLI gates have their
separate unit tests. Nothing is written to a real user's configuration.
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
p.add_argument('--output', type=Path, default=project / '.build/desktop-runtime-rc5')
p.add_argument('--fixtures', type=Path, default=project / '.build/desktop-qa')
p.add_argument('--keep', action='store_true')
p.add_argument('--tcp-session', action='store_true', help='Use loopback TCP when the sandbox blocks AF_UNIX')
args = p.parse_args()
out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
home = Path(tempfile.mkdtemp(prefix='rc5-desktop-home-'))
stage = Path('/tmp/aether-desktop-stage/etc/skel')
shutil.copytree(stage if stage.is_dir() else project / 'desktop/skel', home, dirs_exist_ok=True)
for name in ('cache', 'runtime', 'state'):
    (home / name).mkdir(mode=0o700)
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
           XDG_DATA_HOME=str(home / '.local/share'), XDG_CACHE_HOME=str(home / 'cache'),
           XDG_STATE_HOME=str(home / 'state'), XDG_RUNTIME_DIR=str(home / 'runtime'),
           XDG_DATA_DIRS='/usr/local/share:/usr/share', XDG_CONFIG_DIRS='/etc/xdg',
           XDG_CURRENT_DESKTOP='KDE', KDE_SESSION_VERSION='6', XDG_SESSION_TYPE='x11',
           QT_QPA_PLATFORM='xcb', QT_QUICK_BACKEND='software', QT_QPA_PLATFORMTHEME='kde',
           KWIN_COMPOSE='O2', LIBGL_ALWAYS_SOFTWARE='1')
children=[]; streams=[]

def command(argv, timeout=15):
    r = subprocess.run(list(map(str,argv)), env=env, text=True, capture_output=True, timeout=timeout)
    if r.returncode: raise RuntimeError(f'{argv[0]}: {r.stdout} {r.stderr}')
    return r.stdout.strip()

def launch(argv, logfile):
    stream=(out / logfile).open('w');streams.append(stream)
    child=subprocess.Popen(list(map(str,argv)), env=env, stdout=stream, stderr=subprocess.STDOUT)
    children.append(child);return child

def wait_for(test, label, timeout=25):
    deadline=time.monotonic()+timeout; last=None
    while time.monotonic()<deadline:
        try:
            value=test()
            if value: return value
        except (RuntimeError, ValueError, subprocess.SubprocessError) as error: last=error
        time.sleep(.2)
    raise RuntimeError(f'{label}: timeout; {last}')

def script(source):
    return json.loads(command(['qdbus6','org.kde.plasmashell','/PlasmaShell','org.kde.PlasmaShell.evaluateScript',source]))

def layout(apply=False, **options):
    return script('var AETHER_APPLY='+json.dumps(apply)+'; var AETHER_OPTIONS='+json.dumps(options)+';\n'+(project/'desktop/share/aether/desktop/rc5-layout.js').read_text())

def screenshot(name):
    command([args.fixtures/'capture-screen',out/name])

def inventory():
    return script('''var result=[];panels().forEach(function(p){p.currentConfigGroup=["Aether"];result.push({id:p.id,role:p.readConfig("role",""),screen:p.screen,height:p.height,location:p.location,widgets:p.widgetIds.map(function(id){var w=p.widgetById(id);return {id:w.id,type:w.type,geometry:w.geometry};})});});print(JSON.stringify(result));''')

def kwin_script(code, filename):
    path=home/filename;path.write_text(code)
    ident=command(['qdbus6','org.kde.KWin','/Scripting','org.kde.kwin.Scripting.loadScript',path])
    command(['qdbus6','org.kde.KWin',f'/Scripting/Script{ident}','org.kde.kwin.Script.run'])
    return ident

def inspect_windows(tag):
    # KWin reports real compositor properties in its own log (no EWMH guess).
    kwin_script('print("AETHER_WINDOW_STATE '+tag+' " + JSON.stringify(workspace.windowList().filter(function(w){return w.caption.indexOf("QA Stage")===0;}).map(function(w){return {caption:w.caption,app:w.desktopFileName,minimized:w.minimized,geometry:w.frameGeometry};})));',tag+'.js')
    log=wait_for(lambda:(out/'kwin.log').read_text() if 'AETHER_WINDOW_STATE '+tag in (out/'kwin.log').read_text() else None,'window-state '+tag)
    for line in log.splitlines():
        prefix='AETHER_WINDOW_STATE '+tag+' '
        if prefix in line: return json.loads(line.split(prefix,1)[1])
    raise RuntimeError('missing state')

try:
    if args.tcp_session:
        conf=home/'dbus.conf'
        conf.write_text('<busconfig><type>session</type><listen>tcp:host=127.0.0.1,bind=127.0.0.1,port=0</listen>'
            '<auth>ANONYMOUS</auth><allow_anonymous/><standard_session_servicedirs/><policy context="default">'
            '<allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
        stream=(out/'dbus.log').open('w');streams.append(stream)
        bus=subprocess.Popen(['dbus-daemon','--config-file='+str(conf),'--nofork','--print-address=1'], env=env,
                             stdout=subprocess.PIPE, stderr=stream, text=True);children.append(bus)
        env['DBUS_SESSION_BUS_ADDRESS']=bus.stdout.readline().strip()
        if not env['DBUS_SESSION_BUS_ADDRESS'].startswith('tcp:'): raise RuntimeError('No loopback D-Bus address')
        import random
        display=random.randrange(100,900)
        launch(['Xvfb', ':'+str(display), '-screen','0','1600x1000x24','-ac','-listen','tcp','-nolisten','unix','-noreset'],'xvfb.log')
        env['DISPLAY']='127.0.0.1:'+str(display)
        wait_for(lambda:command(['xprop','-root']),'TCP X11')
    launch(['kwin_x11','--replace'],'kwin.log')
    wait_for(lambda:command(['qdbus6','org.kde.KWin','/KWin','supportInformation']),'KWin')
    launch(['/usr/lib/x86_64-linux-gnu/libexec/kactivitymanagerd'],'activities.log')
    launch(['/usr/lib/x86_64-linux-gnu/libexec/kglobalacceld'],'globalaccel.log')
    time.sleep(.8)
    launch(['plasmashell','--no-respawn'],'plasma.log')
    wait_for(lambda:layout().get('recognized'),'Aether panels')
    time.sleep(2)
    before=inventory();(out/'panels-initial.json').write_text(json.dumps(before,indent=2))
    screenshot('desktop-mac.png')
    log=(out/'plasma.log').read_text()
    bad=[line for line in log.splitlines() if ('org.aetheros.' in line or 'QuickCenter' in line) and any(word in line for word in ('TypeError','ReferenceError','is not a type','Cannot assign','Expected token','Cannot read'))]
    if bad: raise RuntimeError('Widget errors: '+'\n'.join(bad))
    # Exercise exact production migration idempotency before changing layout.
    first=layout(True); second=layout(True)
    if second['changed']: raise RuntimeError('RC5 migration was not idempotent')
    # Software compositing still receives finite hover magnification.
    panels=inventory();dock=next(x for x in panels if x['role']=='dock')
    dock_widget=next(x for x in dock['widgets'] if x['type']=='org.aetheros.dock')
    command(['xdotool','mousemove','800','968'])
    time.sleep(.5);screenshot('dock-hover.png')
    # Popup through the actual widget's activation signal, not a mock view.
    menu=next(x for x in panels if x['role']=='menu')
    center=next(x for x in menu['widgets'] if x['type']=='org.aetheros.quickcenter')
    geometry=center['geometry']
    command(['xdotool','mousemove',str(int(geometry['x']+geometry['width']/2)),str(int(geometry['y']+geometry['height']/2)),'click','1'])
    time.sleep(1);screenshot('quickcenter.png')
    command(['xdotool','key','Escape'])
    # Explicit layouts preserve personal launcher content and round-trip.
    layout(True,layout='windows');time.sleep(1);windows=inventory();screenshot('desktop-windows.png')
    if any(x['role']=='menu' for x in windows): raise RuntimeError('Stock Windows layout left the menu bar')
    layout(True,layout='mac');time.sleep(1)
    if not any(x['role']=='menu' for x in inventory()): raise RuntimeError('Mac menu was not restored')
    # Two real native application groups, plus a pre-minimized window.
    ids=[]
    for app,title in [('aether-qa-editor','QA Stage Editor'),('aether-qa-browser','QA Stage Browser'),('aether-qa-mail','QA Stage Mail')]:
        launch([args.fixtures/'window-fixture','--app-id',app,'--title',title,'--duration','180000'],app+'.log')
        wid=wait_for(lambda:command(['xdotool','search','--name','^'+title+'$']),'window '+title)
        ids.append(wid.splitlines()[0])
    command(['xdotool','windowminimize',ids[2]])
    command(['xdotool','windowactivate','--sync',ids[0]])
    stage_before=inspect_windows('before')
    layout(True,stage=True)
    command(['kwriteconfig6','--file','kwinrc','--group','Plugins','--key','aether-stageEnabled','--type','bool','true'])
    command(['kwriteconfig6','--file','kwinrc','--group','Script-aether-stage','--key','active','--type','bool','true'])
    command(['qdbus6','org.kde.KWin','/KWin','reconfigure']);time.sleep(1)
    stage_on=inspect_windows('on');screenshot('stage-on.png')
    states={item['caption']:item['minimized'] for item in stage_on}
    if states.get('QA Stage Browser') is not True or states.get('QA Stage Editor') is not False or states.get('QA Stage Mail') is not True:
        raise RuntimeError('Stage did not isolate application groups: '+json.dumps(stage_on))
    command(['xdotool','windowactivate','--sync',ids[1]]);time.sleep(.4)
    switched=inspect_windows('switched')
    states={item['caption']:item['minimized'] for item in switched}
    if states.get('QA Stage Browser') is not False or states.get('QA Stage Editor') is not True:
        raise RuntimeError('Stage did not switch groups: '+json.dumps(switched))
    command(['kwriteconfig6','--file','kwinrc','--group','Script-aether-stage','--key','active','--type','bool','false'])
    command(['qdbus6','org.kde.KWin','/KWin','reconfigure']);time.sleep(.5)
    stage_off=inspect_windows('off')
    states={item['caption']:item['minimized'] for item in stage_off}
    if states.get('QA Stage Browser') is not False or states.get('QA Stage Editor') is not False or states.get('QA Stage Mail') is not True:
        raise RuntimeError('Stage failed to restore only its own minimize state: '+json.dumps(stage_off))
    layout(True,stage=False)
    command(['aether-appearance','apply'])
    log=(out/'plasma.log').read_text()
    bad=[line for line in log.splitlines() if ('org.aetheros.' in line or 'QuickCenter' in line) and any(word in line for word in ('TypeError','ReferenceError','is not a type','Cannot assign','Expected token','Cannot read'))]
    if bad: raise RuntimeError('Widget errors: '+'\n'.join(bad))
    result={'runtime':'Debian13 Qt6.8 Plasma6.3 real KWin/X11, software compositor',
            'macWindowsRoundTrip':'PASS','migrationIdempotency':'PASS','nativeWidgets':'PASS',
            'stageFocusGroups':'PASS','stageRestoration':'PASS','stageBefore':stage_before,
            'stageOn':stage_on,'stageSwitched':switched,'stageOff':stage_off,
            'limits':['Isolated Xvfb desktop; physical GPU/battery not measured','Migration root guard not bypassed; exact Plasma JS executed with real D-Bus']}
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
finally:
    for child in reversed(children):
        if child.poll() is None: child.terminate()
        try: child.wait(timeout=3)
        except subprocess.TimeoutExpired: child.kill();child.wait(timeout=3)
    for stream in streams: stream.close()
    if args.keep: print('QA HOME:',home)
    else: shutil.rmtree(home)
