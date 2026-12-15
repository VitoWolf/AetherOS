import QtQuick
import QtQuick.Controls
import QtQuick.Window

Row {
    id: buttons
    required property var targetWindow
    property var c: backend.colors
    spacing: 8
    Repeater {
        model: [{color:"#ff5f57",symbol:"×",action:"close",label:"Chiudi"},{color:"#febc2e",symbol:"−",action:"minimize",label:"Riduci a icona"},{color:"#28c840",symbol:"+",action:"maximize",label:"Ingrandisci"}]
        delegate: Button {
            id: traffic
            required property var modelData
            width: 14; height: 14; padding: 0; hoverEnabled: true
            Accessible.name: modelData.label
            background: Rectangle { radius: 7; color: buttons.targetWindow.active || traffic.hovered ? traffic.modelData.color : buttons.c.border; border.width: 1; border.color: Qt.darker(color, 1.08) }
            contentItem: Text { text: traffic.modelData.symbol; visible: traffic.hovered || traffic.activeFocus; font.pixelSize: 13; font.weight: Font.DemiBold; color: "#49362d"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            onClicked: {
                if (modelData.action === "close") buttons.targetWindow.close();
                else if (modelData.action === "minimize") buttons.targetWindow.showMinimized();
                else if (buttons.targetWindow.visibility === Window.Maximized) buttons.targetWindow.showNormal();
                else buttons.targetWindow.showMaximized();
            }
        }
    }
}
