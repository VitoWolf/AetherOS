import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Button {
    id: control
    property var c: backend.colors
    property bool primary: false
    property bool danger: false
    property string iconName: ""
    readonly property color foreground: primary ? (c.light ? "#ffffff" : "#0c2038") : danger ? c.red : c.text
    implicitHeight: 40
    implicitWidth: row.implicitWidth + 32
    horizontalPadding: 16
    verticalPadding: 8
    hoverEnabled: true
    opacity: enabled ? 1 : 0.42
    Accessible.name: text
    contentItem: RowLayout {
        id: row
        spacing: 8
        Icon { name: control.iconName; tint: control.foreground; visible: control.iconName !== ""; Layout.preferredWidth: 18; Layout.preferredHeight: 18 }
        Text {
            text: control.text
            font.pixelSize: 12
            font.weight: Font.DemiBold
            color: control.foreground
            textFormat: Text.PlainText
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            Layout.fillWidth: true
            elide: Text.ElideRight
        }
    }
    background: Rectangle {
        radius: height / 2
        color: control.primary ? control.c.accent : control.hovered ? control.c.surfaceRaised : control.c.surface
        border.width: control.activeFocus ? 2 : 1
        border.color: control.primary ? control.c.accent : control.activeFocus ? control.c.accent : control.c.border
        opacity: control.down ? 0.72 : 1
    }
}
