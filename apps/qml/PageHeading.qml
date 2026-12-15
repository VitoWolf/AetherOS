import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: heading
    property string title: ""
    property string subtitle: ""
    property string eyebrow: ""
    spacing: 8
    Text { visible:heading.eyebrow!==""; text:heading.eyebrow; color:backend.colors.secondary; font.pixelSize:11; font.letterSpacing:1.6; font.weight:Font.Medium; textFormat:Text.PlainText }
    Text { text:heading.title; color:backend.colors.text; font.pixelSize:29; font.weight:Font.DemiBold; font.letterSpacing:-1; textFormat:Text.PlainText; Layout.fillWidth:true; wrapMode:Text.WordWrap }
    Text { text:heading.subtitle; color:backend.colors.secondary; font.pixelSize:14; lineHeight:1.35; textFormat:Text.PlainText; Layout.fillWidth:true; wrapMode:Text.WordWrap; visible:text!=="" }
}
