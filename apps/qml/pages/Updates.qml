import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var updates: backend.updates
    property var maintenance: backend.maintenance
    property var automation: maintenance.automation || ({})
    property var recovery: maintenance.recovery || automation.recovery || ({})
    property string pendingMode: "off"
    property var aetherPackages: (updates.packages || []).filter(function(p){return String(p.name).indexOf("aether-")===0;})
    property var restart: maintenance.restart || ({})
    property var release: maintenance.release || ({})
    property var preflight: maintenance.preflight || ({})
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "SEMPRE CON TE"; title: "Le novità arrivano qui."; subtitle: "Un sistema che evolve. Scegli tu quanto automatizzare." }
    GlassCard {
        width: parent.width; implicitHeight: status.implicitHeight + 48
        ColumnLayout {
            id: status
            x: 24; y: 24; width: parent.width - 48; spacing: 18
            RowLayout {
                spacing: 18
                Rectangle { width: 60; height: 60; radius: 20; color: page.c.accentBg; Icon { anchors.centerIn: parent; name: "system-software-update"; tint: page.c.accent; width: 31; height: 31 } }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 7
                    Text { text: !page.updates.available ? "Verifica non disponibile" : page.updates.count > 0 ? page.updates.count + " aggiornamenti disponibili" : "Nessun aggiornamento nell'indice locale"; color: page.c.text; font.pixelSize: 23; font.letterSpacing: -0.5; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { text: (page.maintenance.updates || {}).last_refresh_utc ? "Indice verificato · " + F.date(page.maintenance.updates.last_refresh_utc) : "Controlla online per aggiornare l'indice dei pacchetti."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
            }
            RowLayout {
                spacing: 10
                AButton { text: "Controlla online"; iconName: "view-refresh"; enabled: !backend.busy && !!backend.actions.system; onClicked: backend.systemAction("refresh") }
                AButton { text: "Installa aggiornamenti"; primary: true; enabled: !backend.busy && !!page.updates.available && page.updates.count > 0 && !backend.systemInfo.live && page.preflight.allowed !== false; onClicked: upgradeConfirm.open() }
                Item { Layout.fillWidth: true }
            }
            Text { visible: !!backend.systemInfo.live; text: "Gli aggiornamenti permanenti si installano dopo l'installazione di Aether su disco."; color: page.c.amber; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Text { visible: !!page.updates.error; text: page.updates.error || ""; color: page.c.amber; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
            Repeater { model: (page.preflight.blockers || []).concat(page.preflight.warnings || []); delegate: Text { required property string modelData; text: modelData; color: page.c.amber; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText } }
        }
    }
    GlassCard {
        width:parent.width;implicitHeight:automaticContent.implicitHeight+44
        ColumnLayout {
            id:automaticContent;x:22;y:22;width:parent.width-44;spacing:18
            RowLayout {spacing:12
                IconBadge {name:"system-software-update";accent:page.c.accent;Layout.preferredWidth:40;Layout.preferredHeight:40}
                ColumnLayout {Layout.fillWidth:true;spacing:5
                    Text {text:"Aggiornamenti automatici";color:page.c.text;font.pixelSize:18;font.weight:Font.DemiBold}
                    Text {text:"Solo componenti Aether · facoltativi";color:page.c.secondary;font.pixelSize:12}
                }
                Text {text:page.automation.enabled?"ATTIVI":"DISATTIVATI";color:page.automation.enabled?page.c.green:page.c.tertiary;font.pixelSize:10;font.weight:Font.Medium;font.letterSpacing:.6}
            }
            GridLayout {Layout.fillWidth:true;columns:2;columnSpacing:10;rowSpacing:10
                Repeater {model:[{mode:"off",title:"Decido io",detail:"Controllo e installazione manuali.",icon:"preferences-system"},{mode:"check",title:"Controlla",detail:"Verifica se sono disponibili novità.",icon:"edit-find"},{mode:"download",title:"Scarica",detail:"Prepara i pacchetti, installo io.",icon:"document-save"},{mode:"install",title:"Installa",detail:"Aggiorna Aether quando è possibile.",icon:"check"}]
                    delegate:Button {id:modeButton;required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:91;padding:15;hoverEnabled:true
                        enabled:(modelData.mode==="off"||!!page.automation.available)&&!backend.busy
                        Accessible.name:"Aggiornamenti: "+modelData.title
                        readonly property bool selected:(page.automation.mode||"off")===modelData.mode
                        background:GlassCard {radius:13;highlighted:modeButton.selected||modeButton.activeFocus;color:modeButton.hovered?page.c.surfaceRaised:page.c.surface}
                        contentItem:ColumnLayout {spacing:9
                            RowLayout {spacing:9;Icon {name:modeButton.modelData.icon;tint:modeButton.selected?page.c.accent:page.c.secondary;Layout.preferredWidth:18;Layout.preferredHeight:18}Text {text:modeButton.modelData.title;color:page.c.text;font.pixelSize:14;font.weight:Font.DemiBold;Layout.fillWidth:true}Icon {name:"check";tint:page.c.accent;Layout.preferredWidth:14;Layout.preferredHeight:14;visible:modeButton.selected}}
                            Text {text:modeButton.modelData.detail;color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        }
                        onClicked:{if(modelData.mode==="install"){page.pendingMode=modelData.mode;automaticConfirm.open();}else backend.setAutomation(modelData.mode);}
                    }
                }
            }
            Text {text:page.automation.available?"Il controllo pianificato richiede alimentazione esterna, rete non a consumo e almeno 15 minuti di inattività. Se le condizioni non sono adatte, Aether rimanda. Non è previsto alcun riavvio automatico.":backend.systemInfo.live?"Queste preferenze saranno disponibili dopo l'installazione su disco.":"Serve un repository Aether firmato e configurato prima di attivare l'automazione.";color:page.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.35}
            Text {text:"Kernel e pacchetti Debian restano sotto il tuo controllo con Installa aggiornamenti. L'installazione automatica riguarda soltanto i sei componenti Aether e richiede un punto di recupero verificato.";color:page.c.tertiary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
            InfoRow {Layout.fillWidth:true;visible:!!(page.automation.last_run||{}).status;label:"Ultima attività automatica";value:({current:"Nessuna novità",available:"Novità disponibili",downloaded:"Pacchetti pronti",installed:"Aggiornato",postponed:"Rimandata",failed:"Da verificare",restored:"Versione precedente ripristinata"})[(page.automation.last_run||{}).status]||"In attesa"}
            AButton {text:"Aggiorna solo Aether";iconName:"system-software-update";enabled:!backend.busy&&!!page.automation.available;onClicked:aetherConfirm.open()}
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: restartContent.implicitHeight + 44
        ColumnLayout {
            id: restartContent
            x: 22; y: 22; width: parent.width - 44; spacing: 14
            RowLayout {
                Icon { name: "system-reboot"; tint: page.restart.required ? page.c.amber : page.c.accent }
                Text { text: F.restart(page.restart.level); color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                AButton { text: "Riavvia…"; enabled: !backend.busy; onClicked: rebootConfirm.open() }
            }
            Text { text: page.restart.required ? "Salva i tuoi file e riavvia quando sei pronto. L'aggiornamento non riavvia il computer da solo." : page.restart.required === null || !page.restart.level ? "Nessun segnale affidabile conferma un riavvio obbligatorio. Alcune applicazioni possono richiedere di essere riaperte." : "Puoi continuare a lavorare. Il riavvio rimane una tua scelta."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            Repeater { model: page.restart.reasons || []; delegate: Text { required property string modelData; text: modelData; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText } }
            InfoRow { Layout.fillWidth: true; label: "Kernel in esecuzione"; value: page.restart.running_kernel || backend.systemInfo.kernel }
        }
    }
    GlassCard {
        width: parent.width; visible: (page.updates.packages || []).length > 0
        implicitHeight: packages.implicitHeight + 44
        ColumnLayout {
            id: packages
            x: 22; y: 22; width: parent.width - 44; spacing: 14
            Text { text: "Cosa cambia"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Repeater {
                model: (page.updates.packages || []).slice(0, 20)
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Text { text: modelData.name; color: page.c.text; font.pixelSize: 13; Layout.fillWidth: true; textFormat: Text.PlainText; elide: Text.ElideRight }
                    Text { text: (modelData.installed || "Nuovo") + " → " + modelData.candidate; color: page.c.secondary; font.pixelSize: 11; Layout.maximumWidth: page.width * 0.53; textFormat: Text.PlainText; elide: Text.ElideMiddle }
                }
            }
            Text { visible: (page.updates.count || 0) > 20; text: "E altri " + (page.updates.count - 20) + " pacchetti."; color: page.c.tertiary; font.pixelSize: 12 }
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: details.implicitHeight + 44
        ColumnLayout {
            id: details
            x: 22; y: 22; width: parent.width - 44; spacing: 15
            Text { text: "La versione che stai usando"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            InfoRow { label: "Sistema"; value: (page.release.os || {}).name || backend.systemInfo.base; Layout.fillWidth: true }
            InfoRow { label: "Aether Control in esecuzione"; value: backend.systemInfo.controlVersion; Layout.fillWidth: true }
            Repeater { model: page.release.components || []; delegate: InfoRow { required property var modelData; Layout.fillWidth: true; label: modelData.name; value: modelData.version || "Non installato" } }
            Divider { Layout.fillWidth: true }
            Text { text: "Il gestore avanzato permette di verificare il repository firmato e il canale Aether. Gli aggiornamenti del sistema provengono dai repository APT configurati."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            RowLayout {
                AButton { text: "Repository avanzato"; iconName: "system-software-update"; enabled: !!backend.actions["aether-update"]; onClicked: backend.openAction("aether-update") }
                AButton { text: "Ripristino e attività"; iconName: "document-revert"; onClicked: backend.page = "recovery" }
                Item { Layout.fillWidth: true }
            }
        }
    }
    HistoryCard { width: parent.width; history: page.maintenance.history || ({}) }
    ConfirmDialog {id:automaticConfirm;heading:"Lasciare che Aether si aggiorni?";description:"I componenti Aether verranno aggiornati automaticamente su alimentazione esterna, rete non a consumo e computer inattivo. Prima dell'installazione viene verificata una copia recuperabile della versione corrente. File personali, kernel e pacchetti Debian sono esclusi da questa operazione. Nessun riavvio automatico.";confirmText:"Attiva installazione";onConfirmed:backend.setAutomation(page.pendingMode)}
    ConfirmDialog {id:aetherConfirm;heading:"Aggiornare i componenti Aether?";description:"Verranno scaricati e verificati i componenti Aether. Prima di installarli viene conservata la versione corrente per il recupero. Non verranno eseguiti riavvii automatici né aggiornamenti del kernel.";confirmText:"Aggiorna Aether";onConfirmed:backend.systemAction("upgrade-aether")}
    ConfirmDialog { id: upgradeConfirm; heading: "Installare gli aggiornamenti?"; description: "Verranno verificati e aggiornati i pacchetti del sistema. Quando Btrfs è disponibile viene prima creato uno snapshot del volume di sistema. Mantieni il computer alimentato e attendi la conclusione. Non avverrà alcun riavvio automatico."; confirmText: "Installa"; onConfirmed: backend.systemAction("upgrade") }
    ConfirmDialog { id: rebootConfirm; heading: "Riavviare il computer?"; description: "Salva prima i documenti aperti. Il riavvio chiude la sessione e riavvia Aether OS."; confirmText: "Riavvia"; onConfirmed: backend.sessionAction("reboot") }
}
