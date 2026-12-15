import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id:window
    objectName:"aetherFilesWindow"
    width:1180;height:770;minimumWidth:880;minimumHeight:620
    visible:true;color:"transparent";flags:Qt.Window|Qt.FramelessWindowHint
    title:files.title+" — Aether File"
    font.family:(backend.designSystem.typography||{}).family||"Inter";font.pixelSize:14
    palette.text:c.text;palette.windowText:c.text;palette.buttonText:c.text;palette.highlight:c.accent
    palette.window: c.background
    palette.base: c.surface
    palette.button: c.surface
    palette.mid: c.border
    palette.placeholderText: c.tertiary
    readonly property var c:backend.colors
    readonly property int sidebarWidth:205
    property bool detailsOpen:true
    readonly property int detailsWidth:detailsOpen&&width>=1090?238:0
    property bool renaming:false
    readonly property int tabHeight:files.tabs.length>1?36:0
    readonly property bool editing: filter.activeFocus||nameDialog.visible||locationDialog.visible||previewDialog.visible||trashDialog.visible||deleteDialog.visible
    function updateActive(){files.setActive(active&&visible&&visibility!==Window.Minimized)}
    function requestName(rename){renaming=rename;nameInput.text=rename?(files.selection.name||""):"Nuova cartella";nameDialog.open();}
    onActiveChanged:updateActive()
    onVisibleChanged:updateActive()
    onVisibilityChanged:updateActive()
    onClosing:function(event){if(files.busy){event.accepted=false;busyClose.open();}}
    Shortcut {sequence:"Ctrl+W";onActivated:files.tabs.length>1?files.closeTab(files.currentTab):window.close()}
    Shortcut {sequence:"Ctrl+T";enabled:!window.editing&&!files.busy;onActivated:files.addTab()}
    Shortcut {sequence:"Ctrl+Tab";enabled:files.tabs.length>1&&!window.editing&&!files.busy;onActivated:files.selectTab((files.currentTab+1)%files.tabs.length)}
    Shortcut {sequence:"Ctrl+Shift+Tab";enabled:files.tabs.length>1&&!window.editing&&!files.busy;onActivated:files.selectTab((files.currentTab+files.tabs.length-1)%files.tabs.length)}
    Shortcut {sequence:"Ctrl+A";enabled:!window.editing;onActivated:files.selectAll()}
    Shortcut {sequence:"Escape";enabled:!window.editing;onActivated:files.clearSelection()}
    Shortcut {sequence:"Ctrl+I";enabled:!window.editing;onActivated:files.showProperties()}
    Shortcut {sequence:"Ctrl+D";enabled:files.selectedCount===1&&!window.editing&&!files.busy;onActivated:files.duplicateSelected()}
    Shortcut {sequence:"Alt+Left";onActivated:files.back()}
    Shortcut {sequence:"Alt+Right";onActivated:files.forward()}
    Shortcut {sequence:"Alt+Up";onActivated:files.up()}
    Shortcut {sequence:"Ctrl+L";onActivated:{locationInput.text=files.folder;locationDialog.open()}}
    Shortcut {sequence:"Ctrl+F";onActivated:filter.forceActiveFocus()}
    Shortcut {sequence:"Ctrl+H";onActivated:files.showingHidden=!files.showingHidden}
    Shortcut {sequence:"Ctrl+R";onActivated:files.refresh()}
    Shortcut {sequence:"Ctrl+Shift+N";enabled:!window.editing&&!files.busy&&!files.inTrash;onActivated:window.requestName(false)}
    Shortcut {sequence:"F2";enabled:files.selectedCount===1&&!files.busy&&!window.editing&&!files.inTrash;onActivated:window.requestName(true)}
    Shortcut {sequence:"Ctrl+C";enabled:files.hasSelection&&!window.editing;onActivated:files.copySelected(false)}
    Shortcut {sequence:"Ctrl+X";enabled:files.hasSelection&&!window.editing;onActivated:files.copySelected(true)}
    Shortcut {sequence:"Ctrl+V";enabled:files.hasClipboard&&!window.editing;onActivated:files.paste()}
    Shortcut {sequence:"Delete";enabled:files.hasSelection&&!window.editing&&!files.busy;onActivated:files.inTrash?deleteDialog.open():trashDialog.open()}
    Shortcut {sequence:"Shift+Delete";enabled:files.hasSelection&&!window.editing&&!files.busy;onActivated:deleteDialog.open()}
    Shortcut {sequence:"Space";enabled:files.hasSelection&&!window.editing;onActivated:previewDialog.open()}
    Rectangle {
        id:shell;anchors.fill:parent;radius:window.visibility===Window.Maximized?0:22
        color:window.c.background;border.width:1;border.color:window.c.border
        Rectangle {
            width:window.sidebarWidth;height:parent.height;radius:shell.radius;color:window.c.sidebar
            Rectangle {x:parent.width-22;width:22;height:parent.height;color:parent.color}
            Rectangle {anchors.right:parent.right;width:1;height:parent.height-2;y:1;color:window.c.border;opacity:.65}
            MouseArea {x:0;y:0;width:parent.width;height:66;onPressed:window.startSystemMove();onDoubleClicked:window.visibility===Window.Maximized?window.showNormal():window.showMaximized()}
            WindowButtons {x:20;y:25;targetWindow:window}
            RowLayout {x:20;y:79;spacing:9
                Image {source:"qrc:/data/folder.svg";sourceSize.width:64;sourceSize.height:54;Layout.preferredWidth:32;Layout.preferredHeight:28}
                Text {text:"File";color:window.c.text;font.pixelSize:22;font.weight:Font.DemiBold;font.letterSpacing:-.7}
            }
            Flickable {
                x:10;y:129;width:parent.width-20;height:parent.height-192
                contentHeight:placesColumn.height;clip:true;boundsBehavior:Flickable.StopAtBounds
                ScrollBar.vertical:ScrollBar {policy:ScrollBar.AsNeeded}
                Column {
                    id:placesColumn;width:parent.width;spacing:3
                    Text {x:10;text:"PREFERITI";color:window.c.tertiary;font.pixelSize:10;font.weight:Font.Medium;font.letterSpacing:1;height:24}
                    Repeater {
                        model:files.locations
                        delegate:Button {
                            id:place;required property var modelData
                            width:placesColumn.width;height:36;padding:10;hoverEnabled:true
                            readonly property bool selected:files.folder===modelData.path
                            Accessible.name:modelData.name
                            onClicked:files.navigate(modelData.path)
                            background:Rectangle {radius:8;color:place.selected?window.c.selection:place.hovered?window.c.hover:"transparent";border.width:place.activeFocus?1:0;border.color:window.c.accent}
                            contentItem:RowLayout {spacing:10
                                Icon {name:place.modelData.icon;tint:window.c.accent;Layout.preferredWidth:19;Layout.preferredHeight:19}
                                Text {text:place.modelData.name;color:window.c.text;font.pixelSize:13;Layout.fillWidth:true;elide:Text.ElideRight}
                            }
                        }
                    }
                    Item {height:13;width:1}
                    Repeater {
                        model:files.bookmarks
                        delegate:Button {
                            id:bookmark;required property var modelData
                            width:placesColumn.width;height:35;padding:10;hoverEnabled:true
                            Accessible.name:modelData.name
                            ToolTip.visible:hovered;ToolTip.text:modelData.path;ToolTip.delay:700
                            onClicked:files.navigate(modelData.path)
                            background:Rectangle {radius:8;color:files.folder===bookmark.modelData.path?window.c.selection:bookmark.hovered?window.c.hover:"transparent"}
                            contentItem:RowLayout {spacing:10
                                Icon {name:"folder";tint:window.c.accent;Layout.preferredWidth:19;Layout.preferredHeight:19}
                                Text {text:bookmark.modelData.name;textFormat:Text.PlainText;color:window.c.text;font.pixelSize:13;Layout.fillWidth:true;elide:Text.ElideRight}
                            }
                        }
                    }
                    Item {height:files.bookmarks.length?12:0;width:1}
                    Text {x:10;text:"POSIZIONI";color:window.c.tertiary;font.pixelSize:10;font.weight:Font.Medium;font.letterSpacing:1;height:24}
                    Repeater {
                        model:files.volumes
                        delegate:Button {
                            id:volume;required property var modelData
                            width:placesColumn.width;height:39;padding:10;hoverEnabled:true
                            Accessible.name:modelData.name
                            onClicked:files.activateVolume(modelData.udi||"",modelData.path||"")
                            background:Rectangle {radius:8;color:files.folder===volume.modelData.path?window.c.selection:volume.hovered?window.c.hover:"transparent"}
                            contentItem:RowLayout {spacing:10
                                Icon {name:volume.modelData.icon;tint:window.c.secondary;Layout.preferredWidth:19;Layout.preferredHeight:19}
                                Text {text:volume.modelData.name;textFormat:Text.PlainText;color:window.c.text;font.pixelSize:13;Layout.fillWidth:true;elide:Text.ElideRight}
                                AButton {iconName:"media-eject";quiet:true;implicitWidth:24;implicitHeight:24;visible:!!volume.modelData.ejectable;Accessible.name:"Espelli "+volume.modelData.name;onClicked:files.ejectVolume(volume.modelData.udi)}
                            }
                        }
                    }
                    Button {
                        id:network;width:placesColumn.width;height:36;padding:10;hoverEnabled:true
                        Accessible.name:"Rete e NAS"
                        onClicked:files.navigate("smb:/")
                        background:Rectangle {radius:8;color:network.hovered?window.c.hover:"transparent"}
                        contentItem:RowLayout {spacing:10
                            Icon {name:"network-server";tint:window.c.secondary;Layout.preferredWidth:19;Layout.preferredHeight:19}
                            Text {text:"Rete e NAS";color:window.c.text;font.pixelSize:13;Layout.fillWidth:true}
                            Icon {name:"go-next";tint:window.c.tertiary;Layout.preferredWidth:12;Layout.preferredHeight:12}
                        }
                    }
                    Button {
                        id:trashPlace;width:placesColumn.width;height:36;padding:10;hoverEnabled:true
                        Accessible.name:"Cestino"
                        onClicked:files.navigate("trash:/")
                        background:Rectangle {radius:8;color:trashPlace.hovered?window.c.hover:"transparent"}
                        contentItem:RowLayout {spacing:10
                            Icon {name:"edit-delete";tint:window.c.secondary;Layout.preferredWidth:19;Layout.preferredHeight:19}
                            Text {text:"Cestino";color:window.c.text;font.pixelSize:13;Layout.fillWidth:true}
                            Icon {name:"go-next";tint:window.c.tertiary;Layout.preferredWidth:12;Layout.preferredHeight:12}
                        }
                    }

                }
            }
            AButton {anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;anchors.margins:17;text:"Aether Control";iconName:"preferences-system";quiet:true;onClicked:backend.openControl("overview")}
        }
        MouseArea {x:window.sidebarWidth;y:0;width:parent.width-window.sidebarWidth;height:69;onPressed:window.startSystemMove();onDoubleClicked:window.visibility===Window.Maximized?window.showNormal():window.showMaximized()}
        RowLayout {
            x:window.sidebarWidth+17;y:19;width:parent.width-window.sidebarWidth-35;height:34;spacing:5
            AButton {iconName:"go-previous";quiet:true;implicitWidth:32;enabled:files.canBack&&!files.busy;Accessible.name:"Indietro";onClicked:files.back()}
            AButton {iconName:"go-next";quiet:true;implicitWidth:32;enabled:files.canForward&&!files.busy;Accessible.name:"Avanti";onClicked:files.forward()}
            Text {text:files.title;color:window.c.text;font.pixelSize:15;font.weight:Font.DemiBold;font.letterSpacing:-.3;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText;Layout.leftMargin:7}
            Rectangle {Layout.preferredWidth:67;Layout.preferredHeight:31;radius:8;color:window.c.search;border.width:1;border.color:window.c.border
                Row {anchors.fill:parent;anchors.margins:2;spacing:1
                    Repeater {model:[{mode:"grid",icon:"view-grid",label:"Vista icone"},{mode:"list",icon:"view-list-details",label:"Vista elenco"}]
                        delegate:Button {id:view;required property var modelData;width:30;height:27;padding:5;hoverEnabled:true;Accessible.name:modelData.label
                            background:Rectangle {radius:6;color:files.viewMode===view.modelData.mode?window.c.surfaceRaised:"transparent";border.width:files.viewMode===view.modelData.mode?1:0;border.color:window.c.border}
                            contentItem:Icon {name:view.modelData.icon;tint:files.viewMode===view.modelData.mode?window.c.text:window.c.secondary}
                            onClicked:files.viewMode=modelData.mode
                        }
                    }
                }
            }
            AButton {iconName:"sidebar-show";quiet:true;implicitWidth:33;visible:window.width>=1090;Accessible.name:"Mostra o nascondi informazioni";onClicked:window.detailsOpen=!window.detailsOpen}
            TextField {
                id:filter;Layout.preferredWidth:window.width<1024?145:185;implicitHeight:31;Layout.leftMargin:6
                placeholderText:files.recursiveSearch?"Cerca nelle cartelle":"Cerca qui";placeholderTextColor:window.c.tertiary;color:window.c.text;font.pixelSize:13
                leftPadding:30;rightPadding:10;selectByMouse:true
                background:Rectangle {radius:8;color:window.c.search;border.width:1;border.color:filter.activeFocus?window.c.accent:window.c.border;Icon {x:9;anchors.verticalCenter:parent.verticalCenter;name:"edit-find";tint:window.c.tertiary;width:14;height:14}}
                onTextEdited:files.query=text
                Connections {target:files;function onOptionsChanged(){if(filter.text!==files.query)filter.text=files.query}}
            }
        }
        Rectangle {x:window.sidebarWidth+1;y:68;width:parent.width-window.sidebarWidth-2;height:1;color:window.c.border;opacity:.65}
        RowLayout {
            x:window.sidebarWidth+20;y:80;width:parent.width-window.sidebarWidth-40;height:31;spacing:5
            AButton {text:"Nuova cartella";iconName:"folder-new";quiet:true;implicitHeight:31;enabled:!files.busy;onClicked:window.requestName(false);visible:!files.inTrash}
            AButton {iconName:"edit-copy";quiet:true;implicitWidth:31;implicitHeight:31;enabled:files.hasSelection&&!files.busy;Accessible.name:"Copia";onClicked:files.copySelected(false)}
            AButton {iconName:"edit-cut";quiet:true;implicitWidth:31;implicitHeight:31;enabled:files.hasSelection&&!files.busy;Accessible.name:"Taglia";onClicked:files.copySelected(true)}
            AButton {text:files.hasClipboard?"Incolla":"";iconName:"edit-paste";quiet:true;implicitHeight:31;enabled:files.hasClipboard&&!files.busy;Accessible.name:"Incolla";onClicked:files.paste()}
            Item {Layout.fillWidth:true}
            AButton {iconName:"edit-delete";quiet:true;implicitWidth:31;implicitHeight:31;enabled:files.hasSelection&&!files.busy&&!!files.selection.canMutate;Accessible.name:files.inTrash?"Elimina definitivamente":"Sposta nel Cestino";onClicked:files.inTrash?deleteDialog.open():trashDialog.open()}
            AButton {text:"Ripristina";iconName:"edit-undo";quiet:true;implicitHeight:31;visible:files.inTrash;enabled:files.hasSelection&&!files.busy;onClicked:files.restoreSelected()}
            AButton {id:more;iconName:"view-more";quiet:true;implicitWidth:31;implicitHeight:31;Accessible.name:"Altre opzioni";onClicked:options.open()}
            Menu {
                id:options;parent:more;y:more.height;padding:6
                background:GlassCard {color:window.c.surfaceRaised;radius:12}
                MenuItem {text:"Rinomina…";enabled:files.selectedCount===1&&!files.busy&&!files.inTrash;onTriggered:window.requestName(true)}
                MenuItem {text:"Apri";enabled:files.hasSelection;onTriggered:files.openSelected()}
                MenuItem {text:"Copia";enabled:files.hasSelection&&!files.inTrash;onTriggered:files.copySelected(false)}
                MenuItem {text:"Taglia";enabled:files.hasSelection&&!files.inTrash;onTriggered:files.copySelected(true)}
                MenuItem {text:"Incolla";enabled:files.hasClipboard&&!files.inTrash&&!files.busy;onTriggered:files.paste()}
                MenuItem {text:"Duplica";enabled:files.selectedCount===1&&!files.inTrash&&!files.busy;onTriggered:files.duplicateSelected()}
                MenuItem {text:"Informazioni e permessi…";onTriggered:files.showProperties()}
                MenuItem {text:"Anteprima";enabled:files.hasSelection;onTriggered:previewDialog.open()}
                MenuItem {text:"Aggiungi / rimuovi dai preferiti";onTriggered:files.toggleBookmark()}
                MenuSeparator {}
                MenuItem {text:"Ordina per nome";onTriggered:files.sortKey="name"}
                MenuItem {text:"Ordina per data";onTriggered:files.sortKey="modified"}
                MenuItem {text:"Ordina per dimensione";onTriggered:files.sortKey="size"}
                MenuItem {text:"Cerca anche nelle sottocartelle";checkable:true;checked:files.recursiveSearch;onTriggered:files.recursiveSearch=checked}
                MenuItem {text:"Mostra file nascosti";checkable:true;checked:files.showingHidden;onTriggered:files.showingHidden=checked}
                MenuSeparator {}
                MenuItem {text:"Vai alla cartella…";onTriggered:{locationInput.text=files.folder;locationDialog.open()}}
                MenuItem {text:"Connetti a un server…";onTriggered:{locationInput.text="smb://";locationDialog.open()}}
                MenuItem {text:"Nuova scheda";enabled:!files.busy;onTriggered:files.addTab()}
                MenuSeparator {}
                MenuItem {text:"Sposta nel Cestino…";enabled:files.hasSelection&&!files.inTrash&&!files.busy;onTriggered:trashDialog.open()}
                MenuItem {text:"Ripristina dal Cestino";enabled:files.hasSelection&&files.inTrash&&!files.busy;onTriggered:files.restoreSelected()}
                MenuItem {text:"Elimina definitivamente…";enabled:files.hasSelection&&!files.busy;onTriggered:deleteDialog.open()}
                MenuItem {text:"Aggiorna";onTriggered:files.refresh()}
            }
        }
        Item {
            x:window.sidebarWidth+20;y:119;width:parent.width-window.sidebarWidth-window.detailsWidth-40;height:window.tabHeight;visible:window.tabHeight>0
            ListView {
                id:tabStrip;anchors.left:parent.left;anchors.right:addTabButton.left;anchors.rightMargin:5;height:parent.height
                model:files.tabs;orientation:ListView.Horizontal;spacing:5;clip:true;boundsBehavior:Flickable.StopAtBounds
                currentIndex:files.currentTab
                onCurrentIndexChanged:Qt.callLater(function(){tabStrip.positionViewAtIndex(tabStrip.currentIndex,ListView.Contain)})
                onWidthChanged:Qt.callLater(function(){tabStrip.positionViewAtIndex(tabStrip.currentIndex,ListView.Contain)})
                ScrollBar.horizontal:ScrollBar {policy:ScrollBar.AsNeeded}
                delegate:Rectangle {id:tab;required property var modelData;required property int index;width:Math.max(125,Math.min(220,tabStrip.width/Math.max(1,files.tabs.length)-5));height:29;radius:8;color:files.currentTab===index?window.c.surfaceRaised:window.c.hover;border.width:files.currentTab===index?1:0;border.color:window.c.border
                    Text {anchors.left:parent.left;anchors.leftMargin:12;anchors.right:closeTabButton.left;anchors.verticalCenter:parent.verticalCenter;text:tab.modelData.title;color:files.currentTab===tab.index?window.c.text:window.c.secondary;font.pixelSize:12;elide:Text.ElideRight;textFormat:Text.PlainText}
                    MouseArea {anchors.fill:parent;onClicked:files.selectTab(tab.index)}
                    AButton {id:closeTabButton;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;implicitWidth:25;implicitHeight:25;quiet:true;iconName:"window-close";Accessible.name:"Chiudi scheda";onClicked:files.closeTab(tab.index)}
                }
            }
            AButton {id:addTabButton;anchors.right:parent.right;iconName:"list-add";quiet:true;implicitWidth:27;implicitHeight:27;Accessible.name:"Nuova scheda";onClicked:files.addTab()}
        }
        Item {
            id:browserArea;x:window.sidebarWidth+18;y:126+window.tabHeight;width:parent.width-window.sidebarWidth-window.detailsWidth-36;height:parent.height-190-window.tabHeight
            DropArea {anchors.fill:parent;enabled:!files.busy&&!files.inTrash;onDropped:function(drop){if(drop.hasUrls){files.transferUrls(drop.urls,drop.proposedAction===Qt.MoveAction);drop.acceptProposedAction()}}}
            GridView {
                id:grid;anchors.fill:parent;visible:files.viewMode==="grid";model:files
                clip:true;cellWidth:Math.floor(width/Math.max(3,Math.floor(width/124)));cellHeight:132
                boundsBehavior:Flickable.StopAtBounds;keyNavigationEnabled:true;reuseItems:true
                ScrollBar.vertical:ScrollBar {policy:ScrollBar.AsNeeded}
                Keys.onPressed:function(event){if(event.key===Qt.Key_Up||event.key===Qt.Key_Down||event.key===Qt.Key_Left||event.key===Qt.Key_Right){var extend=!!(event.modifiers&Qt.ShiftModifier);Qt.callLater(function(){files.select(currentIndex,extend,false)})}}
                Keys.onReturnPressed:files.openSelected()
                delegate:Item {
                    id:tile
                    required property int index
                    required property string fileName
                    required property string fileUrl
                    required property string filePreview
                    required property bool isDirectory
                    required property string fileIcon
                    required property string sizeText
                    required property bool isSelected
                    required property bool isLink
                    width:grid.cellWidth;height:grid.cellHeight
                    Drag.active:tileDrag.active;Drag.dragType:Drag.Automatic;Drag.supportedActions:Qt.CopyAction|Qt.MoveAction;Drag.proposedAction:Qt.CopyAction
                    Drag.mimeData:({"text/uri-list":files.selectedUrls.join("\r\n")})
                    DragHandler {id:tileDrag;target:null;acceptedButtons:Qt.LeftButton;onActiveChanged:if(active&&!tile.isSelected)files.select(tile.index)}
                    DropArea {anchors.fill:parent;enabled:tile.isDirectory&&!files.busy;onDropped:function(drop){if(drop.hasUrls){files.transferUrls(drop.urls,drop.proposedAction===Qt.MoveAction,tile.fileUrl);drop.acceptProposedAction()}}}
                    Rectangle {x:6;y:3;width:parent.width-12;height:119;radius:12;color:tile.isSelected?window.c.selection:fileMouse.containsMouse?window.c.hover:"transparent";border.width:grid.activeFocus&&tile.isSelected?1:0;border.color:window.c.accent}
                    Image {x:(parent.width-75)/2;y:11;width:75;height:64;asynchronous:true;source:tile.filePreview!==""?tile.filePreview:tile.isDirectory?"qrc:/data/folder.svg":"image://icons/"+backend.theme+"/"+tile.fileIcon;sourceSize.width:150;sourceSize.height:128;fillMode:Image.PreserveAspectFit}
                    Icon {visible:tile.isLink;x:parent.width/2+17;y:54;width:14;height:14;name:"go-next";tint:window.c.accent}
                    Text {x:8;y:81;width:parent.width-16;text:tile.fileName;color:window.c.text;font.pixelSize:12;font.weight:tile.isSelected?Font.Medium:Font.Normal;horizontalAlignment:Text.AlignHCenter;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight;textFormat:Text.PlainText}
                    MouseArea {id:fileMouse;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton
                        onClicked:function(mouse){grid.currentIndex=tile.index;grid.forceActiveFocus();if(mouse.button!==Qt.RightButton||!tile.isSelected)files.select(tile.index,!!(mouse.modifiers&Qt.ShiftModifier),!!(mouse.modifiers&Qt.ControlModifier));if(mouse.button===Qt.RightButton)options.popup()}
                        onPressed:function(mouse){if(mouse.button===Qt.LeftButton&&!tile.isSelected&&!(mouse.modifiers&(Qt.ControlModifier|Qt.ShiftModifier)))files.select(tile.index)}
                        onDoubleClicked:files.open(tile.index)
                    }
                }
            }
            Column {
                anchors.fill:parent;visible:files.viewMode==="list";spacing:0
                RowLayout {width:parent.width;height:29;spacing:14
                    Text {text:"Nome";color:window.c.tertiary;font.pixelSize:11;Layout.fillWidth:true;Layout.leftMargin:11}
                    Text {text:"Dimensione";color:window.c.tertiary;font.pixelSize:11;Layout.preferredWidth:83}
                    Text {text:"Ultima modifica";color:window.c.tertiary;font.pixelSize:11;Layout.preferredWidth:143;visible:browserArea.width>520}
                }
                ListView {
                    id:list;width:parent.width;height:parent.height-29;model:files;clip:true;spacing:2;reuseItems:true
                    boundsBehavior:Flickable.StopAtBounds;keyNavigationEnabled:true
                    ScrollBar.vertical:ScrollBar {policy:ScrollBar.AsNeeded}
                    Keys.onPressed:function(event){if(event.key===Qt.Key_Up||event.key===Qt.Key_Down||event.key===Qt.Key_Left||event.key===Qt.Key_Right){var extend=!!(event.modifiers&Qt.ShiftModifier);Qt.callLater(function(){files.select(currentIndex,extend,false)})}}
                    Keys.onReturnPressed:files.openSelected()
                    delegate:Item {
                        id:entry
                        required property int index
                        required property string fileName
                        required property string fileUrl
                        required property bool isDirectory
                        required property string fileIcon
                        required property string sizeText
                        required property string modifiedText
                        required property bool isSelected
                        width:list.width;height:41
                        Drag.active:entryDrag.active;Drag.dragType:Drag.Automatic;Drag.supportedActions:Qt.CopyAction|Qt.MoveAction;Drag.proposedAction:Qt.CopyAction
                        Drag.mimeData:({"text/uri-list":files.selectedUrls.join("\r\n")})
                        DragHandler {id:entryDrag;target:null;acceptedButtons:Qt.LeftButton;onActiveChanged:if(active&&!entry.isSelected)files.select(entry.index)}
                        DropArea {anchors.fill:parent;enabled:entry.isDirectory&&!files.busy;onDropped:function(drop){if(drop.hasUrls){files.transferUrls(drop.urls,drop.proposedAction===Qt.MoveAction,entry.fileUrl);drop.acceptProposedAction()}}}
                        Rectangle {anchors.fill:parent;radius:8;color:entry.isSelected?window.c.selection:rowMouse.containsMouse?window.c.hover:entry.index%2===0?window.c.row:"transparent";border.width:list.activeFocus&&entry.isSelected?1:0;border.color:window.c.accent}
                        RowLayout {anchors.fill:parent;anchors.leftMargin:10;anchors.rightMargin:6;spacing:13
                            Image {source:entry.isDirectory?"qrc:/data/folder.svg":"image://icons/"+backend.theme+"/"+entry.fileIcon;sourceSize.width:52;sourceSize.height:44;Layout.preferredWidth:26;Layout.preferredHeight:23;fillMode:Image.PreserveAspectFit}
                            Text {text:entry.fileName;color:window.c.text;font.pixelSize:13;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText}
                            Text {text:entry.sizeText;color:window.c.secondary;font.pixelSize:12;Layout.preferredWidth:83}
                            Text {text:entry.modifiedText;color:window.c.secondary;font.pixelSize:11;Layout.preferredWidth:143;visible:browserArea.width>520}
                        }
                        MouseArea {id:rowMouse;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton
                            onClicked:function(mouse){list.currentIndex=entry.index;list.forceActiveFocus();if(mouse.button!==Qt.RightButton||!entry.isSelected)files.select(entry.index,!!(mouse.modifiers&Qt.ShiftModifier),!!(mouse.modifiers&Qt.ControlModifier));if(mouse.button===Qt.RightButton)options.popup()}
                            onPressed:function(mouse){if(mouse.button===Qt.LeftButton&&!entry.isSelected&&!(mouse.modifiers&(Qt.ControlModifier|Qt.ShiftModifier)))files.select(entry.index)}
                            onDoubleClicked:files.open(entry.index)
                        }
                    }
                }
            }
            Column {anchors.centerIn:parent;spacing:16;visible:!files.loading&&files.count===0
                IconBadge {anchors.horizontalCenter:parent.horizontalCenter;name:files.query?"edit-find":"folder";accent:window.c.accent;width:64;height:64}
                Text {anchors.horizontalCenter:parent.horizontalCenter;text:files.query?"Nessun risultato":"Uno spazio da riempire";color:window.c.text;font.pixelSize:18;font.weight:Font.DemiBold}
                Text {anchors.horizontalCenter:parent.horizontalCenter;text:files.query?"Prova un altro nome in questa cartella.":"Crea una cartella o porta qui i tuoi file.";color:window.c.secondary;font.pixelSize:13}
            }
            BusyIndicator {anchors.centerIn:parent;running:files.loading;visible:running;width:32;height:32}
        }
        Rectangle {
            id:inspector;visible:window.detailsWidth>0;x:parent.width-window.detailsWidth-1;y:69;width:window.detailsWidth;height:parent.height-112;color:window.c.inspector
            Rectangle {width:1;height:parent.height;color:window.c.border;opacity:.6}
            Flickable {anchors.fill:parent;anchors.margins:20;contentHeight:inspectorColumn.height;clip:true;boundsBehavior:Flickable.StopAtBounds
                Column {id:inspectorColumn;width:parent.width;spacing:17
                    Text {text:"INFORMAZIONI";color:window.c.tertiary;font.pixelSize:10;font.weight:Font.Medium;font.letterSpacing:1.1}
                    Item {width:parent.width;height:148
                        Image {anchors.fill:parent;anchors.margins:6;asynchronous:true;cache:false;source:files.hasSelection?(files.selection.image?files.selection.previewUrl:files.selection.directory?"qrc:/data/folder.svg":"image://icons/"+backend.theme+"/"+files.selection.icon):"qrc:/data/folder.svg";sourceSize.width:384;sourceSize.height:270;fillMode:Image.PreserveAspectFit}
                    }
                    Text {text:files.selectedCount>1?files.selectedCount+" elementi":files.hasSelection?files.selection.name:files.title;color:window.c.text;font.pixelSize:19;font.weight:Font.DemiBold;font.letterSpacing:-.5;width:parent.width;wrapMode:Text.WrapAnywhere;textFormat:Text.PlainText}
                    Text {text:files.selectedCount>1?"Copia, sposta o organizza insieme.":files.hasSelection?files.selection.kind:"Seleziona un elemento per i dettagli e l'anteprima.";color:window.c.secondary;font.pixelSize:13;width:parent.width;wrapMode:Text.WordWrap;textFormat:Text.PlainText}
                    Divider {width:parent.width}
                    Column {width:parent.width;spacing:8;visible:files.hasSelection&&!files.selection.directory
                        Text {text:"Dimensione";color:window.c.tertiary;font.pixelSize:11}
                        Text {text:files.selection.size||"";color:window.c.text;font.pixelSize:13}
                    }
                    Column {width:parent.width;spacing:8;visible:files.hasSelection
                        Text {text:"Ultima modifica";color:window.c.tertiary;font.pixelSize:11}
                        Text {text:files.selection.modified||"";color:window.c.text;font.pixelSize:12;width:parent.width;wrapMode:Text.WordWrap}
                    }
                    AButton {text:"Apri";primary:true;visible:files.hasSelection;width:parent.width;onClicked:files.openSelected()}
                    AButton {text:"Anteprima rapida";visible:files.hasSelection;width:parent.width;onClicked:previewDialog.open()}
                    Text {text:"Barra spaziatrice per l'anteprima";color:window.c.tertiary;font.pixelSize:11;width:parent.width;wrapMode:Text.WordWrap;visible:files.hasSelection}
                }
            }
        }
        Rectangle {x:window.sidebarWidth+1;anchors.bottom:parent.bottom;anchors.bottomMargin:42;width:parent.width-window.sidebarWidth-2;height:1;color:window.c.border;opacity:.65}
        RowLayout {x:window.sidebarWidth+20;anchors.bottom:parent.bottom;anchors.bottomMargin:13;width:parent.width-window.sidebarWidth-40;height:18;spacing:9
            Icon {name:"folder";tint:window.c.secondary;Layout.preferredWidth:14;Layout.preferredHeight:14}
            Text {text:files.folder;color:window.c.secondary;font.pixelSize:11;Layout.fillWidth:true;elide:Text.ElideLeft;textFormat:Text.PlainText}
            AButton {text:"Interrompi";visible:files.cancellable;quiet:true;implicitHeight:25;onClicked:files.cancelOperation()}
            Text {text:files.busy?files.operation:files.loading?"Lettura…":files.count+" elementi"+(files.selectedCount?" · "+files.selectedCount+" selezionati":"");color:window.c.tertiary;font.pixelSize:11}
        }
    }
    Rectangle {
        z:50;x:window.sidebarWidth+20;y:window.height-height-58;width:window.width-window.sidebarWidth-40;height:notice.implicitHeight+26;radius:12;color:window.c.surfaceRaised;border.width:1;border.color:files.messageError?window.c.amber:window.c.border;visible:files.message!==""
        Text {id:notice;x:14;y:13;width:parent.width-56;text:files.message;color:window.c.text;font.pixelSize:13;wrapMode:Text.WordWrap;textFormat:Text.PlainText}
        AButton {anchors.right:parent.right;anchors.top:parent.top;anchors.margins:6;iconName:"window-close";quiet:true;implicitWidth:28;implicitHeight:28;Accessible.name:"Chiudi messaggio";onClicked:files.clearMessage()}
    }
    Connections {target:files;function onMessageChanged(){if(files.message!=="")noticeTimer.restart()} function onFolderChanged(){grid.contentY=0;list.contentY=0}}
    Timer {id:noticeTimer;interval:12000;onTriggered:files.clearMessage()}
    Dialog {
        id:nameDialog;parent:Overlay.overlay;anchors.centerIn:parent;width:400;modal:true;padding:24;title:""
        background:GlassCard {color:window.c.surfaceRaised}
        onOpened:{nameInput.forceActiveFocus();nameInput.selectAll()}
        contentItem:ColumnLayout {spacing:17
            Text {text:window.renaming?"Un nuovo nome":"Una nuova cartella";color:window.c.text;font.pixelSize:22;font.weight:Font.DemiBold}
            TextField {id:nameInput;Layout.fillWidth:true;implicitHeight:40;color:window.c.text;selectByMouse:true;leftPadding:12;rightPadding:12;background:Rectangle {radius:9;color:window.c.background;border.width:1;border.color:window.c.accent} Keys.onReturnPressed:nameAccept.clicked()}
            Text {text:"Gli elementi esistenti non vengono sostituiti senza una tua conferma.";color:window.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            RowLayout {Item {Layout.fillWidth:true} AButton {text:"Annulla";onClicked:nameDialog.close()} AButton {id:nameAccept;text:window.renaming?"Rinomina":"Crea";primary:true;enabled:nameInput.text.length>0;onClicked:{var ok=window.renaming?files.renameSelected(nameInput.text):files.createFolder(nameInput.text);if(ok)nameDialog.close()}}}
        }
    }
    Dialog {
        id:locationDialog;parent:Overlay.overlay;anchors.centerIn:parent;width:Math.min(600,window.width-80);modal:true;padding:24;title:""
        background:GlassCard {color:window.c.surfaceRaised}
        onOpened:{locationInput.forceActiveFocus();locationInput.selectAll()}
        contentItem:ColumnLayout {spacing:17
            Text {text:"Vai alla cartella";color:window.c.text;font.pixelSize:22;font.weight:Font.DemiBold}
            Text {text:"Cartella locale, smb://server/condivisione o sftp://server. Le credenziali vengono richieste durante la connessione.";color:window.c.secondary;font.pixelSize:13;wrapMode:Text.WordWrap;Layout.fillWidth:true}
            TextField {id:locationInput;Layout.fillWidth:true;implicitHeight:40;color:window.c.text;selectByMouse:true;leftPadding:12;rightPadding:12;background:Rectangle {radius:9;color:window.c.background;border.width:1;border.color:window.c.accent} onAccepted:if(files.navigate(text))locationDialog.close()}
            RowLayout {Item {Layout.fillWidth:true} AButton {text:"Annulla";onClicked:locationDialog.close()} AButton {text:"Vai";primary:true;onClicked:if(files.navigate(locationInput.text))locationDialog.close()}}
        }
    }
    ConfirmDialog {id:trashDialog;heading:"Spostare nel Cestino?";description:(files.selectedCount===1?"“"+(files.selection.name||"")+"” verrà spostato nel Cestino.":files.selectedCount+" elementi verranno spostati nel Cestino.")+" Se il volume non supporta il Cestino, nessun elemento verrà eliminato definitivamente.";confirmText:"Sposta nel Cestino";destructive:true;onConfirmed:files.trashSelected()}
    ConfirmDialog {id:deleteDialog;heading:"Eliminare definitivamente?";description:"Questa operazione elimina "+files.selectedCount+" elementi selezionati e il loro contenuto senza passare dal Cestino. Non può essere annullata.";confirmText:"Elimina definitivamente";destructive:true;onConfirmed:files.deleteSelected()}
    Dialog {
        id:previewDialog;objectName:"quickPreview";parent:Overlay.overlay;anchors.centerIn:parent;width:Math.min(760,window.width-80);height:Math.min(610,window.height-70);modal:true;padding:22;title:""
        background:GlassCard {color:window.c.surfaceRaised}
        contentItem:ColumnLayout {spacing:16
            RowLayout {Text {text:files.selection.name||"Anteprima";color:window.c.text;font.pixelSize:18;font.weight:Font.DemiBold;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText} AButton {iconName:"window-close";quiet:true;Accessible.name:"Chiudi anteprima";onClicked:previewDialog.close()}}
            Item {Layout.fillWidth:true;Layout.fillHeight:true
                Image {anchors.fill:parent;visible:!!files.selection.image;asynchronous:true;cache:false;source:previewDialog.visible&&files.selection.image?files.selection.previewUrl:"";sourceSize.width:1280;sourceSize.height:960;fillMode:Image.PreserveAspectFit}
                ScrollView {anchors.fill:parent;visible:files.previewText!=="";TextArea {readOnly:true;text:files.previewText;color:window.c.text;selectByMouse:true;wrapMode:TextEdit.Wrap;font.family:"monospace";font.pixelSize:13;background:Rectangle {radius:10;color:window.c.background} textFormat:TextEdit.PlainText}}
                Column {anchors.centerIn:parent;spacing:18;visible:!files.selection.image&&files.previewText===""
                    Image {anchors.horizontalCenter:parent.horizontalCenter;width:110;height:100;fillMode:Image.PreserveAspectFit;source:files.hasSelection?(files.selection.directory?"qrc:/data/folder.svg":"image://icons/"+backend.theme+"/"+files.selection.icon):"";sourceSize.width:220;sourceSize.height:200}
                    Text {anchors.horizontalCenter:parent.horizontalCenter;text:files.selection.kind||"Seleziona un file";color:window.c.secondary;font.pixelSize:14}
                    Text {anchors.horizontalCenter:parent.horizontalCenter;text:files.selection.directory?"Apri la cartella per esplorarla.":"Apri questo file nella sua applicazione.";color:window.c.tertiary;font.pixelSize:13}
                }
            }
            RowLayout {Text {text:files.selection.size||"";color:window.c.secondary;font.pixelSize:12;Layout.fillWidth:true} AButton {text:"Apri";primary:true;enabled:files.hasSelection;onClicked:files.openSelected()}}
        }
    }
    Dialog {id:busyClose;parent:Overlay.overlay;anchors.centerIn:parent;width:410;modal:true;padding:24;background:GlassCard {color:window.c.surfaceRaised}
        contentItem:ColumnLayout {spacing:18
            Text {text:"Un momento ancora";color:window.c.text;font.pixelSize:22;font.weight:Font.DemiBold}
            Text {text:"Attendi la conclusione dell'operazione sui file prima di chiudere. Puoi continuare a usare il computer.";color:window.c.secondary;font.pixelSize:14;wrapMode:Text.WordWrap;Layout.fillWidth:true}
            RowLayout {Item {Layout.fillWidth:true} AButton {text:"Interrompi";visible:files.cancellable;onClicked:{files.cancelOperation();busyClose.close();}} AButton {text:"Va bene";primary:true;onClicked:busyClose.close()}}
        }
    }
    WindowResize {targetWindow:window}
}
