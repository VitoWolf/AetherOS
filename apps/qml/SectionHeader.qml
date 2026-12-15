import QtQuick
import QtQuick.Layouts

RowLayout {
    id: heading
    property string text: ""
    property string detail: ""
    spacing: 12
    Text { text:heading.text; color:backend.colors.text; font.pixelSize:17; font.weight:Font.DemiBold; font.letterSpacing:-.3; Layout.fillWidth:true; elide:Text.ElideRight; textFormat:Text.PlainText }
    Text { text:heading.detail; color:backend.colors.secondary; font.pixelSize:12; visible:text!==""; textFormat:Text.PlainText }
}
