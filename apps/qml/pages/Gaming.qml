import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var compatibility: backend.compatibility
    property var hardware: backend.hardware
    property string chosenAction: ""
    property string chosenName: ""
    readonly property var descriptions: ({steam:"Client di gioco e librerie richieste dal pacchetto Debian.", mesa:"Driver OpenGL e Vulkan a 32 bit per applicazioni e giochi compatibili.", vmware:"Ridimensionamento, integrazione desktop e strumenti per macchine VMware.", flatpak:"Applicazioni aggiuntive tramite Flatpak e il repository Flathub."})
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "IL TUO COMPUTER"; title: "Ogni componente, al suo posto."; subtitle: "Driver rilevati e strumenti di compatibilità. Aggiungi ciò che ti serve." }
    GlassCard {
        width:parent.width;implicitHeight:hardwareDetails.implicitHeight+44
        ColumnLayout {
            id:hardwareDetails;x:22;y:22;width:parent.width-44;spacing:16
            RowLayout {spacing:13
                IconBadge {name:"computer";accent:page.c.cyan;Layout.preferredWidth:42;Layout.preferredHeight:42}
                ColumnLayout {Layout.fillWidth:true;spacing:6
                    Text {text:page.hardware.model||backend.systemInfo.device||"Hardware del computer";color:page.c.text;font.pixelSize:18;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap;textFormat:Text.PlainText}
                    Text {text:page.hardware.available?"Rilevamento dei driver in uso":"Diagnosi hardware non disponibile";color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                }
            }
            InfoRow {Layout.fillWidth:true;label:"Ambiente";value:page.hardware.virtualization&&page.hardware.virtualization!=="unknown"?({vmware:"VMware",kvm:"KVM / QEMU",virtualbox:"VirtualBox","hyper-v":"Hyper-V"})[page.hardware.virtualization]||page.hardware.virtualization:"Non identificato come macchina virtuale"}
            InfoRow {Layout.fillWidth:true;label:"Gestione CPU in inattività";value:page.hardware.cpu_idle_driver||"Non rilevata"}
            Divider {Layout.fillWidth:true}
            Repeater {model:page.hardware.devices||[]
                delegate:RowLayout {required property var modelData;Layout.fillWidth:true;spacing:12
                    Icon {name:modelData.category==="graphics"?"video-display":modelData.category==="network"?"network-wireless":"audio-volume-high";tint:page.c.accent;Layout.preferredWidth:19;Layout.preferredHeight:19}
                    ColumnLayout {Layout.fillWidth:true;spacing:5
                        Text {text:({graphics:"Grafica",network:"Rete",audio:"Audio"})[modelData.category]||modelData.category;color:page.c.text;font.pixelSize:13;font.weight:Font.Medium;textFormat:Text.PlainText}
                        Text {text:"PCI "+(modelData.vendor_id||"—")+" : "+(modelData.device_id||"—");color:page.c.tertiary;font.pixelSize:11;textFormat:Text.PlainText}
                    }
                    Text {text:modelData.driver_bound?(modelData.driver||"Driver collegato"):"Driver da verificare";color:modelData.driver_bound?page.c.green:page.c.amber;font.pixelSize:12;Layout.maximumWidth:page.width*.45;elide:Text.ElideRight;textFormat:Text.PlainText}
                }
            }
            Text {text:"I driver collegati non certificano la compatibilità fisica. Rete, audio, luminosità, sospensione e consumi vanno provati sul computer che userai.";color:page.c.tertiary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
            RowLayout {AButton {text:"Schermi";enabled:!!backend.actions.display;onClicked:backend.openAction("display")} AButton {text:"Rete";enabled:!!backend.actions.network;onClicked:backend.openAction("network")} AButton {text:"Audio";enabled:!!backend.actions.audio;onClicked:backend.openAction("audio")} Item {Layout.fillWidth:true} AButton {text:"Esporta diagnosi";iconName:"document-save";enabled:!!backend.actions.diagnostics;onClicked:backend.exportDiagnostics()}}
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: introduction.implicitHeight + 44
        ColumnLayout {
            id: introduction
            x: 22; y: 22; width: parent.width - 44; spacing: 16
            RowLayout {
                Rectangle { width: 52; height: 52; radius: 18; color: page.c.accentBg; Icon { anchors.centerIn: parent; name: "input-gaming"; tint: page.c.accent; width: 32; height: 32 } }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 7
                    Text { text: "Il tuo spazio per giocare"; color: page.c.text; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { text: "I componenti opzionali si installano solo quando li scegli."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                AButton { text: "Apri Steam"; primary: true; enabled: !!backend.actions.steam; onClicked: backend.openAction("steam") }
            }
            Text { text: "La compatibilità dei giochi dipende dal titolo, dai driver e dal sistema anti-cheat. Le librerie a 32 bit non garantiscono l'esecuzione di ogni applicazione Windows."; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
        }
    }
    GridLayout {
        width: parent.width; columns: 2; columnSpacing: 14; rowSpacing: 14
        Repeater {
            model: page.compatibility.items || []
            delegate: GlassCard {
                id: componentCard
                required property var modelData
                Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 238
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 21; spacing: 12
                    RowLayout {
                        Icon { name: componentCard.modelData.icon; tint: componentCard.modelData.installed ? page.c.green : page.c.accent; Layout.preferredWidth: 27; Layout.preferredHeight: 27 }
                        Item { Layout.fillWidth: true }
                        Text { text: page.compatibility.checking ? "Verifica…" : componentCard.modelData.installed ? "Installato" : "Opzionale"; color: componentCard.modelData.installed ? page.c.green : page.c.tertiary; font.pixelSize: 11 }
                    }
                    Text { text: componentCard.modelData.name; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { text: page.descriptions[componentCard.modelData.key] || ""; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
                    Item { Layout.fillHeight: true }
                    Text { text: componentCard.modelData.installed ? "Versione " + componentCard.modelData.version : componentCard.modelData.supported === false ? "Non adatto a questo hardware" : "Download richiesto"; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; textFormat: Text.PlainText; elide: Text.ElideRight }
                    AButton {
                        text: componentCard.modelData.installed ? "Verifica componenti…" : "Installa…"
                        Layout.fillWidth: true; implicitHeight: 36
                        enabled: !backend.busy && !page.compatibility.checking && !!page.compatibility.helperAvailable && componentCard.modelData.supported !== false
                        onClicked: { page.chosenAction = componentCard.modelData.key; page.chosenName = componentCard.modelData.name; installConfirm.open(); }
                    }
                }
            }
        }
    }
    Text { visible: !page.compatibility.helperAvailable || !!page.compatibility.error; width: parent.width; text: page.compatibility.error || (backend.systemInfo.live ? "Installa Aether su disco per aggiungere questi componenti in modo permanente." : "Il gestore dei componenti non è disponibile. Verifica l'installazione di Aether Update."); color: page.c.amber; font.pixelSize: 13; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
    GlassCard {
        width: parent.width; implicitHeight: energy.implicitHeight + 44
        ColumnLayout {
            id: energy
            x: 22; y: 22; width: parent.width - 44; spacing: 16
            RowLayout {
                Icon { name: "battery"; tint: page.c.green }
                Text { text: "Prestazioni con consapevolezza"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            }
            Text { text: "Il profilo Prestazioni può aumentare consumo e temperatura. Scegli Bilanciato per l'uso quotidiano; torna a Efficienza quando vuoi privilegiare l'autonomia."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            InfoRow { Layout.fillWidth: true; label: "Profilo attuale"; value: F.profile(backend.power.profile); valueColor: page.c.green }
            RowLayout {
                AButton { text: "Bilanciato"; enabled: !backend.busy && !!(backend.power.backend || {}).available; onClicked: backend.setProfile("balanced") }
                AButton { text: "Prestazioni"; enabled: !backend.busy && !!(backend.power.backend || {}).available; onClicked: backend.setProfile("performance") }
                Item { Layout.fillWidth: true }
                AButton { text: "Tutti i profili"; onClicked: backend.page = "power" }
            }
        }
    }
    ConfirmDialog { id: installConfirm; heading: "Configura " + page.chosenName + "?"; description: "Il sistema scaricherà e installerà i pacchetti richiesti, chiedendo l'autorizzazione amministratore. Steam e Mesa possono abilitare l'architettura i386; Flatpak configura anche Flathub. Potrebbero essere necessari spazio su disco e diversi minuti. Non verrà effettuato un riavvio automatico."; confirmText: "Continua"; onConfirmed: backend.compatibilityAction(page.chosenAction) }
}
