import QtQuick
import QtQuick.Layouts

GlassCard {
    id: card
    property string label: ""
    property string value: "—"
    property string subtitle: ""
    property string iconName: ""
    property color valueColor: c.text
    implicitHeight: 158
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 10
        RowLayout {
            Text { text: card.label; font.pixelSize: 12; font.weight: Font.Medium; color: card.c.secondary; Layout.fillWidth: true; textFormat: Text.PlainText; elide: Text.ElideRight }
            Icon { name: card.iconName; tint: card.valueColor === card.c.text ? card.c.accent : card.valueColor; Layout.preferredWidth: 21; Layout.preferredHeight: 21; visible: card.iconName !== "" }
        }
        Text { text: card.value; font.pixelSize: 32; font.weight: Font.DemiBold; font.letterSpacing: -1.2; color: card.valueColor; textFormat: Text.PlainText; Layout.fillWidth: true; elide: Text.ElideRight }
        Text { text: card.subtitle; color: card.c.secondary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        Item { Layout.fillHeight: true }
    }
}
