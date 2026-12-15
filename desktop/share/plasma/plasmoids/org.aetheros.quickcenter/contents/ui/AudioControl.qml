/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.private.volume as Volume
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCMUtils

GlassSurface {
    id: audio
    implicitHeight: 112
    readonly property var sink: Volume.PreferredDevice.sink
    readonly property bool available: !!sink && sink.name !== "auto_null"
    readonly property int percent: available ? Math.round(sink.volume / Volume.PulseAudio.NormalVolume * 100) : 0
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 5
        RowLayout {
            Layout.fillWidth: true
            SymbolButton {
                icon.name: audio.sink?.muted ? "audio-volume-muted" : "audio-volume-high"
                icon.color: Kirigami.Theme.textColor
                flat: true
                implicitWidth: 30; implicitHeight: 28
                enabled: audio.available
                Accessible.name: audio.sink?.muted ? i18n("Riattiva audio") : i18n("Disattiva audio")
                onClicked: audio.sink.muted = !audio.sink.muted
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                PlasmaComponents.Label { text: i18n("Suono"); font.pixelSize: 12; font.weight: Font.DemiBold }
                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    text: audio.available ? audio.sink.description : i18n("Nessuna uscita audio")
                    textFormat: Text.PlainText
                    font.pixelSize: 10
                    opacity: 0.6
                    elide: Text.ElideRight
                }
            }
            PlasmaComponents.Label {
                text: audio.available ? (audio.sink.muted ? i18n("Muto") : audio.percent + "%") : "—"
                font.pixelSize: 11
            }
            SymbolButton {
                icon.name: "go-next"
                icon.color: Kirigami.Theme.textColor
                flat: true
                implicitWidth: 28; implicitHeight: 28
                Accessible.name: i18n("Dispositivi audio")
                onClicked: KCMUtils.KCMLauncher.openSystemSettings("kcm_pulseaudio")
            }
        }
        VdsSlider {
            id: volumeSlider
            Layout.fillWidth: true
            enabled: audio.available
            from: 0; to: Volume.PulseAudio.NormalVolume
            stepSize: Volume.PulseAudio.NormalVolume / 100
            value: audio.sink?.volume ?? 0
            Accessible.name: i18n("Volume")
            onMoved: { if (audio.available) { audio.sink.volume = Math.round(value); audio.sink.muted = value === 0; } }
            onPressedChanged: { if (!pressed) value = Qt.binding(() => audio.sink?.volume ?? 0); }
        }
    }
}
