/* SPDX-License-Identifier: GPL-3.0-or-later
 * Real application/window groups. KWin handles focus and restores the windows
 * it minimized; the strip never simulates screenshots or scans processes.
 */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager
PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.icon: "view-grid"
    preferredRepresentation: fullRepresentation
    TaskManager.VirtualDesktopInfo { id: desktops }
    TaskManager.ActivityInfo { id: activities }
    TaskManager.TasksModel {
        id: tasks
        virtualDesktop: desktops.currentDesktop
        activity: activities.currentActivity
        screenGeometry: Plasmoid.containment.screenGeometry
        filterByVirtualDesktop: true
        filterByScreen: true
        filterByActivity: true
        groupMode: TaskManager.TasksModel.GroupApplications
        sortMode: TaskManager.TasksModel.SortLastActivated
        launcherList: []
    }
    fullRepresentation: ColumnLayout {
        implicitWidth: 100
        implicitHeight: Math.min(600, 28 + taskList.contentHeight)
        Layout.minimumWidth: 80
        Layout.preferredWidth: 100
        Layout.maximumWidth: 120
        Layout.minimumHeight: 80
        Layout.preferredHeight: implicitHeight
        Layout.maximumHeight: 600
        spacing: 8
        PlasmaComponents.Label {
            text: "STAGE"
            Layout.alignment: Qt.AlignHCenter
            font.pixelSize: 9
            font.letterSpacing: 1.6
            opacity: 0.62
        }
        ListView {
            id: taskList
            Layout.fillWidth: true
            Layout.fillHeight: true
            implicitHeight: contentHeight
            spacing: 8
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: tasks
            delegate: PlasmaComponents.AbstractButton {
                id: group
                required property int index
                required property var model
                width: taskList.width
                height: 88
                hoverEnabled: true
                Accessible.name: model.AppName || model.display
                Accessible.description: model.IsGroupParent ? i18n("Gruppo di %1 finestre", model.ChildCount) : model.display
                onClicked: tasks.requestActivate(tasks.makeModelIndex(index))
                background: Rectangle {
                    radius: 17
                    color: Kirigami.Theme.backgroundColor
                    opacity: group.model.IsActive ? 0.95 : group.hovered ? 0.85 : 0.62
                    border.width: group.model.IsActive || group.activeFocus ? 2 : 1
                    border.color: group.model.IsActive || group.activeFocus ? Kirigami.Theme.highlightColor : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.1)
                }
                contentItem: ColumnLayout {
                    spacing: 4
                    Kirigami.Icon { Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 38; Layout.preferredHeight: 38; source: group.model.decoration }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: group.model.AppName || group.model.display
                        textFormat: Text.PlainText
                        font.pixelSize: 10
                        elide: Text.ElideRight
                        horizontalAlignment: Text.AlignHCenter
                    }
                }
                QQC2.ToolTip.visible: hovered
                QQC2.ToolTip.text: model.display
            }
        }
    }
}
