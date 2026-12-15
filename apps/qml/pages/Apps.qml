import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var catalog: [
        {name:"Aether File", app:"Aether · Nativa", category:"Lavoro", description:"Cartelle, anteprime, preferiti e operazioni locali.", icon:"system-file-manager", action:"files"},
        {name:"Aether Note", app:"Aether · Nativa", category:"Lavoro", description:"Scrivi, cerca e archivia. Importa ed esporta Markdown.", icon:"document-edit", action:"notes"},
        {name:"Control", app:"Aether · Nativa", category:"Sistema", description:"Impostazioni, profili e controlli in un unico spazio.", icon:"preferences-system", page:"control"},
        {name:"Store", app:"KDE Discover", category:"Sistema", description:"Esplora e installa software dai repository configurati.", icon:"system-software-install", action:"store"},
        {name:"Monitor", app:"Aether · /proc", category:"Sistema", description:"CPU, memoria e processi. Campiona solo quando è visibile.", icon:"utilities-system-monitor", page:"monitor"},
        {name:"Pulizia", app:"Aether · APT", category:"Sistema", description:"Spazio e cache dei pacchetti, con azioni esplicite.", icon:"edit-clear", page:"storage", requires:"system"},
        {name:"Backup", app:"Aether · rsync", category:"Sistema", description:"Copia i file in una nuova cartella, anche su disco esterno.", icon:"document-save", page:"storage", requires:"backup"},
        {name:"Connect", app:"KDE Connect", category:"Connessioni", description:"Associa i dispositivi compatibili e scegli i permessi.", icon:"network-wireless", action:"connect"},
        {name:"Share", app:"KDE Connect", category:"Connessioni", description:"Condividi con dispositivi associati. Richiede la configurazione.", icon:"document-send", action:"connect"},
        {name:"Capture", app:"Spectacle", category:"Creatività", description:"Cattura una finestra, una regione o il tuo schermo.", icon:"spectacle", action:"screenshot"},
        {name:"Foto", app:"Gwenview", category:"Creatività", description:"Sfoglia le immagini e usa gli strumenti di Gwenview.", icon:"gwenview", action:"gallery"},
        {name:"Terminale", app:"Konsole", category:"Lavoro", description:"Shell, SSH e strumenti di sviluppo.", icon:"utilities-terminal", action:"terminal"},
        {name:"Archivi", app:"Ark", category:"Lavoro", description:"Apri e crea archivi con il gestore KDE.", icon:"package-x-generic", action:"archive"},
        {name:"Dischi", app:"KDE Partition Manager", category:"Sistema", description:"Ispeziona e gestisci le partizioni con il motore dedicato.", icon:"drive-harddisk", action:"partitions"},
        {name:"Password", app:"KWallet Manager", category:"Sistema", description:"Gestisci i portafogli KDE. Non è una sincronizzazione cloud.", icon:"security-high", action:"passwords"},
        {name:"Sicurezza", app:"Aether · Nativa", category:"Sistema", description:"Stato del firmware, blocco e limiti delle verifiche.", icon:"security-high", page:"security"},
        {name:"Migrazione desktop", app:"Aether · Migrazione", category:"Sistema", description:"Adotta le impostazioni Aether conservando una copia.", icon:"document-revert", page:"appearance", requires:"desktop-migrate"},
        {name:"Supporto e diagnosi", app:"Aether · Regole locali", category:"Sistema", description:"Segnali reali, consigli spiegati e rapporti privati.", icon:"help-about", page:"health", requires:"diagnostics"},
        {name:"Assistant locale", app:"Aether · Ollama opzionale", category:"Lavoro", description:"Domande a un modello locale già configurato, solo con consenso.", icon:"edit-comment", page:"assistant", requires:"assistant"},
        {name:"Spaces", app:"KWin · Panoramica", category:"Lavoro", description:"La panoramica nativa delle finestre e dei desktop.", icon:"view-grid", action:"workspaces"},
        {name:"Spotlight", app:"KRunner · Ricerca desktop", category:"Lavoro", description:"Applicazioni, azioni e contenuti secondo i plugin attivi.", icon:"edit-find", action:"spotlight"},
        {name:"Rete e NAS", app:"Dolphin · SMB", category:"Connessioni", description:"Apri le condivisioni di rete. Accesso e compatibilità vanno configurati.", icon:"network-server", action:"nas"},
        {name:"Browser", app:"Firefox ESR", category:"Connessioni", description:"Il web, con un browser completo.", icon:"firefox-esr", action:"browser"},
        {name:"Editor", app:"Kate", category:"Lavoro", description:"Testo e codice, con gli strumenti di Kate.", icon:"kate", action:"editor"},
        {name:"Musica", app:"Elisa", category:"Creatività", description:"Ascolta la tua raccolta musicale locale.", icon:"elisa", action:"music"},
        {name:"Video", app:"Haruna", category:"Creatività", description:"Riproduci i tuoi video con il lettore KDE.", icon:"haruna", action:"video"},
        {name:"Benvenuto", app:"Aether · Nativa", category:"Sistema", description:"Scegli il tuo stile e scopri il nuovo spazio.", icon:"help-about", action:"welcome"}
    ]
    property string category: "Tutte"
    function available(app) { return app.requires ? !!backend.actions[app.requires] : app.page ? true : !!backend.actions[app.action]; }
    function open(app) { if (app.page) backend.openControl(app.page); else backend.openAction(app.action); }
    property var filtered: catalog.filter(function(app) { return (page.category === "Tutte" || app.category === page.category) && (app.name + " " + app.app + " " + app.description).toLowerCase().indexOf(search.text.toLowerCase()) >= 0; })
    spacing: 22
    PageHeading { width: parent.width; title: "Uno spazio. I tuoi strumenti."; subtitle: "App Aether e motori open source, con nomi e disponibilità trasparenti."; Layout.fillWidth: true }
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
    RowLayout {
        width: parent.width; spacing: 8
        Repeater { model: ["Tutte", "Lavoro", "Creatività", "Connessioni", "Sistema"]
            delegate: AButton { required property string modelData; text: modelData; primary: page.category === modelData; quiet: page.category !== modelData; onClicked: page.category = modelData }
        }
        Item { Layout.fillWidth: true }
    }
    Text { width: parent.width; text: "Ogni scheda apre l'app o il pannello indicato. I componenti opzionali compaiono solo come disponibili se presenti sul computer."; color: page.c.secondary; font.pixelSize: 12; wrapMode: Text.WordWrap }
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
                        Text { text: page.available(appCard.modelData) ? "DISPONIBILE" : "NON RILEVATA"; color: page.available(appCard.modelData) ? page.c.green : page.c.tertiary; font.pixelSize: 9; font.letterSpacing: 0.6 }
                    }
                    Text { text: appCard.modelData.name; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
                    Text { text: appCard.modelData.description; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.2 }
                    Item { Layout.fillHeight: true }
                    RowLayout {
                        Text { text: appCard.modelData.app; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideRight }
                        AButton { text: "Apri"; implicitHeight: 32; implicitWidth: 56; enabled: page.available(appCard.modelData); onClicked: page.open(appCard.modelData) }
                    }
                }
            }
        }
    }
    Text { width: parent.width; visible: page.filtered.length === 0; text: "Nessuna applicazione corrisponde alla ricerca."; color: page.c.secondary; font.pixelSize: 14 }
}
