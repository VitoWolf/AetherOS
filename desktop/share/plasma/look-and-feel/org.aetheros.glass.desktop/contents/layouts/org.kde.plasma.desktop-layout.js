/* SPDX-License-Identifier: GPL-3.0-or-later
 * Aether's initial layout. Runs only for an initial session or when the user
 * explicitly requests the global theme's layout; it never resets a live user's
 * widgets at subsequent login.
 */
var aetherScreens = Math.max(1, screenCount);

for (var screenIndex = 0; screenIndex < aetherScreens; screenIndex++) {
    var desktop = desktopForScreen(screenIndex);
    if (desktop) {
        desktop.wallpaperPlugin = "org.kde.image";
        desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
        desktop.writeConfig("Image", "file:///usr/share/wallpapers/Aether/contents/images/3840x2160.svg");
        desktop.currentConfigGroup = ["General"];
        desktop.writeConfig("showToolbox", false);
        // Plasma Desktop 6 defaults to org.kde.plasma.folder. Its desktop:/
        // URL resolves the real localized XDG desktop folder (including Live).
        desktop.writeConfig("url", "desktop:/");
    }

    var menuBar = new Panel;
    menuBar.screen = screenIndex;
    menuBar.location = "top";
    menuBar.height = 38;
    menuBar.floating = false;
    menuBar.lengthMode = "fill";
    menuBar.hiding = "none";
    menuBar.opacity = "translucent";
    menuBar.currentConfigGroup = ["Aether"];
    menuBar.writeConfig("role", "menu");
    menuBar.writeConfig("layoutVersion", 5);

    var menu = menuBar.addWidget("org.aetheros.launchpad");
    menu.currentConfigGroup = ["General"];
    menu.writeConfig("icon", "aether");
    menu.writeConfig("favorites", ["org.aetheros.Control.desktop", "org.aetheros.Files.desktop",
                                   "firefox-esr.desktop", "org.aetheros.Terminal.desktop",
                                   "org.kde.discover.desktop", "systemsettings.desktop"]);

    // Global application menus remain the real application's actions. Apps that
    // do not export a menu simply leave this area empty.
    menuBar.addWidget("org.aetheros.activeapp");
    menuBar.addWidget("org.kde.plasma.appmenu");
    var leftSpacer = menuBar.addWidget("org.kde.plasma.panelspacer");
    leftSpacer.currentConfigGroup = ["General"];
    leftSpacer.writeConfig("expanding", true);

    // One instance uses the native MPRIS D-Bus model. No shell process, audio
    // analyser, lyric fetcher or render timer is kept running in the panel.
    if (screenIndex === 0) {
        menuBar.addWidget("org.aetheros.island");
    }

    var tray = menuBar.addWidget("org.kde.plasma.systemtray");
    // The visible applet owns a private containment; tray settings live on that
    // containment, not on the wrapper applet's Configuration/General group.
    tray.currentConfigGroup = [];
    var trayContainment = desktopById(Number(tray.readConfig("SystrayContainmentId", -1)));
    if (trayContainment) {
        var trayItems = ["org.kde.plasma.bluetooth", "org.kde.plasma.keyboardlayout",
                         "org.kde.plasma.devicenotifier", "org.kde.plasma.cameraindicator",
                         "org.kde.plasma.clipboard", "org.kde.plasma.battery",
                         "org.kde.plasma.brightness", "org.kde.plasma.keyboardindicator",
                         "org.kde.plasma.manage-inputmethod", "org.kde.plasma.notifications",
                         "org.kde.plasma.volume", "org.kde.plasma.networkmanagement",
                         "org.kde.kscreen"];
        trayContainment.currentConfigGroup = ["General"];
        trayContainment.writeConfig("knownItems", trayItems.concat(["org.kde.kdeconnect", "org.kde.plasma.mediacontroller"]));
        trayContainment.writeConfig("extraItems", trayItems);
        trayContainment.writeConfig("showAllItems", false);
        trayContainment.writeConfig("hiddenItems", ["org.kde.plasma.clipboard", "org.kde.plasma.volume", "org.kde.plasma.brightness", "org.kde.plasma.bluetooth"]);
        trayContainment.writeConfig("shownItems", ["org.kde.plasma.battery", "org.kde.plasma.networkmanagement",
                                                  "org.kde.plasma.notifications"]);
    }

    menuBar.addWidget("org.aetheros.quickcenter");

    var clock = menuBar.addWidget("org.kde.plasma.digitalclock");
    clock.currentConfigGroup = ["Appearance"];
    clock.writeConfig("showSeconds", 0);
    clock.writeConfig("showDate", true);
    clock.writeConfig("dateFormat", "custom");
    clock.writeConfig("customDateFormat", "ddd d MMM");
    clock.writeConfig("dateDisplayFormat", 1);
    clock.writeConfig("use24hFormat", 2);
    clock.writeConfig("autoFontAndSize", false);
    clock.writeConfig("fontSize", 10);

    var dock = new Panel;
    dock.screen = screenIndex;
    dock.location = "bottom";
    dock.height = 100;
    dock.floating = true;
    dock.lengthMode = "fit";
    dock.alignment = "center";
    dock.hiding = "dodgewindows";
    dock.opacity = "translucent";
    dock.currentConfigGroup = ["Aether"];
    dock.writeConfig("role", "dock");
    dock.writeConfig("layoutVersion", 5);

    dock.addWidget("org.aetheros.launchpad");

    var tasks = dock.addWidget("org.aetheros.dock");
    tasks.currentConfigGroup = ["General"];
    tasks.writeConfig("launchers", ["applications:org.aetheros.Files.desktop",
                                    "applications:firefox-esr.desktop",
                                    "applications:org.aetheros.Terminal.desktop",
                                    "applications:org.kde.gwenview.desktop",
                                    "applications:org.kde.discover.desktop",
                                    "applications:org.aetheros.Control.desktop"]);
    tasks.writeConfig("showOnlyCurrentScreen", true);
    tasks.writeConfig("showOnlyCurrentDesktop", false);
    tasks.writeConfig("magnification", true);
    tasks.writeConfig("interactionDuration", 150);
    tasks.writeConfig("layout", "mac");
}
