import QtQuick

Item {
    id: row
    property string label: ""
    property string value: ""
    property color valueColor: backend.colors.text
    implicitHeight: Math.max(labelText.implicitHeight, valueText.implicitHeight)
    Text { id: labelText; x: 0; width: row.width * 0.38; text: row.label; color: backend.colors.secondary; font.pixelSize: 12; textFormat: Text.PlainText; wrapMode: Text.WordWrap }
    Text { id: valueText; anchors.right: parent.right; width: row.width * 0.58; text: row.value || "—"; color: row.valueColor; font.pixelSize: 12; font.weight: Font.Medium; textFormat: Text.PlainText; horizontalAlignment: Text.AlignRight; wrapMode: Text.WordWrap }
}
