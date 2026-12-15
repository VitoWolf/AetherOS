import QtQuick

Rectangle {
    id: badge
    property string name: "preferences-system"
    property color accent: backend.colors.accent
    property bool filled: false
    property int iconSize: Math.round(width * 0.57)
    width: 36; height: 36; radius: Math.round(width * 0.29)
    color: filled ? accent : Qt.rgba(accent.r,accent.g,accent.b,backend.colors.light ? .12 : .18)
    border.width: filled ? 0 : 1
    border.color: Qt.rgba(accent.r,accent.g,accent.b,.1)
    gradient: filled ? filledGradient : null
    Gradient { id: filledGradient; GradientStop { position:0; color:Qt.lighter(badge.accent,1.16) } GradientStop { position:1; color:badge.accent } }
    Icon { anchors.centerIn: parent; name:badge.name; tint:badge.filled ? "#ffffff" : badge.accent; width:badge.iconSize; height:badge.iconSize }
    Rectangle { visible: badge.filled; x:4; y:1; width:parent.width-8; height:1; radius:1; color:"#45ffffff" }
}
