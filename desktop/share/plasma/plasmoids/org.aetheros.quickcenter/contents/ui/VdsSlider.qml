/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
PlasmaComponents.Slider {
    id: slider
    implicitHeight: 34
    leftPadding: 1
    rightPadding: 1
    topPadding: 0
    bottomPadding: 0
    opacity: enabled ? 1 : 0.5
    background: Rectangle {
        x: slider.leftPadding
        y: (slider.height - height) / 2
        width: slider.availableWidth
        height: 32
        radius: 16
        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
        Rectangle {
            width: Math.max(32, parent.width * slider.visualPosition)
            height: parent.height
            radius: parent.radius
            color: Kirigami.Theme.highlightColor
            opacity: slider.enabled ? 0.9 : 0.4
        }
        border.width: slider.activeFocus ? 2 : 0
        border.color: Kirigami.Theme.highlightColor
    }
    handle: Rectangle {
        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
        y: (slider.height - height) / 2
        width: 28
        height: 28
        radius: 14
        color: "#ffffff"
        border.width: 1
        border.color: "#20000000"
    }
}
