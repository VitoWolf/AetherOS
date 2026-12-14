import QtQuick
import QtQuick.Layouts
import "Format.js" as F

GlassCard {
    id: card
    property var history: ({})
    implicitHeight: content.implicitHeight + 44
    ColumnLayout {
        id: content
        x: 22; y: 22; width: parent.width - 44; spacing: 16
        RowLayout {
            Icon { name: "document-revert"; tint: card.c.accent }
            Text { text: "Attività recenti"; color: card.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Text { text: card.history.count !== undefined ? card.history.count + " registrate" : ""; color: card.c.tertiary; font.pixelSize: 10 }
        }
        Text { visible: (card.history.items || []).length === 0; text: "Le prossime operazioni di manutenzione compariranno qui, con esito e data."; color: card.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        Repeater {
            model: card.history.items || []
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true; spacing: 7
                RowLayout {
                    Text { text: F.operation(modelData.operation); color: card.c.text; font.pixelSize: 12; font.weight: Font.Medium; Layout.fillWidth: true; textFormat: Text.PlainText }
                    Text { text: F.operationStatus(modelData.status); color: modelData.status === "failed" ? card.c.red : modelData.status === "running" ? card.c.amber : card.c.green; font.pixelSize: 10; textFormat: Text.PlainText }
                }
                RowLayout {
                    Text { text: F.date(modelData.finished_at_utc || modelData.started_at_utc); color: card.c.tertiary; font.pixelSize: 10; Layout.fillWidth: true; textFormat: Text.PlainText }
                    Text { text: modelData.package_count ? modelData.package_count + " pacchetti" : ""; color: card.c.tertiary; font.pixelSize: 10 }
                }
                Text { visible: !!modelData.error; text: modelData.error || ""; color: card.c.amber; font.pixelSize: 10; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
                Divider { Layout.fillWidth: true; Layout.topMargin: 5 }
            }
        }
    }
}
