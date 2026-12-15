import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Button {
    id: control
    property var c: backend.colors
    property bool primary: false
    property bool danger: false
    property bool quiet: false
    property string iconName: ""
    readonly property int motionDuration: backend.desktopOptions.interactionDuration || 0
    scale: down ? .98 : 1
    Behavior on scale { NumberAnimation { duration: Math.min(90,control.motionDuration); easing.type: Easing.OutCubic } }
    readonly property color foreground: primary ? (c.light ? "#ffffff" : "#0c2038") : danger ? c.red : c.text
    implicitHeight: 36
    implicitWidth: row.implicitWidth + (text === "" ? 20 : 28)
    horizontalPadding: text === "" ? 10 : 14
    verticalPadding: 7
    hoverEnabled: true
    opacity: enabled ? 1 : .4
    Accessible.name: text
    contentItem: RowLayout {
        id: row
        spacing: 7
        Icon { name:control.iconName; tint:control.foreground; visible:control.iconName!==""; Layout.preferredWidth:17; Layout.preferredHeight:17 }
        Text { text:control.text; visible:text!==""; font.pixelSize:13; font.weight:Font.Medium; color:control.foreground; textFormat:Text.PlainText; horizontalAlignment:Text.AlignHCenter; verticalAlignment:Text.AlignVCenter; Layout.fillWidth:true; elide:Text.ElideRight }
    }
    background: Rectangle {
        radius: 10
        color: control.primary ? control.c.accent : control.hovered ? control.c.surfaceRaised : control.quiet ? "transparent" : control.c.surface
        border.width: control.activeFocus ? 2 : control.quiet && !control.hovered ? 0 : 1
        border.color: control.primary ? Qt.darker(control.c.accent,1.07) : control.activeFocus ? control.c.accent : control.c.border
        opacity: control.down ? .72 : 1
        Behavior on color { ColorAnimation { duration: control.motionDuration; easing.type: Easing.OutCubic } }
        Rectangle { visible:control.primary; x:8; y:1; width:parent.width-16; height:1; color:"#30ffffff" }
    }
}
