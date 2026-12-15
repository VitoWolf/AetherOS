/* SPDX-License-Identifier: GPL-3.0-or-later
 * User workflows with synchronous KWin-like signals, real ownership and
 * independent outputs; test the controller exported to the QML entry point.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const context = {};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), context);
for (const area of [
    {x:0,y:0,width:1920,height:1080},
    {x:-1920,y:0,width:1920,height:1080},
    {x:1920,y:-800,width:1280,height:800},
    {x:-1280,y:-1024,width:1280,height:1024},
    {x:0,y:0,width:100,height:90}
]) {
    for (const contentHeight of [108,340,5000]) {
        const rail=context.railGeometry(area,contentHeight);
        assert.ok(rail.x >= area.x && rail.y >= area.y,'rail starts within its own output');
        assert.ok(rail.x+rail.width <= area.x+area.width,'rail never leaks into the adjacent output');
        assert.ok(rail.y+rail.height <= area.y+area.height,'long groups remain inside the output');
        assert.ok(rail.width > 0 && rail.height > 0);
    }
}
function signal() {
    const slots = new Set();
    return {connect:fn=>slots.add(fn), disconnect:fn=>slots.delete(fn),
        emit:(...values)=>[...slots].forEach(fn=>fn(...values)), count:()=>slots.size};
}
const left = {name:'left', geometry:{x:0,y:0,width:1280,height:800}};
const right = {name:'right', geometry:{x:1280,y:0,width:1920,height:1080}};
function window(id, app, extra={}) {
    const w={internalId:id,desktopFileName:app,normalWindow:true,minimizable:true,moveable:true,resizeable:true,
        minimized:false,deleted:false,transient:false,dialog:false,skipTaskbar:false,keepAbove:false,fullScreen:false,
        desktops:['one'],activities:[],output:left,maximizeMode:0,tile:null,minSize:{width:100,height:80},
        frameGeometry:{x:50,y:50,width:600,height:400},...extra};
    for (const key of ['minimized','frameGeometry','output','desktops','activities']) {
        let value=w[key]; w[key+'Changed']=signal();
        Object.defineProperty(w,key,{get:()=>value,set:next=>{value=next;w[key+'Changed'].emit();}});
    }
    for (const key of ['captionChanged','desktopFileNameChanged','fullScreenChanged','keepAboveChanged']) w[key]=signal();
    return w;
}
function session(windows) {
    let enabled=false;
    const workspace={windowList:()=>windows,activeWindow:windows[0],currentDesktop:'one',currentActivity:'work',
        clientArea:(type,w)=>{assert.equal(type,7,'must use per-monitor PlacementArea');return {...w.output.geometry,y:30,height:w.output.geometry.height-60};},
        windowActivated:signal(),windowAdded:signal(),windowRemoved:signal(),currentDesktopChanged:signal(),
        currentActivityChanged:signal(),screensChanged:signal()};
    const options={configChanged:signal()};
    const controller=context.createController({workspace,options,KWin:{PlacementArea:7},readConfig:()=>enabled});
    return {workspace,controller,options,
        enable:value=>{enabled=value;options.configChanged.emit();},
        activate:w=>{workspace.activeWindow=w;workspace.windowActivated.emit(w);},
        remove:w=>{windows.splice(windows.indexOf(w),1);workspace.windowRemoved.emit(w);w.deleted=true;}};
}
{
    const editor=window('e','editor'), browser=window('b','browser'), terminal=window('t','terminal');
    const mail=window('m','mail',{minimized:true});
    const s=session([editor,browser,terminal,mail]);s.enable(true);
    assert.equal(browser.minimized,true);
    s.controller.join('browser',left);
    assert.equal(browser.minimized,false,'join restores Stage-owned app');
    assert.equal(s.controller.groups(left).find(g=>g.active).applications.length,2);
    s.activate(terminal);assert.equal(editor.minimized,true);assert.equal(browser.minimized,true);
    s.controller.activate('editor',left);assert.equal(editor.minimized,false);assert.equal(browser.minimized,false);
    s.controller.split('editor',left);assert.equal(editor.minimized,false);assert.equal(browser.minimized,true);
    assert.equal(mail.minimized,true,'unrelated pre-minimized window remains hidden');
    s.controller.activate('mail',left);assert.equal(mail.minimized,false,'explicit preview selection restores it');
    s.enable(false);assert.equal(editor.minimized,false);assert.equal(browser.minimized,false);
    s.controller.dispose();
}
{
    const editor=window('e','editor'), browser=window('b','browser');
    const editorR=window('er','editor',{output:right,frameGeometry:{x:1500,y:100,width:700,height:500}});
    const browserR=window('br','browser',{output:right,frameGeometry:{x:1600,y:100,width:700,height:500}});
    const s=session([editor,browser,editorR,browserR]);s.enable(true);s.controller.holdCurrent();
    s.activate(browser);assert.equal(editor.minimized,false,'held app shares the current monitor');
    s.activate(browserR);assert.equal(editorR.minimized,true,'hold must not leak to another monitor');
    assert.ok(browserR.frameGeometry.x >= 1280,'layout stays inside actual output');
    s.controller.next();assert.equal(s.workspace.activeWindow,editorR,'cycle stays on current monitor');
    s.enable(false);assert.equal(browserR.frameGeometry.x,1600);
    s.controller.dispose();
}
{
    const editor=window('e','editor'), browser=window('b','browser');
    const s=session([editor,browser]);s.enable(true);
    assert.equal(browser.minimized,true);
    browser.frameGeometry={x:1700,y:200,width:600,height:400};browser.output=right;
    assert.equal(browser.minimized,false,'moving a hidden window to another output releases its owned minimization');
    editor.frameGeometry={x:360,y:110,width:500,height:350};
    s.enable(false);assert.equal(editor.frameGeometry.x,360);assert.equal(browser.frameGeometry.x,1700);
    s.controller.dispose();
}
{
    const editor=window('e','editor'), browser=window('b','browser');
    const original={...editor.frameGeometry};
    const s=session([editor,browser]);s.enable(true);
    // KWin may emit these during reconfigure without changing their values.
    // Such notifications must not replace the original restore geometry.
    editor.outputChanged.emit();editor.desktopsChanged.emit();editor.activitiesChanged.emit();
    browser.outputChanged.emit();browser.activitiesChanged.emit();
    s.enable(false);assert.deepEqual({...editor.frameGeometry},original);
    assert.equal(browser.minimized,false);s.controller.dispose();
}
{
    const editor=window('e','editor'), browser=window('b','browser'), other=window('o','other',{desktops:['two']});
    const s=session([editor,browser,other]);s.enable(true);
    editor.minimized=true; // Explicit user action relinquishes Stage's ownership.
    s.activate(browser);s.enable(false);assert.equal(editor.minimized,true);assert.equal(other.minimized,false);
    s.enable(true);s.remove(browser);
    assert.equal(browser.minimizedChanged.count(),0,'closed windows release listeners and references');
    s.controller.dispose();assert.equal(s.workspace.windowActivated.count(),0,'unload disconnects observers');
    assert.equal(editor.minimized,true,'unload preserves manual minimize');
}
console.log('Stage grouped workflows: join/split, explicit restore, output scope, negative-monitor rail bounds, per-output placement, relocation, manual state and unload passed');
