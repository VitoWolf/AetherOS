import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var battery: backend.power.battery || ({})
    property var restart: backend.maintenance.restart || ({})
    property var release: backend.maintenance.release || ({})
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "IL TUO AETHER"; title: "Ogni cosa, al suo posto."; subtitle: "Uno spazio personale. Il controllo del tuo computer." }
    GlassCard {
        width: parent.width
        implicitHeight: 208
        clip: true
        gradient: Gradient { GradientStop { position: 0; color: page.c.light ? "#e4edf9" : "#1c2a40" } GradientStop { position: 1; color: page.c.light ? "#f6f7fc" : "#1b202e" } }
        Rectangle { x: parent.width - 233; y: -86; width: 290; height: 290; radius: 145; color: "transparent"; border.width: 1; border.color: page.c.light ? "#ceddee" : "#334966" }
        Rectangle { x: parent.width - 211; y: -61; width: 244; height: 244; radius: 122; color: "transparent"; border.width: 1; border.color: page.c.light ? "#d2dfee" : "#2c3d56" }
        Rectangle { x: parent.width - 162; y: 58; width: 92; height: 92; radius: 28; rotation: -12; color: page.c.light ? "#d1e4ff" : "#273e5e"; border.width: 1; border.color: page.c.light ? "#bbd2f3" : "#4a6384" }
        Icon { x: parent.width - 141; y: 79; width: 50; height: 50; name: "computer"; tint: page.c.accent }
        ColumnLayout {
            x: 27; y: 24; width: parent.width - 215; spacing: 12
            Text { text: backend.systemInfo.live ? "PRONTO DA ESPLORARE" : "BENVENUTO" + (backend.systemInfo.displayName ? ", " + backend.systemInfo.displayName.toLocaleUpperCase() : ""); color: page.c.accent; font.pixelSize: 9; font.letterSpacing: 1.5; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight; textFormat: Text.PlainText }
            Text { text: backend.systemInfo.device || "Il tuo computer"; color: page.c.text; font.pixelSize: 26; font.weight: Font.DemiBold; font.letterSpacing: -0.8; Layout.fillWidth: true; elide: Text.ElideRight; textFormat: Text.PlainText }
            Text { text: "Più spazio alle tue idee. Energia e sistema, a portata di mano."; color: page.c.secondary; font.pixelSize: 12; lineHeight: 1.3; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            RowLayout {
                spacing: 8
                AButton { text: "Personalizza"; primary: true; onClicked: backend.page = "appearance" }
                AButton { text: "Controlli"; onClicked: backend.page = "control" }
            }
        }
    }
    RowLayout {
        width: parent.width; spacing: 14
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Batteria"; value: page.battery.present ? F.number(page.battery.percent, 0, "%") : "—"; subtitle: page.battery.present ? F.batteryState(page.battery.status) : "Nessuna batteria rilevata"; iconName: "battery"; valueColor: page.c.green }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Assorbimento"; value: F.number(page.battery.power_w, 1, "W"); subtitle: F.known(page.battery.power_w) ? "Lettura della batteria" : "Disponibile durante la scarica"; iconName: "preferences-system-power-management" }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Memoria in uso"; value: F.gib(backend.monitor.usedMiB); subtitle: "Su " + F.gib(backend.monitor.totalMiB) + " di memoria"; iconName: "media-flash-sd-mmc" }
    }
    GridLayout {
        width: parent.width; columns: 4; columnSpacing: 12; rowSpacing: 12
        ActionTile { text: "I tuoi file"; iconName: "system-file-manager"; Layout.fillWidth: true; Layout.preferredWidth: 1; enabled: !!backend.actions.files; onClicked: backend.openAction("files") }
        ActionTile { text: "Applicazioni"; iconName: "applications-all"; accent: page.c.violet; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: backend.page = "apps" }
        ActionTile { text: "Energia"; iconName: "battery"; accent: page.c.green; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: backend.page = "power" }
        ActionTile { text: "Ripristino"; iconName: "document-revert"; accent: page.c.cyan; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: backend.page = "recovery" }
    }
    GlassCard {
        width: parent.width; implicitHeight: systemStatus.implicitHeight + 44
        ColumnLayout {
            id: systemStatus
            x: 22; y: 22; width: parent.width - 44; spacing: 16
            RowLayout {
                Icon { name: page.restart.required ? "system-reboot" : "system-software-update"; tint: page.restart.required ? page.c.amber : page.c.accent }
                Text { text: "Il sistema, sotto controllo"; color: page.c.text; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true }
                AButton { text: "Apri"; implicitHeight: 34; onClicked: backend.page = "updates" }
            }
            InfoRow { Layout.fillWidth: true; label: "Sistema installato"; value: (page.release.os || {}).name || backend.systemInfo.base }
            InfoRow { Layout.fillWidth: true; label: "Profilo energetico"; value: F.profile(backend.power.profile); valueColor: page.c.green }
            InfoRow { Layout.fillWidth: true; label: "Dopo gli aggiornamenti"; value: F.restart(page.restart.level); valueColor: page.restart.required ? page.c.amber : page.c.secondary }
            Divider { Layout.fillWidth: true }
            Text { text: backend.systemInfo.live ? "Questa è una sessione Live. Prova rete, audio, grafica e sospensione prima di installare il sistema." : "L'indice dei pacchetti e le verifiche di manutenzione si aggiornano quando li richiedi. Nessun riavvio automatico."; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            AButton { visible: !!backend.systemInfo.live; text: "Installa Aether OS"; primary: true; enabled: !!backend.actions.installer; onClicked: backend.openAction("installer") }
        }
    }
}
