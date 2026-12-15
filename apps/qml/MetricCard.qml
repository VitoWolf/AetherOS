import QtQuick
import QtQuick.Layouts

GlassCard {
    id: card
    property string label: ""
    property string value: "—"
    property string subtitle: ""
    property string iconName: ""
    property color valueColor: c.text
    implicitHeight: 145
    ColumnLayout {
        anchors.fill:parent; anchors.margins:19; spacing:9
        RowLayout {
            Icon { name:card.iconName; tint:card.valueColor===card.c.text?card.c.accent:card.valueColor; Layout.preferredWidth:18; Layout.preferredHeight:18; visible:card.iconName!=="" }
            Text { text:card.label; font.pixelSize:13; font.weight:Font.Medium; color:card.c.secondary; Layout.fillWidth:true; textFormat:Text.PlainText; elide:Text.ElideRight }
        }
        Text { text:card.value; font.pixelSize:31; font.weight:Font.DemiBold; font.letterSpacing:-1.3; color:card.valueColor; textFormat:Text.PlainText; Layout.fillWidth:true; elide:Text.ElideRight }
        Text { text:card.subtitle; color:card.c.secondary; font.pixelSize:12; Layout.fillWidth:true; wrapMode:Text.WordWrap; textFormat:Text.PlainText; maximumLineCount:2; elide:Text.ElideRight }
        Item { Layout.fillHeight:true }
    }
}
