import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var assistant: backend.assistant
    readonly property var models: assistant.models || []
    readonly property string problem: (assistant.error || {}).message || ""
    readonly property string stateLabel: assistant.loading ? "Verifica del motore locale…" : assistant.available ? "Modelli locali disponibili" : ({not_installed:"Motore locale non configurato",unavailable:"Motore locale non raggiungibile",no_model:"Nessun modello locale disponibile",disabled:"Assistente non attivato",error:"Configurazione da verificare"})[assistant.state] || "Motore locale non disponibile"
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "AURORA · OPZIONALE"; title: "Un aiuto, sul tuo computer."; subtitle: "Scegli il modello. Scrivi la domanda. Decidi tu cosa inviare." }
    GlassCard {
        width: parent.width; implicitHeight: introduction.implicitHeight + 44
        ColumnLayout {
            id: introduction; x: 22; y: 22; width: parent.width - 44; spacing: 15
            RowLayout { spacing: 13
                IconBadge { name: "edit-comment"; accent: page.c.violet; Layout.preferredWidth: 43; Layout.preferredHeight: 43 }
                ColumnLayout { Layout.fillWidth: true; spacing: 6
                    Text { text: page.stateLabel; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { text: "Ollama locale · 127.0.0.1 · nessun account Aether"; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                AButton { text: "Verifica"; iconName: "view-refresh"; enabled: !backend.assistantBusy && !page.assistant.loading; onClicked: backend.refresh() }
            }
            Text { text: "Questa integrazione usa soltanto un runtime Ollama locale con un modello già presente. Non installa il motore, non scarica modelli e non inoltra domande a un servizio cloud. La verifica legge solo l'elenco dei modelli, senza generare testo."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.35 }
            Text { visible: !page.assistant.available && !page.assistant.loading; text: "Per usarla, configura separatamente Ollama con un modello locale adatto alla RAM e alla GPU del computer, poi scegli Verifica. Il resto di Aether funziona senza un modello AI."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.35 }
            Text { visible: page.problem !== ""; text: page.problem; color: page.c.amber; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: compose.implicitHeight + 44
        ColumnLayout {
            id: compose; x: 22; y: 22; width: parent.width - 44; spacing: 15
            RowLayout { spacing: 15
                Text { text: "La tua domanda"; color: page.c.text; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                ComboBox {
                    id: modelChoice
                    Layout.preferredWidth: Math.min(280, page.width * .45)
                    model: page.models.map(function(item) { return item.name; })
                    enabled: !!page.assistant.available && !backend.assistantBusy
                    Accessible.name: "Scegli un modello già installato localmente"
                    displayText: count ? currentText : "Nessun modello locale"
                }
            }
            ScrollView {
                Layout.fillWidth: true; Layout.preferredHeight: 175; clip: true
                TextArea {
                    id: prompt
                    placeholderText: "Per esempio: aiutami a organizzare le idee per un progetto."
                    color: page.c.text; placeholderTextColor: page.c.tertiary
                    font.pixelSize: 14; padding: 14; wrapMode: TextEdit.Wrap
                    selectByMouse: true; textFormat: TextEdit.PlainText
                    readOnly: backend.assistantBusy
                    background: Rectangle { radius: 12; color: page.c.surface; border.width: 1; border.color: prompt.activeFocus ? page.c.accent : page.c.border }
                    Accessible.name: "Domanda per il modello locale, massimo 8 KiB UTF-8"
                }
            }
            CheckBox {
                id: consent
                Layout.fillWidth: true
                enabled: !backend.assistantBusy
                text: "Autorizzo l'invio di questa domanda al modello locale selezionato."
                contentItem: Text { text: consent.text; color: page.c.secondary; font.pixelSize: 12; wrapMode: Text.WordWrap; leftPadding: consent.indicator.width + consent.spacing; verticalAlignment: Text.AlignVCenter }
                Accessible.name: text
            }
            RowLayout { spacing: 14
                Text { text: "Solo il testo che scrivi. Nessun file o comando viene eseguito.\nLimite: 8 KiB UTF-8. Nessuna cronologia persistente in Aether."; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                AButton { text: "Interrompi"; visible: backend.assistantBusy; onClicked: backend.cancelAssistant() }
                AButton {
                    text: backend.assistantBusy ? "Generazione locale…" : "Invia al modello locale"
                    primary: true
                    enabled: !!page.assistant.available && !backend.assistantBusy && consent.checked && prompt.text.trim().length > 0 && modelChoice.currentText !== ""
                    onClicked: { backend.askAssistant(modelChoice.currentText, prompt.text, consent.checked); consent.checked = false; }
                }
            }
        }
    }
    GlassCard {
        width: parent.width; visible: backend.assistantReply !== "" || backend.assistantBusy
        implicitHeight: responseContent.implicitHeight + 44
        ColumnLayout {
            id: responseContent; x: 22; y: 22; width: parent.width - 44; spacing: 14
            Text { text: backend.assistantBusy ? "Il modello sta lavorando…" : "La risposta"; color: page.c.text; font.pixelSize: 19; font.weight: Font.DemiBold }
            Text { visible: backend.assistantBusy; text: "La velocità dipende dal modello e dall'hardware. La richiesta ha un tempo massimo e puoi interromperla."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            ScrollView {
                visible: backend.assistantReply !== ""; Layout.fillWidth: true; Layout.preferredHeight: Math.min(420, Math.max(130, answer.implicitHeight)); clip: true
                TextArea {
                    id: answer
                    text: backend.assistantReply; readOnly: true; selectByMouse: true
                    textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap
                    color: page.c.text; font.pixelSize: 14; padding: 2; background: Item {}
                    Accessible.name: "Risposta generata dal modello locale"
                }
            }
            Text { text: "Una risposta generata può contenere errori. Valutala prima di usarla: Aether non la esegue e non la applica al sistema."; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
    }
    Text { width: parent.width; text: "La diagnosi di Salute e consigli è disponibile anche senza AI: usa regole locali e fonti esplicite."; color: page.c.secondary; font.pixelSize: 13; wrapMode: Text.WordWrap }
    AButton { text: "Apri Salute e consigli"; quiet: true; onClicked: backend.openControl("health") }
}
