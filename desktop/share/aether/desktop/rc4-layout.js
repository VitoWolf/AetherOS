/* SPDX-License-Identifier: GPL-3.0-or-later
 * AETHER_APPLY is supplied by the unprivileged migration helper after a backup.
 * Only Aether-marked docks and recognized Aether menu bars are touched. Custom
 * launchers, panel placement, personal widgets and wallpaper are preserved.
 */
var aetherPanelList = panels();
var aetherResult = {recognized: [], changed: [], otherPanels: 0};
var aetherStockDock = ["applications:org.kde.dolphin.desktop", "applications:firefox-esr.desktop",
                       "applications:org.kde.konsole.desktop", "applications:org.kde.gwenview.desktop",
                       "applications:org.kde.discover.desktop", "applications:org.aetheros.Control.desktop"];

// Plasma 6.3's panel implementation returns -1 for Widget.index. Inserting
// with the documented geometry overload places a replacement in the old
// widget's live slot without rewriting the order of any personal widgets.
function aetherAddBefore(panel, plugin, anchor) {
    var box = anchor ? anchor.geometry : {x: 0, y: 0, width: 32, height: 32};
    return panel.addWidget(plugin, Math.max(0, box.x), Math.max(0, box.y),
                           Math.max(1, box.width), Math.max(1, box.height));
}

for (var index = 0; index < aetherPanelList.length; index++) {
    var panel = aetherPanelList[index];
    var widgets = panel.widgetIds.map(function(id) { return panel.widgetById(id); });
    var types = widgets.map(function(widget) { return widget.type; });
    panel.currentConfigGroup = ["Aether"];
    var role = String(panel.readConfig("role", ""));
    var version = Number(panel.readConfig("layoutVersion", 0));
    var oldControls = widgets.filter(function(widget) {
        if (widget.type !== "org.kde.plasma.icon") return false;
        widget.currentConfigGroup = ["General"];
        return String(widget.readConfig("url", "")) === "file:///usr/share/applications/org.aetheros.Control.desktop";
    });
    var knownMenu = panel.location === "top"
        && (types.indexOf("org.kde.plasma.kickoff") !== -1 || types.indexOf("org.aetheros.launchpad") !== -1)
        && types.indexOf("org.kde.plasma.appmenu") !== -1
        && types.indexOf("org.kde.plasma.systemtray") !== -1
        && types.indexOf("org.kde.plasma.digitalclock") !== -1
        && (types.indexOf("org.aetheros.island") !== -1 || oldControls.length > 0);
    if (role !== "menu" && role !== "dock" && !knownMenu) {
        aetherResult.otherPanels++;
        continue;
    }
    if (role !== "dock") role = "menu";
    var hasCenter = types.indexOf("org.aetheros.quickcenter") !== -1;
    var hasLauncher = types.indexOf("org.aetheros.launchpad") !== -1;
    aetherResult.recognized.push({id: panel.id, screen: panel.screen, role: role,
        layoutVersion: version, hasQuickCenter: hasCenter, hasLaunchpad: hasLauncher, widgets: types});
    if (!AETHER_APPLY) continue;
    var changed = version !== 4;
    if (!hasLauncher) {
        var kickoff = widgets.filter(function(w) { return w.type === "org.kde.plasma.kickoff"; })[0];
        var launcher = aetherAddBefore(panel, "org.aetheros.launchpad", kickoff);
        if (!launcher) throw new Error("Impossibile aggiungere Aether Launchpad");
        // A downgraded Aether dock also contains the recovery Kickoff. Replace
        // that fallback on a subsequent upgrade instead of duplicating launchers.
        if (kickoff) {
            kickoff.currentConfigGroup = ["General"];
            var favorites = kickoff.readConfig("favorites", []);
            if (favorites && favorites.length > 0) {
                launcher.currentConfigGroup = ["General"];
                launcher.writeConfig("favorites", favorites);
            }
            kickoff.remove();
        }
        changed = true;
    }
    if (role === "menu" && !hasCenter) {
        var clock = widgets.filter(function(w) { return w.type === "org.kde.plasma.digitalclock"; })[0];
        var center = aetherAddBefore(panel, "org.aetheros.quickcenter", oldControls[0] || clock);
        if (!center) throw new Error("Impossibile aggiungere Centro rapido");
        if (oldControls.length > 0) {
            oldControls[0].remove();
        }
        changed = true;
    }
    if (role === "menu" && panel.height === 40) { panel.height = 36; changed = true; }
    if (role === "dock") {
        if (panel.height === 68) { panel.height = 78; changed = true; }
        var tasks = widgets.filter(function(w) { return w.type === "org.kde.plasma.icontasks"; })[0];
        if (tasks) {
            tasks.currentConfigGroup = ["General"];
            var launchers = tasks.readConfig("launchers", []);
            // Replace the old default file-manager shortcut only if the entire
            // default RC3 launcher list is unchanged. Personal pins remain exact.
            if (String(launchers) === String(aetherStockDock)) {
                var upgraded = aetherStockDock.slice();
                upgraded[0] = "applications:org.aetheros.Files.desktop";
                tasks.writeConfig("launchers", upgraded);
                changed = true;
            }
        }
    }
    panel.currentConfigGroup = ["Aether"];
    panel.writeConfig("role", role);
    panel.writeConfig("layoutVersion", 4);
    if (changed) aetherResult.changed.push(panel.id);
}
print(JSON.stringify(aetherResult));
