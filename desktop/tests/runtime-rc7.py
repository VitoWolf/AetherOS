#!/usr/bin/env python3
"""Exercise actual RC7 widgets, Plasma layout and KWin Stage in an isolated X11.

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
import re
import shutil
import subprocess
import tempfile
import time

project = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, default=project / '.build/desktop-runtime-rc7')
p.add_argument('--fixtures', type=Path, default=project / '.build/desktop-qa')
p.add_argument('--keep', action='store_true')
p.add_argument('--tcp-session', action='store_true', help='Use loopback TCP when the sandbox blocks AF_UNIX')
p.add_argument('--opengl', action='store_true', help='Exercise real compositor thumbnails through OpenGL instead of the icon fallback')
args = p.parse_args()
out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
home = Path(tempfile.mkdtemp(prefix='rc7-desktop-home-'))
stage = Path('/etc/skel')
if not (stage / '.config/aether/appearance.json').is_file():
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
if args.opengl:
    env.pop('QT_QUICK_BACKEND', None)
    env['QSG_RHI_BACKEND'] = 'opengl'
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
    return script('var AETHER_APPLY='+json.dumps(apply)+'; var AETHER_OPTIONS='+json.dumps(options)+';\n'+(project/'desktop/share/aether/desktop/rc7-layout.js').read_text())

def screenshot(name):
    command([args.fixtures/'capture-screen',out/name])

def stage_card_click(index, join=False):
    rail = command(['xdotool','search','--name','^Aether Stage$']).splitlines()[0]
    geometry = command(['xdotool','getwindowgeometry','--shell',rail])
    values = dict(line.split('=',1) for line in geometry.splitlines() if '=' in line)
    x = int(values['X']) + int(values['WIDTH']) // 2
    y = int(values['Y']) + 30 + index * 116 + 54
    command(['xdotool','mousemove',str(x),str(y)])
    try:
        if join: command(['xdotool','keydown','ctrl'])
        command(['xdotool','click','1'])
    finally:
        if join: command(['xdotool','keyup','ctrl'])

def inventory():
    return script('''var result=[];panels().forEach(function(p){p.currentConfigGroup=["Aether"];result.push({id:p.id,role:p.readConfig("role",""),screen:p.screen,height:p.height,location:p.location,lengthMode:p.lengthMode,alignment:p.alignment,floating:p.floating,widgets:p.widgetIds.map(function(id){var w=p.widgetById(id);return {id:w.id,type:w.type,geometry:w.geometry};})});});print(JSON.stringify(result));''')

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
    (out/'plasmashell-dbus.txt').write_text(wait_for(lambda:command(['qdbus6','org.kde.plasmashell','/PlasmaShell']),'Plasma D-Bus'))
    wait_for(lambda:layout().get('recognized'),'Aether panels')
    time.sleep(2)
    before=inventory();(out/'panels-initial.json').write_text(json.dumps(before,indent=2))
    script('panels().forEach(function(p){p.currentConfigGroup=["Aether"];if(p.readConfig("role", "")){p.writeConfig("layoutVersion",6);if(p.readConfig("role", "")==="dock"){p.floating=false;p.lengthMode="fill";}}});print(JSON.stringify({ok:true}));')
    time.sleep(2)
    screenshot('desktop-before-migration.png')
    log=(out/'plasma.log').read_text()
    bad=[line for line in log.splitlines() if ('org.aetheros.' in line or 'QuickCenter' in line) and any(word in line for word in ('TypeError','ReferenceError','is not a type','Cannot assign','Expected token','Cannot read'))]
    if bad: raise RuntimeError('Widget errors: '+'\n'.join(bad))
    # Exercise exact production migration idempotency before changing layout.
    first=layout(True); second=layout(True)
    if second['changed']: raise RuntimeError('RC7 migration was not idempotent')
    time.sleep(2)
    screenshot('desktop-after-migration.png')
    # A Plasma panel configuration change need not redraw in the same X11 session.
    # Assert the real script's resulting state, then compare visibly distinct layouts below.
    if not first['changed']:
        raise RuntimeError('RC7 migration did not report changing the downgraded panels')
    migrated=layout()
    assert all(p['layoutVersion']==7 for p in migrated['recognized'])
    # Reproduce the user's observed RC7 state: only the managed top menu survives.
    # The next migration must recreate exactly one functional Aether Dock.
    script('panels().forEach(function(p){p.currentConfigGroup=["Aether"];if(p.readConfig("role","")==="dock")p.remove();});print(JSON.stringify({ok:true}));')
    time.sleep(2)
    damaged=layout()
    if [p['role'] for p in damaged['recognized']] != ['menu']:
        raise RuntimeError('Could not reproduce the single-menu missing-Dock state: '+json.dumps(damaged))
    fixed=layout(True)
    time.sleep(2)
    verified_dock=layout()
    roles=[p['role'] for p in verified_dock['recognized']]
    if roles.count('menu') != 1 or roles.count('dock') != 1 or not fixed['changed']:
        raise RuntimeError('Missing Dock was not repaired exactly once: '+json.dumps(verified_dock))
    if layout(True)['changed']:
        raise RuntimeError('Missing-Dock repair is not idempotent')
    screenshot('dock-after-repair.png')
    (out/'panels-after-dock-repair.json').write_text(json.dumps(inventory(),indent=2))
    # Software compositing still receives finite hover magnification.
    panels=inventory();dock=next(x for x in panels if x['role']=='dock')
    dock_widget=next(x for x in dock['widgets'] if x['type']=='org.aetheros.dock')
    (out/'panels-after-migration.json').write_text(json.dumps(panels,indent=2))
    geometry=dock_widget['geometry']
    # Widget geometry is relative to the centered Plasma panel, not global X11.
    # Previous QA hovered a location near x=314, outside the actual Dock.
    panel_width=max(float(w['geometry']['x'])+float(w['geometry']['width']) for w in dock['widgets'])+20
    hover_x=int(1600/2-panel_width/2+float(geometry['x'])+float(geometry['width'])/2)
    hover_y=int(1000-float(dock['height']))
    command(['xdotool','mousemove',str(hover_x),str(hover_y)])
    time.sleep(.7);screenshot('dock-hover.png')
    if (out/'dock-hover.png').read_bytes() == (out/'desktop-after-migration.png').read_bytes():
        raise RuntimeError('Dock did not visibly respond to actual global pointer hover')
    # Popup through the actual widget's activation signal, not a mock view.
    menu=next(x for x in panels if x['role']=='menu')
    center=next(x for x in menu['widgets'] if x['type']=='org.aetheros.quickcenter')
    geometry=center['geometry']
    command(['xdotool','mousemove',str(int(geometry['x']+geometry['width']/2)),str(int(geometry['y']+geometry['height']/2)),'click','1'])
    time.sleep(1);screenshot('quickcenter.png')
    command(['xdotool','key','Escape'])
    # Explicit layouts preserve personal launcher content and round-trip.
    layout(True,layout='windows');time.sleep(2);windows=inventory();screenshot('desktop-windows.png')
    if (out/'desktop-windows.png').read_bytes() == (out/'desktop-after-migration.png').read_bytes():
        raise RuntimeError('Mac/Windows layouts rendered identically')
    windows_dock=next(x for x in windows if x['role']=='dock')
    if windows_dock['lengthMode'] != 'fill' or int(windows_dock['height']) != 56:
        raise RuntimeError('Windows dock does not have taskbar height: '+json.dumps(windows_dock))
    if any(x['role']=='menu' for x in windows): raise RuntimeError('Stock Windows layout left the menu bar')
    layout(True,layout='mac');time.sleep(1)
    mac_dock=next(x for x in inventory() if x['role']=='dock')
    if mac_dock['lengthMode'] != 'fit' or mac_dock['alignment'] != 'center' or int(mac_dock['height']) != 84:
        raise RuntimeError('Mac dock does not have floating-dock height: '+json.dumps(mac_dock))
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
    # Operate the actual compositor rail rather than activating a window via
    # a backend-only shortcut: this catches transparent/non-clickable rails.
    stage_card_click(1);time.sleep(.4)
    switched=inspect_windows('switched')
    states={item['caption']:item['minimized'] for item in switched}
    if states.get('QA Stage Browser') is not False or states.get('QA Stage Editor') is not True:
        raise RuntimeError('Stage did not switch groups: '+json.dumps(switched))
    stage_card_click(1,join=True);time.sleep(.4)
    joined=inspect_windows('joined');screenshot('stage-group-joined.png')
    states={item['caption']:item['minimized'] for item in joined}
    if states.get('QA Stage Browser') is not False or states.get('QA Stage Editor') is not False or states.get('QA Stage Mail') is not True:
        raise RuntimeError('Stage did not join the selected real applications: '+json.dumps(joined))
    # A covered rail hides inside its output, then reveals at that output's
    # edge. Never slide its standalone window onto a neighbouring monitor.
    command(['xdotool','mousemove','800','500'])
    kwin_script('workspace.activeWindow.setMaximize(true,true);','maximize-stage.js');time.sleep(.4)
    def rail_visible():
        return bool(subprocess.run(['xdotool','search','--onlyvisible','--name','^Aether Stage$'],env=env,capture_output=True,text=True).stdout.strip())
    if rail_visible(): raise RuntimeError('Stage rail stayed visible over a maximized window')
    command(['xdotool','mousemove','2','500'])
    wait_for(rail_visible,'Stage edge reveal')
    rail=command(['xdotool','search','--onlyvisible','--name','^Aether Stage$']).splitlines()[0]
    bounds=dict(line.split('=',1) for line in command(['xdotool','getwindowgeometry','--shell',rail]).splitlines() if '=' in line)
    if int(bounds['X']) < 0 or int(bounds['X'])+int(bounds['WIDTH']) > 1600:
        raise RuntimeError('Stage rail escaped its output: '+json.dumps(bounds))
    screenshot('stage-edge-reveal.png')
    kwin_script('workspace.activeWindow.setMaximize(false,false);','restore-stage.js');time.sleep(.4)
    command(['kwriteconfig6','--file','kwinrc','--group','Script-aether-stage','--key','active','--type','bool','false'])
    command(['qdbus6','org.kde.KWin','/KWin','reconfigure']);time.sleep(.5)
    stage_off=inspect_windows('off')
    states={item['caption']:item['minimized'] for item in stage_off}
    if states.get('QA Stage Browser') is not False or states.get('QA Stage Editor') is not False or states.get('QA Stage Mail') is not True:
        raise RuntimeError('Stage failed to restore only its own minimize state: '+json.dumps(stage_off))
    original_geometry={item['caption']:item['geometry'] for item in stage_before}
    for item in stage_off:
        if item['geometry'] != original_geometry[item['caption']]:
            raise RuntimeError('Stage did not restore untouched geometry: '+json.dumps(item))
    layout(True,stage=False)
    command(['aether-appearance','apply'])
    log=(out/'plasma.log').read_text()
    bad=[line for line in log.splitlines() if ('org.aetheros.' in line or 'QuickCenter' in line) and any(word in line for word in ('TypeError','ReferenceError','is not a type','Cannot assign','Expected token','Cannot read'))]
    if bad: raise RuntimeError('Widget errors: '+'\n'.join(bad))
    missing_modules=sorted(set(re.findall(r'module "([^"]+)" is not installed',log)))
    kwinlog=(out/'kwin.log').read_text()
    errors=[line for line in kwinlog.splitlines() if 'aether-stage' in line and any(word in line for word in ('TypeError','ReferenceError','is not a type','Cannot assign','Expected token','Cannot read','Component failed'))]
    if errors: raise RuntimeError('Stage QML errors: '+'\n'.join(errors))
    result={'runtime':'Debian13 Qt6.8 Plasma6.3 KWin/X11, '+('OpenGL llvmpipe' if args.opengl else 'Qt Quick software fallback'),
            'macWindowsRoundTrip':'PASS','migrationIdempotency':'PASS','missingDockRepair':'PASS','nativeWidgets':'PASS',
            'controlCenterModules':'UNAVAILABLE in SDK' if missing_modules else 'PASS', 'missingModules':missing_modules,
            'stageFocusGroups':'PASS','stagePreviewClick':'PASS','stageJoinGesture':'PASS','stageEdgeReveal':'PASS','stageRestoration':'PASS','stageBefore':stage_before,
            'stageOn':stage_on,'stageSwitched':switched,'stageJoined':joined,'stageOff':stage_off,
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
