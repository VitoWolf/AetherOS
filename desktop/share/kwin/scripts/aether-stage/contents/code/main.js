/* SPDX-License-Identifier: GPL-3.0-or-later
 * Event-driven Stage controller for KWin 6.3. The declarative entry supplies
 * Workspace.windows, Qt.rect and real compositor thumbnails. No polling.
 */
function railGeometry(area, contentHeight) {
    // Keep the entire standalone QWindow inside its output, including outputs
    // to the left/above the primary screen. Hiding never changes these bounds.
    var margin = Math.min(8, area.width / 4, area.height / 4);
    var width = Math.min(area.width - margin * 2, 160, Math.max(112, area.width * 0.14));
    var height = Math.min(area.height - margin * 2, Math.max(100, area.height - 140), 30 + contentHeight);
    return {x: area.x + margin, y: area.y + Math.round((area.height - height) / 2), width: width, height: height};
}

function createController(environment) {
    "use strict";
    var workspace = environment.workspace;
    var listWindows = environment.windows || function() { return workspace.windowList(); };
    var connections = [];
    var records = Object.create(null);
    var observed = Object.create(null);
    var memberships = Object.create(null);
    var heldApplications = Object.create(null);
    var recent = Object.create(null);
    var activation = Object.create(null);
    var sequence = 0;
    var enabled = false;
    var updating = false;
    var disposed = false;

    function connect(signal, callback) {
        if (!signal || !signal.connect) return;
        signal.connect(callback);
        var connection = {signal: signal, callback: callback};
        connections.push(connection);
        return connection;
    }
    function disconnect(connection) {
        if (!connection) return;
        try { if (connection.signal.disconnect) connection.signal.disconnect(connection.callback); } catch(error) {}
        var index = connections.indexOf(connection);
        if (index >= 0) connections.splice(index, 1);
    }
    function notify() {
        if (!updating && !disposed && environment.changed) environment.changed();
    }
    function id(window) { return String(window.internalId); }
    function app(window) { return String(window.desktopFileName || window.resourceClass || id(window)); }
    function outputId(output) { return String(output && output.name || output); }
    function location(window) {
        return JSON.stringify([outputId(window.output), !!window.onAllDesktops,
            Array.prototype.map.call(window.desktops, function(desktop) { return String(desktop && desktop.id || desktop); }).sort(),
            Array.prototype.slice.call(window.activities).sort()]);
    }
    function scope(output) {
        var desktop = workspace.currentDesktop;
        return JSON.stringify([outputId(output), String(desktop && desktop.id || desktop), String(workspace.currentActivity)]);
    }
    function rectangle(value) {
        return environment.rectangle ? environment.rectangle(value.x, value.y, value.width, value.height)
            : {x: value.x, y: value.y, width: value.width, height: value.height};
    }
    function sameRect(a, b) {
        return a && b && Math.abs(a.x-b.x) < 2 && Math.abs(a.y-b.y) < 2
            && Math.abs(a.width-b.width) < 2 && Math.abs(a.height-b.height) < 2;
    }
    function trackable(window) {
        return window && !window.deleted && window.normalWindow && !window.transient
            && !window.dialog && !window.skipTaskbar;
    }
    function eligible(window) {
        return trackable(window) && !window.keepAbove && !window.fullScreen && window.minimizable;
    }
    function current(window) {
        return (window.onAllDesktops || Array.prototype.indexOf.call(window.desktops, workspace.currentDesktop) >= 0)
            && (!window.activities.length || Array.prototype.indexOf.call(window.activities, workspace.currentActivity) >= 0);
    }
    function resolve(window) {
        for (var depth = 0; window && window.transientFor && depth < 8; depth++) window = window.transientFor;
        return window;
    }
    function groupKey(window) {
        var map = memberships[scope(window.output)];
        return map && map[app(window)] || app(window);
    }
    function held(window) {
        var map = heldApplications[scope(window.output)];
        return !!(map && map[app(window)]);
    }
    function record(window) {
        var key = id(window);
        if (!records[key]) records[key] = {window: window, location: location(window), minimizedByStage: false,
            geometry: null, assigned: null, userGeometry: false};
        return records[key];
    }
    function release(state) {
        var window = state.window;
        if (!window || window.deleted) return;
        if (state.minimizedByStage) {
            state.minimizedByStage = false;
            window.minimized = false;
        }
        if (state.geometry && !state.userGeometry && !window.fullScreen
                && window.maximizeMode === 0 && !window.tile && sameRect(window.frameGeometry, state.assigned))
            window.frameGeometry = rectangle(state.geometry);
        state.geometry = null;
        state.assigned = null;
    }
    function arrange(window, state) {
        if (state.geometry || !window.moveable || !window.resizeable || window.maximizeMode !== 0 || window.tile) return;
        // PlacementArea is per-output. WorkArea spans all outputs in KWin 6.3.
        var area = workspace.clientArea(environment.KWin.PlacementArea, window);
        if (area.width < 700 || area.height < 500) return;
        var before = rectangle(window.frameGeometry);
        var gutter = Math.min(174, Math.floor(area.width * 0.16));
        var width = Math.min(before.width, area.width - gutter - 28);
        var height = Math.min(before.height, area.height - 32);
        if (width < window.minSize.width || height < window.minSize.height) return;
        var target = rectangle({x: Math.round(area.x + gutter + (area.width - gutter - width) / 2),
            y: Math.round(area.y + (area.height - height) / 2), width: width, height: height});
        state.geometry = before;
        state.assigned = target;
        window.frameGeometry = target;
    }
    function focus(original) {
        var window = resolve(original);
        if (!enabled || updating || !eligible(window) || !current(window)) { notify(); return; }
        updating = true;
        try {
            var group = groupKey(window);
            var key = scope(window.output);
            recent[key] = (recent[key] || []).filter(function(value) { return value !== group; });
            recent[key].unshift(group);
            activation[id(window)] = ++sequence;
            listWindows().forEach(function(other) {
                if (!eligible(other) || !current(other) || other.output !== window.output) return;
                var state = record(other);
                if (groupKey(other) === group || held(other)) {
                    if (state.minimizedByStage) {
                        state.minimizedByStage = false;
                        other.minimized = false;
                    }
                    if (!other.minimized) arrange(other, state);
                } else if (!other.minimized) {
                    state.minimizedByStage = true;
                    other.minimized = true;
                }
            });
        } finally { updating = false; }
        notify();
    }
    function restore() {
        updating = true;
        try {
            Object.keys(records).forEach(function(key) { release(records[key]); });
            records = Object.create(null);
        } finally { updating = false; }
        notify();
    }
    function configure() {
        var next = environment.readConfig("active", false) === true;
        if (enabled === next) { notify(); return; }
        enabled = next;
        if (!enabled) restore();
        else focus(workspace.activeWindow);
    }
    function groups(output) {
        if (!enabled || !output) return [];
        var map = Object.create(null);
        var active = resolve(workspace.activeWindow);
        listWindows().forEach(function(window) {
            if (!trackable(window) || !current(window) || window.output !== output) return;
            var key = groupKey(window);
            if (!map[key]) map[key] = {key: key, windows: [], applications: [], active: false, held: false};
            var group = map[key];
            group.windows.push(window);
            if (group.applications.indexOf(app(window)) < 0) group.applications.push(app(window));
            group.active = group.active || active === window;
            group.held = group.held || held(window);
        });
        var order = recent[scope(output)] || [];
        return Object.keys(map).map(function(key) {
            var group = map[key];
            group.windows.sort(function(a,b) { return (activation[id(b)] || 0) - (activation[id(a)] || 0); });
            return group;
        }).sort(function(a,b) {
            var ai = order.indexOf(a.key), bi = order.indexOf(b.key);
            return (ai < 0 ? 100000 : ai) - (bi < 0 ? 100000 : bi);
        });
    }
    function activate(key, output) {
        var group = groups(output).filter(function(item) { return item.key === key; })[0];
        if (!group || !group.windows.length) return;
        var window = group.windows[0];
        // Explicit selection may restore a manually minimized window. Merely
        // switching another group never restores a pre-minimized window.
        record(window).minimizedByStage = false;
        window.minimized = false;
        workspace.activeWindow = window;
        focus(window);
    }
    function join(key, output) {
        var window = resolve(workspace.activeWindow);
        if (!eligible(window) || !current(window) || window.output !== output) return;
        var target = groupKey(window);
        var source = groups(output).filter(function(item) { return item.key === key; })[0];
        if (!source || key === target) return;
        var map = memberships[scope(output)] || (memberships[scope(output)] = Object.create(null));
        source.applications.forEach(function(application) { map[application] = target; });
        focus(window);
    }
    function split(key, output) {
        var source = groups(output).filter(function(item) { return item.key === key; })[0];
        var map = memberships[scope(output)];
        if (!source || !map) return;
        source.applications.forEach(function(application) { delete map[application]; });
        focus(workspace.activeWindow);
    }
    function toggleHeld(key, output) {
        var source = groups(output).filter(function(item) { return item.key === key; })[0];
        if (!source) return;
        var map = heldApplications[scope(output)] || (heldApplications[scope(output)] = Object.create(null));
        source.applications.forEach(function(application) { map[application] = !source.held; });
        focus(workspace.activeWindow);
    }
    function holdCurrent() {
        var window = resolve(workspace.activeWindow);
        if (enabled && eligible(window)) toggleHeld(groupKey(window), window.output);
    }
    function next() {
        var window = resolve(workspace.activeWindow);
        if (!enabled || !window) return;
        var list = groups(window.output);
        for (var i = 0; i < list.length; i++) {
            if (!list[i].active) { activate(list[i].key, window.output); return; }
        }
    }
    function relocated(window) {
        var state = records[id(window)];
        if (state && !updating && state.location !== location(window)) {
            // Do not snap a user-moved window into its old monitor/desktop.
            state.userGeometry = true;
            updating = true;
            try { release(state); delete records[id(window)]; }
            finally { updating = false; }
        }
        focus(workspace.activeWindow);
    }
    function observe(window) {
        if (!window || observed[id(window)]) return;
        var listeners = observed[id(window)] = [];
        function listen(signal, callback) { listeners.push(connect(signal, callback)); }
        listen(window.frameGeometryChanged, function() {
            var state = records[id(window)];
            if (state && state.assigned && !updating && (window.move || window.resize)) state.userGeometry = true;
        });
        listen(window.minimizedChanged, function() {
            var state = records[id(window)];
            if (state && !updating) state.minimizedByStage = false;
            notify();
        });
        [window.outputChanged, window.desktopsChanged, window.activitiesChanged].forEach(function(signal) {
            listen(signal, function() { relocated(window); });
        });
        [window.captionChanged, window.desktopFileNameChanged, window.fullScreenChanged,
            window.keepAboveChanged].forEach(function(signal) { listen(signal, notify); });
    }
    listWindows().forEach(observe);
    connect(workspace.windowAdded, function(window) { observe(window); notify(); });
    connect(workspace.windowRemoved, function(window) {
        (observed[id(window)] || []).forEach(disconnect);
        delete records[id(window)]; delete observed[id(window)]; delete activation[id(window)]; notify();
    });
    connect(workspace.windowActivated, focus);
    connect(workspace.currentDesktopChanged, function() { focus(workspace.activeWindow); });
    connect(workspace.currentActivityChanged, function() { focus(workspace.activeWindow); });
    connect(workspace.screensChanged, function() { focus(workspace.activeWindow); });
    connect(environment.options.configChanged, configure);
    if (environment.registerShortcut) {
        environment.registerShortcut("AetherStageHold", "Aether Stage: mantieni l'app in tutti i gruppi", "Meta+Ctrl+G", holdCurrent);
        environment.registerShortcut("AetherStageNext", "Aether Stage: gruppo precedente", "Meta+Ctrl+Tab", next);
    }
    configure();
    return {groups: groups, activate: activate, join: join, split: split, toggleHeld: toggleHeld,
        holdCurrent: holdCurrent, next: next, enabled: function() { return enabled; },
        dispose: function() {
            disposed = true;
            connections.slice().forEach(disconnect);
            restore();
        }};
}

// Importing in QML has no global side effects. Keep the standalone entry for
// the existing isolated JS/compositor probes and compatibility tools.
if (typeof workspace !== "undefined") createController({workspace: workspace, options: options,
    KWin: KWin, readConfig: readConfig, registerShortcut: registerShortcut});
