/* SPDX-License-Identifier: GPL-3.0-or-later
 * Real asynchronous NetworkManager / BlueZ properties. Only user gestures
 * request state changes; absent hardware stays explicitly unavailable.
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
import org.kde.plasma.networkmanagement as Network
import org.kde.bluezqt as BluezQt
import org.kde.kcmutils as KCMUtils

RowLayout {
    id: connectionControls
    spacing: 10
    implicitHeight: 104
    Network.AvailableDevices { id: devices }
    Network.EnabledConnections { id: radios }
    Network.WirelessStatus { id: wireless }
    Network.Handler { id: handler }
    readonly property var adapter: BluezQt.Manager.usableAdapter || BluezQt.Manager.adapters[0] || null
    readonly property bool bluetoothOn: !!adapter && adapter.powered && !BluezQt.Manager.bluetoothBlocked

    component ConnectionTile: PlasmaComponents.AbstractButton {
        id: tile
        property string title
        property string detail
        property string symbol
        property bool on: false
        property bool available: true
        signal settingsRequested()
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.fillHeight: true
        implicitHeight: 104
        hoverEnabled: true
        Accessible.name: title + ": " + detail
        background: GlassSurface {
            highlighted: tile.on
            border.color: tile.activeFocus ? Kirigami.Theme.highlightColor : Qt.rgba(ink.r, ink.g, ink.b, 0.08)
        }
        contentItem: ColumnLayout {
            spacing: 7
            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 13
                Layout.rightMargin: 5
                Layout.topMargin: 10
                Rectangle {
                    width: 32; height: 32; radius: 16
                    color: tile.on ? Kirigami.Theme.highlightColor : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: 18; height: 18
                        source: tile.symbol
                        isMask: true
                        color: tile.on ? (Kirigami.Theme.backgroundColor.r < 0.4 ? "#101116" : "#ffffff") : Kirigami.Theme.textColor
                        opacity: tile.available ? 1 : 0.45
                    }
                }
                Item { Layout.fillWidth: true }
                SymbolButton {
                    icon.name: "go-next"
                    icon.color: Kirigami.Theme.textColor
                    flat: true
                    Accessible.name: i18n("Impostazioni %1", tile.title)
                    onClicked: tile.settingsRequested()
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 13
                Layout.rightMargin: 13
                Layout.bottomMargin: 10
                spacing: 2
                PlasmaComponents.Label { text: tile.title; font.pixelSize: 13; font.weight: Font.DemiBold }
                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    text: tile.detail
                    textFormat: Text.PlainText
                    font.pixelSize: 10
                    elide: Text.ElideRight
                    opacity: 0.65
                }
            }
        }
    }

    ConnectionTile {
        title: i18n("Wi-Fi")
        symbol: "network-wireless"
        available: devices.wirelessDeviceAvailable
        on: available && radios.wirelessEnabled
        detail: !available ? i18n("Non disponibile") : !radios.wirelessHwEnabled ? i18n("Bloccato dall’hardware")
            : !radios.wirelessEnabled ? i18n("Disattivato") : wireless.wifiSSID || i18n("Attivo · non connesso")
        onClicked: { if (available && radios.wirelessHwEnabled) handler.enableWireless(!radios.wirelessEnabled); }
        onSettingsRequested: KCMUtils.KCMLauncher.openSystemSettings("kcm_networkmanagement")
    }
    ConnectionTile {
        title: i18n("Bluetooth")
        symbol: "network-bluetooth"
        available: BluezQt.Manager.operational && BluezQt.Manager.adapters.length > 0
        on: connectionControls.bluetoothOn
        detail: !available ? i18n("Non disponibile") : on ? i18n("Attivo") : i18n("Disattivato")
        onClicked: {
            if (!available || !connectionControls.adapter) return;
            const enable = !connectionControls.bluetoothOn;
            if (enable) BluezQt.Manager.bluetoothBlocked = false;
            connectionControls.adapter.powered = enable;
        }
        onSettingsRequested: KCMUtils.KCMLauncher.openSystemSettings("kcm_bluetooth")
    }
}
