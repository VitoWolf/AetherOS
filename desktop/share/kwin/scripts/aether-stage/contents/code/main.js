/* SPDX-License-Identifier: GPL-3.0-or-later
 * Aether Stage for KWin 6.3. No polling, simulated windows or idle animation.
 * Focus a group in the native sidebar/dock/Alt+Tab: other application groups
 * on that output and virtual desktop are minimized. Only Stage-owned changes
 * are reversed. Pre-minimized windows, dialogs and other desktops stay intact.
 */
(function () {
    "use strict";
    var enabled = false;
    var updating = false;
    var records = {};
    var heldApplications = {};
    var recent = [];

    function id(window) { return String(window.internalId); }
    function app(window) { return String(window.desktopFileName || window.resourceClass || id(window)); }
    function rectangle(value) { return {x: value.x, y: value.y, width: value.width, height: value.height}; }
    function sameRect(a, b) { return a && b && Math.abs(a.x-b.x) < 2 && Math.abs(a.y-b.y) < 2 && Math.abs(a.width-b.width) < 2 && Math.abs(a.height-b.height) < 2; }
    function eligible(window) {
        return window && !window.deleted && window.normalWindow && !window.transient && !window.dialog
            && !window.skipTaskbar && !window.keepAbove && !window.fullScreen && window.minimizable;
    }
    function current(window) {
        return (window.onAllDesktops || window.desktops.indexOf(workspace.currentDesktop) >= 0)
            && (!window.activities.length || window.activities.indexOf(workspace.currentActivity) >= 0);
    }
    function record(window) {
        var key = id(window);
        if (!records[key]) records[key] = {window: window, minimizedByStage: false,
            geometry: null, assigned: null, userGeometry: false};
        return records[key];
    }
    function arrange(window, state) {
        if (state.geometry || !window.moveable || !window.resizeable || window.maximizeMode !== 0 || window.tile) return;
        var area = workspace.clientArea(KWin.WorkArea, window);
        if (area.width < 700 || area.height < 500) return;
        var before = rectangle(window.frameGeometry);
        var gutter = Math.min(120, Math.floor(area.width * 0.1));
        var width = Math.min(before.width, area.width - gutter - 36);
        var height = Math.min(before.height, area.height - 44);
        if (width < window.minSize.width || height < window.minSize.height) return;
        var target = {x: Math.round(area.x + gutter + (area.width - gutter - width) / 2),
            y: Math.round(area.y + (area.height - height) / 2), width: width, height: height};
        state.geometry = before;
        state.assigned = target;
        window.frameGeometry = target;
    }
    function focus(window) {
        if (!enabled || updating || !eligible(window) || !current(window)) return;
        updating = true;
        try {
            var application = app(window);
            recent = recent.filter(function(key) { return key !== application; });
            recent.unshift(application);
            workspace.windowList().forEach(function(other) {
                if (!eligible(other) || !current(other) || other.output !== window.output) return;
                var state = record(other);
                if (app(other) === application || heldApplications[app(other)]) {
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
    }
    function restore() {
        updating = true;
        try {
            Object.keys(records).forEach(function(key) {
                var state = records[key];
                var window = state.window;
                if (!window || window.deleted) return;
                if (state.minimizedByStage) window.minimized = false;
                if (state.geometry && !state.userGeometry && !window.fullScreen && window.maximizeMode === 0 && sameRect(window.frameGeometry, state.assigned))
                    window.frameGeometry = state.geometry;
            });
            records = {};
            heldApplications = {};
            recent = [];
        } finally { updating = false; }
    }
    function configure() {
        var next = readConfig("active", false) === true;
        if (enabled === next) return;
        enabled = next;
        if (!enabled) restore();
        else focus(workspace.activeWindow);
    }
    function observe(window) {
        window.frameGeometryChanged.connect(function() {
            var state = records[id(window)];
            if (state && state.assigned && !updating && !sameRect(window.frameGeometry, state.assigned)) state.userGeometry = true;
        });
        window.minimizedChanged.connect(function() {
            var state = records[id(window)];
            if (state && !updating) state.minimizedByStage = false;
        });
    }
    workspace.windowList().forEach(observe);
    workspace.windowAdded.connect(function(window) { observe(window); });
    workspace.windowRemoved.connect(function(window) { delete records[id(window)]; });
    workspace.windowActivated.connect(focus);
    workspace.currentDesktopChanged.connect(function() { focus(workspace.activeWindow); });
    workspace.currentActivityChanged.connect(function() { focus(workspace.activeWindow); });
    options.configChanged.connect(configure);
    registerShortcut("AetherStageHold", "Aether Stage: mantieni l'app in tutti i gruppi", "Meta+Ctrl+G", function() {
        var window = workspace.activeWindow;
        if (!enabled || !eligible(window)) return;
        var key = app(window);
        heldApplications[key] = !heldApplications[key];
        focus(window);
    });
    registerShortcut("AetherStageNext", "Aether Stage: gruppo precedente", "Meta+Ctrl+Tab", function() {
        if (!enabled || recent.length < 2) return;
        var windows = workspace.windowList();
        for (var n = 1; n < recent.length; n++) {
            for (var i = 0; i < windows.length; i++) {
                if (eligible(windows[i]) && current(windows[i]) && app(windows[i]) === recent[n]) {
                    var state = record(windows[i]);
                    state.minimizedByStage = false;
                    windows[i].minimized = false;
                    workspace.activeWindow = windows[i];
                    return;
                }
            }
        }
    });
    configure();
}());
