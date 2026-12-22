/* SPDX-License-Identifier: GPL-3.0-or-later
 * Backed-up, selective RC6 -> RC7 migration. AETHER_OPTIONS is data from
 * aether-desktop-migrate. Explicit layout changes affect only Aether panels.
 * Unknown panels, widgets, pin order, wallpaper and personal sizing survive.
 */
var options = typeof AETHER_OPTIONS === "object" ? AETHER_OPTIONS : {};
var all = panels();
var result = {recognized: [], changed: [], otherPanels: 0, preservedMenus: []};
var defaultPins = ["applications:org.aetheros.Files.desktop", "applications:firefox-esr.desktop",
    "applications:org.aetheros.Terminal.desktop", "applications:org.kde.gwenview.desktop",
    "applications:org.kde.discover.desktop", "applications:org.aetheros.Control.desktop"];
var ownedTypes = ["org.aetheros.launchpad", "org.kde.plasma.kickoff", "org.aetheros.activeapp",
    "org.kde.plasma.appmenu", "org.kde.plasma.panelspacer", "org.aetheros.island",
    "org.kde.plasma.systemtray", "org.aetheros.quickcenter", "org.kde.plasma.digitalclock"];
function widgets(panel) { return panel.widgetIds.map(function(id) { return panel.widgetById(id); }); }
function get(panel, type) { return widgets(panel).filter(function(widget) { return widget.type === type; })[0]; }
function add(panel, type, before) {
    var box = before ? before.geometry : null;
    var item = box ? panel.addWidget(type, Math.max(0,box.x), Math.max(0,box.y), Math.max(1,box.width), Math.max(1,box.height)) : panel.addWidget(type);
    if (!item) throw new Error("Widget non disponibile: " + type);
    return item;
}
function changed(panel) { if (result.changed.indexOf(panel.id) < 0) result.changed.push(panel.id); }
function pins(values) {
    if (!Array.isArray(values)) values = String(values || "").split(",").filter(Boolean);
    return values.map(function(value) {
        return String(value).replace(/(^|[/ :])org\.kde\.dolphin\.desktop$/, "$1org.aetheros.Files.desktop")
            .replace(/(^|[/ :])org\.kde\.konsole\.desktop$/, "$1org.aetheros.Terminal.desktop");
    }).filter(function(value, index, list) { return list.indexOf(value) === index; });
}
function launcher(panel) {
    var existing = get(panel, "org.aetheros.launchpad");
    if (!existing) {
        var old = get(panel, "org.kde.plasma.kickoff");
        existing = add(panel, "org.aetheros.launchpad", old || widgets(panel)[0]);
        if (old) {
            old.currentConfigGroup = ["General"];
            var favorites = old.readConfig("favorites", []);
            existing.currentConfigGroup = ["General"];
            if (favorites.length) existing.writeConfig("favorites", pins(favorites));
            old.remove();
        }
        changed(panel);
    } else {
        existing.currentConfigGroup = ["General"];
        var before = existing.readConfig("favorites", []);
        var after = pins(before);
        if (String(before) !== String(after)) { existing.writeConfig("favorites", after); changed(panel); }
    }
    return existing;
}
function setClock(clock) {
    clock.currentConfigGroup = ["Appearance"];
    clock.writeConfig("showSeconds", 0); clock.writeConfig("showDate", true);
    clock.writeConfig("dateFormat", "custom"); clock.writeConfig("customDateFormat", "ddd d MMM");
    clock.writeConfig("dateDisplayFormat", 1); clock.writeConfig("use24hFormat", 2);
    clock.writeConfig("autoFontAndSize", false); clock.writeConfig("fontSize", 10);
}
function menu(screen) {
    var panel = new Panel;
    panel.screen = screen; panel.location = "top"; panel.height = 30;
    panel.floating = false; panel.lengthMode = "fill"; panel.hiding = "none"; panel.opacity = "translucent";
    panel.currentConfigGroup = ["Aether"]; panel.writeConfig("role", "menu"); panel.writeConfig("layoutVersion", 7);
    add(panel, "org.aetheros.launchpad"); add(panel, "org.aetheros.activeapp"); add(panel, "org.kde.plasma.appmenu");
    var spacer = add(panel, "org.kde.plasma.panelspacer"); spacer.currentConfigGroup = ["General"]; spacer.writeConfig("expanding", true);
    add(panel, "org.aetheros.island"); add(panel, "org.kde.plasma.systemtray"); add(panel, "org.aetheros.quickcenter");
    setClock(add(panel, "org.kde.plasma.digitalclock"));
    changed(panel); return panel;
}
// Repair an Aether-managed desktop whose stock Dock containment disappeared.
// Never add a panel beside an unrecognized/custom panel: ownership is ambiguous.
function restoreMissingDock(screen) {
    var panel = new Panel;
    panel.screen = screen; panel.location = "bottom"; panel.height = 84;
    panel.floating = true; panel.lengthMode = "fit"; panel.alignment = "center";
    panel.hiding = "dodgewindows"; panel.opacity = "translucent";
    panel.currentConfigGroup = ["Aether"];
    panel.writeConfig("role", "dock"); panel.writeConfig("layoutVersion", 7);
    add(panel, "org.aetheros.launchpad");
    var tasks = add(panel, "org.aetheros.dock");
    tasks.currentConfigGroup = ["General"];
    tasks.writeConfig("launchers", defaultPins);
    tasks.writeConfig("showOnlyCurrentScreen", true);
    tasks.writeConfig("showOnlyCurrentDesktop", false);
    tasks.writeConfig("magnification", true);
    tasks.writeConfig("interactionDuration", 150);
    tasks.writeConfig("layout", "mac");
    changed(panel);
    return panel;
}
function roleOf(panel) {
    panel.currentConfigGroup = ["Aether"];
    var role = String(panel.readConfig("role", ""));
    if (["menu", "dock", "stage"].indexOf(role) >= 0) return role;
    var types = widgets(panel).map(function(widget) { return widget.type; });
    // Recover an Aether Dock whose metadata was lost, without claiming an ordinary KDE panel.
    if (panel.location === "bottom" && types.indexOf("org.aetheros.dock") >= 0) return "dock";
    var control = widgets(panel).some(function(widget) {
        if (widget.type !== "org.kde.plasma.icon") return false;
        widget.currentConfigGroup = ["General"];
        return String(widget.readConfig("url", "")) === "file:///usr/share/applications/org.aetheros.Control.desktop";
    });
    if (panel.location === "top" && types.indexOf("org.kde.plasma.appmenu") >= 0
        && types.indexOf("org.kde.plasma.systemtray") >= 0 && types.indexOf("org.kde.plasma.digitalclock") >= 0
        && (types.indexOf("org.aetheros.island") >= 0 || control)
        && (types.indexOf("org.aetheros.launchpad") >= 0 || types.indexOf("org.kde.plasma.kickoff") >= 0)) return "menu";
    return "";
}
var inventory = all.map(function(panel) { return {panel:panel, role:roleOf(panel)}; });
inventory.forEach(function(entry) {
    var panel = entry.panel; var role = entry.role;
    if (!role) { result.otherPanels++; return; }
    panel.currentConfigGroup = ["Aether"];
    var version = Number(panel.readConfig("layoutVersion", 0));
    result.recognized.push({id: panel.id, screen: panel.screen, role: role, layoutVersion: version,
        hasLaunchpad: !!get(panel,"org.aetheros.launchpad"), hasDock: !!get(panel,"org.aetheros.dock"),
        hasQuickCenter: !!get(panel,"org.aetheros.quickcenter"), hasActiveApp: !!get(panel,"org.aetheros.activeapp"),
        widgets: widgets(panel).map(function(widget) { return widget.type; })});
    if (!AETHER_APPLY) return;
    if (version !== 7) changed(panel);
    if (role !== "stage") launcher(panel);
    if (role === "menu") {
        var appmenu = get(panel, "org.kde.plasma.appmenu");
        if (!get(panel,"org.aetheros.activeapp")) { add(panel,"org.aetheros.activeapp",appmenu); changed(panel); }
        if (!get(panel,"org.aetheros.quickcenter")) {
            var oldControl = widgets(panel).filter(function(widget) {
                if (widget.type !== "org.kde.plasma.icon") return false;
                widget.currentConfigGroup = ["General"];
                return String(widget.readConfig("url", "")) === "file:///usr/share/applications/org.aetheros.Control.desktop";
            })[0];
            add(panel,"org.aetheros.quickcenter",oldControl || get(panel,"org.kde.plasma.digitalclock"));
            if (oldControl) oldControl.remove(); changed(panel);
        }
        if (panel.height === 36 || panel.height === 40 || (version === 6 && panel.height === 38)) { panel.height = 30; changed(panel); }
        if (version < 5) panel.opacity = "translucent";
    }
    if (role === "dock") {
        var dock = get(panel,"org.aetheros.dock");
        var old = get(panel,"org.kde.plasma.icontasks");
        if (!dock) {
            dock = add(panel,"org.aetheros.dock",old);
            dock.currentConfigGroup = ["General"];
            if (old) {
                old.currentConfigGroup = ["General"];
                dock.writeConfig("launchers", pins(old.readConfig("launchers", defaultPins)));
                ["showOnlyCurrentScreen","showOnlyCurrentDesktop"].forEach(function(key) { dock.writeConfig(key, old.readConfig(key, key === "showOnlyCurrentScreen")); });
                old.remove();
            } else dock.writeConfig("launchers", defaultPins);
            changed(panel);
        } else {
            dock.currentConfigGroup = ["General"];
            var before = dock.readConfig("launchers", defaultPins); var after = pins(before);
            if (String(before) !== String(after)) { dock.writeConfig("launchers", after); changed(panel); }
        }
        if (version < 7 && ([68,78,84].indexOf(panel.height) >= 0 || (version === 6 && panel.height === 100)) && (function() { panel.currentConfigGroup = ["Aether"]; return String(panel.readConfig("selectedLayout", "mac")) === "mac"; })()) { panel.floating = true; panel.lengthMode = "fit"; panel.alignment = "center"; changed(panel); }
        if ([68,78].indexOf(panel.height) >= 0 || (version === 6 && panel.height === 100)) { panel.height = 84; changed(panel); }
        if (options.layout === "mac" || options.layout === "windows") {
            var windows = options.layout === "windows";
            panel.location = "bottom"; panel.height = windows ? 56 : 84;
            panel.floating = !windows; panel.lengthMode = windows ? "fill" : "fit";
            panel.alignment = "center"; panel.hiding = windows ? "none" : "dodgewindows";
            panel.opacity = "translucent";
            dock.currentConfigGroup = ["General"]; dock.writeConfig("layout", options.layout);
            panel.currentConfigGroup = ["Aether"]; panel.writeConfig("selectedLayout", options.layout);
            if (windows) {
                var left = widgets(panel).filter(function(item) { item.currentConfigGroup=["Aether"]; return item.readConfig("windowsSpacer", "") === "left"; })[0];
                if (!left) {
                    left = add(panel,"org.kde.plasma.panelspacer", get(panel,"org.aetheros.launchpad"));
                    left.currentConfigGroup=["General"]; left.writeConfig("expanding",true);
                    left.currentConfigGroup=["Aether"]; left.writeConfig("windowsAdded",true); left.writeConfig("windowsSpacer","left");
                }
                var right = widgets(panel).filter(function(item) { item.currentConfigGroup=["Aether"]; return item.readConfig("windowsSpacer", "") === "right"; })[0];
                if (!right) {
                    right = add(panel,"org.kde.plasma.panelspacer", get(panel,"org.aetheros.quickcenter") || get(panel,"org.kde.plasma.systemtray"));
                    right.currentConfigGroup=["General"]; right.writeConfig("expanding",true);
                    right.currentConfigGroup=["Aether"]; right.writeConfig("windowsAdded",true); right.writeConfig("windowsSpacer","right");
                }
                ["org.aetheros.quickcenter","org.kde.plasma.systemtray","org.kde.plasma.digitalclock"].forEach(function(type) {
                    if (get(panel,type)) return;
                    var item = add(panel,type);
                    if (type === "org.kde.plasma.digitalclock") setClock(item);
                    item.currentConfigGroup = ["Aether"]; item.writeConfig("windowsAdded",true);
                });
            } else {
                widgets(panel).forEach(function(item) {
                    item.currentConfigGroup = ["Aether"];
                    if (item.readConfig("windowsAdded",false) === true) item.remove();
                });
            }
            changed(panel);
        }
    }
    panel.currentConfigGroup = ["Aether"]; panel.writeConfig("role",role); panel.writeConfig("layoutVersion",7);
});
if (AETHER_APPLY) {
    // Restore only the known single-menu Aether layout, never a custom desktop.
    // The existing menu is retained, and all launchers/other panels are untouched.
    if (result.otherPanels === 0 && options.layout !== "windows") {
        inventory.filter(function(entry) { return entry.role === "menu"; }).forEach(function(entry) {
            var hasDock = inventory.some(function(other) {
                return other.role === "dock" && other.panel.screen === entry.panel.screen;
            });
            if (!hasDock) restoreMissingDock(entry.panel.screen);
        });
    }
    if (options.layout === "windows") {
        inventory.forEach(function(entry) {
            if (entry.role !== "menu") return;
            var panel = entry.panel;
            if (widgets(panel).some(function(widget) { return ownedTypes.indexOf(widget.type) < 0; })) {
                result.preservedMenus.push(panel.id); return;
            }
            var dock = inventory.filter(function(other) { return other.role === "dock" && other.panel.screen === panel.screen; })[0];
            if (!dock) return;
            var launch = get(panel,"org.aetheros.launchpad"); launch.currentConfigGroup = ["General"];
            var clock = get(panel,"org.kde.plasma.digitalclock"); clock.currentConfigGroup = ["Appearance"];
            var stored = {favorites: launch.readConfig("favorites",[]), clock:{}, height:panel.height};
            ["showSeconds","showDate","dateFormat","customDateFormat","dateDisplayFormat","use24hFormat","autoFontAndSize","fontSize"].forEach(function(key) { stored.clock[key] = clock.readConfig(key,""); });
            dock.panel.currentConfigGroup = ["Aether"]; dock.panel.writeConfig("savedMenu",JSON.stringify(stored));
            panel.remove(); changed(panel);
        });
    }
    if (options.layout === "mac") {
        inventory.forEach(function(entry) {
            if (entry.role !== "dock" || inventory.some(function(other) { return other.role === "menu" && other.panel.screen === entry.panel.screen; })) return;
            var created = menu(entry.panel.screen);
            entry.panel.currentConfigGroup = ["Aether"];
            var saved = {};
            try { saved = JSON.parse(entry.panel.readConfig("savedMenu","{}")); } catch(error) {}
            if (saved.favorites && saved.favorites.length) {
                var launch = get(created,"org.aetheros.launchpad"); launch.currentConfigGroup = ["General"]; launch.writeConfig("favorites",pins(saved.favorites));
            }
            if (saved.clock) {
                var clock = get(created,"org.kde.plasma.digitalclock"); clock.currentConfigGroup = ["Appearance"];
                Object.keys(saved.clock).forEach(function(key) { if (saved.clock[key] !== "") clock.writeConfig(key,saved.clock[key]); });
            }
            if (saved.height >= 30 && saved.height <= 200) created.height = saved.height;
        });
    }
    if (typeof options.stage === "boolean") {
        // KWin owns the live preview rail on each output. Remove the earlier
        // icon-only stock rail so enabling Stage never draws two sidebars.
        // A panel containing any user-added widget is deliberately preserved.
        inventory.forEach(function(entry) {
            if (entry.role !== "stage") return;
            var owned = widgets(entry.panel).every(function(widget) { return widget.type === "org.aetheros.stage"; });
            if (owned) { entry.panel.remove(); changed(entry.panel); }
        });
    }
}
print(JSON.stringify(result));
