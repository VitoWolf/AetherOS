// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick 2.15
import QtQuick.Layouts 1.15

Item {
    id: root
    function onActivate() {}
    function onLeave() {}
    Rectangle {
        anchors.fill: parent
        radius: 24
        gradient: Gradient {
            GradientStop { position: 0; color: "#203257" }
            GradientStop { position: 0.6; color: "#111e35" }
            GradientStop { position: 1; color: "#101827" }
        }
        border.color: "#526384"
        border.width: 1
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Math.max(22, Math.min(42, parent.width * 0.06))
        spacing: 20
        Text {
            text: "A E T H E R"
            color: "#b0c6ff"
            font.family: "Inter"
            font.pixelSize: 15
            font.weight: Font.DemiBold
        }
        Text {
            text: qsTr("Uno spazio per le tue idee.")
            color: "#f1f5ff"
            font.family: "Inter"
            font.pixelSize: Math.min(38, root.width / 17)
            font.weight: Font.DemiBold
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }
        Text {
            text: qsTr("Il sistema viene installato dal supporto locale.\nAl termine troverai un desktop nativo, le tue applicazioni e controlli energetici basati sui dati reali del computer.")
            color: "#b7c8e4"
            font.family: "Inter"
            font.pixelSize: 15
            lineHeight: 1.3
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }
        Item { Layout.fillHeight: true; Layout.minimumHeight: 2 }
        Repeater {
            model: [
                { title: qsTr("Design essenziale"), subtitle: qsTr("Dock, ricerca, gesti e finestre coordinate.") },
                { title: qsTr("Energia sotto controllo"), subtitle: qsTr("Profili adattivi e misure hardware, senza stime inventate.") },
                { title: qsTr("La solidità di Debian"), subtitle: qsTr("Pacchetti firmati e strumenti Linux per il lavoro quotidiano.") }
            ]
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: 66
                radius: 14
                color: "#263652"
                border.color: "#425573"
                Column {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 16
                    spacing: 5
                    Text { text: modelData.title; color: "#eef3ff"; font.family: "Inter"; font.pixelSize: 14; font.weight: Font.DemiBold }
                    Text { text: modelData.subtitle; color: "#abbfdc"; font.family: "Inter"; font.pixelSize: 12; width: parent.width; wrapMode: Text.WordWrap }
                }
            }
        }
    }
}
