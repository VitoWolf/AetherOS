import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var desktop: backend.desktopOptions
    spacing: 22
    PageHeading { width: parent.width; title: "A modo tuo."; subtitle: "Materiali delicati, colori personali e movimento sotto controllo."; Layout.fillWidth: true }

    GlassCard {
        width:parent.width;implicitHeight:layoutOptions.implicitHeight+44
        ColumnLayout {
            id:layoutOptions;x:22;y:22;width:parent.width-44;spacing:19
            RowLayout {Layout.fillWidth:true
                ColumnLayout {Layout.fillWidth:true;spacing:6
                    Text {text:"La tua scrivania";color:page.c.text;font.pixelSize:22;font.weight:Font.DemiBold;font.letterSpacing:-.6}
                    Text {text:"Due disposizioni familiari. Lo stesso spazio Aether.";color:page.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                }
                IconBadge {name:"user-desktop";accent:page.c.accent;Layout.preferredWidth:42;Layout.preferredHeight:42}
            }
            RowLayout {Layout.fillWidth:true;spacing:12
                Repeater {model:[{key:"mac",label:"Aether Mac",detail:"Menu in alto e Dock centrale."},{key:"windows",label:"Aether Windows",detail:"Barra delle applicazioni in basso."},{key:"custom",label:"Personalizzata",detail:"Mantieni la tua disposizione."}]
                    delegate:Button {id:layoutChoice;required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:175;padding:13;hoverEnabled:true;enabled:!!page.desktop.available&&!backend.busy
                        Accessible.name:modelData.label
                        background:GlassCard {highlighted:page.desktop.layout===layoutChoice.modelData.key||layoutChoice.activeFocus}
                        contentItem:ColumnLayout {spacing:11
                            Rectangle {Layout.fillWidth:true;Layout.fillHeight:true;radius:10;color:page.c.light?"#dce7fa":"#30394d";clip:true
                                PrismArt {anchors.fill:parent;opacity:page.c.light?.9:.5}
                                Rectangle {x:0;y:0;width:parent.width;height:12;color:page.c.light?"#e6f0ff":"#414c60";visible:layoutChoice.modelData.key!=="windows"
                                    Row {x:6;anchors.verticalCenter:parent.verticalCenter;spacing:3;Repeater {model:3;Rectangle {width:6;height:2;radius:1;color:page.c.secondary}}}
                                }
                                Rectangle {anchors.horizontalCenter:parent.horizontalCenter;y:parent.height*.26;width:parent.width*.59;height:parent.height*.46;radius:5;color:page.c.light?"#f8faff":"#182235";border.width:1;border.color:page.c.border
                                    Row {x:5;y:5;spacing:3;Repeater {model:["#f97070","#efbd59","#5dcd93"];Rectangle {required property string modelData;width:3;height:3;radius:2;color:modelData}}}
                                    Rectangle {x:6;y:14;width:parent.width*.22;height:parent.height-19;radius:2;color:page.c.light?"#e1e9f4":"#303c51"}
                                }
                                Rectangle {anchors.horizontalCenter:parent.horizontalCenter;anchors.bottom:parent.bottom;anchors.bottomMargin:layoutChoice.modelData.key==="windows"?0:5;width:layoutChoice.modelData.key==="windows"?parent.width:parent.width*.58;height:layoutChoice.modelData.key==="windows"?15:16;radius:layoutChoice.modelData.key==="windows"?0:6;color:page.c.light?"#eaf3ff":"#435067"
                                    Row {anchors.centerIn:parent;spacing:4;Repeater {model:["#74bce3","#bc8ad7","#e6a76c","#83bfae"];Rectangle {required property string modelData;width:8;height:8;radius:2;color:modelData}}}
                                }
                            }
                            RowLayout {Text {text:layoutChoice.modelData.label;color:page.c.text;font.pixelSize:14;font.weight:Font.DemiBold;Layout.fillWidth:true}Icon {name:"check";tint:page.c.accent;Layout.preferredWidth:15;Layout.preferredHeight:15;visible:page.desktop.layout===layoutChoice.modelData.key}}
                            Text {text:layoutChoice.modelData.detail;color:page.c.secondary;font.pixelSize:11;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        }
                        onClicked:if(page.desktop.layout!==modelData.key)backend.setDesktopLayout(modelData.key)
                    }
                }
            }
            Divider {Layout.fillWidth:true}
            RowLayout {Layout.fillWidth:true
                ColumnLayout {Layout.fillWidth:true;spacing:6
                    Text {text:"Ingrandimento del Dock";color:page.c.text;font.pixelSize:14;font.weight:Font.Medium}
                    Text {text:"Le icone seguono il puntatore. Il movimento si ferma quando non interagisci. Ultra ed effetti disattivati sospendono l’ingrandimento senza cancellare la preferenza.";color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                }
                Toggle {checked:!!page.desktop.dockMagnification;enabled:!!page.desktop.available&&!backend.busy;Accessible.name:"Ingrandimento del Dock";onClicked:backend.setDockMagnification(checked)}
            }
            Divider {Layout.fillWidth:true}
            RowLayout {Layout.fillWidth:true
                ColumnLayout {Layout.fillWidth:true;spacing:6
                    Text {text:"Aether Stage";color:page.c.text;font.pixelSize:14;font.weight:Font.Medium}
                    Text {text:page.desktop.stageAvailable?"Una colonna laterale raccoglie i gruppi di finestre. Meta + Ctrl + G mantiene un'app con gli altri gruppi; Meta + Ctrl + Tab torna al gruppo precedente.":"Disponibile nella sessione Aether con il compositore KWin.";color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                }
                Toggle {checked:!!page.desktop.stageEnabled;enabled:!!page.desktop.stageAvailable&&!backend.busy;Accessible.name:"Aether Stage";onClicked:backend.setStageEnabled(checked)}
            }
        }
    }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        spacing: 14
        Repeater {
            model: [
                {key:"light", name:"Chiaro", bg:"#f0f2f7", panel:"#ffffff", side:"#e8ecf3", line:"#d0d5df", accent:"#2868cf"},
                {key:"dark", name:"Scuro", bg:"#101116", panel:"#191b23", side:"#1d202b", line:"#353844", accent:"#7bbaff"},
                {key:"oled", name:"OLED", bg:"#000000", panel:"#10131c", side:"#07080d", line:"#242a3b", accent:"#7bbaff"}
            ]
            delegate: Button {
                id: themeButton
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 205
                padding: 14
                hoverEnabled: true
                enabled: backend.actions.appearance
                Accessible.name: "Tema " + modelData.name
                onClicked: backend.setTheme(modelData.key)
                background: GlassCard { highlighted: backend.theme === themeButton.modelData.key || themeButton.hovered }
                contentItem: ColumnLayout {
                    spacing: 14
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 11
                        color: themeButton.modelData.bg
                        border.color: themeButton.modelData.line
                        Rectangle { x: 14; y: 17; width: parent.width - 28; height: parent.height - 42; radius: 8; color: themeButton.modelData.panel; border.color: themeButton.modelData.line
                            Rectangle { x: 0; y: 0; width: parent.width * 0.27; height: parent.height; radius: 8; color: themeButton.modelData.side }
                            Rectangle { x: 8; y: 12; width: 7; height: 7; radius: 4; color: "#e18a91" }
                            Rectangle { x: parent.width * 0.34; y: 20; width: parent.width * 0.47; height: 6; radius: 3; color: themeButton.modelData.accent }
                            Rectangle { x: parent.width * 0.34; y: 34; width: parent.width * 0.36; height: 4; radius: 2; color: themeButton.modelData.line }
                            Rectangle { x: parent.width * 0.34; y: 46; width: parent.width * 0.45; height: 4; radius: 2; color: themeButton.modelData.line }
                        }
                        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 8; width: parent.width * 0.58; height: 15; radius: 6; color: themeButton.modelData.panel; border.color: themeButton.modelData.line
                            Row { anchors.centerIn: parent; spacing: 6; Repeater { model: 4; Rectangle { width: 7; height: 7; radius: 2; color: themeButton.modelData.accent; opacity: 0.8 } } }
                        }
                    }
                    RowLayout {
                        Text { text: themeButton.modelData.name; color: page.c.text; font.pixelSize: 14; font.weight: Font.DemiBold; Layout.fillWidth: true }
                        Rectangle { width: 14; height: 14; radius: 7; color: backend.theme === themeButton.modelData.key ? page.c.accent : "transparent"; border.width: 1; border.color: backend.theme === themeButton.modelData.key ? page.c.accent : page.c.tertiary }
                    }
                }
            }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: personal.implicitHeight + 44
        ColumnLayout {
            id: personal
            x: 22; y: 22; width: parent.width - 44
            spacing: 17
            RowLayout {
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 7
                    Text { text: "Il tuo sfondo"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
                    Text { text: backend.wallpaper ? backend.wallpaper.split("/").pop() : "Sfondo Aether"; color: page.c.secondary; font.pixelSize: 13; textFormat: Text.PlainText; Layout.fillWidth: true; elide: Text.ElideRight }
                }
                AButton { text: "Scegli immagine"; iconName: "preferences-desktop-wallpaper"; enabled: backend.actions.appearance; onClicked: wallpaperPicker.open() }
            }
            Divider { Layout.fillWidth: true }
            RowLayout {
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 7
                    Text { text: "Colori dal tuo sfondo"; color: page.c.text; font.pixelSize: 14; font.weight: Font.Medium }
                    Text { text: "Usa una tonalità dell'immagine per i dettagli e i controlli."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
                Toggle { checked: backend.accent === "wallpaper"; enabled: backend.actions.appearance; Accessible.name: "Colori dallo sfondo"; onClicked: backend.setAccent(checked ? "wallpaper" : "scheme") }
            }
        }
    }

    PageHeading { width: parent.width; title: "Il movimento giusto."; subtitle: "Trasparenze secondo il profilo energetico. Il vetro usa il compositore del desktop quando disponibile."; Layout.fillWidth: true }
    GridLayout { width: parent.width;
        Layout.fillWidth: true
        columns: 2
        rowSpacing: 12
        columnSpacing: 12
        Repeater {
            model: [
                {key:"auto", name:"Automatici", detail:"Si adattano al profilo energetico."},
                {key:"full", name:"Completi", detail:"Vetro del compositore, entro i limiti del profilo."},
                {key:"reduced", name:"Ridotti", detail:"Meno effetti per un desktop più essenziale."},
                {key:"off", name:"Disattivati", detail:"Priorità alla sobrietà, senza animazioni."}
            ]
            delegate: Button {
                id: effect
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 104
                padding: 20
                enabled: backend.actions.appearance
                hoverEnabled: true
                Accessible.name: "Effetti " + modelData.name
                onClicked: backend.setEffects(modelData.key)
                background: GlassCard { highlighted: backend.effects === effect.modelData.key || effect.hovered }
                contentItem: ColumnLayout {
                    spacing: 9
                    Text { text: effect.modelData.name; color: backend.effects === effect.modelData.key ? page.c.accent : page.c.text; font.pixelSize: 16; font.weight: Font.DemiBold }
                    Text { text: effect.modelData.detail; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
            }
        }
    }
    Text { width: parent.width; text: "Il nero OLED può ridurre il consumo dei pannelli OLED. Sugli schermi LCD il consumo dipende soprattutto dalla retroilluminazione."; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    RowLayout { width: parent.width;
        AButton { text: "Schermi e ridimensionamento"; enabled: backend.actions.display; onClicked: backend.openAction("display") }
        AButton { text: "Impostazioni del desktop"; enabled: backend.actions.settings; onClicked: backend.openAction("settings") }
        Item { Layout.fillWidth: true }
    }
    GlassCard {
        width: parent.width; implicitHeight: desktopUpdate.implicitHeight + 44
        ColumnLayout {
            id: desktopUpdate
            x: 22; y: 22; width: parent.width - 44; spacing: 15
            Text { text: "Il desktop Aether"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Text { text: "Aggiorna i pannelli Aether alla nuova scrivania, con Dock, Launchpad e centro rapido. Prima viene salvata una copia della configurazione; le scelte personali di sfondo e tema rimangono disponibili."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            InfoRow { Layout.fillWidth: true; label: "Materiale del centro di controllo"; value: backend.glassEnabled ? "Vetro del compositore" : "Superficie opaca · risparmio o compositore non disponibile" }
            AButton { text: "Ripristina i componenti del desktop…"; iconName: "view-grid"; enabled: !!backend.actions["desktop-migrate"] && !backend.busy; onClicked: desktopConfirm.open() }
        }
    }
    ConfirmDialog { id: desktopConfirm; heading: "Aggiornare i pannelli Aether?"; description: "Il desktop salva una copia della configurazione, aggiorna i pannelli Aether riconosciuti e mantiene le tue preferenze. I pannelli personalizzati estranei ad Aether vengono preservati. La sessione non verrà riavviata."; confirmText: "Aggiorna desktop"; onConfirmed: backend.migrateDesktop() }
    FileDialog { id: wallpaperPicker; title: "Scegli uno sfondo"; currentFolder: backend.systemInfo.homeUrl; nameFilters: ["Immagini (*.png *.jpg *.jpeg *.webp *.bmp *.svg)"]; onAccepted: backend.setWallpaper(selectedFile) }
}
