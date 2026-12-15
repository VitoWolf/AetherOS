/* SPDX-License-Identifier: GPL-3.0-or-later */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
function signal() { const slots=[]; return {connect:fn=>slots.push(fn), emit:(...v)=>slots.forEach(fn=>fn(...v))}; }
function window(id, app, extra={}) {
 const w={internalId:id,desktopFileName:app,normalWindow:true,minimizable:true,moveable:true,resizeable:true,
  minimized:false,deleted:false,transient:false,dialog:false,skipTaskbar:false,keepAbove:false,fullScreen:false,
  desktops:['one'],activities:[],output:'left',maximizeMode:0,tile:null,minSize:{width:100,height:80},
  frameGeometry:{x:50,y:50,width:600,height:400},frameGeometryChanged:signal(),minimizedChanged:signal(),...extra};
 return w;
}
const a=window('a','editor'), b=window('b','browser'), a2=window('a2','editor'), manual=window('manual','mail',{minimized:true});
const remote=window('remote','browser',{output:'right'}), other=window('other','browser',{desktops:['two']});
const dialog=window('dialog','mail',{dialog:true}), pinned=window('pinned','chat',{keepAbove:true});
const desktop={windowList:()=>windows,activeWindow:a,currentDesktop:'one',currentActivity:'work',clientArea:()=>({x:0,y:30,width:1280,height:770}),
 windowActivated:signal(),windowAdded:signal(),windowRemoved:signal(),currentDesktopChanged:signal(),currentActivityChanged:signal()};
const windows=[a,b,a2,manual,remote,other,dialog,pinned];
const options={configChanged:signal()};let active=false;const shortcuts={};
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),{workspace:desktop,options,KWin:{WorkArea:0},readConfig:()=>active,registerShortcut:(id,text,key,fn)=>shortcuts[id]=fn});
assert.equal(b.minimized,false,'disabled script must not touch windows');
active=true;options.configChanged.emit();
assert.equal(b.minimized,true); assert.equal(a2.minimized,false);assert.equal(manual.minimized,true);
assert.equal(remote.minimized,false);assert.equal(other.minimized,false);assert.equal(dialog.minimized,false);assert.equal(pinned.minimized,false);
assert.notEqual(a.frameGeometry.x,50,'active windows are centered into stage work area');
desktop.activeWindow=b;desktop.windowActivated.emit(b);
assert.equal(b.minimized,false);assert.equal(a.minimized,true);assert.equal(a2.minimized,true);
shortcuts.AetherStageHold();desktop.activeWindow=a;desktop.windowActivated.emit(a);
assert.equal(b.minimized,false,'a held application stays visible alongside current group');
a.frameGeometry={x:400,y:100,width:550,height:400};a.frameGeometryChanged.emit();
active=false;options.configChanged.emit();
assert.equal(b.minimized,false);assert.equal(a2.minimized,false);assert.equal(manual.minimized,true,'pre-existing minimize is preserved');
assert.equal(a.frameGeometry.x,400,'user geometry changes are preserved');assert.equal(b.frameGeometry.x,50,'stage-owned geometry is restored');
active=true;options.configChanged.emit();desktop.windowRemoved.emit(b);b.deleted=true;
active=false;options.configChanged.emit();
console.log('Stage: focus groups, held app, output/desktop isolation, manual minimize, geometry, disable and closed-window restoration passed');
