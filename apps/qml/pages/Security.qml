import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var security: backend.security
    spacing: 22
    PageHeading { width: parent.width; title: "Controllo e riservatezza."; subtitle: "Accesso al computer, blocco della sessione e aggiornamenti."; Layout.fillWidth: true }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: account.implicitHeight + 48
        ColumnLayout {
            id: account
            x: 24; y: 24; width: parent.width - 48
            spacing: 18
            RowLayout {
                Rectangle { width: 50; height: 50; radius: 16; color: page.c.accentBg; Icon { anchors.centerIn: parent; name: "user-identity"; width: 29; height: 29 } }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 5
                    Text { text: page.security.account || "Account corrente"; color: page.c.text; font.pixelSize: 21; font.weight: Font.DemiBold; textFormat: Text.PlainText }
                    Text { text: page.security.live ? "Account temporaneo della sessione Live" : "Account della sessione corrente"; color: page.c.secondary; font.pixelSize: 12 }
                }
                AButton { text: "Account e password"; enabled: backend.actions.users; onClicked: backend.openAction("users") }
            }
            Text { visible: !!page.security.live; text: "Durante l'installazione crea il tuo account personale e scegli una password. La sessione Live è pensata per la prova dell'hardware."; color: page.c.amber; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Divider { Layout.fillWidth: true }
            InfoRow { label: "Blocco automatico configurato"; value: page.security.autoLockConfigured ? (page.security.autoLock ? "Attivo" : "Disattivo") : "Preferenza non salvata esplicitamente"; Layout.fillWidth: true }
            InfoRow { label: "Tempo di blocco salvato"; value: page.security.lockTimeoutMinutes !== undefined && page.security.lockTimeoutMinutes !== null ? page.security.lockTimeoutMinutes + " min" : "Default del desktop"; Layout.fillWidth: true }
            InfoRow { label: "Secure Boot"; value: page.security.secureBoot === true ? "Attivo secondo il firmware" : page.security.secureBoot === false ? "Disattivo secondo il firmware" : "Non rilevabile"; Layout.fillWidth: true }
            InfoRow { label: "Protezione del kernel"; value: page.security.kernelLockdown || "Non esposta dal sistema"; Layout.fillWidth: true }
            RowLayout {
                AButton { text: "Blocca adesso"; iconName: "system-lock-screen"; onClicked: backend.sessionAction("lock") }
                AButton { text: "Preferenze del blocco"; enabled: backend.actions["lock-settings"]; onClicked: backend.openAction("lock-settings") }
                Item { Layout.fillWidth: true }
            }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: protection.implicitHeight + 44
        ColumnLayout {
            id: protection
            x: 22; y: 22; width: parent.width - 44
            spacing: 18
            Text { text: "Mantieni protetti i tuoi dati"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text { text: "Gli aggiornamenti verificano i pacchetti tramite i repository Debian configurati. Un backup separato conserva una copia dei file importanti."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.25 }
            RowLayout {
                AButton { text: "Aggiornamenti"; iconName: "system-software-update"; onClicked: backend.page = "updates" }
                AButton { text: "Backup dei file"; iconName: "document-save"; onClicked: backend.page = "storage" }
                Item { Layout.fillWidth: true }
            }
            Divider { Layout.fillWidth: true }
            Text { text: "I rapporti di Aether sono salvati localmente, solo quando li richiedi. Aether Control non invia automaticamente dati diagnostici."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.25 }
            Text { text: "Questa pagina non certifica lo stato del firewall o della cifratura dei dischi."; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
    }
}
