import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var battery: backend.power.battery || ({})
    spacing: 22
    PageHeading { width: parent.width; title: "Benvenuto in Aether."; subtitle: "Uno sguardo al sistema. Tutto a portata di mano."; Layout.fillWidth: true }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: 224
        clip: true
        gradient: Gradient {
            GradientStop { position: 0; color: page.c.light ? "#e4e0fa" : "#2c2846" }
            GradientStop { position: 1; color: page.c.light ? "#f2f4fb" : "#192634" }
        }
        Rectangle { width: 220; height: 220; radius: 110; x: parent.width - 235; y: 58; color: "transparent"; border.width: 1; border.color: page.c.light ? "#ccc5e9" : "#565078"; rotation: -24; opacity: 0.6 }
        Rectangle { width: 174; height: 174; radius: 87; x: parent.width - 206; y: 26; color: "transparent"; border.width: 1; border.color: page.c.light ? "#cbc5e7" : "#565078"; opacity: 0.7 }
        Image { source: "qrc:/data/aether-control.svg"; x: parent.width - 180; y: 55; width: 108; height: 108; sourceSize.width: 216; sourceSize.height: 216; rotation: -8; opacity: 0.9 }
        ColumnLayout {
            x: 28; y: 26; width: parent.width - 230
            spacing: 14
            Text { text: "PROGETTATO PER IL TUO QUOTIDIANO"; color: page.c.accent; font.pixelSize: 9; font.letterSpacing: 1.5; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Text { text: "Il tuo spazio,\npiù essenziale."; color: page.c.text; font.pixelSize: 31; font.letterSpacing: -1; lineHeight: 1.06; font.weight: Font.DemiBold }
            RowLayout {
                spacing: 9
                AButton { text: "Personalizza"; primary: true; onClicked: backend.page = "appearance" }
                AButton { text: "Centro di controllo"; onClicked: backend.page = "control" }
            }
        }
    }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        spacing: 14
        MetricCard {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            label: "Batteria"
            value: page.battery.present ? F.number(page.battery.percent, 0, "%") : "—"
            subtitle: page.battery.present ? F.batteryState(page.battery.status) : "Nessuna batteria rilevata"
            iconName: "battery"
            valueColor: page.c.green
        }
        MetricCard {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            label: "Assorbimento"
            value: F.number(page.battery.power_w, 1, "W")
            subtitle: F.known(page.battery.power_w) ? "Totale misurato a batteria" : "Disponibile durante la scarica"
            iconName: "preferences-system-power-management"
        }
        MetricCard {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            label: "Memoria in uso"
            value: F.gib(backend.monitor.usedMiB)
            subtitle: "Su " + F.gib(backend.monitor.totalMiB) + " disponibili nel sistema"
            iconName: "media-flash-sd-mmc"
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: quickApps.implicitHeight + 44
        ColumnLayout {
            id: quickApps
            x: 22; y: 22; width: parent.width - 44
            spacing: 20
            RowLayout {
                Text { text: "Il tuo prossimo passo"; color: page.c.text; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Text { text: F.profile(backend.power.profile); color: page.c.green; font.pixelSize: 11 }
            }
            RowLayout {
                spacing: 10
                AButton { text: "File"; iconName: "system-file-manager"; Layout.fillWidth: true; enabled: backend.actions.files; onClicked: backend.openAction("files") }
                AButton { text: "Browser"; iconName: "firefox-esr"; Layout.fillWidth: true; enabled: backend.actions.browser; onClicked: backend.openAction("browser") }
                AButton { text: "Applicazioni"; iconName: "system-software-install"; Layout.fillWidth: true; enabled: backend.actions.store; onClicked: backend.openAction("store") }
                AButton { text: "Energia"; iconName: "battery"; Layout.fillWidth: true; onClicked: backend.page = "power" }
            }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: device.implicitHeight + 44
        ColumnLayout {
            id: device
            x: 22; y: 22; width: parent.width - 44
            spacing: 16
            Text { text: backend.systemInfo.device || "Questo computer"; font.pixelSize: 16; font.weight: Font.DemiBold; color: page.c.text; textFormat: Text.PlainText; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            InfoRow { label: "Processore"; value: backend.systemInfo.cpu || "—"; Layout.fillWidth: true }
            InfoRow { label: "Ambiente"; value: "Aether OS · " + (backend.systemInfo.session === "wayland" ? "Wayland" : backend.systemInfo.session); Layout.fillWidth: true }
            Divider { Layout.fillWidth: true }
            RowLayout {
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 5
                    Text { text: backend.systemInfo.live ? "Prova prima di installare" : "Mantieni il sistema in ordine"; color: page.c.text; font.pixelSize: 13; font.weight: Font.Medium }
                    Text { text: backend.systemInfo.live ? "Verifica Wi-Fi, audio, grafica e sospensione su questo computer." : "Aggiornamenti, backup e diagnostica sono sempre a disposizione."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                AButton { text: backend.systemInfo.live ? "Apri installer" : "Aggiornamenti"; enabled: !backend.systemInfo.live || backend.actions.installer; onClicked: backend.systemInfo.live ? backend.openAction("installer") : backend.page = "updates" }
            }
        }
    }
}
