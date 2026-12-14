import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Button {
    id: control
    property var c: backend.colors
    property bool primary: false
    property bool danger: false
    property string iconName: ""
    implicitHeight: 40
    implicitWidth: row.implicitWidth + 30
    horizontalPadding: 15
    verticalPadding: 8
    hoverEnabled: true
    opacity: enabled ? 1 : 0.43
    Accessible.name: text
    contentItem: RowLayout {
        id: row
        spacing: 9
        Icon { name: control.iconName; visible: control.iconName !== ""; Layout.preferredWidth: 18; Layout.preferredHeight: 18 }
        Text {
            text: control.text
            font.pixelSize: 12
            font.weight: Font.DemiBold
            color: control.primary ? (control.c.light ? "#ffffff" : "#1c1731") : control.danger ? control.c.red : control.c.text
            textFormat: Text.PlainText
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            Layout.fillWidth: true
            elide: Text.ElideRight
        }
    }
    background: Rectangle {
        radius: 12
        color: control.primary ? control.c.accent : control.hovered ? control.c.surfaceRaised : control.c.surface
        border.width: 1
        border.color: control.primary ? control.c.accent : control.activeFocus ? control.c.accent : control.c.border
        opacity: control.down ? 0.75 : 1
    }
}
