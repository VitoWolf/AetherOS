import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    property string heading: "Conferma operazione"
    property string description: ""
    property string confirmText: "Continua"
    property bool destructive: false
    signal confirmed()
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(480, parent ? parent.width - 64 : 480)
    modal: true
    padding: 26
    closePolicy: Popup.CloseOnEscape
    background: GlassCard { color: backend.colors.surfaceRaised }
    contentItem: ColumnLayout {
        spacing: 18
        Text { text: dialog.heading; color: backend.colors.text; font.pixelSize: 22; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        Text { text: dialog.description; color: backend.colors.secondary; font.pixelSize: 14; lineHeight: 1.35; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        RowLayout {
            Item { Layout.fillWidth: true }
            AButton { text: "Annulla"; onClicked: dialog.close() }
            AButton { text: dialog.confirmText; primary: !dialog.destructive; danger: dialog.destructive; onClicked: { dialog.close(); dialog.confirmed(); } }
        }
    }
}
