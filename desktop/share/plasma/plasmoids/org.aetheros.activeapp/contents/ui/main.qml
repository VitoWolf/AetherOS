/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.taskmanager as TaskManager
import org.kde.kirigami as Kirigami
PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    TaskManager.TasksModel { id: active; filterByActivity: false; filterByVirtualDesktop: false; groupMode: TaskManager.TasksModel.GroupDisabled }
    readonly property string application: {
        if (!active.activeTask.valid) return "Aether";
        return active.data(active.activeTask, TaskManager.AbstractTasksModel.AppName) || "Aether";
    }
    fullRepresentation: Item {
        implicitWidth: Math.min(activeLabel.implicitWidth + 34, 214)
        implicitHeight: 28
        Layout.minimumWidth: 75
        Layout.preferredWidth: implicitWidth
        Layout.maximumWidth: 214
        Rectangle {
            anchors.fill: parent
            radius: 11
            color: Kirigami.Theme.backgroundColor
            opacity: 0.9
            border.width: 1
            border.color: Kirigami.Theme.highlightColor
        }
        PlasmaComponents.Label {
        id: activeLabel
        anchors.fill: parent
        anchors.leftMargin: 13
        anchors.rightMargin: 13

        text: root.application
        textFormat: Text.PlainText
        font.weight: Font.DemiBold
        font.pixelSize: 13
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight

        Accessible.name: i18n("Applicazione attiva: %1", text)
        }
    }
}
