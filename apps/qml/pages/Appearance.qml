import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    spacing: 22
    PageHeading { width: parent.width; title: "A modo tuo."; subtitle: "Materiali delicati, colori personali e movimento sotto controllo."; Layout.fillWidth: true }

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
            Text { text: "Il desktop Aether Prism"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Text { text: "Aggiorna i pannelli Aether alla nuova scrivania Prism, con Dock, Launchpad e centro rapido. Prima viene salvata una copia della configurazione; le scelte personali di sfondo e tema rimangono disponibili."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            InfoRow { Layout.fillWidth: true; label: "Materiale del centro di controllo"; value: backend.glassEnabled ? "Vetro del compositore" : "Superficie opaca · risparmio o compositore non disponibile" }
            AButton { text: "Aggiorna il desktop Prism…"; iconName: "view-grid"; enabled: !!backend.actions["desktop-migrate"] && !backend.busy; onClicked: desktopConfirm.open() }
        }
    }
    ConfirmDialog { id: desktopConfirm; heading: "Aggiornare i pannelli Aether?"; description: "Il desktop salva una copia della configurazione, aggiorna i pannelli Aether riconosciuti e mantiene le tue preferenze. I pannelli personalizzati estranei ad Aether vengono preservati. La sessione non verrà riavviata."; confirmText: "Aggiorna desktop"; onConfirmed: backend.migrateDesktop() }
    FileDialog { id: wallpaperPicker; title: "Scegli uno sfondo"; currentFolder: backend.systemInfo.homeUrl; nameFilters: ["Immagini (*.png *.jpg *.jpeg *.webp *.bmp *.svg)"]; onAccepted: backend.setWallpaper(selectedFile) }
}
