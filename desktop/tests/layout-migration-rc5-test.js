/* SPDX-License-Identifier: GPL-3.0-or-later */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
let nextId=100; const all=[];
function settings(object) {
 object.currentConfigGroup=[];object.config={};
 object.readConfig=function(key,fallback){return this.config[this.currentConfigGroup.join('/')+'/'+key] ?? fallback;};
 object.writeConfig=function(key,value){this.config[this.currentConfigGroup.join('/')+'/'+key]=value;};return object;
}
function panel(id,location,types,role='',screen=0) {
 const p=settings({id,location,screen,height:location==='top'?36:78,_widgets:[],floating:location==='bottom'});
 p.currentConfigGroup=['Aether']; if(role){p.writeConfig('role',role);p.writeConfig('layoutVersion',4);}
 Object.defineProperty(p,'widgetIds',{get(){return this._widgets.map(w=>w.id);}});
 p.widgets=function(){return this._widgets;};p.widgetById=function(id){return this._widgets.find(w=>w.id===id);};
 p.remove=function(){all.splice(all.indexOf(this),1);};
 p.addWidget=function(type,x,y,width,height){
  const w=settings({id:nextId++,type});
  Object.defineProperty(w,'geometry',{get(){return {x:p._widgets.indexOf(this)*100,y:0,width:100,height:32};}});
  Object.defineProperty(w,'index',{get(){return -1;},set(){}});
  w.remove=function(){p._widgets.splice(p._widgets.indexOf(this),1);};
  if(x===undefined)p._widgets.push(w);else p._widgets.splice(Math.max(0,Math.floor(x/100)),0,w);return w;
 };
 types.forEach(t=>p.addWidget(t));all.push(p);return p;
}
function get(p,type){return p._widgets.find(w=>w.type===type);}
function config(w,group,key,value){w.currentConfigGroup=group; if(arguments.length===4)w.writeConfig(key,value);return w.readConfig(key,null);}
const menuTypes=['org.aetheros.launchpad','org.kde.plasma.appmenu','org.kde.plasma.panelspacer','org.aetheros.island','org.kde.plasma.systemtray','org.aetheros.quickcenter','org.kde.plasma.digitalclock'];
const menu=panel(1,'top',menuTypes,'menu');
config(get(menu,'org.aetheros.launchpad'),['General'],'favorites',['personal.desktop','org.kde.konsole.desktop']);
config(get(menu,'org.kde.plasma.digitalclock'),['Appearance'],'customDateFormat','yyyy/MM/dd');
const dock=panel(2,'bottom',['org.aetheros.launchpad','org.kde.plasma.icontasks'],'dock');
config(get(dock,'org.kde.plasma.icontasks'),['General'],'launchers',['personal.desktop','applications:org.kde.dolphin.desktop','applications:org.kde.konsole.desktop','applications:firefox-esr.desktop']);
const custom=panel(3,'right',['org.kde.plasma.icontasks','org.kde.plasma.digitalclock']);
const personal=panel(4,'top',menuTypes.concat(['weather.personal']),'menu',1);personal.height=52;
const personalDock=panel(5,'bottom',['org.kde.plasma.icontasks'],'dock',1);personalDock.height=100;
config(get(personalDock,'org.kde.plasma.icontasks'),['General'],'launchers',['applications:org.kde.dolphin.desktop','my.desktop']);
function snap(value){return JSON.stringify(value,(key,v)=>key==='currentConfigGroup'?undefined:v);}
const customBefore=snap(custom);const entireBefore=snap(all);
function execute(apply,options={}){
 let result;vm.runInNewContext(source,{AETHER_APPLY:apply,AETHER_OPTIONS:options,panels:()=>all.slice(),Panel:function(){return panel(nextId++,'top',[]);},print:value=>result=JSON.parse(value)});return result;
}
const inventory=execute(false);assert.equal(inventory.recognized.length,4);assert.equal(snap(all),entireBefore);
assert.equal(execute(true).changed.length,4);
assert.equal(snap(custom),customBefore);assert.equal(personal.height,52);assert.equal(personalDock.height,100);
assert.equal(menu.height,30);assert.equal(dock.height,84);
assert.deepEqual(config(get(dock,'org.aetheros.dock'),['General'],'launchers'),['personal.desktop','applications:org.aetheros.Files.desktop','applications:org.aetheros.Terminal.desktop','applications:firefox-esr.desktop']);
assert.deepEqual(config(get(personalDock,'org.aetheros.dock'),['General'],'launchers'),['applications:org.aetheros.Files.desktop','my.desktop']);
assert.equal(get(menu,'org.aetheros.activeapp').type,'org.aetheros.activeapp');
const completed=snap(all);assert.deepEqual(execute(true).changed,[]);assert.equal(snap(all),completed);
let r=execute(true,{layout:'windows'});assert.equal(all.includes(menu),false);assert.equal(all.includes(personal),true);assert.deepEqual(r.preservedMenus,[4]);
assert.equal(dock.lengthMode,'fill');assert.equal(dock.height,56);assert.equal(dock.floating,false);
assert.ok(get(dock,'org.aetheros.quickcenter'));
execute(true,{layout:'mac'});assert.equal(dock.lengthMode,'fit');assert.equal(dock.height,84);assert.equal(dock.floating,true);
assert.equal(get(dock,'org.aetheros.quickcenter'),undefined);
const restoredMenu=all.find(p=>p.screen===0&&config(p,['Aether'],'role')==='menu');assert.ok(restoredMenu);
assert.deepEqual(Array.from(config(get(restoredMenu,'org.aetheros.launchpad'),['General'],'favorites')),['personal.desktop','org.aetheros.Terminal.desktop']);
assert.equal(config(get(restoredMenu,'org.kde.plasma.digitalclock'),['Appearance'],'customDateFormat'),'yyyy/MM/dd');
const legacyStage=panel(600,'left',['org.aetheros.stage'],'stage');
const customStage=panel(601,'left',['org.aetheros.stage','weather.personal'],'stage',1);
execute(true,{stage:true});assert.equal(all.includes(legacyStage),false);assert.equal(all.includes(customStage),true);
assert.deepEqual(execute(true,{stage:true}).changed,[],'no duplicate stage panels');
execute(true,{stage:false});assert.equal(all.filter(p=>config(p,['Aether'],'role')==='stage').length,1);
assert.equal(all.includes(customStage),true,'user widgets in old Stage panel survive');
const arrangement=snap(all);execute(true,{layout:'custom'});assert.equal(snap(all),arrangement,'custom preserves arrangement');
assert.equal(snap(custom),customBefore);
if(process.argv[3]){
 let result;vm.runInNewContext(fs.readFileSync(process.argv[3],'utf8'),{panels:()=>all.slice(),print:value=>result=JSON.parse(value)});
 assert.ok(result.changed.length>0);assert.ok(get(dock,'org.kde.plasma.icontasks'));
 assert.equal(config(get(dock,'org.kde.plasma.icontasks'),['General'],'launchers')[0],'personal.desktop');
 assert.equal(snap(custom),customBefore);
 const restored=snap(all);vm.runInNewContext(fs.readFileSync(process.argv[3],'utf8'),{panels:()=>all.slice(),print:()=>{}});assert.equal(snap(all),restored);
}
console.log('RC5 migration: inspection, personal panels and sizing, selective pins, idempotency, Mac/Windows round trip, Stage and recovery passed');
