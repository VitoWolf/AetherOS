import QtQuick
import QtQuick.Controls

Switch {
    id: control
    implicitWidth: 46
    implicitHeight: 28
    indicator: Rectangle {
        width: 46
        height: 28
        radius: 14
        color: control.checked ? backend.colors.accent : backend.colors.border
        opacity: control.enabled ? 1 : 0.4
        border.width: control.activeFocus ? 2 : 0
        border.color: backend.colors.text
        Rectangle {
            x: control.checked ? 21 : 3
            y: 3
            width: 22
            height: 22
            radius: 11
            color: "#ffffff"
        }
    }
}
