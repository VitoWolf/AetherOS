#!/usr/bin/env python3
"""Exercise production RC3 widgets with real Plasma, Kicker and MPRIS APIs.

Uses an extracted Debian SDK (or --sdk / on a prepared Debian 13 test host),
a local-only temporary TCP D-Bus service and disposable XDG directories.
The six desktop entries execute only a harmless local marker fixture. Test
instrumentation and a solid background for screenshot capture are inserted
only into temporary copies; neither is installed in production widgets.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import subprocess,os,json,shutil,time,tempfile
import argparse
project=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description='Run isolated native Plasma RC3 widget checks; no host packages or preferences are changed.')
parser.add_argument('--sdk',type=Path,default=project/'.build/sdk')
parser.add_argument('--output',type=Path,default=project/'.build/desktop-runtime')
args=parser.parse_args()
sdk=args.sdk.resolve(); lib=sdk/'usr/lib/x86_64-linux-gnu'
out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
test=Path(tempfile.mkdtemp(prefix='aether-rc3-desktop-'))
env=dict(os.environ,QT_PLUGIN_PATH=str(lib/'qt6/plugins'),QML_IMPORT_PATH=str(lib/'qt6/qml'),QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software',QT_QPA_PLATFORMTHEME='kde',XDG_DATA_DIRS=str(project/'desktop/share')+':'+str(sdk/'usr/share')+':/usr/share',XDG_CONFIG_DIRS=str(sdk/'etc/xdg'),XDG_MENU_PREFIX='plasma-',XDG_CURRENT_DESKTOP='KDE',KDE_SESSION_VERSION='6')
for key,name in [('XDG_CONFIG_HOME','config'),('XDG_CACHE_HOME','cache'),('XDG_DATA_HOME','data'),('XDG_RUNTIME_DIR','runtime')]:
 (test/name).mkdir(mode=0o700); env[key]=str(test/name)
(test/'config/kdeglobals').write_text((project/'desktop/share/color-schemes/AetherDark.colors').read_text()+'\n[Icons]\nTheme=Aether\n')
(test/'config/plasmarc').write_text('[Theme]\nname=aether-glass\n')
(test/'data/applications').mkdir()
for ident,title,icon in [('Control','Centro di controllo','aether-control'),('Power','Energia','aether-power'),('Appearance','Aspetto','aether-appearance'),('Update','Aggiornamenti','aether-update'),('Recovery','Ripristino','aether-recovery'),('Gaming','Gaming','aether-gaming')]:
 (test/'data/applications'/f'org.aetheros.{ident}.desktop').write_text('[Desktop Entry]\nType=Application\nName=Aether '+title+'\nComment=Native launcher fixture\nExec=/usr/bin/touch '+str(test/'launcher-called')+'\nIcon='+icon+'\nNoDisplay=true\n')
conf=test/'dbus.conf';conf.write_text('<busconfig><type>session</type><listen>tcp:host=127.0.0.1,bind=127.0.0.1,port=0</listen><auth>ANONYMOUS</auth><allow_anonymous/><policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
def cmd(p,*args):return [str(lib/'ld-linux-x86-64.so.2'),'--library-path',str(lib),str(sdk/p),*map(str,args)]
streams=[];children=[]
def launch(command,log,environment=env):
 stream=(out/log).open('w');streams.append(stream);p=subprocess.Popen(command,env=environment,stdout=stream,stderr=subprocess.STDOUT);children.append(p);return p
buslog=(out/'runtime-dbus.log').open('w');streams.append(buslog)
bus=subprocess.Popen(cmd('usr/bin/dbus-daemon','--config-file='+str(conf),'--nofork','--print-address=1'),env=env,stdout=subprocess.PIPE,stderr=buslog,text=True);children.append(bus)
def instrument(plugin,extra):
 probe=test/(plugin+'.probe');shutil.copytree(project/'desktop/share/plasma/plasmoids'/plugin,probe)
 meta=json.loads((probe/'metadata.json').read_text());meta['KPlugin']['Id']=probe.name;(probe/'metadata.json').write_text(json.dumps(meta))
 main=probe/'contents/ui/main.qml';src=main.read_text();main.write_text(src.rstrip()[:-1]+extra+'\n}\n');return probe
try:
 address=bus.stdout.readline().strip();env['DBUS_SESSION_BUS_ADDRESS']=address
 subprocess.run(cmd('usr/bin/kbuildsycoca6','--noincremental'),env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
 quick=instrument('org.aetheros.quickcenter','\n Component.onCompleted: {root.expanded = true; console.info("QUICKCENTER_ROOT_READY");}\n')
 quickmain=quick/'contents/ui/main.qml'; quickmain.write_text(quickmain.read_text().replace('preferredRepresentation: compactRepresentation', 'preferredRepresentation: fullRepresentation').replace('active: root.expanded', 'active: true'))
 popup=quick/'contents/ui/QuickCenter.qml';src=popup.read_text();popup.write_text(src.rstrip()[:-1]+'''
    Rectangle { anchors.fill: parent; color: Kirigami.Theme.backgroundColor; z: -100 }
    Timer { interval: 800; running: true; repeat: false; onTriggered: {
        console.info("QUICKCENTER_CONTENT_READY", applications.count);
        console.info("QUICKCENTER_KCM_API", typeof KCMUtils.KCMLauncher.openSystemSettings);
        console.info("QUICKCENTER_LAUNCH", applications.trigger(0, "", null));
        center.grabToImage(function(result) { console.info("QUICKCENTER_CAPTURE", result.saveToFile('''+json.dumps(str(out/'quickcenter-dark.png'))+''')); });
    }}
}\n''')
 qp=launch(cmd('usr/bin/plasmawindowed',str(quick)),'quickcenter-runtime.log')
 for _ in range(50):
  log=(out/'quickcenter-runtime.log').read_text()
  if 'QUICKCENTER_CAPTURE' in log or qp.poll() is not None:break
  time.sleep(.2)
 time.sleep(.5)
 qlog=(out/'quickcenter-runtime.log').read_text();print('QUICK CENTER',qlog[-7000:],flush=True)
 if 'QUICKCENTER_CONTENT_READY 6' not in qlog or 'QUICKCENTER_CAPTURE true' not in qlog:raise RuntimeError('Quick Center did not complete')
 print('LAUNCHER_EXECUTED', (test/'launcher-called').exists(),flush=True)
 qp.terminate();qp.wait(timeout=3)
 fixture_env=dict(env,PYTHONHOME=str(sdk/'usr'),PYTHONPATH=str(sdk/'usr/lib/python3/dist-packages'),GI_TYPELIB_PATH=str(lib/'girepository-1.0'),AETHER_MPRIS_ART_URL=(project/'desktop/share/icons/hicolor/scalable/apps/aether.svg').as_uri())
 fixture=launch(cmd('usr/bin/python3.13',project/'desktop/tests/mock_mpris.py'),'mpris-actions.jsonl',fixture_env)
 instrumentation='''
    property int smokeStage: 0
    onHasMediaChanged: Qt.callLater(advanceSmoke)
    onTrackTitleChanged: Qt.callLater(advanceSmoke)
    onPlaybackStatusChanged: Qt.callLater(advanceSmoke)
    function advanceSmoke() {
        if (!root.player || !root.hasMedia) return;
        if (smokeStage === 0 && root.trackTitle === "Aether test track" && root.canToggle) {
            console.info("ISLAND_METADATA_OK", root.artistName, root.albumName);
            root.expanded = true; smokeStage = 1; root.togglePlayback();
        } else if (smokeStage === 1 && !root.playing) {smokeStage = 2; root.togglePlayback();
        } else if (smokeStage === 2 && root.playing) {smokeStage = 3; root.player.Next();
        } else if (smokeStage === 3 && root.trackTitle === "Aether next track") {smokeStage = 4; root.player.Previous();
        } else if (smokeStage === 4 && root.trackTitle === "Aether test track") {
            smokeStage = 5; root.player.Raise(); console.info("ISLAND_MPRIS_SMOKE_OK");
        }
    }
'''
 island=instrument('org.aetheros.island',instrumentation)
 ip=launch(cmd('usr/bin/plasmawindowed',str(island)),'island-runtime.log')
 for _ in range(70):
  log=(out/'island-runtime.log').read_text()
  if 'ISLAND_MPRIS_SMOKE_OK' in log or ip.poll() is not None:break
  time.sleep(.2)
 time.sleep(.5)
 ilog=(out/'island-runtime.log').read_text();print('ISLAND',ilog[-7000:],flush=True)
 print('FIXTURE',(out/'mpris-actions.jsonl').read_text()[-4000:],flush=True)
 if 'ISLAND_MPRIS_SMOKE_OK' not in ilog:raise RuntimeError('Island failed MPRIS check')
 actions=[json.loads(line)['method'] for line in (out/'mpris-actions.jsonl').read_text().splitlines() if line.startswith('{')]
 if actions!=['Pause','Play','Next','Previous','Raise']:raise RuntimeError(str(actions))
 result={'quickCenter':'PASS','applicationCount':6,'launchRequested':True,'launcherExecuted':(test/'launcher-called').exists(),'island':'PASS','mprisCalls':actions,'runtime':'Debian 13 Plasma 6.3.6 Qt 6.8.2, offscreen and isolated TCP bus','scope':'Native widget loading, opaque-fallback render, launcher execution and MPRIS fixture; not hardware or complete session qualification'}
 (out/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
finally:
 for p in reversed(children):
  if p.poll() is None:p.terminate()
 for p in reversed(children):
  try:p.wait(timeout=2)
  except subprocess.TimeoutExpired:p.kill()
 for s in streams:s.close()
 shutil.rmtree(test)
 print('Isolated fixture directory removed.')
