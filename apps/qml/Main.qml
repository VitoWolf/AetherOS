import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: window
    width: 1200
    height: 800
    minimumWidth: 940
    minimumHeight: 640
    visible: true
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint
    title: "Aether Control"
    font.family: "Inter"
    font.pixelSize: 13
    readonly property var c: backend.colors
    readonly property var pages: ({overview:"Overview", control:"Control", power:"Power", monitor:"Monitor", storage:"Storage", updates:"Updates", apps:"Apps", appearance:"Appearance", security:"Security", about:"About"})
    onActiveChanged: backend.setWindowActive(active && visible && visibility !== Window.Minimized)
    onVisibleChanged: backend.setWindowActive(active && visible && visibility !== Window.Minimized)
    onVisibilityChanged: backend.setWindowActive(active && visible && visibility !== Window.Minimized)
    onClosing: function(event) {
        if (backend.busy) { event.accepted = false; busyClose.open(); }
    }

    Rectangle {
        id: shell
        anchors.fill: parent
        radius: window.visibility === Window.Maximized ? 0 : 24
        color: window.c.background
        border.width: 1
        border.color: window.c.border
        antialiasing: true

        Rectangle {
            id: sidebar
            width: 208
            height: parent.height
            radius: shell.radius
            color: window.c.sidebar
            Rectangle { x: 180; width: 28; height: parent.height; color: parent.color }
            Rectangle { x: 207; y: 20; width: 1; height: parent.height - 40; color: window.c.border; opacity: 0.6 }

            Row {
                z: 5
                x: 26
                y: 27
                spacing: 10
                Repeater {
                    model: [{color:"#ff6c70", symbol:"×", action:"close"}, {color:"#eec46b", symbol:"−", action:"minimize"}, {color:"#68cba5", symbol:"+", action:"maximize"}]
                    delegate: Rectangle {
                        required property var modelData
                        width: 13; height: 13; radius: 7
                        color: modelData.color
                        Text { anchors.centerIn: parent; text: modelData.symbol; font.pixelSize: 12; font.weight: Font.Bold; color: "#422f36"; visible: trafficMouse.containsMouse }
                        MouseArea {
                            id: trafficMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: {
                                if (modelData.action === "close") window.close();
                                else if (modelData.action === "minimize") window.showMinimized();
                                else if (window.visibility === Window.Maximized) window.showNormal();
                                else window.showMaximized();
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.action === "close" ? "Chiudi" : modelData.action === "minimize" ? "Riduci a icona" : "Ingrandisci"
                        Accessible.onPressAction: trafficMouse.clicked(null)
                    }
                }
            }

            RowLayout {
                x: 23
                y: 73
                spacing: 12
                Image { source: "qrc:/data/aether-control.svg"; Layout.preferredWidth: 35; Layout.preferredHeight: 35; sourceSize.width: 70; sourceSize.height: 70 }
                ColumnLayout {
                    spacing: 0
                    Text { text: "Aether"; color: window.c.text; font.pixelSize: 25; font.weight: Font.DemiBold; font.letterSpacing: -0.8 }
                    Text { text: "CONTROL"; color: window.c.tertiary; font.pixelSize: 9; font.letterSpacing: 2.8 }
                }
            }

            Column {
                x: 16
                y: 142
                width: 176
                spacing: 4
                Repeater {
                    model: [
                        {key:"overview", name:"Panoramica", icon:"view-grid"},
                        {key:"control", name:"Centro di controllo", icon:"preferences-system"},
                        {key:"power", name:"Energia e batteria", icon:"battery"},
                        {key:"monitor", name:"Monitor", icon:"utilities-system-monitor"},
                        {key:"storage", name:"Archiviazione", icon:"drive-harddisk"},
                        {key:"updates", name:"Aggiornamenti", icon:"system-software-update"},
                        {key:"apps", name:"Applicazioni", icon:"applications-all"},
                        {key:"appearance", name:"Aspetto", icon:"preferences-desktop-theme"},
                        {key:"security", name:"Sicurezza", icon:"security-high"},
                        {key:"about", name:"Informazioni", icon:"help-about"}
                    ]
                    delegate: Button {
                        id: nav
                        required property var modelData
                        width: 176
                        height: 40
                        hoverEnabled: true
                        readonly property bool selected: backend.page === modelData.key
                        Accessible.name: modelData.name
                        onClicked: { backend.page = modelData.key; contentFlick.contentY = 0; }
                        background: Rectangle { radius: 12; color: nav.selected ? window.c.accentBg : nav.hovered ? window.c.surface : "transparent" }
                        contentItem: RowLayout {
                            spacing: 11
                            Item { Layout.preferredWidth: 5 }
                            Icon { name: nav.modelData.icon; Layout.preferredWidth: 20; Layout.preferredHeight: 20; opacity: nav.selected ? 1 : 0.75 }
                            Text { text: nav.modelData.name; color: nav.selected ? window.c.accent : window.c.secondary; font.pixelSize: 12; font.weight: nav.selected ? Font.DemiBold : Font.Normal; Layout.fillWidth: true }
                        }
                    }
                }
            }

            Column {
                x: 28
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 25
                spacing: 5
                Row {
                    spacing: 7
                    Rectangle { width: 5; height: 5; radius: 3; color: window.c.green; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: backend.systemInfo.live ? "Sessione Live" : "Aether OS"; color: window.c.secondary; font.pixelSize: 11 }
                }
                Text { text: "1.0.0-rc.1  ·  Debian 13"; color: window.c.tertiary; font.pixelSize: 10 }
            }
        }

        MouseArea {
            x: 208; y: 1; width: parent.width - 210; height: 65
            onPressed: function(mouse) { if (mouse.button === Qt.LeftButton) window.startSystemMove(); }
            onDoubleClicked: window.visibility === Window.Maximized ? window.showNormal() : window.showMaximized()
        }

        RowLayout {
            x: 242; y: 20; width: parent.width - 274; height: 36
            Text { text: "IL TUO SPAZIO, IN EQUILIBRIO"; color: window.c.tertiary; font.pixelSize: 9; font.letterSpacing: 1.8; Layout.fillWidth: true }
            AButton { visible: backend.operationTitle !== ""; text: backend.busy ? "Operazione in corso…" : "Ultima operazione"; onClicked: operationDialog.open(); implicitHeight: 34 }
            AButton { text: ""; iconName: "view-refresh"; implicitWidth: 36; implicitHeight: 34; Accessible.name: "Aggiorna i dati"; onClicked: backend.refresh() }
        }

        Flickable {
            id: contentFlick
            x: 242; y: 84
            width: parent.width - 270
            height: parent.height - 104
            clip: true
            contentWidth: width
            contentHeight: pageLoader.height + 24
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            Loader {
                id: pageLoader
                width: contentFlick.width - 8
                height: item ? item.implicitHeight : 0
                source: "pages/" + (window.pages[backend.page] || "Overview") + ".qml"
            }
        }
    }

    Rectangle {
        z: 20
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 242
        anchors.rightMargin: 36
        anchors.bottomMargin: 22
        height: toastText.implicitHeight + 32
        radius: 16
        color: window.c.surfaceRaised
        border.color: backend.notificationError ? window.c.red : window.c.border
        border.width: 1
        visible: backend.notification !== ""
        Text {
            id: toastText
            anchors.left: parent.left; anchors.right: closeToast.left; anchors.verticalCenter: parent.verticalCenter
            anchors.leftMargin: 16; anchors.rightMargin: 10
            text: backend.notification
            color: window.c.text
            font.pixelSize: 12
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }
        AButton { id: closeToast; anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; text: "×"; implicitWidth: 30; implicitHeight: 30; onClicked: backend.clearNotification(); Accessible.name: "Chiudi messaggio" }
    }
    Timer { id: toastTimeout; interval: 12000; onTriggered: backend.clearNotification() }
    Connections { target: backend; function onNotificationChanged() { if (backend.notification !== "") toastTimeout.restart(); } }

    Dialog {
        id: operationDialog
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(780, window.width - 80)
        height: Math.min(570, window.height - 80)
        modal: true
        padding: 22
        title: ""
        background: GlassCard {}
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
        background: GlassCard {}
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
