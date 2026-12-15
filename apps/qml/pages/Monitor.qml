import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var monitor: backend.monitor
    spacing: 22
    PageHeading { width: parent.width; title: "Lo spazio per respirare."; subtitle: "CPU, memoria e processi. Campionamento ogni 2 secondi, solo mentre guardi questa pagina."; Layout.fillWidth: true }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        spacing: 16
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 228
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 10
                RowLayout { Text { text: "CPU"; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true } Text { text: backend.systemInfo.cores + " CPU logiche"; color: page.c.tertiary; font.pixelSize: 11 } }
                Text { text: F.number(page.monitor.cpuPercent, 1, "%"); color: page.c.accent; font.pixelSize: 35; font.weight: Font.DemiBold }
                Sparkline { Layout.fillWidth: true; Layout.fillHeight: true; values: page.monitor.cpuHistory || []; lineColor: page.c.accent }
                Text { text: "Ultimi 60 campioni · capacità totale del sistema"; color: page.c.tertiary; font.pixelSize: 11 }
            }
        }
        GlassCard {
            Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 228
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 10
                RowLayout { Text { text: "MEMORIA"; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true } Text { text: "Totale " + F.gib(page.monitor.totalMiB); color: page.c.tertiary; font.pixelSize: 11 } }
                Text { text: F.gib(page.monitor.usedMiB); color: page.c.green; font.pixelSize: 35; font.weight: Font.DemiBold }
                Sparkline { Layout.fillWidth: true; Layout.fillHeight: true; values: page.monitor.ramHistory || []; lineColor: page.c.green }
                Text { text: "Memoria totale meno memoria disponibile"; color: page.c.tertiary; font.pixelSize: 11 }
            }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: processList.implicitHeight + 44
        ColumnLayout {
            id: processList
            x: 22; y: 22; width: parent.width - 44
            spacing: 15
            RowLayout {
                Text { text: "Processi più attivi"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Rectangle { width: 6; height: 6; radius: 3; color: backend.sampling ? page.c.green : page.c.tertiary }
                Text { text: backend.sampling ? "In tempo reale" : "In pausa"; color: page.c.secondary; font.pixelSize: 12 }
            }
            RowLayout {
                Text { text: "APPLICAZIONE"; color: page.c.tertiary; font.pixelSize: 10; font.letterSpacing: 1; Layout.fillWidth: true }
                Text { text: "PID"; color: page.c.tertiary; font.pixelSize: 10; Layout.preferredWidth: 58; horizontalAlignment: Text.AlignRight }
                Text { text: "CPU TOTALE"; color: page.c.tertiary; font.pixelSize: 10; Layout.preferredWidth: 90; horizontalAlignment: Text.AlignRight }
                Text { text: "RAM RESIDENTE"; color: page.c.tertiary; font.pixelSize: 10; Layout.preferredWidth: 108; horizontalAlignment: Text.AlignRight }
            }
            Divider { Layout.fillWidth: true }
            Repeater {
                model: page.monitor.processes || []
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 16
                    Text { text: modelData.name; color: page.c.text; font.pixelSize: 13; Layout.fillWidth: true; elide: Text.ElideRight; textFormat: Text.PlainText }
                    Text { text: String(modelData.pid); color: page.c.tertiary; font.pixelSize: 12; Layout.preferredWidth: 58; horizontalAlignment: Text.AlignRight }
                    Text { text: F.number(modelData.cpu, 1, "%"); color: F.known(modelData.cpu) && modelData.cpu > 5 ? page.c.accent : page.c.secondary; font.pixelSize: 13; Layout.preferredWidth: 90; horizontalAlignment: Text.AlignRight }
                    Text { text: F.number(modelData.memoryMiB, 0, "MB"); color: page.c.secondary; font.pixelSize: 13; Layout.preferredWidth: 108; horizontalAlignment: Text.AlignRight }
                }
            }
            Text { visible: !page.monitor.processes || page.monitor.processes.length === 0; text: "Raccolta dei processi…"; color: page.c.secondary; font.pixelSize: 13 }
            Divider { Layout.fillWidth: true }
            RowLayout {
                Text { text: (page.monitor.processCount || 0) + " processi · CPU normalizzata su tutti i core"; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                AButton { text: "Monitor completo"; enabled: backend.actions.monitor; onClicked: backend.openAction("monitor") }
            }
        }
    }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        spacing: 14
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Memoria di scambio in uso"; value: F.number(page.monitor.swapUsedMiB, 0, "MB"); subtitle: "Su " + F.number(page.monitor.swapTotalMiB, 0, "MB") }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Tempo dall'avvio"; value: F.uptime(page.monitor.uptimeSeconds); subtitle: "Sessione corrente del kernel" }
    }
}
