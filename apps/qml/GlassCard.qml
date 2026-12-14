import QtQuick

Rectangle {
    id: card
    property var c: backend.colors
    property bool highlighted: false
    radius: 22
    border.width: 1
    border.color: highlighted ? c.accent : c.border
    color: c.surface
    antialiasing: true
    // A static highlight, not an offscreen blur pass. KWin handles background
    // translucency when available; the backend selects opaque fallback colors.
    Rectangle {
        x: 18; y: 1; width: Math.max(0, parent.width - 36); height: 1
        color: card.c.highlight
        opacity: card.highlighted ? 1 : 0.6
    }
}
