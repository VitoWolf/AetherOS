import QtQuick
import QtQuick.Window

Item {
    id: icon
    property string name: "preferences-system"
    property color tint: backend.colors.secondary
    readonly property var symbols: ["view-grid", "applications-all", "system-software-install", "preferences-system", "battery", "preferences-system-power-management", "utilities-system-monitor", "drive-harddisk", "media-flash-sd-mmc", "system-software-update", "view-refresh", "preferences-desktop-theme", "security-high", "security-medium", "help-about", "help-contents", "input-gaming", "document-revert", "recovery", "edit-find", "network-wireless", "preferences-system-bluetooth", "audio-volume-high", "audio-volume-muted", "brightness-high", "brightness-low", "weather-clear-night", "system-suspend", "system-lock-screen", "system-reboot", "system-shutdown", "system-file-manager", "folder", "document-save", "download", "check", "dialog-ok", "go-next", "go-up", "computer", "video-display", "edit-delete", "dialog-warning", "network-server", "window-close", "go-previous", "view-list-details", "sidebar-show", "view-more", "edit-copy", "edit-cut", "edit-paste", "folder-new", "user-home", "user-desktop", "folder-download", "folder-documents", "folder-pictures", "folder-music", "folder-videos", "drive-removable-media", "utilities-terminal", "preferences-desktop-wallpaper", "gwenview", "elisa", "haruna"]
    // Image's intrinsic dimensions are read-only device-pixel results. Keep
    // layout hints on an outer item so fractional DPI cannot grow the layout.
    implicitWidth: 22
    implicitHeight: 22
    width: implicitWidth
    height: implicitHeight
    Image {
        anchors.fill: parent
        source: icon.symbols.indexOf(icon.name) >= 0 ? "image://symbols/" + String(icon.tint).replace("#", "") + "/" + icon.name : "image://icons/" + backend.theme + "/" + icon.name
        sourceSize.width: Math.ceil(Math.max(22, icon.width) * Screen.devicePixelRatio)
        sourceSize.height: Math.ceil(Math.max(22, icon.height) * Screen.devicePixelRatio)
        fillMode: Image.PreserveAspectFit
        smooth: true
    }
}
