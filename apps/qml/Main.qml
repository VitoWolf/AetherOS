import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "Format.js" as F

ApplicationWindow {
    id: window
    objectName: "aetherWindow"
    width: 1240
    height: 840
    minimumWidth: 820
    minimumHeight: 640
    visible: true
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint
    title: "Aether Control"
    font.family: (backend.designSystem.typography || {}).family || "Inter"
    font.pixelSize: 14
    palette.text: c.text
    palette.windowText: c.text
    palette.buttonText: c.text
    palette.highlight: c.accent
    palette.highlightedText: c.light ? "#ffffff" : "#101116"
    palette.window: c.background
    palette.base: c.surface
    palette.button: c.surface
    palette.mid: c.border
    palette.placeholderText: c.tertiary
    readonly property var c: backend.colors
    readonly property bool compact: width < 960
    readonly property int sidebarWidth: compact ? 76 : 230
    readonly property var pages: ({overview:"Overview", control:"Control", power:"Power", monitor:"Monitor", storage:"Storage", updates:"Updates", apps:"Apps", appearance:"Appearance", security:"Security", about:"About", recovery:"Recovery", gaming:"Gaming"})
    readonly property var navigation: [
        {key:"overview", name:"Panoramica", icon:"view-grid", accent:"#6676dc", category:""},
        {key:"control", name:"Centro di controllo", icon:"preferences-system", accent:"#5a91b9", category:""},
        {key:"appearance", name:"Aspetto", icon:"preferences-desktop-theme", accent:"#b170d7", category:"PERSONALIZZA"},
        {key:"apps", name:"Applicazioni", icon:"applications-all", accent:"#518be0", category:""},
        {key:"gaming", name:"Gaming e hardware", icon:"input-gaming", accent:"#a57bd4", category:""},
        {key:"power", name:"Energia e batteria", icon:"battery", accent:"#39a880", category:"IL TUO COMPUTER"},
        {key:"monitor", name:"Monitor attività", icon:"utilities-system-monitor", accent:"#35a0a9", category:""},
        {key:"storage", name:"Archiviazione", icon:"drive-harddisk", accent:"#7f8da4", category:""},
        {key:"updates", name:"Aggiornamenti", icon:"system-software-update", accent:"#5b87d6", category:"SISTEMA"},
        {key:"recovery", name:"Ripristino", icon:"document-revert", accent:"#5ea7b8", category:""},
        {key:"security", name:"Privacy e sicurezza", icon:"security-high", accent:"#6881a3", category:""},
        {key:"about", name:"Informazioni", icon:"help-about", accent:"#8790a3", category:""}
    ]
    readonly property string currentTitle: { for (var i=0;i<navigation.length;i++) if(navigation[i].key===backend.page) return navigation[i].name; return "Aether Control"; }
    function searchResults(query) {
        var all = navigation.slice();
        var apps = [
            {key:"files", name:"Apri Aether File", icon:"system-file-manager", app:true},
            {key:"welcome", name:"Benvenuto in Aether", icon:"help-about", app:true},
            {key:"browser", name:"Apri Browser", icon:"firefox-esr", app:true},
            {key:"terminal", name:"Apri Terminale", icon:"utilities-terminal", app:true},
            {key:"settings", name:"Impostazioni avanzate", icon:"preferences-system", app:true},
            {key:"aether-update", name:"Repository Aether avanzato", icon:"system-software-update", app:true}
        ];
        for (var i=0;i<apps.length;i++) if(backend.actions[apps[i].key]) all.push(apps[i]);
        var needle=query.trim().toLocaleLowerCase();
        return all.filter(function(item){return item.name.toLocaleLowerCase().indexOf(needle)>=0;});
    }
    function activateSearch() {
        var result=commandList.model[commandList.currentIndex];
        if(!result)return;
        commandPalette.close();
        if(result.app)backend.openAction(result.key);else backend.page=result.key;
    }
    onActiveChanged: backend.setWindowActive(active&&visible&&visibility!==Window.Minimized)
    onVisibleChanged: backend.setWindowActive(active&&visible&&visibility!==Window.Minimized)
    onVisibilityChanged: backend.setWindowActive(active&&visible&&visibility!==Window.Minimized)
    onClosing: function(event){if(backend.busy){event.accepted=false;busyClose.open();}}
    Shortcut { sequence:"Ctrl+K"; onActivated:commandPalette.open() }
    Shortcut { sequence:"Ctrl+R"; onActivated:backend.refresh() }

    Rectangle {
        id:shell
        anchors.fill:parent
        radius:window.visibility===Window.Maximized?0:22
        color:window.c.background
        border.width:1
        border.color:window.c.border
        antialiasing:true
        Rectangle {
            id:sidebar
            width:window.sidebarWidth; height:parent.height
            radius:shell.radius; color:window.c.sidebar
            Rectangle { x:parent.width-22; width:22; height:parent.height; color:parent.color }
            Rectangle { anchors.right:parent.right; y:1; width:1; height:parent.height-2; color:window.c.border; opacity:.65 }
            MouseArea { x:0;y:0;width:parent.width;height:66; onPressed:window.startSystemMove(); onDoubleClicked:window.visibility===Window.Maximized?window.showNormal():window.showMaximized() }
            WindowButtons { x:window.compact?10:21; y:23; targetWindow:window }
            RowLayout {
                x:window.compact?19:20; y:77; spacing:12
                Image { source:"qrc:/data/aether.svg"; Layout.preferredWidth:window.compact?38:47; Layout.preferredHeight:window.compact?38:47; sourceSize.width:94; sourceSize.height:94 }
                Column {
                    visible:!window.compact; spacing:4
                    Text { text:"Aether OS"; color:window.c.text; font.pixelSize:19; font.weight:Font.DemiBold; font.letterSpacing:-.6 }
                    Text { text:"Il tuo spazio personale"; color:window.c.secondary; font.pixelSize:11 }
                }
            }
            Button {
                id:sidebarSearch
                x:14;y:143;width:parent.width-28;height:33;padding:8;hoverEnabled:true
                Accessible.name:"Cerca in Aether, Control K"
                onClicked:commandPalette.open()
                background:Rectangle { radius:8; color:window.c.search; border.width:sidebarSearch.activeFocus?2:1; border.color:sidebarSearch.activeFocus?window.c.accent:window.c.border }
                contentItem:RowLayout {
                    spacing:7
                    Icon { name:"edit-find"; tint:window.c.tertiary; Layout.preferredWidth:14; Layout.preferredHeight:14 }
                    Text { visible:!window.compact; text:"Cerca"; color:window.c.tertiary; font.pixelSize:12; Layout.fillWidth:true }
                    Text { visible:!window.compact; text:"⌃ K"; color:window.c.tertiary; font.pixelSize:11 }
                }
            }
            Flickable {
                id:navViewport
                x:10;y:194;width:parent.width-20;height:parent.height-275
                contentHeight:navColumn.height;clip:true;boundsBehavior:Flickable.StopAtBounds
                ScrollBar.vertical:ScrollBar {policy:ScrollBar.AsNeeded}
                Column {
                    id:navColumn;width:parent.width;spacing:2
                    Repeater {
                        model:window.navigation
                        delegate:Column {
                            required property var modelData
                            width:navColumn.width;spacing:4
                            Item {
                                visible:!window.compact&&modelData.category!==""
                                height:visible?29:0;width:parent.width
                                Text { x:10;anchors.bottom:parent.bottom;anchors.bottomMargin:4;text:modelData.category;color:window.c.tertiary;font.pixelSize:10;font.weight:Font.Medium;font.letterSpacing:.8 }
                            }
                            Button {
                                id:nav;width:parent.width;height:37;hoverEnabled:true;padding:0
                                readonly property bool selected:backend.page===modelData.key
                                function ensureVisible() {
                                    if(!selected)return;
                                    var top=mapToItem(navColumn,0,0).y;
                                    if(top<navViewport.contentY)navViewport.contentY=top;
                                    else if(top+height>navViewport.contentY+navViewport.height)navViewport.contentY=Math.max(0,top+height-navViewport.height);
                                }
                                onSelectedChanged:if(selected)Qt.callLater(ensureVisible)
                                Component.onCompleted:if(selected)Qt.callLater(ensureVisible)
                                Connections {target:navViewport;function onHeightChanged(){if(nav.selected)Qt.callLater(nav.ensureVisible)}}
                                Accessible.name:modelData.name
                                ToolTip.visible:window.compact&&hovered;ToolTip.text:modelData.name;ToolTip.delay:450
                                onClicked:backend.page=modelData.key
                                background:Rectangle { radius:9;color:nav.selected?window.c.selection:nav.hovered?window.c.hover:"transparent";border.width:nav.activeFocus?1:0;border.color:window.c.accent }
                                contentItem:RowLayout {
                                    spacing:9
                                    Item {Layout.preferredWidth:window.compact?6:8}
                                    IconBadge {name:modelData.icon;accent:modelData.accent;filled:true;Layout.preferredWidth:25;Layout.preferredHeight:25;iconSize:16}
                                    Text { visible:!window.compact;text:modelData.name;color:nav.selected?window.c.text:window.c.secondary;font.pixelSize:13;font.weight:nav.selected?Font.DemiBold:Font.Normal;Layout.fillWidth:true;elide:Text.ElideRight }
                                    Item {Layout.preferredWidth:4;visible:!window.compact}
                                    Item {visible:window.compact;Layout.fillWidth:true}
                                }
                            }
                        }
                    }
                }
            }
            Rectangle { x:18;anchors.bottom:parent.bottom;anchors.bottomMargin:68;width:parent.width-36;height:1;color:window.c.border;opacity:.65 }
            RowLayout {
                x:window.compact?24:22;anchors.bottom:parent.bottom;anchors.bottomMargin:24;spacing:10
                Icon { name:backend.systemInfo.live?"computer":"battery";tint:window.c.green;Layout.preferredWidth:22;Layout.preferredHeight:22 }
                Column {
                    visible:!window.compact;spacing:4
                    Text {text:backend.systemInfo.live?"Sessione Live":F.profile(backend.power.profile);color:window.c.text;font.pixelSize:12;font.weight:Font.Medium}
                    Text {text:"Aether " + backend.systemInfo.controlVersion;color:window.c.tertiary;font.pixelSize:10}
                }
            }
        }
        MouseArea { x:window.sidebarWidth;y:1;width:parent.width-window.sidebarWidth-1;height:65;onPressed:window.startSystemMove();onDoubleClicked:window.visibility===Window.Maximized?window.showNormal():window.showMaximized() }
        RowLayout {
            x:window.sidebarWidth+29;y:17;width:parent.width-window.sidebarWidth-56;height:32;spacing:8
            Text {text:window.currentTitle;color:window.c.text;font.pixelSize:14;font.weight:Font.DemiBold;Layout.fillWidth:true}
            AButton {visible:backend.operationTitle!=="";text:backend.busy?"In corso…":"Attività";iconName:"document-revert";quiet:true;implicitHeight:32;onClicked:operationDialog.open()}
            AButton {text:"";iconName:"edit-find";quiet:true;implicitWidth:32;implicitHeight:32;Accessible.name:"Cerca, Control K";onClicked:commandPalette.open()}
            AButton {text:"";iconName:"view-refresh";quiet:true;implicitWidth:32;implicitHeight:32;Accessible.name:"Aggiorna i dati, Control R";onClicked:backend.refresh()}
        }
        Rectangle {x:window.sidebarWidth+1;y:64;width:parent.width-window.sidebarWidth-2;height:1;color:window.c.border;opacity:.65}
        Flickable {
            id:contentFlick;objectName:"pageScroll"
            x:window.sidebarWidth+30;y:89;width:parent.width-window.sidebarWidth-54;height:parent.height-110
            clip:true;contentWidth:width;contentHeight:pageLoader.height+24;boundsBehavior:Flickable.StopAtBounds
            ScrollBar.vertical:ScrollBar {policy:ScrollBar.AsNeeded}
            Loader {
                id:pageLoader;objectName:"pageLoader"
                width:contentFlick.width-8;height:item?item.implicitHeight:0
                source:"pages/"+(window.pages[backend.page]||"Overview")+".qml"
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
        Text { id: toastText; anchors.left: parent.left; anchors.right: closeToast.left; anchors.verticalCenter: parent.verticalCenter; anchors.leftMargin: 17; anchors.rightMargin: 10; text: backend.notification; color: window.c.text; font.pixelSize: 13; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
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
                        Text { text: result.modelData.name; color: window.c.text; font.pixelSize: 14; Layout.fillWidth: true }
                        Text { text: result.modelData.app ? "Apri" : "Sezione"; color: window.c.tertiary; font.pixelSize: 11 }
                    }
                }
                Text { anchors.centerIn: parent; visible: commandList.count === 0; text: "Nessun risultato. Prova un altro nome."; color: window.c.secondary; font.pixelSize: 13 }
            }
            Text { text: "↑ ↓ per scegliere   ·   Invio per aprire   ·   Esc per chiudere"; color: window.c.tertiary; font.pixelSize: 11; Layout.alignment: Qt.AlignHCenter }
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
                TextArea { text: backend.operationLog || (backend.busy ? "In attesa dell'autorizzazione o del servizio…" : "Nessuna operazione eseguita."); readOnly: true; color: window.c.secondary; font.family: "monospace"; font.pixelSize: 12; wrapMode: TextEdit.Wrap; background: Rectangle { color: window.c.background; radius: 10 } selectByMouse: true }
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
            Text { text: "Attendi la conclusione prima di chiudere Aether Control. Puoi continuare a usare il computer."; color: window.c.secondary; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Item { Layout.fillWidth: true }
                AButton { text: "Dettagli"; onClicked: { busyClose.close(); operationDialog.open(); } }
                AButton { text: "Resta qui"; primary: true; onClicked: busyClose.close() }
            }
        }
    }

    WindowResize { targetWindow: window }
}
