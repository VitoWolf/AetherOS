import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var catalog: [
        {name:"Benvenuto", app:"Aether · Nativa", description:"Personalizza e scopri il tuo nuovo spazio.", icon:"help-about", action:"welcome"},
        {name:"Aether File", app:"Aether · Nativa", description:"Cartelle, dischi e server in un unico spazio.", icon:"system-file-manager", action:"files"},
        {name:"Browser", app:"Firefox ESR", description:"Il web, con un browser completo.", icon:"firefox-esr", action:"browser"},
        {name:"Applicazioni", app:"Discover", description:"Scopri e installa software.", icon:"system-software-install", action:"store"},
        {name:"Foto", app:"Gwenview", description:"Visualizza le tue immagini.", icon:"gwenview", action:"gallery"},
        {name:"Aether Terminale", app:"Motore Konsole", description:"Shell, SSH e strumenti di sviluppo.", icon:"utilities-terminal", action:"terminal"},
        {name:"Editor", app:"Kate", description:"Testo e codice, con strumenti nativi.", icon:"kate", action:"editor"},
        {name:"Musica", app:"Elisa", description:"La tua raccolta musicale locale.", icon:"elisa", action:"music"},
        {name:"Video", app:"Haruna", description:"Riproduci i tuoi video locali.", icon:"haruna", action:"video"},
        {name:"Schermate", app:"Spectacle", description:"Cattura una finestra o lo schermo.", icon:"spectacle", action:"screenshot"},
        {name:"Monitor", app:"System Monitor", description:"Risorse, applicazioni e processi.", icon:"utilities-system-monitor", action:"monitor"},
        {name:"Dischi", app:"Partition Manager", description:"Gestisci le partizioni dei dischi.", icon:"partitionmanager", action:"partitions"},
        {name:"Impostazioni", app:"System Settings", description:"Configura ogni dettaglio del desktop.", icon:"preferences-system", action:"settings"}
    ]
    property var filtered: catalog.filter(function(app) { return (app.name + " " + app.app + " " + app.description).toLowerCase().indexOf(search.text.toLowerCase()) >= 0; })
    spacing: 22
    PageHeading { width: parent.width; title: "Il necessario, a portata di clic."; subtitle: "Applicazioni native integrate, con i loro nomi e le loro funzioni."; Layout.fillWidth: true }
    TextField { width: parent.width;
        id: search
        Layout.fillWidth: true
        implicitHeight: 46
        placeholderText: "Cerca un'applicazione…"
        color: page.c.text
        placeholderTextColor: page.c.tertiary
        leftPadding: 16
        font.pixelSize: 14
        selectByMouse: true
        background: Rectangle { radius: 14; color: page.c.surface; border.width: 1; border.color: search.activeFocus ? page.c.accent : page.c.border }
        Accessible.name: "Cerca un'applicazione"
    }
    GridLayout { width: parent.width;
        Layout.fillWidth: true
        columns: page.width < 700 ? 2 : 3
        columnSpacing: 14
        rowSpacing: 14
        Repeater {
            model: page.filtered
            delegate: GlassCard {
                id: appCard
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 213
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 19; spacing: 9
                    RowLayout {
                        Icon { name: appCard.modelData.icon; Layout.preferredWidth: 33; Layout.preferredHeight: 33 }
                        Item { Layout.fillWidth: true }
                        Text { text: backend.actions[appCard.modelData.action] ? "INCLUSA" : "NON INCLUSA"; color: backend.actions[appCard.modelData.action] ? page.c.green : page.c.tertiary; font.pixelSize: 9; font.letterSpacing: 0.6 }
                    }
                    Text { text: appCard.modelData.name; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
                    Text { text: appCard.modelData.description; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.2 }
                    Item { Layout.fillHeight: true }
                    RowLayout {
                        Text { text: appCard.modelData.app; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideRight }
                        AButton { text: "Apri"; implicitHeight: 32; implicitWidth: 56; enabled: !!backend.actions[appCard.modelData.action]; onClicked: backend.openAction(appCard.modelData.action) }
                    }
                }
            }
        }
    }
    Text { width: parent.width; visible: page.filtered.length === 0; text: "Nessuna applicazione corrisponde alla ricerca."; color: page.c.secondary; font.pixelSize: 14 }
}
