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
        implicitWidth: Math.min(activeLabel.implicitWidth + 20, 214)
        implicitHeight: 28
        Layout.minimumWidth: 75
        Layout.preferredWidth: implicitWidth
        Layout.maximumWidth: 214
        PlasmaComponents.Label {
        id: activeLabel
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10

        text: root.application
        textFormat: Text.PlainText
        font.weight: Font.Bold
        font.pixelSize: 13
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight

        Accessible.name: i18n("Applicazione attiva: %1", text)
        }
    }
}
