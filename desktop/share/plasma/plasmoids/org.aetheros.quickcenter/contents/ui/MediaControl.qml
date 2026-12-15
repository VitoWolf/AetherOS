/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.private.mpris as Mpris
import org.kde.kirigami as Kirigami
GlassSurface {
    id: media
    implicitHeight: 104
    readonly property var player: players.currentPlayer
    readonly property bool playing: player?.playbackStatus === Mpris.PlaybackStatus.Playing
    Mpris.Mpris2Model { id: players }
    RowLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 12
        Rectangle {
            Layout.preferredWidth: 58
            Layout.preferredHeight: 58
            radius: 14
            color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
            Kirigami.Icon { anchors.centerIn: parent; width: 30; height: 30; source: "audio-x-generic"; visible: cover.status !== Image.Ready }
            Image { id: cover; anchors.fill: parent; anchors.margins: 4; source: media.player?.artUrl ?? ""; sourceSize: Qt.size(96,96); asynchronous: true; fillMode: Image.PreserveAspectFit; visible: status === Image.Ready }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 3
            PlasmaComponents.Label { Layout.fillWidth: true; text: media.player?.track || i18n("Nessuna riproduzione"); textFormat: Text.PlainText; font.pixelSize: 12; font.weight: Font.DemiBold; elide: Text.ElideRight }
            PlasmaComponents.Label { Layout.fillWidth: true; text: media.player?.artist || media.player?.identity || i18n("Musica, video e podcast"); textFormat: Text.PlainText; font.pixelSize: 10; opacity: 0.6; elide: Text.ElideRight }
            RowLayout {
                spacing: 2
                SymbolButton { icon.name: "media-skip-backward"; flat: true; implicitHeight: 27; implicitWidth: 28; enabled: media.player?.canGoPrevious ?? false; Accessible.name: i18n("Precedente"); onClicked: media.player.Previous() }
                SymbolButton { icon.name: media.playing ? "media-playback-pause" : "media-playback-start"; flat: true; implicitHeight: 27; implicitWidth: 32; enabled: media.playing ? (media.player?.canPause ?? false) : (media.player?.canPlay ?? false); Accessible.name: media.playing ? i18n("Pausa") : i18n("Riproduci"); onClicked: { if (media.playing) media.player.Pause(); else media.player.Play(); } }
                SymbolButton { icon.name: "media-skip-forward"; flat: true; implicitHeight: 27; implicitWidth: 28; enabled: media.player?.canGoNext ?? false; Accessible.name: i18n("Successivo"); onClicked: media.player.Next() }
            }
        }
    }
}
