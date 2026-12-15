import QtQuick
import QtQuick.Window

Image {
    property int radius: 22
    source: "image://artwork/prism/"+Math.round(radius*Screen.devicePixelRatio)
    sourceSize.width: Math.ceil(width*Screen.devicePixelRatio)
    sourceSize.height: Math.ceil(height*Screen.devicePixelRatio)
    fillMode: Image.Stretch
    smooth: true
}
