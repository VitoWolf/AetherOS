import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var maintenance: backend.maintenance
    property var recovery: maintenance.recovery || (maintenance.automation || {}).recovery || ({})
    property var recoveryNames: ({none:"Nessun punto di recupero",prepared:"Punto di recupero pronto",installing:"Aggiornamento in corso",succeeded:"Versione precedente disponibile",restoring:"Ripristino in corso",restored:"Versione precedente ripristinata",failed:"Recupero da verificare",unavailable:"Recupero non disponibile"})
    property var snapshots: maintenance.snapshots || ({})
    property string snapshotToRemove: ""
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "PRENDITI CURA DEL SISTEMA"; title: "Un punto a cui tornare."; subtitle: "Copie dei file, snapshot e cronologia. Sai sempre cosa è cambiato." }
    GlassCard {
        width:parent.width;implicitHeight:otaRecovery.implicitHeight+44
        ColumnLayout {
            id:otaRecovery;x:22;y:22;width:parent.width-44;spacing:17
            RowLayout {spacing:13
                IconBadge {name:"document-revert";accent:page.c.cyan;Layout.preferredWidth:44;Layout.preferredHeight:44}
                ColumnLayout {Layout.fillWidth:true;spacing:5
                    Text {text:"Tornare a un Aether conosciuto";color:page.c.text;font.pixelSize:18;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    Text {text:page.recoveryNames[page.recovery.state]||"Verifica del recupero…";color:page.recovery.available?page.c.green:page.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                }
            }
            Text {text:"Gli aggiornamenti protetti conservano i pacchetti Aether della versione corrente. Se l'installazione fallisce o viene interrotta, il servizio tenta il ripristino automatico della transazione verificata.";color:page.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.35}
            Text {visible:!!page.recovery.reason;text:page.recovery.reason||"";textFormat:Text.PlainText;color:page.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
            InfoRow {Layout.fillWidth:true;visible:!!page.recovery.from_version;label:"Versione recuperabile";value:page.recovery.from_version||"—"}
            InfoRow {Layout.fillWidth:true;visible:!!page.recovery.to_version;label:"Versione della transazione";value:page.recovery.to_version||"—"}
            Text {text:"Il recupero riguarda i sei componenti Aether. Non ripristina documenti, kernel, partizione EFI o un sistema che non riesce ad avviarsi. Per il volume di sistema restano disponibili snapshot e supporto Live.";color:page.c.tertiary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
            AButton {text:"Ripristina versione precedente…";iconName:"document-revert";enabled:!!page.recovery.available&&!backend.busy&&page.recovery.state!=="restoring";onClicked:rollbackConfirm.open()}
        }
    }
    RowLayout {
        width: parent.width; spacing: 14
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Snapshot"; value: page.maintenance.available ? String(page.snapshots.count || 0) : "—"; subtitle: page.snapshots.supported ? "Volume Btrfs disponibile" : "Verifica il filesystem del sistema"; iconName: "document-revert"; valueColor: page.c.cyan }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Spazio disponibile"; value: F.number((page.maintenance.storage || {}).available_gib, 1, "GB"); subtitle: "Sul volume di sistema"; iconName: "drive-harddisk" }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Attività"; value: page.maintenance.available ? String((page.maintenance.history || {}).count || 0) : "—"; subtitle: "Operazioni registrate"; iconName: "help-about" }
    }
    GlassCard {
        width: parent.width; implicitHeight: protection.implicitHeight + 44
        ColumnLayout {
            id: protection
            x: 22; y: 22; width: parent.width - 44; spacing: 17
            Text { text: "Prima di cambiare qualcosa"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text { text: page.snapshots.supported ? "Uno snapshot conserva una vista in sola lettura del volume di sistema. La cartella personale e le partizioni separate, inclusa EFI, richiedono un backup dedicato." : page.snapshots.reason || page.maintenance.error || "Verifica di manutenzione non disponibile."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; lineHeight: 1.35 }
            RowLayout {
                AButton { text: "Crea snapshot"; iconName: "document-revert"; primary: true; enabled: !!page.snapshots.supported && !backend.busy; onClicked: backend.systemAction("snapshot") }
                AButton { text: "Backup dei file"; iconName: "system-file-manager"; onClicked: backend.page = "storage" }
                Item { Layout.fillWidth: true }
            }
            Divider { Layout.fillWidth: true }
            Text { text: "Il ripristino di uno snapshot completo del sistema si esegue da un supporto Live. Il recupero automatico Aether descritto sopra protegge invece le transazioni dei componenti Aether."; color: page.c.amber; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            RowLayout {
                AButton { text: "Guida al recupero"; iconName: "help-contents"; enabled: !!backend.actions["recovery-guide"]; onClicked: backend.openAction("recovery-guide") }
                AButton { text: "Esporta diagnosi"; iconName: "document-save"; enabled: !!backend.actions.diagnostics; onClicked: backend.exportDiagnostics() }
                Item { Layout.fillWidth: true }
            }
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: snapshotList.implicitHeight + 44
        ColumnLayout {
            id: snapshotList
            x: 22; y: 22; width: parent.width - 44; spacing: 16
            Text { text: "Snapshot disponibili"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Text { visible: (page.snapshots.items || []).length === 0; text: page.snapshots.supported ? "Non ci sono ancora snapshot. Puoi creare il primo prima di modificare il sistema." : "Nessuno snapshot disponibile per questo sistema."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Repeater {
                model: page.snapshots.items || []
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true; spacing: 8
                    RowLayout {
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 6
                            Text { text: F.date(modelData.created_at_utc); color: page.c.text; font.pixelSize: 14; font.weight: Font.Medium; Layout.fillWidth: true; textFormat: Text.PlainText }
                            Text { text: modelData.id; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideMiddle; textFormat: Text.PlainText }
                        }
                        Text { text: modelData.read_only === true ? "Sola lettura" : "Da verificare"; color: modelData.read_only === true ? page.c.green : page.c.amber; font.pixelSize: 11 }
                        AButton { text: "Rimuovi…"; danger: true; implicitHeight: 32; enabled: modelData.read_only === true && !backend.busy; onClicked: { page.snapshotToRemove = modelData.id; removeConfirm.open(); } }
                    }
                    Text { text: modelData.path || ""; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
                    Divider { Layout.fillWidth: true; Layout.topMargin: 6 }
                }
            }
        }
    }
    HistoryCard { width: parent.width; history: page.maintenance.history || ({}) }
    ConfirmDialog { id: removeConfirm; heading: "Rimuovere questo snapshot?"; description: "Verrà eliminato definitivamente lo snapshot " + page.snapshotToRemove + ". Gli altri snapshot e i file in uso restano disponibili. Questa copia non potrà più essere usata per il recupero."; confirmText: "Rimuovi snapshot"; destructive: true; onConfirmed: backend.removeSnapshot(page.snapshotToRemove) }
    ConfirmDialog {id:rollbackConfirm;heading:"Ripristinare la versione precedente?";description:"Verranno ripristinati i sei pacchetti Aether conservati e verificati prima dell'ultimo aggiornamento protetto. Salva il lavoro aperto. Documenti, kernel e pacchetti Debian restano invariati. Al termine può servire riaprire le applicazioni o la sessione.";confirmText:"Ripristina Aether";onConfirmed:backend.systemAction("rollback-aether")}

}
