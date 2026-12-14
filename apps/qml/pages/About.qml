import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    spacing: 22
    PageHeading { width: parent.width; title: "Questo è Aether."; subtitle: "Un'esperienza desktop su Debian, con strumenti e interfaccia Aether."; Layout.fillWidth: true }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: 270
        ColumnLayout {
            anchors.centerIn: parent
            spacing: 12
            Image { source: "qrc:/data/aether.svg"; Layout.preferredWidth: 80; Layout.preferredHeight: 80; sourceSize.width: 160; sourceSize.height: 160; Layout.alignment: Qt.AlignHCenter }
            Text { text: "Aether OS"; color: page.c.text; font.pixelSize: 34; font.letterSpacing: -1.2; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignHCenter }
            Text { text: "Control " + backend.systemInfo.controlVersion; color: page.c.accent; font.pixelSize: 14; Layout.alignment: Qt.AlignHCenter }
            Text { text: "Rilascio candidato · Collaudo hardware da completare"; color: page.c.secondary; font.pixelSize: 11; Layout.alignment: Qt.AlignHCenter }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: systemDetails.implicitHeight + 44
        ColumnLayout {
            id: systemDetails
            x: 22; y: 22; width: parent.width - 44
            spacing: 15
            Text { text: "Sistema"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            InfoRow { label: "Base"; value: backend.systemInfo.base; Layout.fillWidth: true }
            InfoRow { label: "Architettura"; value: backend.systemInfo.architecture; Layout.fillWidth: true }
            InfoRow { label: "Kernel"; value: backend.systemInfo.kernel; Layout.fillWidth: true }
            InfoRow { label: "Sessione grafica"; value: backend.systemInfo.session; Layout.fillWidth: true }
            InfoRow { label: "Interfaccia nativa"; value: "Qt " + backend.systemInfo.qtVersion + " · C++ / QML"; Layout.fillWidth: true }
            Divider { Layout.fillWidth: true }
            Text { text: "Aether integra il desktop Plasma e KWin con una propria direzione visiva, un centro di controllo e strumenti energetici. File, foto, terminale, store e altre applicazioni usano componenti KDE e Debian mantenendo i nomi originali."; color: page.c.secondary; font.pixelSize: 12; lineHeight: 1.3; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Text { text: "L'autonomia, la sospensione e la compatibilità dipendono dal computer. I valori mostrati sono letture del sistema; questa versione non dichiara consumi minimi o certificazioni hardware."; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: credits.implicitHeight + 44
        ColumnLayout {
            id: credits
            x: 22; y: 22; width: parent.width - 44
            spacing: 16
            Text { text: "Software libero, contributi riconoscibili"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Text { text: "Il nuovo codice Aether è distribuito con licenza GPL-3.0-or-later. Debian, Linux, KDE, Qt, TLP e gli altri componenti conservano le proprie licenze e attribuzioni."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            RowLayout {
                AButton { text: "Documentazione dei componenti"; iconName: "help-contents"; enabled: backend.actions.licenses; onClicked: backend.openAction("licenses") }
                AButton { text: "Esporta diagnosi"; iconName: "document-save"; enabled: backend.actions.power; onClicked: backend.exportDiagnostics() }
                Item { Layout.fillWidth: true }
            }
        }
    }
}
