import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var controls: backend.controls
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "ESSENZIALI"; title: "Il tuo centro di controllo."; subtitle: "Piccoli gesti, tutto a portata di mano." }
    RowLayout {
        width: parent.width; spacing: 14
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 176
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 12
                RowLayout {
                    Rectangle { width: 44; height: 44; radius: 15; color: page.controls.wifiEnabled ? page.c.accentBg : page.c.surfaceRaised; Icon { anchors.centerIn: parent; name: "network-wireless"; tint: page.controls.wifiEnabled ? page.c.accent : page.c.secondary; width: 26; height: 26 } }
                    Item { Layout.fillWidth: true }
                    Toggle { checked: !!page.controls.wifiEnabled; enabled: !!page.controls.wifiSupported; Accessible.name: "Wi-Fi"; onClicked: backend.setWifi(checked) }
                }
                Text { text: "Wi-Fi e rete"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold }
                RowLayout {
                    Text { text: page.controls.networkState || "Stato non disponibile"; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    AButton { text: "Reti"; implicitHeight: 32; enabled: !!backend.actions.network; onClicked: backend.openAction("network") }
                }
            }
        }
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 176
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 12
                RowLayout {
                    Rectangle { width: 44; height: 44; radius: 15; color: page.controls.bluetoothEnabled ? page.c.accentBg : page.c.surfaceRaised; Icon { anchors.centerIn: parent; name: "preferences-system-bluetooth"; tint: page.controls.bluetoothEnabled ? page.c.accent : page.c.secondary; width: 26; height: 26 } }
                    Item { Layout.fillWidth: true }
                    Toggle { checked: !!page.controls.bluetoothEnabled; enabled: !!page.controls.bluetoothSupported; Accessible.name: "Bluetooth"; onClicked: backend.setBluetooth(checked) }
                }
                Text { text: "Bluetooth"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold }
                RowLayout {
                    Text { text: !page.controls.bluetoothSupported ? "Adattatore non disponibile" : !page.controls.bluetoothEnabled ? "Disattivato" : page.controls.bluetoothConnected > 0 ? page.controls.bluetoothConnected + " dispositivi connessi" : "Attivo · nessun dispositivo connesso"; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    AButton { text: "Dispositivi"; implicitHeight: 32; enabled: !!backend.actions.bluetooth; onClicked: backend.openAction("bluetooth") }
                }
            }
        }
    }
    RowLayout {
        width: parent.width; spacing: 14
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 228
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 13
                RowLayout {
                    Icon { name: page.controls.muted ? "audio-volume-muted" : "audio-volume-high"; tint: page.c.accent; Layout.preferredWidth: 25; Layout.preferredHeight: 25 }
                    Text { text: "Audio"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Text { text: page.controls.volumeSupported ? (page.controls.muted ? "Muto" : Math.round(volumeSlider.value) + "%") : "—"; color: page.c.secondary; font.pixelSize: 15 }
                }
                LevelSlider {
                    id: volumeSlider
                    Layout.fillWidth: true
                    value: page.controls.volume || 0; enabled: !!page.controls.volumeSupported
                    Accessible.name: "Volume di uscita"
                    onPressedChanged: if (!pressed) backend.setVolume(Math.round(value))
                    onMoved: if (!pressed) backend.setVolume(Math.round(value))
                }
                Text { text: page.controls.volumeSupported ? "Volume dell'uscita audio predefinita" : "Uscita audio non disponibile"; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                RowLayout {
                    AButton { text: page.controls.muted ? "Riattiva" : "Silenzia"; enabled: !!page.controls.volumeSupported; implicitHeight: 34; onClicked: backend.toggleMute() }
                    Item { Layout.fillWidth: true }
                    AButton { text: "Uscite"; enabled: !!backend.actions.audio; implicitHeight: 34; onClicked: backend.openAction("audio") }
                }
            }
        }
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 228
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 13
                RowLayout {
                    Icon { name: "brightness-high"; tint: page.c.amber; Layout.preferredWidth: 25; Layout.preferredHeight: 25 }
                    Text { text: "Luminosità"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Text { text: page.controls.brightnessSupported ? Math.round(brightnessSlider.value) + "%" : "—"; color: page.c.secondary; font.pixelSize: 15 }
                }
                LevelSlider {
                    id: brightnessSlider
                    Layout.fillWidth: true
                    from: 1; value: page.controls.brightness || 50; enabled: !!page.controls.brightnessSupported
                    Accessible.name: "Luminosità dello schermo"
                    onPressedChanged: if (!pressed) backend.setBrightness(Math.round(value))
                    onMoved: if (!pressed) backend.setBrightness(Math.round(value))
                }
                Text { text: page.controls.brightnessSupported ? "Luminosità del pannello integrato" : "Regolazione non esposta dallo schermo"; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                RowLayout {
                    AButton { text: "Luce notturna"; enabled: !!backend.actions.nightlight; implicitHeight: 34; onClicked: backend.openAction("nightlight") }
                    Item { Layout.fillWidth: true }
                    AButton { text: "Schermi"; enabled: !!backend.actions.display; implicitHeight: 34; onClicked: backend.openAction("display") }
                }
            }
        }
    }
    GridLayout {
        width: parent.width; columns: 3; columnSpacing: 12; rowSpacing: 12
        ActionTile { text: "Blocca sessione"; iconName: "system-lock-screen"; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: backend.sessionAction("lock") }
        ActionTile { text: "Sospendi"; iconName: "system-suspend"; accent: page.c.violet; Layout.fillWidth: true; Layout.preferredWidth: 1; enabled: (((backend.power.sleep || {}).kernel_states || []).indexOf("mem") >= 0); onClicked: backend.sessionAction("suspend") }
        ActionTile { text: "Energia"; iconName: "battery"; accent: page.c.green; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: backend.page = "power" }
    }
    Text { width: parent.width; text: "Le opzioni avanzate aprono i pannelli nativi del desktop. I controlli si attivano quando i servizi e l'hardware li rendono disponibili."; color: page.c.tertiary; font.pixelSize: 12; lineHeight: 1.35; wrapMode: Text.WordWrap }
}
