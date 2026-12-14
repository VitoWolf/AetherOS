import QtQuick

Image {
    property string name: "preferences-system"
    // Theme is part of the cache key so switching schemes cannot reuse a
    // white dark-theme glyph on a light background (or the reverse).
    source: "image://icons/" + backend.theme + "/" + name
    sourceSize.width: Math.max(22, width)
    sourceSize.height: Math.max(22, height)
    fillMode: Image.PreserveAspectFit
    width: 22
    height: 22
    smooth: true
    mipmap: true
}
