// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Layouts

Item {
    id: root
    function onActivate() {}
    function onLeave() {}
    Rectangle {
        anchors.fill: parent
        radius: 24
        gradient: Gradient {
            GradientStop { position: 0; color: "#edf5ff" }
            GradientStop { position: 0.62; color: "#f6f1ff" }
            GradientStop { position: 1; color: "#f0f2f7" }
        }
        border.color: "#ffffff"
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Math.max(22, Math.min(42, parent.width * 0.06))
        spacing: 18
        RowLayout {
            spacing: 12
            Image { source: "aether.svg"; sourceSize.width: 44; sourceSize.height: 44; Layout.preferredWidth: 44; Layout.preferredHeight: 44 }
            Column {
                spacing: 3
                Text { text: "Aether OS"; color: "#171a25"; font.family: "Inter"; font.pixelSize: 22; font.weight: Font.DemiBold }
                Text { text: "VITO DESIGN SYSTEM"; color: "#50586b"; font.family: "Inter"; font.pixelSize: 11; font.letterSpacing: 1.4 }
            }
        }
        Item { Layout.preferredHeight: 6 }
        Text {
            text: qsTr("Fai spazio\nalle tue idee.")
            color: "#171a25"; font.family: "Inter"
            font.pixelSize: Math.min(46, Math.max(26, root.width / 15))
            font.weight: Font.DemiBold; font.letterSpacing: -1.2
            Layout.fillWidth: true; wrapMode: Text.WordWrap
        }
        Text {
            text: qsTr("Stiamo preparando il tuo nuovo desktop. I pacchetti vengono installati dal supporto locale; qui sotto puoi seguire l’avanzamento reale.")
            color: "#50586b"; font.family: "Inter"; font.pixelSize: 14; lineHeight: 1.3
            Layout.fillWidth: true; wrapMode: Text.WordWrap
        }
        Item { Layout.fillHeight: true; Layout.minimumHeight: 0 }
        Repeater {
            model: [
                { title: qsTr("Uno spazio, un’identità"), subtitle: qsTr("Superfici in vetro, applicazioni native e controlli coordinati."), accent: "#2467c9" },
                { title: qsTr("Leggero per scelta"), subtitle: qsTr("Effetti adattivi, profili energetici e aggiornamenti a tua scelta."), accent: "#21845b" }
            ]
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: Math.max(68, featureText.implicitHeight + 28)
                radius: 18; color: "#dfffffff"; border.color: "#ffffff"
                Rectangle { x: 16; y: 20; width: 5; height: parent.height - 40; radius: 2; color: modelData.accent }
                Column {
                    id: featureText
                    anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 34; anchors.rightMargin: 16; spacing: 5
                    Text { text: modelData.title; color: "#171a25"; font.family: "Inter"; font.pixelSize: 14; font.weight: Font.DemiBold; width: parent.width; wrapMode: Text.WordWrap }
                    Text { text: modelData.subtitle; color: "#50586b"; font.family: "Inter"; font.pixelSize: 12; width: parent.width; wrapMode: Text.WordWrap }
                }
            }
        }
    }
}
