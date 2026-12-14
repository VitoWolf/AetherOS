/* SPDX-License-Identifier: GPL-3.0-or-later
 * Called only by aether-desktop-migrate after a private backup. AETHER_APPLY
 * is supplied as a boolean by that helper. The same script supports read-only
 * discovery, so unknown layouts never become a reason to reset a user's home.
 */
var aetherPanelList = panels();
var aetherResult = {recognized: [], changed: [], otherPanels: 0};

for (var aetherIndex = 0; aetherIndex < aetherPanelList.length; aetherIndex++) {
    var aetherPanel = aetherPanelList[aetherIndex];
    var aetherWidgets = aetherPanel.widgetIds.map(function(id) { return aetherPanel.widgetById(id); });
    var aetherTypes = aetherWidgets.map(function(widget) { return widget.type; });
    var aetherLegacyControls = aetherWidgets.filter(function(widget) {
        if (widget.type !== "org.kde.plasma.icon") return false;
        widget.currentConfigGroup = ["General"];
        return String(widget.readConfig("url", "")) === "file:///usr/share/applications/org.aetheros.Control.desktop";
    });
    aetherPanel.currentConfigGroup = ["Aether"];
    var aetherMarked = String(aetherPanel.readConfig("role", "")) === "menu";
    var aetherLegacy = aetherPanel.location === "top"
        && aetherTypes.indexOf("org.kde.plasma.kickoff") !== -1
        && aetherTypes.indexOf("org.kde.plasma.appmenu") !== -1
        && aetherTypes.indexOf("org.kde.plasma.systemtray") !== -1
        && aetherTypes.indexOf("org.kde.plasma.digitalclock") !== -1
        && (aetherTypes.indexOf("org.aetheros.island") !== -1 || aetherLegacyControls.length > 0);
    if (!aetherMarked && !aetherLegacy) {
        aetherResult.otherPanels++;
        continue;
    }

    var aetherHasCenter = aetherTypes.indexOf("org.aetheros.quickcenter") !== -1;
    aetherResult.recognized.push({id: aetherPanel.id, screen: aetherPanel.screen,
                                 hasQuickCenter: aetherHasCenter, widgets: aetherTypes});
    if (!AETHER_APPLY) continue;

    if (!aetherHasCenter) {
        var aetherCenter = aetherPanel.addWidget("org.aetheros.quickcenter");
        if (!aetherCenter) throw new Error("Impossibile aggiungere Aether Centro rapido");
        if (aetherLegacyControls.length > 0) {
            // Replace only the exact old Aether shortcut; never another icon
            // widget, user launcher, tray, dock or application menu.
            aetherCenter.index = aetherLegacyControls[0].index;
            aetherLegacyControls[0].remove();
        } else {
            for (var aetherClockIndex = 0; aetherClockIndex < aetherWidgets.length; aetherClockIndex++) {
                if (aetherWidgets[aetherClockIndex].type === "org.kde.plasma.digitalclock") {
                    aetherCenter.index = aetherWidgets[aetherClockIndex].index;
                    break;
                }
            }
        }
        aetherResult.changed.push(aetherPanel.id);
    }
    aetherPanel.currentConfigGroup = ["Aether"];
    aetherPanel.writeConfig("role", "menu");
    aetherPanel.writeConfig("layoutVersion", 3);
}
print(JSON.stringify(aetherResult));
