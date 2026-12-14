import QtQuick
import QtQuick.Layouts

ColumnLayout {
    property string title: ""
    property string subtitle: ""
    spacing: 8
    Text {
        text: parent.title
        color: backend.colors.text
        font.pixelSize: 29
        font.weight: Font.DemiBold
        font.letterSpacing: -0.8
        textFormat: Text.PlainText
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }
    Text {
        text: parent.subtitle
        color: backend.colors.secondary
        font.pixelSize: 13
        lineHeight: 1.25
        textFormat: Text.PlainText
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        visible: text !== ""
    }
}
