/* SPDX-License-Identifier: GPL-3.0-or-later
 * Persistent native Stage rail, inspired by KWin's MIT quick-script example.
 * WindowThumbnail is provided by the compositor itself on X11 and Wayland.
 * No screen scraping, capture service, saved screenshots or refresh timer.
 */
import QtQuick
import QtQuick.Window
import QtQuick.Controls as QQC2
import QtQml.Models
import org.kde.kirigami as Kirigami
import org.kde.kwin as KWinComponents
import "../code/main.js" as Stage

Item {
    id: root
    property var controller: null
    property var snapshots: ({})
    property int duration: 150
    property bool stageEnabled: false

    function refresh() {
        if (!controller) return;
        stageEnabled = controller.enabled();
        duration = Math.max(0, Math.min(250, Number(KWin.readConfig("interactionDuration", 150))));
        const next = {};
        for (const output of KWinComponents.Workspace.screens) next[output.name] = controller.groups(output);
        snapshots = next;
    }
    Component.onCompleted: {
        controller = Stage.createController({
            workspace: KWinComponents.Workspace,
            windows: function() { return Array.prototype.slice.call(KWinComponents.Workspace.windows); },
            options: KWinComponents.Options,
            KWin: KWin,
            readConfig: function(key, fallback) { return KWin.readConfig(key, fallback); },
            rectangle: function(x,y,width,height) { return Qt.rect(x,y,width,height); },
            changed: function() { root.refresh(); }
        });
        refresh();
    }
    Component.onDestruction: if (controller) controller.dispose()

    KWinComponents.ShortcutHandler {
        name: "AetherStageHold"
        text: "Aether Stage: mantieni l'app in tutti i gruppi"
        sequence: "Meta+Ctrl+G"
        onActivated: if (root.controller) root.controller.holdCurrent()
    }
    KWinComponents.ShortcutHandler {
        name: "AetherStageNext"
        text: "Aether Stage: gruppo precedente"
        sequence: "Meta+Ctrl+Tab"
        onActivated: if (root.controller) root.controller.next()
    }
    Instantiator {
        model: KWinComponents.Workspace.screens
        delegate: Window {
            id: rail
            required property var modelData
            readonly property var output: modelData
            readonly property bool _q_showWithoutActivating: true
            readonly property var groups: root.snapshots[output.name] || []
            readonly property var activeWindow: KWinComponents.Workspace.activeWindow
            readonly property rect area: output.geometry
            readonly property var panelGeometry: Stage.railGeometry(area, list.contentHeight)
            readonly property bool sameOutput: activeWindow && activeWindow.output === output
            readonly property bool covered: sameOutput && !activeWindow.minimized
                && (activeWindow.maximizeMode !== 0 || activeWindow.frameGeometry.x < area.x + width + 12)
            readonly property bool reveal: !covered || hover.hovered || groupMenu.visible
                || (KWinComponents.Workspace.cursorPos.x >= area.x
                    && KWinComponents.Workspace.cursorPos.x <= area.x + 8
                    && KWinComponents.Workspace.cursorPos.y >= area.y
                    && KWinComponents.Workspace.cursorPos.y < area.y + area.height)
            readonly property bool previewsAvailable: contentItem.GraphicsInfo.api !== GraphicsInfo.Software
                && contentItem.GraphicsInfo.api !== GraphicsInfo.Unknown
            property var contextGroup: null
            title: "Aether Stage"
            objectName: "aether-stage-rail-" + output.name
            color: "transparent"
            flags: Qt.FramelessWindowHint | Qt.BypassWindowManagerHint | Qt.Tool
            // A standalone Window is not clipped to its output. Moving it to
            // a negative relative x would expose it on the adjacent monitor.
            // Hide in place and use Workspace.cursorPos to reveal at the edge.
            visible: root.stageEnabled && groups.length > 0 && reveal && !(sameOutput && activeWindow.fullScreen)
            width: panelGeometry.width
            height: panelGeometry.height
            x: panelGeometry.x
            y: panelGeometry.y

            HoverHandler { id: hover }
            Rectangle {
                anchors.fill: parent
                radius: 22
                color: Qt.rgba(Kirigami.Theme.backgroundColor.r, Kirigami.Theme.backgroundColor.g, Kirigami.Theme.backgroundColor.b, 0.94)
                border.width: 1
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.12)
            }
            Text {
                id: heading
                anchors.horizontalCenter: parent.horizontalCenter
                y: 9
                text: "STAGE"
                font.family: "Inter"
                font.pixelSize: 9
                font.letterSpacing: 1.8
                color: Kirigami.Theme.textColor
                opacity: 0.55
            }
            ListView {
                id: list
                anchors.fill: parent
                anchors.topMargin: 30
                anchors.leftMargin: 8
                anchors.rightMargin: 8
                anchors.bottomMargin: 8
                model: rail.groups
                spacing: 8
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                delegate: QQC2.AbstractButton {
                    id: card
                    required property var modelData
                    required property int index
                    readonly property var group: modelData
                    readonly property var firstWindow: group.windows.length ? group.windows[0] : null
                    readonly property string caption: firstWindow ? firstWindow.caption : ""
                    width: list.width
                    height: 108
                    padding: 6
                    hoverEnabled: true
                    focusPolicy: Qt.StrongFocus
                    Accessible.name: caption
                    Accessible.description: group.applications.length > 1
                        ? i18n("Gruppo di %1 applicazioni", group.applications.length)
                        : i18n("%1 finestre. Ctrl e clic per unire al gruppo attivo.", group.windows.length)
                    onClicked: root.controller.activate(group.key, rail.output)
                    Keys.onMenuPressed: { rail.contextGroup = group; groupMenu.popup(); }
                    background: Rectangle {
                        radius: 14
                        color: card.group.active || card.hovered
                            ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.14)
                            : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.045)
                        border.width: card.activeFocus || card.group.active ? 2 : 1
                        border.color: card.activeFocus || card.group.active ? Kirigami.Theme.highlightColor : "transparent"
                    }
                    contentItem: Item {
                        Item {
                            id: preview
                            anchors.top: parent.top
                            anchors.left: parent.left
                            anchors.right: parent.right
                            height: 72
                            clip: true
                            Repeater {
                                model: rail.previewsAvailable ? card.group.windows.slice(0, 3).reverse() : []
                                delegate: KWinComponents.WindowThumbnail {
                                    required property var modelData
                                    required property int index
                                    client: modelData
                                    anchors.centerIn: parent
                                    anchors.horizontalCenterOffset: (index - 1) * 3
                                    anchors.verticalCenterOffset: (index - 1) * 2
                                    width: Math.min(preview.width - 8, (preview.height - 8) * modelData.frameGeometry.width / Math.max(1, modelData.frameGeometry.height))
                                    height: Math.min(preview.height - 8, width * modelData.frameGeometry.height / Math.max(1, modelData.frameGeometry.width))
                                }
                            }
                            Kirigami.Icon {
                                anchors.centerIn: parent
                                width: 38
                                height: 38
                                source: card.firstWindow ? card.firstWindow.icon : "application-x-executable"
                                visible: !rail.previewsAvailable
                                roundToIconSize: false
                            }
                        }
                        Row {
                            anchors.bottom: parent.bottom
                            anchors.left: parent.left
                            anchors.right: parent.right
                            spacing: 5
                            Kirigami.Icon {
                                width: 15; height: 15
                                source: card.firstWindow ? card.firstWindow.icon : "application-x-executable"
                                roundToIconSize: false
                            }
                            Text {
                                width: parent.width - 23
                                text: card.caption
                                color: Kirigami.Theme.textColor
                                textFormat: Text.PlainText
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
                        }
                        Rectangle {
                            anchors.right: parent.right
                            anchors.top: parent.top
                            width: 20; height: 18; radius: 6
                            visible: card.group.windows.length > 1 || card.group.held
                            color: Kirigami.Theme.highlightColor
                            Text {
                                anchors.centerIn: parent
                                text: card.group.held ? "+" : card.group.windows.length
                                color: Kirigami.Theme.highlightedTextColor
                                font.pixelSize: 10
                            }
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        onClicked: mouse => {
                            if (mouse.button === Qt.RightButton) { rail.contextGroup = card.group; groupMenu.popup(); }
                            else if (mouse.modifiers & Qt.ControlModifier) root.controller.join(card.group.key, rail.output);
                            else root.controller.activate(card.group.key, rail.output);
                        }
                    }
                    QQC2.ToolTip.visible: hovered
                    QQC2.ToolTip.delay: 700
                    QQC2.ToolTip.text: caption + "\n" + i18n("Ctrl + clic: unisci al gruppo attivo")
                }
            }
            QQC2.Menu {
                id: groupMenu
                QQC2.MenuItem {
                    text: i18n("Apri gruppo")
                    onTriggered: if (rail.contextGroup) root.controller.activate(rail.contextGroup.key, rail.output)
                }
                QQC2.MenuItem {
                    text: i18n("Unisci al gruppo attivo")
                    enabled: rail.contextGroup && !rail.contextGroup.active
                    onTriggered: if (rail.contextGroup) root.controller.join(rail.contextGroup.key, rail.output)
                }
                QQC2.MenuItem {
                    text: i18n("Separa le applicazioni")
                    enabled: rail.contextGroup && rail.contextGroup.applications.length > 1
                    onTriggered: if (rail.contextGroup) root.controller.split(rail.contextGroup.key, rail.output)
                }
                QQC2.MenuSeparator {}
                QQC2.MenuItem {
                    text: rail.contextGroup && rail.contextGroup.held ? i18n("Mostra solo nel suo gruppo") : i18n("Mantieni visibile in tutti i gruppi")
                    onTriggered: if (rail.contextGroup) root.controller.toggleHeld(rail.contextGroup.key, rail.output)
                }
            }
        }
    }
}
