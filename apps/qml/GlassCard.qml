import QtQuick

Rectangle {
    id: card
    property var c: backend.colors
    property bool highlighted: false
    radius: 22
    border.width: 1
    border.color: highlighted ? c.accent : c.border
    gradient: Gradient {
        GradientStop { position: 0; color: Qt.lighter(card.c.surface, 1.035) }
        GradientStop { position: 1; color: card.c.surface }
    }
    antialiasing: true
}
