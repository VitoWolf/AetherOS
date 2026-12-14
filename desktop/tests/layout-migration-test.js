/* SPDX-License-Identifier: GPL-3.0-or-later
 * Execute the production Plasma script with a small isolated panel API model.
 * This verifies selection/mutation logic, not the presence of the real KDE API.
 */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[2], "utf8");
let nextId = 100;

function panel(id, location, plugins, marked = false) {
    const p = {id, location, screen: id, currentConfigGroup: [], settings: marked ? {role: "menu"} : {}, widgets: [],
        readConfig(key, fallback) { return this.settings[key] ?? fallback; },
        writeConfig(key, value) { this.settings[key] = value; },
        get widgetIds() { return this.widgets.map(w => w.id); },
        widgetById(id) { return this.widgets.find(w => w.id === id); },
        addWidget(type) {
            const w = {id: nextId++, type, currentConfigGroup: [], settings: {},
                readConfig(key, fallback) { return this.settings[key] ?? fallback; },
                get index() { return p.widgets.indexOf(this); },
                set index(position) { p.widgets.splice(p.widgets.indexOf(this), 1); p.widgets.splice(position, 0, this); },
                remove() { p.widgets.splice(p.widgets.indexOf(this), 1); }};
            this.widgets.push(w);
            return w;
        }};
    plugins.forEach(plugin => p.addWidget(plugin));
    return p;
}
const legacyPlugins = ["org.kde.plasma.kickoff", "org.kde.plasma.appmenu", "org.aetheros.island",
                       "org.kde.plasma.systemtray", "org.kde.plasma.icon", "org.kde.plasma.digitalclock"];
const primary = panel(1, "top", legacyPlugins);
const secondary = panel(2, "top", legacyPlugins.filter(t => t !== "org.aetheros.island"));
for (const p of [primary, secondary]) {
    p.widgets.find(w => w.type === "org.kde.plasma.icon").settings.url =
        "file:///usr/share/applications/org.aetheros.Control.desktop";
}
const dock = panel(3, "bottom", ["org.kde.plasma.icontasks"]);
dock.widgets[0].settings.launchers = ["personal.desktop", "applications:org.aetheros.Control.desktop"];
const custom = panel(4, "left", ["org.kde.plasma.icon", "org.kde.plasma.digitalclock"]);
custom.widgets[0].settings.url = "file:///usr/share/applications/org.aetheros.Control.desktop";
const all = [primary, secondary, dock, custom];
// currentConfigGroup is the script wrapper's read cursor, not stored settings.
const snapshot = value => JSON.stringify(value, (key, item) => key === "currentConfigGroup" ? undefined : item);
const untouched = snapshot([dock, custom]);

function execute(apply) {
    let output;
    vm.runInNewContext(source, {AETHER_APPLY: apply, panels: () => all, print: value => { output = JSON.parse(value); }});
    return output;
}
const preflight = execute(false);
assert.equal(preflight.recognized.length, 2);
assert.deepEqual(preflight.changed, []);
assert.equal(primary.widgets.length, legacyPlugins.length);
assert.equal(primary.widgets.some(w => w.type === "org.aetheros.quickcenter"), false);

const first = execute(true);
assert.deepEqual(first.changed, [1, 2]);
assert.equal(snapshot([dock, custom]), untouched);
for (const p of [primary, secondary]) {
    const types = p.widgets.map(w => w.type);
    assert.equal(types.filter(t => t === "org.aetheros.quickcenter").length, 1);
    assert.equal(types.indexOf("org.aetheros.quickcenter") + 1, types.indexOf("org.kde.plasma.digitalclock"));
    assert.equal(types.includes("org.kde.plasma.icon"), false);
    assert.equal(p.settings.layoutVersion, 3);
}
const second = execute(true);
assert.deepEqual(second.changed, []);
assert.equal(snapshot([dock, custom]), untouched);
assert.equal(primary.widgets.filter(w => w.type === "org.aetheros.quickcenter").length, 1);
console.log("RC3_LAYOUT_MIGRATION_LOGIC_OK");
