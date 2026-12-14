import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "Format.js" as F

ApplicationWindow {
    id: window
    objectName: "aetherWindow"
    width: 1200
    height: 820
    minimumWidth: 820
    minimumHeight: 640
    visible: true
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint
    title: "Aether Control"
    font.family: "Inter"
    font.pixelSize: 13
    readonly property var c: backend.colors
    readonly property bool compact: width < 1040
    readonly property int sidebarWidth: compact ? 78 : 218
    readonly property var pages: ({overview:"Overview", control:"Control", power:"Power", monitor:"Monitor", storage:"Storage", updates:"Updates", apps:"Apps", appearance:"Appearance", security:"Security", about:"About", recovery:"Recovery", gaming:"Gaming"})
    readonly property var navigation: [
        {key:"overview", name:"Panoramica", icon:"view-grid", category:"IL TUO AETHER"},
        {key:"control", name:"Centro di controllo", icon:"preferences-system", category:""},
        {key:"power", name:"Energia e batteria", icon:"battery", category:""},
        {key:"monitor", name:"Monitor", icon:"utilities-system-monitor", category:""},
        {key:"apps", name:"Applicazioni", icon:"applications-all", category:"PERSONALIZZA"},
        {key:"gaming", name:"Gaming e compatibilità", icon:"input-gaming", category:""},
        {key:"appearance", name:"Aspetto", icon:"preferences-desktop-theme", category:""},
        {key:"storage", name:"Archiviazione", icon:"drive-harddisk", category:"SISTEMA"},
        {key:"updates", name:"Aggiornamenti", icon:"system-software-update", category:""},
        {key:"recovery", name:"Ripristino", icon:"document-revert", category:""},
        {key:"security", name:"Sicurezza", icon:"security-high", category:""},
        {key:"about", name:"Informazioni", icon:"help-about", category:""}
    ]
    function searchResults(query) {
        var all = navigation.slice();
        var apps = [
            {key:"files", name:"Apri File", icon:"system-file-manager", app:true},
            {key:"browser", name:"Apri Browser", icon:"firefox-esr", app:true},
            {key:"terminal", name:"Apri Terminale", icon:"utilities-terminal", app:true},
            {key:"settings", name:"Impostazioni del desktop", icon:"preferences-system", app:true},
            {key:"aether-update", name:"Aether Update", icon:"system-software-update", app:true}
        ];
        for (var i = 0; i < apps.length; ++i) if (backend.actions[apps[i].key]) all.push(apps[i]);
        var needle = query.trim().toLocaleLowerCase();
        return all.filter(function(item) { return item.name.toLocaleLowerCase().indexOf(needle) >= 0; });
    }
    function activateSearch() {
        var result = commandList.model[commandList.currentIndex];
        if (!result) return;
        commandPalette.close();
        if (result.app) backend.openAction(result.key); else backend.page = result.key;
    }
    onActiveChanged: backend.setWindowActive(active && visible && visibility !== Window.Minimized)
    onVisibleChanged: backend.setWindowActive(active && visible && visibility !== Window.Minimized)
    onVisibilityChanged: backend.setWindowActive(active && visible && visibility !== Window.Minimized)
    onClosing: function(event) { if (backend.busy) { event.accepted = false; busyClose.open(); } }
    Shortcut { sequence: "Ctrl+K"; onActivated: commandPalette.open() }
    Shortcut { sequence: "Ctrl+R"; onActivated: backend.refresh() }

    Rectangle {
        id: shell
        anchors.fill: parent
        radius: window.visibility === Window.Maximized ? 0 : 26
        color: window.c.background
        border.width: 1
        border.color: window.c.border
        antialiasing: true
        Rectangle {
            id: sidebar
            width: window.sidebarWidth
            height: parent.height
            radius: shell.radius
            color: window.c.sidebar
            Rectangle { x: parent.width - 26; width: 26; height: parent.height; color: parent.color }
            Rectangle { anchors.right: parent.right; y: 1; width: 1; height: parent.height - 2; color: window.c.border; opacity: 0.6 }
            Row {
                x: window.compact ? 11 : 25; y: 25; spacing: 8
                Repeater {
                    model: [{color:"#ff6c70", symbol:"×", action:"close", label:"Chiudi"}, {color:"#eec46b", symbol:"−", action:"minimize", label:"Riduci a icona"}, {color:"#68cba5", symbol:"+", action:"maximize", label:"Ingrandisci"}]
                    delegate: Button {
                        id: traffic
                        required property var modelData
                        width: 13; height: 13; padding: 0; hoverEnabled: true
                        Accessible.name: modelData.label
                        background: Rectangle { radius: 7; color: traffic.modelData.color; border.width: traffic.activeFocus ? 1 : 0; border.color: window.c.text }
                        contentItem: Text { text: traffic.modelData.symbol; visible: traffic.hovered || traffic.activeFocus; font.pixelSize: 11; font.weight: Font.Bold; color: "#422f36"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                        onClicked: {
                            if (modelData.action === "close") window.close();
                            else if (modelData.action === "minimize") window.showMinimized();
                            else if (window.visibility === Window.Maximized) window.showNormal();
                            else window.showMaximized();
                        }
                    }
                }
            }
            RowLayout {
                x: window.compact ? 20 : 24; y: 73; spacing: 13
                Image { source: "qrc:/data/aether.svg"; Layout.preferredWidth: 37; Layout.preferredHeight: 37; sourceSize.width: 74; sourceSize.height: 74 }
                Column {
                    visible: !window.compact; spacing: 1
                    Text { text: "Aether"; color: window.c.text; font.pixelSize: 25; font.weight: Font.DemiBold; font.letterSpacing: -1 }
                    Text { text: "CONTROL"; color: window.c.tertiary; font.pixelSize: 9; font.letterSpacing: 2.8 }
                }
            }
            Flickable {
                x: 12; y: 135; width: parent.width - 24; height: parent.height - 218
                contentHeight: navColumn.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                Column {
                    id: navColumn
                    width: parent.width
                    spacing: 3
                    Repeater {
                        model: window.navigation
                        delegate: Column {
                            required property var modelData
                            width: navColumn.width
                            spacing: 5
                            Item {
                                visible: !window.compact && modelData.category !== ""
                                height: visible ? 25 : 0
                                width: parent.width
                                Text { x: 13; anchors.bottom: parent.bottom; text: modelData.category; color: window.c.tertiary; font.pixelSize: 8; font.letterSpacing: 1.4; font.weight: Font.DemiBold }
                            }
                            Button {
                                id: nav
                                width: parent.width; height: 40; hoverEnabled: true; padding: 0
                                readonly property bool selected: backend.page === modelData.key
                                Accessible.name: modelData.name
                                ToolTip.visible: window.compact && hovered
                                ToolTip.text: modelData.name
                                ToolTip.delay: 450
                                onClicked: backend.page = modelData.key
                                background: Rectangle { radius: 13; color: nav.selected ? window.c.accentBg : nav.hovered ? window.c.surfaceRaised : "transparent"; border.width: nav.activeFocus ? 1 : 0; border.color: window.c.accent }
                                contentItem: RowLayout {
                                    spacing: 10
                                    Item { Layout.preferredWidth: window.compact ? 4 : 9 }
                                    Icon { name: modelData.icon; tint: nav.selected ? window.c.accent : window.c.secondary; Layout.preferredWidth: 20; Layout.preferredHeight: 20 }
                                    Text { visible: !window.compact; text: modelData.name; color: nav.selected ? window.c.accent : window.c.secondary; font.pixelSize: 11; font.weight: nav.selected ? Font.DemiBold : Font.Normal; Layout.fillWidth: true; elide: Text.ElideRight }
                                    Item { visible: window.compact; Layout.fillWidth: true }
                                }
                            }
                        }
                    }
                }
            }
            Rectangle {
                x: 14; anchors.bottom: parent.bottom; anchors.bottomMargin: 18
                width: parent.width - 28; height: 49; radius: 15; color: window.c.surface
                Icon { x: 13; anchors.verticalCenter: parent.verticalCenter; name: backend.systemInfo.live ? "computer" : "battery"; tint: window.c.green; width: 21; height: 21 }
                Column {
                    x: 44; anchors.verticalCenter: parent.verticalCenter; visible: !window.compact; spacing: 4
                    Text { text: backend.systemInfo.live ? "Sessione Live" : F.profile(backend.power.profile); color: window.c.text; font.pixelSize: 10; font.weight: Font.Medium }
                    Text { text: "Control " + backend.systemInfo.controlVersion; color: window.c.tertiary; font.pixelSize: 9 }
                }
            }
        }
        MouseArea {
            x: window.sidebarWidth; y: 1; width: parent.width - window.sidebarWidth - 1; height: 72
            onPressed: function(mouse) { if (mouse.button === Qt.LeftButton) window.startSystemMove(); }
            onDoubleClicked: window.visibility === Window.Maximized ? window.showNormal() : window.showMaximized()
        }
        RowLayout {
            x: window.sidebarWidth + 30; y: 20; width: parent.width - window.sidebarWidth - 60; height: 36; spacing: 10
            Button {
                id: searchButton
                Layout.preferredWidth: window.compact ? 250 : 285; Layout.fillHeight: true; padding: 10; hoverEnabled: true
                Accessible.name: "Cerca nelle sezioni e nelle applicazioni, Control K"
                onClicked: commandPalette.open()
                background: Rectangle { radius: 12; color: searchButton.hovered ? window.c.surfaceRaised : window.c.surface; border.width: 1; border.color: searchButton.activeFocus ? window.c.accent : window.c.border }
                contentItem: RowLayout {
                    spacing: 8
                    Icon { name: "edit-find"; tint: window.c.tertiary; Layout.preferredWidth: 16; Layout.preferredHeight: 16 }
                    Text { text: "Cerca in Aether"; color: window.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true }
                    Text { text: "Ctrl K"; color: window.c.tertiary; font.pixelSize: 10 }
                }
            }
            Item { Layout.fillWidth: true }
            AButton { visible: backend.operationTitle !== ""; text: backend.busy ? "In corso…" : "Attività"; onClicked: operationDialog.open(); implicitHeight: 34 }
            AButton { text: ""; iconName: "view-refresh"; implicitWidth: 36; implicitHeight: 34; Accessible.name: "Aggiorna i dati, Control R"; onClicked: backend.refresh() }
        }
        Flickable {
            id: contentFlick
            objectName: "pageScroll"
            x: window.sidebarWidth + 30; y: 91
            width: parent.width - window.sidebarWidth - 56; height: parent.height - 111
            clip: true; contentWidth: width; contentHeight: pageLoader.height + 24
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            Loader {
                id: pageLoader
                objectName: "pageLoader"
                width: contentFlick.width - 8
                height: item ? item.implicitHeight : 0
                source: "pages/" + (window.pages[backend.page] || "Overview") + ".qml"
            }
        }
    }
    Connections {
        target: backend
        function onPageChanged() { contentFlick.contentY = 0; }
        function onNotificationChanged() { if (backend.notification !== "") toastTimeout.restart(); }
    }
    Rectangle {
        z: 20
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.leftMargin: window.sidebarWidth + 30; anchors.rightMargin: 36; anchors.bottomMargin: 22
        height: toastText.implicitHeight + 34; radius: 17; color: window.c.surfaceRaised
        border.color: backend.notificationError ? window.c.red : window.c.border; border.width: 1
        visible: backend.notification !== ""
        Text { id: toastText; anchors.left: parent.left; anchors.right: closeToast.left; anchors.verticalCenter: parent.verticalCenter; anchors.leftMargin: 17; anchors.rightMargin: 10; text: backend.notification; color: window.c.text; font.pixelSize: 12; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        AButton { id: closeToast; anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; iconName: "window-close"; implicitWidth: 32; implicitHeight: 32; onClicked: backend.clearNotification(); Accessible.name: "Chiudi messaggio" }
    }
    Timer { id: toastTimeout; interval: 12000; onTriggered: backend.clearNotification() }
    Popup {
        id: commandPalette
        parent: Overlay.overlay
        x: (parent.width - width) / 2; y: Math.min(115, parent.height * 0.16)
        width: Math.min(580, window.width - 80); height: Math.min(500, window.height - 180)
        modal: true; padding: 14
        background: GlassCard { color: window.c.surfaceRaised }
        onOpened: { commandInput.clear(); commandInput.forceActiveFocus(); commandList.currentIndex = 0; }
        contentItem: ColumnLayout {
            spacing: 12
            TextField {
                id: commandInput
                Layout.fillWidth: true; implicitHeight: 46
                placeholderText: "Sezioni e applicazioni…"; placeholderTextColor: window.c.tertiary; color: window.c.text; font.pixelSize: 16
                background: Rectangle { radius: 12; color: window.c.background; border.width: 1; border.color: window.c.border }
                leftPadding: 15; rightPadding: 15
                onTextChanged: commandList.currentIndex = 0
                Keys.onDownPressed: commandList.currentIndex = Math.min(commandList.count - 1, commandList.currentIndex + 1)
                Keys.onUpPressed: commandList.currentIndex = Math.max(0, commandList.currentIndex - 1)
                Keys.onReturnPressed: window.activateSearch()
                Keys.onEnterPressed: window.activateSearch()
            }
            ListView {
                id: commandList
                Layout.fillWidth: true; Layout.fillHeight: true
                clip: true; spacing: 4; model: window.searchResults(commandInput.text)
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                delegate: Button {
                    id: result
                    required property var modelData
                    required property int index
                    width: commandList.width; height: 44; padding: 12; hoverEnabled: true
                    onClicked: { commandList.currentIndex = index; window.activateSearch(); }
                    background: Rectangle { radius: 11; color: result.index === commandList.currentIndex ? window.c.accentBg : result.hovered ? window.c.surface : "transparent" }
                    contentItem: RowLayout {
                        spacing: 13
                        Icon { name: result.modelData.icon; tint: window.c.accent; Layout.preferredWidth: 20; Layout.preferredHeight: 20 }
                        Text { text: result.modelData.name; color: window.c.text; font.pixelSize: 13; Layout.fillWidth: true }
                        Text { text: result.modelData.app ? "Apri" : "Sezione"; color: window.c.tertiary; font.pixelSize: 10 }
                    }
                }
                Text { anchors.centerIn: parent; visible: commandList.count === 0; text: "Nessun risultato. Prova un altro nome."; color: window.c.secondary; font.pixelSize: 12 }
            }
            Text { text: "↑ ↓ per scegliere   ·   Invio per aprire   ·   Esc per chiudere"; color: window.c.tertiary; font.pixelSize: 10; Layout.alignment: Qt.AlignHCenter }
        }
    }
    Dialog {
        id: operationDialog
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(780, window.width - 80)
        height: Math.min(570, window.height - 80)
        modal: true
        padding: 22
        title: ""
        background: GlassCard { color: window.c.surfaceRaised }
        contentItem: ColumnLayout {
            spacing: 16
            Text { text: backend.operationTitle || "Dettagli operazione"; color: window.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
            ProgressBar { Layout.fillWidth: true; indeterminate: backend.busy; visible: backend.busy }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea { text: backend.operationLog || (backend.busy ? "In attesa dell'autorizzazione o del servizio…" : "Nessuna operazione eseguita."); readOnly: true; color: window.c.secondary; font.family: "monospace"; font.pixelSize: 11; wrapMode: TextEdit.Wrap; background: Rectangle { color: window.c.background; radius: 10 } selectByMouse: true }
            }
            RowLayout {
                Item { Layout.fillWidth: true }
                AButton { text: "Interrompi copia"; visible: backend.cancellable; danger: true; onClicked: backend.cancelOperation() }
                AButton { text: "Chiudi"; onClicked: operationDialog.close() }
            }
        }
    }

    Dialog {
        id: busyClose
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 440
        modal: true
        padding: 24
        background: GlassCard { color: window.c.surfaceRaised }
        contentItem: ColumnLayout {
            spacing: 18
            Text { text: "Operazione in corso"; color: window.c.text; font.pixelSize: 21; font.weight: Font.DemiBold }
            Text { text: "Attendi la conclusione prima di chiudere Aether Control. Puoi continuare a usare il computer."; color: window.c.secondary; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Item { Layout.fillWidth: true }
                AButton { text: "Dettagli"; onClicked: { busyClose.close(); operationDialog.open(); } }
                AButton { text: "Resta qui"; primary: true; onClicked: busyClose.close() }
            }
        }
    }

    Repeater {
        model: [
            {x:0,y:8,w:6,h:window.height-16,e:Qt.LeftEdge,c:Qt.SizeHorCursor},
            {x:window.width-6,y:8,w:6,h:window.height-16,e:Qt.RightEdge,c:Qt.SizeHorCursor},
            {x:8,y:0,w:window.width-16,h:6,e:Qt.TopEdge,c:Qt.SizeVerCursor},
            {x:8,y:window.height-6,w:window.width-16,h:6,e:Qt.BottomEdge,c:Qt.SizeVerCursor},
            {x:0,y:0,w:10,h:10,e:Qt.TopEdge|Qt.LeftEdge,c:Qt.SizeFDiagCursor},
            {x:window.width-10,y:0,w:10,h:10,e:Qt.TopEdge|Qt.RightEdge,c:Qt.SizeBDiagCursor},
            {x:0,y:window.height-10,w:10,h:10,e:Qt.BottomEdge|Qt.LeftEdge,c:Qt.SizeBDiagCursor},
            {x:window.width-10,y:window.height-10,w:10,h:10,e:Qt.BottomEdge|Qt.RightEdge,c:Qt.SizeFDiagCursor}
        ]
        delegate: MouseArea {
            required property var modelData
            z: 50
            x: modelData.x; y: modelData.y; width: modelData.w; height: modelData.h
            enabled: window.visibility !== Window.Maximized
            cursorShape: modelData.c
            onPressed: window.startSystemResize(modelData.e)
        }
    }
}
