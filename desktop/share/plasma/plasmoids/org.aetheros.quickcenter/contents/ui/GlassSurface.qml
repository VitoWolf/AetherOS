/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import org.kde.kirigami as Kirigami
Rectangle {
    property bool highlighted: false
    readonly property color ink: Kirigami.Theme.textColor
    readonly property color base: Kirigami.Theme.backgroundColor
    readonly property bool dark: base.r + base.g + base.b < 1.5
    radius: 20
    color: highlighted ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, dark ? 0.21 : 0.15)
                       : Qt.rgba(base.r, base.g, base.b, dark ? 0.92 : 0.8)
    border.width: 1
    border.color: Qt.rgba(ink.r, ink.g, ink.b, dark ? 0.10 : 0.07)
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: parent.radius
        anchors.rightMargin: parent.radius
        height: 1
        color: parent.dark ? "#1cffffff" : "#d9ffffff"
    }
}
