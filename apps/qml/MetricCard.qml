import QtQuick
import QtQuick.Layouts

GlassCard {
    id: card
    property string label: ""
    property string value: "—"
    property string subtitle: ""
    property string iconName: ""
    property color valueColor: c.text
    implicitHeight: 150
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 8
        RowLayout {
            Text { text: card.label; font.pixelSize: 12; color: card.c.secondary; Layout.fillWidth: true; textFormat: Text.PlainText }
            Icon { name: card.iconName; Layout.preferredWidth: 20; Layout.preferredHeight: 20; visible: card.iconName !== "" }
        }
        Text {
            text: card.value
            font.pixelSize: 30
            font.weight: Font.DemiBold
            font.letterSpacing: -0.7
            color: card.valueColor
            textFormat: Text.PlainText
            Layout.fillWidth: true
            elide: Text.ElideRight
        }
        Text { text: card.subtitle; color: card.c.secondary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        Item { Layout.fillHeight: true }
    }
}
