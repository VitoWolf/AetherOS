/* SPDX-License-Identifier: GPL-3.0-or-later
 * Original Aether native dock. Window/launcher state comes from TasksModel.
 * One panel material; icons never draw their own blurred/square backgrounds.
 * All movement is bounded input feedback, with no timer running while idle.
 */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import QtQml.Models
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root
    Plasmoid.icon: "aether-launchpad"
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: compactRepresentation
    switchWidth: 10000
    switchHeight: 10000
    readonly property bool windowsLayout: Plasmoid.configuration.layout === "windows"
    readonly property int duration: Math.max(0, Math.min(250, Plasmoid.configuration.interactionDuration))
    readonly property bool magnify: Plasmoid.configuration.magnification && !windowsLayout && duration > 0
    property real pointerX: -10000
    property int selectedIndex: -1
    property var selectedTask: null
    property var taskDelegates: null
    readonly property int slotSize: windowsLayout ? 48 : 76
    readonly property int baseIconSize: windowsLayout ? 30 : 48
    toolTipMainText: ""

    TaskManager.VirtualDesktopInfo { id: desktops }
    TaskManager.ActivityInfo { id: activities }
    TaskManager.TasksModel {
        id: tasks
        virtualDesktop: desktops.currentDesktop
        activity: activities.currentActivity
        screenGeometry: Plasmoid.containment.screenGeometry
        filterByScreen: Plasmoid.configuration.showOnlyCurrentScreen
        filterByVirtualDesktop: Plasmoid.configuration.showOnlyCurrentDesktop
        filterByActivity: true
        sortMode: TaskManager.TasksModel.SortManual
        groupMode: TaskManager.TasksModel.GroupApplications
        groupInline: false
        launchInPlace: true
        separateLaunchers: true
        hideActivatedLaunchers: true
        onLauncherListChanged: Plasmoid.configuration.launchers = launcherList
        Component.onCompleted: launcherList = Plasmoid.configuration.launchers
    }
    Connections {
        target: Plasmoid.configuration
        function onLaunchersChanged() {
            if (String(tasks.launcherList) !== String(Plasmoid.configuration.launchers))
                tasks.launcherList = Plasmoid.configuration.launchers;
        }
    }
    Connections {
        target: tasks
        function invalidateSelection() {
            root.expanded = false;
            contextMenu.close();
            root.selectedIndex = -1;
            root.selectedTask = null;
        }
        function onCountChanged() { invalidateSelection(); }
        function onModelReset() { invalidateSelection(); }
        function onRowsRemoved() { invalidateSelection(); }
        function onRowsMoved() { invalidateSelection(); }
        function onLayoutChanged() { invalidateSelection(); }
    }
    // The pinned stock launchers must keep branded icons even when the SDK
    // lacks their .desktop packages (for example Firefox and Aether Control).
    // Only recognized Aether stock pins are overridden; user apps retain the
    // actual TaskManager decoration and launcher preferences remain untouched.
    function iconForTask(data) {
        if (!data.IsLauncher) return data.decoration;
        const url = String(data.LauncherUrlWithoutIcon || data.LauncherUrl || "").toLowerCase();
        if (url.includes("org.aetheros.files.desktop")) return "aether-files";
        if (url.includes("firefox-esr.desktop")) return "internet-web-browser";
        if (url.includes("org.aetheros.terminal.desktop")) return "aether-terminal";
        if (url.includes("org.kde.gwenview.desktop")) return "aether-gallery";
        if (url.includes("org.kde.discover.desktop")) return "aether-store";
        if (url.includes("org.aetheros.control.desktop")) return "aether-control";
        return data.decoration;
    }

    function activate(index, data, forceNew) {
        if (index < 0) return;
        const item = tasks.makeModelIndex(index);
        if (forceNew) tasks.requestNewInstance(item);
        else if (data.IsGroupParent) {
            selectedIndex = index;
            selectedTask = data;
            root.expanded = !root.expanded;
        } else if (data.IsActive && data.IsMinimizable) tasks.requestToggleMinimized(item);
        else tasks.requestActivate(item);
    }
    // Plasma's Meta+number shortcut uses this public applet entry point.
    function activateTaskAtIndex(index) {
        const delegate = taskDelegates ? taskDelegates.itemAt(index) : null;
        if (delegate) activate(index, delegate.model, false);
    }

    compactRepresentation: FocusScope {
        id: strip
        Component.onCompleted: root.taskDelegates = taskRepeater
        Component.onDestruction: root.taskDelegates = null
        implicitWidth: Math.min(taskRepeater.count * root.slotSize, Math.max(240, Plasmoid.containment.screenGeometry.width * 0.78))
        implicitHeight: root.windowsLayout ? 44 : 82
        Layout.minimumWidth: Math.min(implicitWidth, 120)
        Layout.preferredWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        Layout.minimumHeight: implicitHeight
        Layout.preferredHeight: implicitHeight
        Layout.maximumHeight: implicitHeight
        // Opaque, rounded dock material: no stacked framebuffer blur.
        Rectangle {
            id: dockMaterial
            anchors.fill: parent
            anchors.leftMargin: root.windowsLayout ? 0 : 3
            anchors.rightMargin: root.windowsLayout ? 0 : 3
            anchors.topMargin: root.windowsLayout ? 0 : 10
            anchors.bottomMargin: root.windowsLayout ? 0 : 3
            radius: root.windowsLayout ? 8 : 29
            color: root.windowsLayout ? Kirigami.Theme.backgroundColor : Qt.tint(Kirigami.Theme.backgroundColor, Qt.rgba(0.65, 0.72, 0.85, 0.18))
            opacity: 0.98
            border.width: 1
            border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.22)
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.lighter(dockMaterial.color, 1.12) }
                GradientStop { position: 1; color: dockMaterial.color }
            }
        }
        HoverHandler { onHoveredChanged: if (!hovered) root.pointerX = -10000 }
        Flickable {
            id: viewport
            anchors.fill: parent
            anchors.topMargin: root.windowsLayout ? 0 : 0
            contentWidth: taskRow.width
            contentHeight: height
            clip: contentWidth > width
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.HorizontalFlick
            Row {
                id: taskRow
                y: root.windowsLayout ? 0 : 0
                height: strip.height
                Repeater {
                    id: taskRepeater
                    model: tasks
                    delegate: Item {
                        id: task
                        required property int index
                        required property var model
                        width: root.slotSize
                        height: taskRow.height
                        readonly property real distance: Math.abs(root.pointerX - (x + width / 2)) / root.slotSize
                        readonly property real influence: root.magnify ? Math.max(activeFocus ? 1 : 0, Math.max(0, 1 - distance / 1.65)) : 0
                        readonly property string title: model.AppName || model.display || i18n("Applicazione")
                        property real lift: 0
                        activeFocusOnTab: true
                        onActiveFocusChanged: if (activeFocus) {
                            if (x < viewport.contentX) viewport.contentX = x;
                            else if (x + width > viewport.contentX + viewport.width)
                                viewport.contentX = Math.min(Math.max(0, viewport.contentWidth - viewport.width), x + width - viewport.width);
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: title
                        Accessible.description: model.IsLauncher ? i18n("Apri applicazione") : model.IsGroupParent ? i18n("Mostra le finestre dell'applicazione") : model.display
                        Accessible.onPressAction: root.activate(index, model, false)
                        Keys.onReturnPressed: root.activate(index, model, false)
                        Keys.onEnterPressed: root.activate(index, model, false)
                        Keys.onSpacePressed: root.activate(index, model, false)
                        Keys.onMenuPressed: { root.selectedIndex = index; root.selectedTask = model; contextMenu.popup(); }
                        Keys.onRightPressed: { const next = taskRepeater.itemAt((index + 1) % taskRepeater.count); if (next) next.forceActiveFocus(); }
                        Keys.onLeftPressed: { const prev = taskRepeater.itemAt((index + taskRepeater.count - 1) % taskRepeater.count); if (prev) prev.forceActiveFocus(); }
                        PlasmaCore.ToolTipArea {
                            anchors.fill: parent
                            mainText: task.title
                            subText: task.model.IsGroupParent ? i18n("%1 finestre", task.model.ChildCount) : (task.model.IsLauncher ? "" : task.model.display)
                            textFormat: Text.PlainText
                            Rectangle {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: root.windowsLayout ? 0 : 1
                                width: root.windowsLayout && task.model.IsActive ? 16 : 5
                                height: root.windowsLayout ? 3 : 4
                                radius: 2
                                visible: !task.model.IsLauncher && !task.model.IsStartup
                                color: root.windowsLayout && task.model.IsActive ? Kirigami.Theme.highlightColor : Kirigami.Theme.textColor
                                opacity: task.model.IsActive ? 1 : 0.55
                            }
                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: 3
                                radius: 12
                                visible: task.activeFocus
                                color: "transparent"
                                border.color: Kirigami.Theme.highlightColor
                                border.width: 2
                            }
                            Kirigami.Icon {
                                id: appIcon
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: root.windowsLayout ? 8 : 14 + task.influence * 8 + task.lift
                                width: root.baseIconSize + task.influence * 22
                                height: width
                                source: root.iconForTask(task.model)
                                active: false
                                smooth: true
                                roundToIconSize: false
                                Accessible.ignored: true
                                Behavior on width { NumberAnimation { duration: root.duration; easing.type: Easing.OutCubic } }
                                Behavior on anchors.bottomMargin { NumberAnimation { duration: root.duration; easing.type: Easing.OutCubic } }
                            }
                            MouseArea {
                                anchors.fill: parent
                                acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                                hoverEnabled: true
                                onPositionChanged: mouse => root.pointerX = task.x + mouse.x
                                onEntered: root.pointerX = task.x + width / 2
                                onClicked: mouse => {
                                    if (mouse.button === Qt.RightButton) {
                                        root.selectedIndex = task.index; root.selectedTask = task.model; contextMenu.popup();
                                    } else {
                                        if (task.model.IsLauncher && root.duration > 0) launchBounce.restart();
                                        root.activate(task.index, task.model, mouse.button === Qt.MiddleButton || (mouse.modifiers & Qt.ShiftModifier));
                                    }
                                }
                            }
                            DropArea {
                                anchors.fill: parent
                                onEntered: drag => { if (drag.hasUrls) drag.accepted = true; }
                                onDropped: drop => {
                                    if (!drop.hasUrls) return;
                                    const urls = Array.from(drop.urls);
                                    const launchers = urls.filter(url => String(url).endsWith(".desktop"));
                                    if (launchers.length === urls.length) launchers.forEach(url => tasks.requestAddLauncher(url));
                                    else tasks.requestOpenUrls(tasks.makeModelIndex(task.index), urls);
                                    drop.acceptProposedAction();
                                }
                            }
                        }
                        SequentialAnimation {
                            id: launchBounce
                            loops: 1
                            NumberAnimation { target: task; property: "lift"; to: 7; duration: root.duration; easing.type: Easing.OutQuad }
                            NumberAnimation { target: task; property: "lift"; to: 0; duration: root.duration; easing.type: Easing.OutQuad }
                        }
                    }
                }
            }
        }
    }
    QQC2.Menu {
        id: contextMenu
        property var taskData: root.selectedTask
        property bool pinned: taskData && tasks.launcherPosition(taskData.LauncherUrlWithoutIcon || taskData.LauncherUrl) >= 0
        QQC2.MenuItem { text: i18n("Apri"); onTriggered: if (root.selectedIndex >= 0) tasks.requestActivate(tasks.makeModelIndex(root.selectedIndex)) }
        QQC2.MenuItem { text: i18n("Nuova finestra"); onTriggered: if (root.selectedIndex >= 0) tasks.requestNewInstance(tasks.makeModelIndex(root.selectedIndex)) }
        QQC2.MenuSeparator {}
        QQC2.MenuItem {
            text: contextMenu.pinned ? i18n("Rimuovi dal Dock") : i18n("Mantieni nel Dock")
            enabled: !!contextMenu.taskData && contextMenu.taskData.HasLauncher
            onTriggered: {
                const url = contextMenu.taskData.LauncherUrlWithoutIcon || contextMenu.taskData.LauncherUrl;
                if (contextMenu.pinned) tasks.requestRemoveLauncher(url); else tasks.requestAddLauncher(url);
            }
        }
        QQC2.MenuItem { text: i18n("Sposta a sinistra"); enabled: root.selectedIndex > 0; onTriggered: { tasks.move(root.selectedIndex, root.selectedIndex - 1); tasks.syncLaunchers(); } }
        QQC2.MenuItem { text: i18n("Sposta a destra"); enabled: root.selectedIndex >= 0 && root.selectedIndex < tasks.count - 1; onTriggered: { tasks.move(root.selectedIndex, root.selectedIndex + 1); tasks.syncLaunchers(); } }
        QQC2.MenuSeparator {}
        QQC2.MenuItem { text: i18n("Riduci a icona"); enabled: !!contextMenu.taskData && contextMenu.taskData.IsMinimizable; onTriggered: tasks.requestToggleMinimized(tasks.makeModelIndex(root.selectedIndex)) }
        QQC2.MenuItem { text: i18n("Chiudi"); enabled: !!contextMenu.taskData && contextMenu.taskData.IsClosable; onTriggered: tasks.requestClose(tasks.makeModelIndex(root.selectedIndex)) }
    }
    fullRepresentation: ColumnLayout {
        implicitWidth: 340
        implicitHeight: Math.min(460, 50 + groupList.count * 52)
        Layout.minimumWidth: 280
        PlasmaComponents.Label {
            Layout.fillWidth: true
            Layout.margins: 12
            text: root.selectedTask?.AppName || i18n("Finestre")
            font.weight: Font.DemiBold
            textFormat: Text.PlainText
            elide: Text.ElideRight
        }
        ListView {
            id: groupList
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: DelegateModel {
                model: tasks
                rootIndex: root.selectedIndex >= 0 ? tasks.makeModelIndex(root.selectedIndex) : undefined
                delegate: PlasmaComponents.ItemDelegate {
                    required property int index
                    required property var model
                    width: groupList.width
                    height: 50
                    contentItem: RowLayout {
                        Kirigami.Icon { Layout.preferredWidth: 26; Layout.preferredHeight: 26; source: model.decoration }
                        PlasmaComponents.Label { Layout.fillWidth: true; text: model.display; textFormat: Text.PlainText; elide: Text.ElideRight }
                    }
                    highlighted: model.IsActive
                    Accessible.name: model.display
                    onClicked: { tasks.requestActivate(tasks.makeModelIndex(root.selectedIndex, index)); root.expanded = false; }
                }
            }
        }
    }
}
