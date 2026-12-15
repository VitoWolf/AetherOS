/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
PlasmaComponents.ToolButton {
    id: control
    implicitWidth: Math.max(32, contentItem.implicitWidth + leftPadding + rightPadding)
    implicitHeight: 32
    flat: true
    contentItem: RowLayout {
        spacing: 5
        Kirigami.Icon {
            Layout.alignment: Qt.AlignCenter
            Layout.preferredWidth: 18
            Layout.preferredHeight: 18
            visible: control.icon.name.length > 0
            source: control.icon.name
            isMask: true
            color: Kirigami.Theme.textColor
            opacity: control.enabled ? 0.9 : 0.4
        }
        PlasmaComponents.Label {
            Layout.alignment: Qt.AlignCenter
            visible: control.text.length > 0
            text: control.text
            font: control.font
            textFormat: Text.PlainText
            opacity: control.enabled ? 1 : 0.4
        }
    }
}
