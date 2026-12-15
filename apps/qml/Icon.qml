import QtQuick
import QtQuick.Window

Image {
    property string name: "preferences-system"
    property color tint: backend.colors.secondary
    readonly property var symbols: ["view-grid", "applications-all", "system-software-install", "preferences-system", "battery", "preferences-system-power-management", "utilities-system-monitor", "drive-harddisk", "media-flash-sd-mmc", "system-software-update", "view-refresh", "preferences-desktop-theme", "security-high", "security-medium", "help-about", "help-contents", "input-gaming", "document-revert", "recovery", "edit-find", "network-wireless", "preferences-system-bluetooth", "audio-volume-high", "audio-volume-muted", "brightness-high", "brightness-low", "weather-clear-night", "system-suspend", "system-lock-screen", "system-reboot", "system-shutdown", "system-file-manager", "folder", "document-save", "download", "check", "dialog-ok", "go-next", "go-up", "computer", "video-display", "edit-delete", "dialog-warning", "network-server", "window-close", "go-previous", "view-list-details", "sidebar-show", "view-more", "edit-copy", "edit-cut", "edit-paste", "folder-new", "user-home", "user-desktop", "folder-download", "folder-documents", "folder-pictures", "folder-music", "folder-videos", "drive-removable-media", "utilities-terminal", "preferences-desktop-wallpaper", "gwenview", "elisa", "haruna"]
    source: symbols.indexOf(name) >= 0 ? "image://symbols/" + String(tint).replace("#", "") + "/" + name : "image://icons/" + backend.theme + "/" + name
    sourceSize.width: Math.ceil(Math.max(22, width) * Screen.devicePixelRatio)
    sourceSize.height: Math.ceil(Math.max(22, height) * Screen.devicePixelRatio)
    fillMode: Image.PreserveAspectFit
    width: 22
    height: 22
    smooth: true
}
