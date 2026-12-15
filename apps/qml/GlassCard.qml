import QtQuick

Rectangle {
    id: card
    property var c: backend.colors
    property bool highlighted: false
    property bool elevated: false
    radius: c.radius || 20
    border.width: 1
    border.color: highlighted ? c.accent : c.border
    color: c.surface
    antialiasing: true
    // Specular borders are static vector geometry. Background blur is supplied
    // once by KWin, never by a live full-window offscreen texture in each card.
    Rectangle {
        anchors.fill: parent; anchors.margins: 1
        radius: Math.max(0,card.radius-1); color:"transparent"
        border.width:1; border.color:card.c.highlight; opacity:card.highlighted ? .9 : .45
    }
    Rectangle {
        x:Math.min(20,parent.width/4); y:1; width:Math.max(0,parent.width-40); height:1
        gradient: Gradient { orientation:Gradient.Horizontal; GradientStop {position:0;color:"transparent"} GradientStop {position:.4;color:card.c.highlight} GradientStop {position:1;color:"transparent"} }
    }
}
