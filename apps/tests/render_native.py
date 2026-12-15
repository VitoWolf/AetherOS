#!/usr/bin/env python3
"""Load real Qt/QML windows in isolated preferences and capture real renders.

This test never substitutes telemetry or invokes privileged system changes. The
file fixture contains only disposable local documents.
"""
import argparse
import struct
import zlib
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

p=argparse.ArgumentParser()
p.add_argument('--binary',type=Path,required=True)
p.add_argument('--sdk',type=Path)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--smoke-only',action='store_true')
p.add_argument('--gallery-only',action='store_true',help='Capture three publication-safe native windows with disposable content')
a=p.parse_args();a.binary=a.binary.resolve();a.output.mkdir(parents=True,exist_ok=True);a.output=a.output.resolve()
repo=Path(__file__).resolve().parents[2]
def run(case):
    mode,theme,capture,page=case
    label=f'{mode}-{theme}'+('-'+page if page else '')+('-render' if capture else '-smoke')
    with tempfile.TemporaryDirectory(prefix='aether-native-render-') as tmp:
        base=Path(tmp);env=dict(os.environ)
        for name,value in [('XDG_CONFIG_HOME','config'),('XDG_CACHE_HOME','cache'),('XDG_DATA_HOME','data'),('XDG_RUNTIME_DIR','run')]:
            target=base/value;target.mkdir(mode=0o700);env[name]=str(target)
        config=base/'config'/'aether';config.mkdir()
        (config/'appearance.json').write_text(json.dumps({'scheme':theme,'effects':'auto','accent':'scheme'}))
        env.update(QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software',QT_LOGGING_RULES='qt.qpa.*=false',XDG_CURRENT_DESKTOP='KDE',KDE_SESSION_VERSION='6')
        env.pop('DBUS_SESSION_BUS_ADDRESS',None)
        if a.sdk:
            lib=a.sdk.resolve()/'usr/lib/x86_64-linux-gnu'
            env.update(LD_LIBRARY_PATH=str(lib),QT_PLUGIN_PATH=str(lib/'qt6/plugins'),QML_IMPORT_PATH=str(lib/'qt6/qml'),QT_QPA_FONTDIR=str(a.sdk.resolve()/'usr/share/fonts/truetype/inter'))
            env['XDG_DATA_DIRS']=str(repo/'desktop/share')+':'+str(a.sdk.resolve()/'usr/share')+':/usr/share'
        fixture=base/'Spazio personale';fixture.mkdir()
        for name in ['Documenti','Immagini','Musica','Progetti']:(fixture/name).mkdir()
        (fixture/'Benvenuto.txt').write_text('Benvenuto in Aether File.\nQuesta è una cartella temporanea del test grafico.\n')
        (fixture/'Note di viaggio.md').write_text('# Una nuova prospettiva\nUna superficie chiara, una struttura semplice.\n')
        (fixture/'Budget.csv').write_text('Voce,Importo\nEsempio,10\n')
        if mode == 'notes':
            notebook=base/'data/aether/notes';notebook.mkdir(parents=True,mode=0o700)
            examples=[('Idee per un nuovo inizio', 'Uno spazio per pensare con calma.\n\nObiettivi della settimana\n\n• Dare forma a una nuova idea\n• Raccogliere riferimenti e ispirazioni\n• Ritrovare il tempo per scrivere\n\nUna nota resta qui, sul mio computer. Posso esportarla in Markdown e portarla dove voglio.\n\n— Contenuto di prova del rendering Aurora',True),('Il prossimo viaggio', 'Una città da scoprire. Un taccuino da riempire.\n\nAppunti di esempio, senza dati personali.',False),('Una playlist per concentrarsi', 'Piano, ambient e un pomeriggio tranquillo.\n\nContenuto di prova, nessun servizio musicale collegato.',False)]
            records=[{'id':str(uuid.uuid4()),'title':title,'body':body,'created_at':'2026-12-15T10:00:00.000Z','modified_at':'2026-12-15T10:00:00.000Z','pinned':pinned,'archived':False} for title,body,pinned in examples]
            (notebook/'notebook.json').write_text(json.dumps({'schema_version':1,'notes':records}),encoding='utf-8')
            (notebook/'notebook.json').chmod(0o600)
        def chunk(kind,data):return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
        raster=b''.join(b'\x00'+bytes([80+y*4,145,225])*16 for y in range(16))
        (fixture/'Anteprima 100% luce.png').write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!IIBBBBB',16,16,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raster))+chunk(b'IEND',b''))
        command=[str(a.binary),'--app',mode,'--window-size','1024x768']
        if mode=='files':command+=[str(fixture)]
        if page:command+=['--page',page]
        if capture:command+=['--screenshot',str(a.output/(label+'.png'))]
        else:command+=['--smoke-test']
        result=subprocess.run(command,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
        (a.output/(label+'.log')).write_text(result.stdout)
        qml_errors=[line for line in result.stdout.splitlines() if any(token in line for token in ['qrc:/qml/', 'ReferenceError:', 'TypeError:', 'binding loop', 'Binding loop'])]
        ok=result.returncode==0 and not qml_errors
        if capture:ok=ok and (a.output/(label+'.png')).exists()
        return {'case':label,'exit':result.returncode,'passed':ok,'qml_errors':qml_errors,'scope':'Real native software test rendering, isolated preferences and disposable files/notes; any telemetry belongs to the test host, not a released OS session or performance claim'}
cases=[(mode,theme,False,'') for mode in ['control','files','welcome','notes'] for theme in ['light','dark','oled']]
if not a.smoke_only:
    cases +=[(mode,theme,True,page) for mode,theme,page in [('control','light','overview'),('control','dark','overview'),('control','light','updates'),('control','light','appearance'),('control','light','power'),('control','light','health'),('control','light','assistant'),('files','light',''),('files','dark',''),('welcome','light',''),('welcome','dark',''),('notes','light',''),('notes','dark','')]]
if a.gallery_only:
    cases=[('control','light',True,'appearance'),('files','light',True,''),('notes','light',True,'')]
with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
    results=list(pool.map(run,cases))
(a.output/'native-render-result.json').write_text(json.dumps({'tests':results,'passed':all(r['passed'] for r in results)},indent=2))
for r in results:
    print(('PASS' if r['passed'] else 'FAIL')+' '+r['case']+' exit='+str(r['exit']))
    for err in r['qml_errors']:print('  '+err)
raise SystemExit(0 if all(r['passed'] for r in results) else 1)
