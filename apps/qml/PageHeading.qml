import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: heading
    property string title: ""
    property string subtitle: ""
    property string eyebrow: ""
    spacing: 8
    Text { visible: heading.eyebrow !== ""; text: heading.eyebrow; color: backend.colors.accent; font.pixelSize: 10; font.letterSpacing: 1.8; font.weight: Font.DemiBold; textFormat: Text.PlainText }
    Text { text: heading.title; color: backend.colors.text; font.pixelSize: 30; font.weight: Font.DemiBold; font.letterSpacing: -1; textFormat: Text.PlainText; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    Text { text: heading.subtitle; color: backend.colors.secondary; font.pixelSize: 13; lineHeight: 1.3; textFormat: Text.PlainText; Layout.fillWidth: true; wrapMode: Text.WordWrap; visible: text !== "" }
}
