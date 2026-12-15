import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var security: backend.security
    property var access: backend.access
    spacing: 22
    PageHeading { width: parent.width; title: "Controllo e riservatezza."; subtitle: "Accesso al computer, blocco della sessione e aggiornamenti."; Layout.fillWidth: true }

    GlassCard {
        width:parent.width;implicitHeight:authorization.implicitHeight+48
        ColumnLayout {
            id:authorization;x:24;y:24;width:parent.width-48;spacing:18
            RowLayout {
                IconBadge {name:"security-high";accent:page.c.accent;Layout.preferredWidth:44;Layout.preferredHeight:44}
                ColumnLayout {Layout.fillWidth:true;spacing:6
                    Text {text:"Le autorizzazioni, a modo tuo";color:page.c.text;font.pixelSize:20;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    Text {text:"Scegli una volta come gestire le operazioni comuni su questo computer.";color:page.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                }
            }
            RowLayout {Layout.fillWidth:true;spacing:12
                Repeater {model:[
                    {key:"standard",name:"Standard",detail:"Conferma con la password quando necessario. Il sistema può ricordarla per un breve intervallo.",icon:"system-lock-screen"},
                    {key:"personal",name:"Computer personale",detail:"Autorizza stabilmente le operazioni Aether e le azioni locali previste. La scelta vale per il tuo account.",icon:"user-home"}
                ]
                    delegate:Button {id:accessMode;required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:150;padding:18;hoverEnabled:true;enabled:!!page.access.available&&!backend.busy&&!(modelData.key==="standard"&&page.access.passwordless_local)
                        Accessible.name:modelData.name
                        background:GlassCard {highlighted:page.access.mode===accessMode.modelData.key||accessMode.activeFocus}
                        contentItem:ColumnLayout {spacing:10
                            RowLayout {Icon {name:accessMode.modelData.icon;tint:page.c.accent;Layout.preferredWidth:20;Layout.preferredHeight:20}Text {text:accessMode.modelData.name;color:page.c.text;font.pixelSize:15;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap}Icon {name:"check";tint:page.c.accent;Layout.preferredWidth:17;Layout.preferredHeight:17;visible:page.access.mode===accessMode.modelData.key}}
                            Text {text:accessMode.modelData.key==="standard"&&page.access.passwordless_local?"Imposta prima una password per richiedere nuovamente l’autorizzazione.":accessMode.modelData.detail;color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.2}
                        }
                        onClicked:if(modelData.key!==page.access.mode){if(modelData.key==="personal")personalConfirm.open();else backend.setAccessMode("standard")}
                    }
                }
            }
            Text {text:page.access.message||"L'autorizzazione personale può essere revocata scegliendo Standard.";color:page.access.available&&!page.access.access_repair_required?page.c.secondary:page.c.amber;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap;textFormat:Text.PlainText}
            Text {visible:page.access.mode==="personal";text:"Chi può usare questa sessione potrà svolgere le operazioni autorizzate senza la tua password. Le altre applicazioni e i comandi amministrativi mantengono le proprie richieste.";color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
        }
    }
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
                    Text { text: page.security.live ? "Account temporaneo della sessione Live" : "Account della sessione corrente"; color: page.c.secondary; font.pixelSize: 13 }
                }
                AButton { text: (page.access.passwordless_local || page.access.password_state === "unset") ? "Imposta password" : "Cambia password"; enabled: !!page.access.available && !backend.busy; onClicked: passwordDialog.open() }
            }
            Text { visible: !!page.security.live; text: "La sessione Live non richiede una password. Durante l'installazione puoi scegliere una password di almeno 4 caratteri oppure un account senza password con accesso automatico."; color: page.c.amber; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Divider { Layout.fillWidth: true }
            InfoRow { label: "Password del tuo account"; value: page.access.passwordless_local ? "Accesso locale senza password" : page.access.password_state === "set" ? "Impostata" : page.access.password_state === "unset" ? "Non impostata" : page.access.password_state === "locked" ? "Accesso con password bloccato" : "Verifica in corso"; Layout.fillWidth: true }
            InfoRow { label: "Accesso automatico"; value: page.access.autologin === true ? "Attivo per questo account" : page.access.autologin === false ? "Disattivo" : "Non rilevabile"; Layout.fillWidth: true }
            InfoRow { label: "Blocco automatico configurato"; value: page.security.autoLockConfigured ? (page.security.autoLock ? "Attivo" : "Disattivo") : "Preferenza non salvata esplicitamente"; Layout.fillWidth: true }
            InfoRow { label: "Tempo di blocco salvato"; value: page.security.lockTimeoutMinutes !== undefined && page.security.lockTimeoutMinutes !== null ? page.security.lockTimeoutMinutes + " min" : "Default del desktop"; Layout.fillWidth: true }
            InfoRow { label: "Secure Boot"; value: page.security.secureBoot === true ? "Attivo secondo il firmware" : page.security.secureBoot === false ? "Disattivo secondo il firmware" : "Non rilevabile"; Layout.fillWidth: true }
            InfoRow { label: "Protezione del kernel"; value: page.security.kernelLockdown || "Non esposta dal sistema"; Layout.fillWidth: true }
            RowLayout {
                AButton { text: "Blocca adesso"; iconName: "system-lock-screen"; onClicked: backend.sessionAction("lock") }
                AButton { text: "Preferenze del blocco"; enabled: backend.actions["lock-settings"]; onClicked: backend.openAction("lock-settings") }
                AButton { text: "Gestisci account"; enabled: !!backend.actions.users; onClicked: backend.openAction("users") }
                Item { Layout.fillWidth: true }
            }
        }
    }

    ConfirmDialog {id:personalConfirm;heading:"Autorizzare questo computer personale?";description:"Le operazioni Aether e le azioni locali previste non richiederanno più la password per questo account amministratore. Chi usa la tua sessione avrà le stesse autorizzazioni. Puoi tornare a Standard in qualsiasi momento.";confirmText:"Usa modalità personale";onConfirmed:backend.setAccessMode("personal")}
    Dialog {
        id:passwordDialog;parent:Overlay.overlay;anchors.centerIn:parent;width:Math.min(460,parent?parent.width-64:460);modal:true;padding:26;closePolicy:Popup.CloseOnEscape
        background:GlassCard {color:page.c.surfaceRaised}
        onOpened:{passwordInput.text="";passwordAgain.text="";passwordInput.forceActiveFocus()}
        onClosed:{passwordInput.text="";passwordAgain.text=""}
        contentItem:ColumnLayout {spacing:17
            Text {text:"La tua nuova password";color:page.c.text;font.pixelSize:22;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Text {text:"Da 4 a 128 caratteri. La password non compare nei comandi o nei rapporti. Il login automatico e la modalità di autorizzazione mantengono la scelta attuale.";color:page.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
            TextField {id:passwordInput;Layout.fillWidth:true;implicitHeight:42;echoMode:TextInput.Password;placeholderText:"Nuova password";passwordCharacter:"●";maximumLength:128;selectByMouse:true;color:page.c.text;leftPadding:12;rightPadding:12;background:Rectangle {radius:9;color:page.c.search;border.width:1;border.color:passwordInput.activeFocus?page.c.accent:page.c.border} onAccepted:passwordAgain.forceActiveFocus()}
            TextField {id:passwordAgain;Layout.fillWidth:true;implicitHeight:42;echoMode:TextInput.Password;placeholderText:"Ripeti la password";passwordCharacter:"●";maximumLength:128;selectByMouse:true;color:page.c.text;leftPadding:12;rightPadding:12;background:Rectangle {radius:9;color:page.c.search;border.width:1;border.color:passwordAgain.activeFocus?page.c.accent:page.c.border} onAccepted:if(passwordSave.enabled)passwordSave.clicked()}
            Text {text:passwordAgain.text!==""&&passwordInput.text!==passwordAgain.text?"Le due password devono coincidere.":"Una frase più lunga protegge meglio i tuoi dati.";color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            RowLayout {Item {Layout.fillWidth:true}AButton {text:"Annulla";onClicked:passwordDialog.close()}AButton {id:passwordSave;text:"Salva password";primary:true;enabled:passwordInput.text.length>=4&&passwordInput.text===passwordAgain.text&&!backend.busy;onClicked:{backend.setAccountPassword(passwordInput.text);passwordDialog.close()}}}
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
            Text { text: "Gli aggiornamenti verificano i pacchetti tramite i repository Debian configurati. Un backup separato conserva una copia dei file importanti."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.25 }
            RowLayout {
                AButton { text: "Aggiornamenti"; iconName: "system-software-update"; onClicked: backend.page = "updates" }
                AButton { text: "Backup dei file"; iconName: "document-save"; onClicked: backend.page = "storage" }
                Item { Layout.fillWidth: true }
            }
            Divider { Layout.fillWidth: true }
            Text { text: "I rapporti di Aether sono salvati localmente, solo quando li richiedi. Aether Control non invia automaticamente dati diagnostici."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.25 }
            Text { text: "Questa pagina non certifica lo stato del firewall o della cifratura dei dischi."; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
    }
}
