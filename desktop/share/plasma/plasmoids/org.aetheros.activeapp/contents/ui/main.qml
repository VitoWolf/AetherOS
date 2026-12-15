/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.taskmanager as TaskManager
PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    TaskManager.TasksModel { id: active; filterByActivity: false; filterByVirtualDesktop: false; groupMode: TaskManager.TasksModel.GroupDisabled }
    readonly property string application: {
        if (!active.activeTask.valid) return "Aether";
        return active.data(active.activeTask, TaskManager.AbstractTasksModel.AppName) || "Aether";
    }
    fullRepresentation: PlasmaComponents.Label {
        text: root.application
        textFormat: Text.PlainText
        font.weight: Font.DemiBold
        font.pixelSize: 13
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        Layout.minimumWidth: 54
        Layout.preferredWidth: Math.min(implicitWidth + 12, 180)
        Layout.maximumWidth: 180
        Accessible.name: i18n("Applicazione attiva: %1", text)
    }
}
