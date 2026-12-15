/* SPDX-License-Identifier: GPL-3.0-or-later
 * Run the production Plasma migration against a small isolated panel API.
 * This validates decisions, preserving custom settings and idempotence; the
 * real Plasma runtime is qualified separately in the guest desktop session.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
let nextId = 100;
function panel(id, location, plugins, role = '') {
    const p = {id, location, screen: 0, height: location === 'top' ? 40 : 68,
        currentConfigGroup: [], settings: role ? {role, layoutVersion: 3} : {}, widgets: [],
        readConfig(key, fallback) { return this.settings[key] ?? fallback; },
        writeConfig(key, value) { this.settings[key] = value; },
        get widgetIds() { return this.widgets.map(w => w.id); },
        widgetById(id) { return this.widgets.find(w => w.id === id); },
        addWidget(type, x, y, width, height) {
            const w = {id: nextId++, type, currentConfigGroup: [], settings: {},
                readConfig(key, fallback) { return this.settings[key] ?? fallback; },
                writeConfig(key, value) { this.settings[key] = value; },
                // Match the observed Plasma 6.3 panel API regression. An
                // index-based implementation must not silently pass this test.
                get index() { return -1; },
                set index(position) {},
                get geometry() { return {x:p.widgets.indexOf(this)*100, y:0, width:100, height:32}; },
                remove() { p.widgets.splice(p.widgets.indexOf(this), 1); }};
            if (x === undefined) this.widgets.push(w);
            else this.widgets.splice(Math.max(0,Math.floor(x/100)),0,w);
            return w;
        }};
    plugins.forEach(plugin => p.addWidget(plugin)); return p;
}
const menuPlugins = ['org.kde.plasma.kickoff', 'org.kde.plasma.appmenu', 'org.aetheros.island',
                     'org.kde.plasma.systemtray', 'org.aetheros.quickcenter', 'org.kde.plasma.digitalclock'];
const menu = panel(1, 'top', menuPlugins, 'menu');
menu.widgets[0].settings.favorites = ['org.kde.kate.desktop', 'personal.desktop'];
const legacy = panel(2, 'top', menuPlugins.map(t => t === 'org.aetheros.quickcenter' ? 'org.kde.plasma.icon' : t));
legacy.widgets.find(w => w.type === 'org.kde.plasma.icon').settings.url = 'file:///usr/share/applications/org.aetheros.Control.desktop';
legacy.height = 52; // explicit user size must survive.
const custom = panel(3, 'left', ['org.kde.plasma.kickoff', 'org.kde.plasma.systemtray']);
const dock = panel(4, 'bottom', ['org.kde.plasma.icontasks'], 'dock');
dock.widgets[0].settings.launchers = ['applications:org.kde.dolphin.desktop', 'applications:firefox-esr.desktop',
    'applications:org.kde.konsole.desktop', 'applications:org.kde.gwenview.desktop',
    'applications:org.kde.discover.desktop', 'applications:org.aetheros.Control.desktop'];
const personalDock = panel(5, 'bottom', ['org.kde.plasma.icontasks', 'org.kde.plasma.digitalclock'], 'dock');
personalDock.widgets[0].settings.launchers = ['personal.desktop', 'applications:org.kde.dolphin.desktop'];
personalDock.height = 90;
const unknownDock = panel(6, 'bottom', ['org.kde.plasma.icontasks']);
unknownDock.widgets[0].settings.launchers = ['applications:org.kde.dolphin.desktop'];
const all = [menu, legacy, custom, dock, personalDock, unknownDock];
const snapshot = value => JSON.stringify(value, (key, item) => key === 'currentConfigGroup' ? undefined : item);
const untouched = snapshot([custom, unknownDock]);
const personalPins = snapshot(personalDock.widgets[0].settings.launchers);
function execute(apply) {
    let output;
    vm.runInNewContext(source, {AETHER_APPLY: apply, panels: () => all, print: value => output = JSON.parse(value)});
    return output;
}
const before = snapshot(all);
const inventory = execute(false);
assert.equal(inventory.recognized.length, 4);
assert.equal(inventory.otherPanels, 2);
assert.equal(snapshot(all), before, 'inspection must not mutate panel state');
assert.deepEqual(execute(true).changed, [1, 2, 4, 5]);
assert.equal(snapshot([custom, unknownDock]), untouched);
assert.equal(menu.height, 36);
assert.equal(legacy.height, 52);
assert.equal(dock.height, 78);
assert.equal(personalDock.height, 90);
for (const p of [menu, legacy, dock, personalDock]) {
    assert.equal(p.widgets.filter(w => w.type === 'org.aetheros.launchpad').length, 1);
    assert.equal(p.settings.layoutVersion, 4);
}
for (const p of [menu, legacy]) {
    assert.equal(p.widgets.filter(w => w.type === 'org.aetheros.quickcenter').length, 1);
    assert.equal(p.widgets.some(w => w.type === 'org.kde.plasma.kickoff'), false);
}
assert.deepEqual(menu.widgets[0].settings.favorites, ['org.kde.kate.desktop', 'personal.desktop']);
assert.equal(menu.widgets[0].type, 'org.aetheros.launchpad');
assert.equal(dock.widgets[0].type, 'org.aetheros.launchpad');
assert.equal(legacy.widgets[legacy.widgets.length-2].type, 'org.aetheros.quickcenter');
assert.equal(dock.widgets.find(w => w.type === 'org.kde.plasma.icontasks').settings.launchers[0], 'applications:org.aetheros.Files.desktop');
assert.equal(snapshot(personalDock.widgets.find(w => w.type === 'org.kde.plasma.icontasks').settings.launchers), personalPins);
const migrated = snapshot(all);
assert.deepEqual(execute(true).changed, []);
assert.equal(snapshot(all), migrated, 'repeating migration must be inert');
if (process.argv[3]) {
    // The exact inverse script embedded in the retained user-session helper.
    let result;
    vm.runInNewContext(fs.readFileSync(process.argv[3], 'utf8'), {panels: () => all, print: value => result = JSON.parse(value)});
    assert.equal(result.remaining, 0);
    assert.deepEqual(result.changed, [1, 2, 4, 5]);
    assert.equal(snapshot([custom, unknownDock]), untouched);
    assert.equal(snapshot(personalDock.widgets.find(w => w.type === 'org.kde.plasma.icontasks').settings.launchers), personalPins);
    assert.deepEqual(menu.widgets[0].settings.favorites, ['org.kde.kate.desktop', 'personal.desktop']);
    for (const p of [menu, legacy, dock, personalDock]) {
        assert.equal(p.widgets.filter(w => w.type === 'org.kde.plasma.kickoff').length, 1);
        assert.equal(p.settings.layoutVersion, 3);
    }
    const restored = snapshot(all);
    vm.runInNewContext(fs.readFileSync(process.argv[3], 'utf8'), {panels: () => all, print: value => result = JSON.parse(value)});
    assert.deepEqual(result.changed, []);
    assert.equal(snapshot(all), restored, 'inverse migration must also be idempotent');
    execute(true);
    for (const p of [menu, legacy, dock, personalDock]) {
        assert.equal(p.widgets.filter(w => w.type === 'org.aetheros.launchpad').length, 1);
        assert.equal(p.widgets.filter(w => w.type === 'org.kde.plasma.kickoff').length, 0,
            'a subsequent upgrade must replace the recovery launcher in the dock too');
    }
    assert.equal(snapshot(personalDock.widgets.find(w => w.type === 'org.kde.plasma.icontasks').settings.launchers), personalPins);
}
console.log('RC4_LAYOUT_MIGRATION_OK');
