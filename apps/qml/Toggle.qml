import QtQuick
import QtQuick.Controls

Switch {
    id: control
    implicitWidth: 48
    implicitHeight: 30
    padding: 0
    indicator: Rectangle {
        width: 48; height: 30; radius: 15
        color: control.checked ? backend.colors.accent : backend.colors.border
        Behavior on color { ColorAnimation { duration: backend.desktopOptions.interactionDuration || 0 } }
        opacity: control.enabled ? 1 : 0.4
        border.width: control.activeFocus ? 2 : 0
        border.color: backend.colors.text
        Rectangle { x: control.checked ? 21 : 3; y: 3; width: 24; height: 24; radius: 12; color: "#ffffff"; Behavior on x { NumberAnimation { duration: backend.desktopOptions.interactionDuration || 0; easing.type: Easing.OutCubic } } }
    }
}
