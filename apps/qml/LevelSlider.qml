import QtQuick
import QtQuick.Controls

Slider {
    id: control
    implicitHeight: 46
    from: 0; to: 100; stepSize: 1
    opacity: enabled ? 1 : 0.4
    background: Rectangle {
        x: control.leftPadding; y: control.topPadding + (control.availableHeight - height) / 2
        width: control.availableWidth; height: 36; radius: 18; color: backend.colors.border
        Rectangle { width: Math.max(36, parent.width * control.visualPosition); height: parent.height; radius: 18; color: backend.colors.accent; opacity: control.enabled ? 0.85 : 0.5 }
    }
    handle: Rectangle {
        x: control.leftPadding + control.visualPosition * (control.availableWidth - width)
        y: control.topPadding + (control.availableHeight - height) / 2
        width: 30; height: 30; radius: 15
        color: "#ffffff"; border.width: control.activeFocus ? 2 : 0; border.color: backend.colors.accent
        opacity: control.pressed ? 0.85 : 1
    }
}
