import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var health: backend.health
    property var summary: health.summary || ({})
    property var measurement: backend.benchmark
    property string filter: "all"
    readonly property var advice: (health.insights || []).filter(function(item) { return page.filter === "all" || item.state === page.filter; })
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "AURORA · INTELLIGENZA LOCALE"; title: "Capire prima di cambiare."; subtitle: "Dati reali, consigli spiegati. Il controllo resta nelle tue mani." }
    GlassCard {
        width: parent.width; implicitHeight: introduction.implicitHeight + 42
        ColumnLayout {
            id: introduction; x: 21; y: 21; width: parent.width - 42; spacing: 14
            RowLayout { spacing: 13
                IconBadge { name: "security-high"; accent: page.c.violet; Layout.preferredWidth: 42; Layout.preferredHeight: 42 }
                ColumnLayout { Layout.fillWidth: true; spacing: 5
                    Text { text: "Un controllo locale, quando lo chiedi."; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { text: "Nessuna scansione continua, nessun invio automatico."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                AButton { text: page.health.loading ? "Lettura…" : "Aggiorna"; iconName: "view-refresh"; enabled: !page.health.loading; onClicked: backend.refresh() }
            }
            Text { text: "Aurora interpreta i segnali del sistema con regole trasparenti. I consigli indicano sempre la prova disponibile; le informazioni mancanti restano da verificare. Questo pannello non usa un modello AI e non modifica il computer."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.35 }
            Text { visible: !!page.health.error; text: page.health.error || ""; color: page.c.amber; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        }
    }
    RowLayout {
        width: parent.width; spacing: 14; visible: !!page.health.available
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Da valutare"; value: String(page.summary.attention || 0); subtitle: "Situazioni con un segnale concreto"; iconName: "dialog-warning"; valueColor: page.c.amber }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Osservati"; value: String(page.summary.observed || 0); subtitle: "Controlli con dati disponibili"; iconName: "check"; valueColor: page.c.green }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Da verificare"; value: String(page.summary.unknown || 0); subtitle: "Nessuna falsa garanzia"; iconName: "help-about"; valueColor: page.c.violet }
    }
    RowLayout {
        width: parent.width; visible: !!page.health.available; spacing: 9
        Text { text: "I tuoi consigli"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true }
        AButton { text: "Tutti"; primary: page.filter === "all"; quiet: page.filter !== "all"; onClicked: page.filter = "all" }
        AButton { text: "Da valutare"; primary: page.filter === "attention"; quiet: page.filter !== "attention"; onClicked: page.filter = "attention" }
        AButton { text: "Da verificare"; primary: page.filter === "unknown"; quiet: page.filter !== "unknown"; onClicked: page.filter = "unknown" }
    }
    Repeater {
        model: page.advice
        delegate: GlassCard {
            id: adviceCard
            required property var modelData
            width: page.width; implicitHeight: adviceContent.implicitHeight + 38
            ColumnLayout {
                id: adviceContent; x: 19; y: 19; width: parent.width - 38; spacing: 11
                RowLayout { spacing: 12
                    Rectangle { width: 7; height: 7; radius: 4; color: adviceCard.modelData.state === "attention" ? page.c.amber : adviceCard.modelData.state === "observed" ? page.c.green : page.c.violet }
                    Text { text: adviceCard.modelData.category.toLocaleUpperCase(); color: page.c.secondary; font.pixelSize: 10; font.letterSpacing: 1.2; textFormat: Text.PlainText; Layout.fillWidth: true }
                    Text { text: ({attention:"Da valutare",observed:"Osservato",unknown:"Da verificare"})[adviceCard.modelData.state] || "Da verificare"; color: page.c.secondary; font.pixelSize: 11 }
                }
                Text { text: adviceCard.modelData.title; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
                Text { text: adviceCard.modelData.detail; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.35; textFormat: Text.PlainText }
                RowLayout { spacing: 15
                    Text { text: "Fonte · " + adviceCard.modelData.evidence; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
                    AButton { text: "Apri pannello"; implicitHeight: 32; onClicked: backend.openControl(adviceCard.modelData.action) }
                }
            }
        }
    }
    Text { visible: !!page.health.available && page.advice.length === 0; width: parent.width; text: "Nessun consiglio in questa categoria al momento del controllo."; color: page.c.secondary; font.pixelSize: 13; wrapMode: Text.WordWrap }
    GlassCard {
        width: parent.width; implicitHeight: benchmarkContent.implicitHeight + 42
        ColumnLayout {
            id: benchmarkContent; x: 21; y: 21; width: parent.width - 42; spacing: 14
            Text { text: "Misura il tuo uso reale."; color: page.c.text; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Text { text: "Una misura passiva di CPU e batteria mentre usi il computer. Non esegue stress test, non cambia il profilo e termina da sola. I watt totali richiedono una batteria in scarica con sensori utilizzabili."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.35 }
            RowLayout { spacing: 9
                AButton { text: "15 secondi"; enabled: !!backend.actions.power && !backend.benchmarking; onClicked: backend.startBenchmark(15) }
                AButton { text: "30 secondi"; primary: true; enabled: !!backend.actions.power && !backend.benchmarking; onClicked: backend.startBenchmark(30) }
                AButton { text: "60 secondi"; enabled: !!backend.actions.power && !backend.benchmarking; onClicked: backend.startBenchmark(60) }
                Item { Layout.fillWidth: true }
                AButton { text: "Interrompi"; visible: backend.benchmarking; onClicked: backend.cancelBenchmark() }
            }
            Text { visible: backend.benchmarking; text: "Misurazione in corso… Puoi continuare a lavorare; il carico rilevato includerà le attività che svolgi."; color: page.c.accent; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            ColumnLayout {
                visible: !!page.measurement.sample_count; Layout.fillWidth: true; spacing: 9
                Divider { Layout.fillWidth: true }
                InfoRow { Layout.fillWidth: true; label: "CPU media"; value: F.number(page.measurement.mean_cpu_percent, 1, "%") }
                InfoRow { Layout.fillWidth: true; label: "Scarica media batteria"; value: page.measurement.mean_battery_discharge_w === null || page.measurement.mean_battery_discharge_w === undefined ? "Non disponibile" : F.number(page.measurement.mean_battery_discharge_w, 2, "W") }
                InfoRow { Layout.fillWidth: true; label: "Durata e campioni"; value: F.number(page.measurement.duration_s, 1, "s") + " · " + (page.measurement.sample_count || 0) + " campioni" }
                Text { text: "Il risultato vale per questo hardware, luminosità e carico. Non è una promessa di autonomia o prestazioni dell'intera distribuzione."; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            }
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: supportContent.implicitHeight + 42
        ColumnLayout {
            id: supportContent; x: 21; y: 21; width: parent.width - 42; spacing: 14
            Text { text: "Un rapporto da condividere, se vuoi."; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Text { text: "Il JSON contiene campi selezionati su hardware e manutenzione. Esclude documenti, account, indirizzi di rete e log dei comandi. Viene salvato nei Documenti con permessi privati; leggilo prima di inviarlo. Se hai concluso una misura, include anche quel risultato."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.35 }
            RowLayout {
                AButton { text: "Esporta rapporto locale"; iconName: "document-save"; enabled: !!backend.actions.diagnostics && !backend.benchmarking; onClicked: backend.exportDiagnostics() }
                Item { Layout.fillWidth: true }
                AButton { text: "Privacy e sicurezza"; quiet: true; onClicked: backend.openControl("security") }
            }
        }
    }
}
