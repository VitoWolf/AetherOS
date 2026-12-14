import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var controls: backend.controls
    spacing: 22
    PageHeading { width: parent.width; title: "Centro di controllo"; subtitle: "Connessioni, audio e schermo. I comandi che usi più spesso."; Layout.fillWidth: true }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        spacing: 16
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 170
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 15
                RowLayout {
                    Rectangle { width: 42; height: 42; radius: 13; color: page.controls.wifiEnabled ? page.c.accentBg : page.c.surfaceRaised; Icon { anchors.centerIn: parent; name: "network-wireless"; width: 24; height: 24 } }
                    Item { Layout.fillWidth: true }
                    Toggle { checked: !!page.controls.wifiEnabled; enabled: !!page.controls.wifiSupported; Accessible.name: "Wi-Fi"; onClicked: backend.setWifi(checked) }
                }
                Text { text: "Wi-Fi e rete"; color: page.c.text; font.pixelSize: 16; font.weight: Font.DemiBold }
                RowLayout {
                    Text { text: page.controls.networkState || "Stato non disponibile"; color: page.c.secondary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    AButton { text: "Configura"; implicitHeight: 32; enabled: backend.actions.network; onClicked: backend.openAction("network") }
                }
            }
        }
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 170
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 15
                Rectangle { width: 42; height: 42; radius: 13; color: page.c.accentBg; Icon { anchors.centerIn: parent; name: "preferences-system-bluetooth"; width: 24; height: 24 } }
                Text { text: "Bluetooth"; color: page.c.text; font.pixelSize: 16; font.weight: Font.DemiBold }
                RowLayout {
                    Text { text: "Collega cuffie, mouse e dispositivi"; color: page.c.secondary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    AButton { text: "Dispositivi"; implicitHeight: 32; enabled: backend.actions.bluetooth; onClicked: backend.openAction("bluetooth") }
                }
            }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: sliders.implicitHeight + 48
        ColumnLayout {
            id: sliders
            x: 24; y: 24; width: parent.width - 48
            spacing: 18
            RowLayout {
                Icon { name: page.controls.muted ? "audio-volume-muted" : "audio-volume-high" }
                Text { text: "Volume"; color: page.c.text; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Text { text: page.controls.volumeSupported ? (page.controls.muted ? "Silenzioso" : Math.round(page.controls.volume) + "%") : "Uscita audio non disponibile"; color: page.c.secondary; font.pixelSize: 12 }
            }
            RowLayout {
                spacing: 16
                AButton { text: page.controls.muted ? "Attiva" : "Muto"; enabled: !!page.controls.volumeSupported; onClicked: backend.toggleMute(); implicitWidth: 82 }
                Slider {
                    id: volumeSlider
                    Layout.fillWidth: true
                    from: 0; to: 100; stepSize: 1
                    value: page.controls.volume || 0
                    enabled: !!page.controls.volumeSupported
                    Accessible.name: "Volume di uscita"
                    onPressedChanged: if (!pressed) backend.setVolume(Math.round(value))
                    onMoved: if (!pressed) backend.setVolume(Math.round(value))
                }
                AButton { text: "Uscite audio"; enabled: backend.actions.audio; onClicked: backend.openAction("audio") }
            }
            Divider { Layout.fillWidth: true }
            RowLayout {
                Icon { name: "brightness-high" }
                Text { text: "Luminosità"; color: page.c.text; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Text { text: page.controls.brightnessSupported ? Math.round(page.controls.brightness || 0) + "%" : "Regolazione non esposta dallo schermo"; color: page.c.secondary; font.pixelSize: 12; Layout.maximumWidth: 300; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignRight }
            }
            RowLayout {
                spacing: 16
                Icon { name: "brightness-low"; Layout.preferredWidth: 22 }
                Slider {
                    Layout.fillWidth: true
                    from: 1; to: 100; stepSize: 1
                    value: page.controls.brightness || 50
                    enabled: !!page.controls.brightnessSupported
                    Accessible.name: "Luminosità dello schermo"
                    onPressedChanged: if (!pressed) backend.setBrightness(Math.round(value))
                    onMoved: if (!pressed) backend.setBrightness(Math.round(value))
                }
                AButton { text: "Schermi"; enabled: backend.actions.display; onClicked: backend.openAction("display") }
            }
        }
    }

    GridLayout { width: parent.width;
        Layout.fillWidth: true
        columns: 3
        columnSpacing: 12
        rowSpacing: 12
        Repeater {
            model: [
                {name:"Luce notturna", icon:"weather-clear-night", action:"nightlight"},
                {name:"Schermata", icon:"spectacle", action:"screenshot"},
                {name:"Impostazioni", icon:"preferences-system", action:"settings"},
                {name:"Blocca sessione", icon:"system-lock-screen", action:"lock"},
                {name:"Sospendi", icon:"system-suspend", action:"suspend"},
                {name:"Energia", icon:"battery", action:"power"}
            ]
            delegate: AButton {
                required property var modelData
                text: modelData.name
                iconName: modelData.icon
                Layout.fillWidth: true
                implicitHeight: 56
                enabled: modelData.action === "lock" || modelData.action === "suspend" || modelData.action === "power" || !!backend.actions[modelData.action]
                onClicked: {
                    if (modelData.action === "lock" || modelData.action === "suspend") backend.sessionAction(modelData.action);
                    else if (modelData.action === "power") backend.page = "power";
                    else backend.openAction(modelData.action);
                }
            }
        }
    }

    Text { width: parent.width; text: "Le impostazioni avanzate si aprono nei pannelli nativi del desktop. I controlli non supportati dall'hardware rimangono disattivati."; color: page.c.tertiary; font.pixelSize: 11; lineHeight: 1.3; Layout.fillWidth: true; wrapMode: Text.WordWrap }
}
