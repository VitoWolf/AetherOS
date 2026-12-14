import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Button {
    id: tile
    property string iconName: "preferences-system"
    property string subtitle: ""
    property color accent: backend.colors.accent
    implicitHeight: 110
    padding: 18
    hoverEnabled: true
    opacity: enabled ? 1 : 0.4
    Accessible.name: text
    background: GlassCard { highlighted: tile.activeFocus; color: tile.hovered ? backend.colors.surfaceRaised : backend.colors.surface }
    contentItem: ColumnLayout {
        spacing: 10
        RowLayout {
            Icon { name: tile.iconName; tint: tile.accent; Layout.preferredWidth: 26; Layout.preferredHeight: 26 }
            Item { Layout.fillWidth: true }
            Icon { name: "go-next"; tint: backend.colors.tertiary; Layout.preferredWidth: 14; Layout.preferredHeight: 14 }
        }
        Text { text: tile.text; color: backend.colors.text; font.pixelSize: 13; font.weight: Font.DemiBold; textFormat: Text.PlainText; Layout.fillWidth: true; elide: Text.ElideRight }
        Text { text: tile.subtitle; visible: text !== ""; color: backend.colors.secondary; font.pixelSize: 11; textFormat: Text.PlainText; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    }
}
