/* SPDX-License-Identifier: GPL-3.0-or-later
 * Native MPRIS properties are delivered over D-Bus. There are deliberately no
 * timers, executable data engines, looping visualisers or progress polling.
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.private.mpris as Mpris
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    readonly property var player: mediaModel.currentPlayer
    readonly property int playbackStatus: player?.playbackStatus ?? Mpris.PlaybackStatus.Stopped
    readonly property bool hasMedia: !!player && playbackStatus !== Mpris.PlaybackStatus.Stopped
    readonly property bool playing: playbackStatus === Mpris.PlaybackStatus.Playing
    readonly property string trackTitle: player?.track || player?.identity || i18n("Nessun contenuto")
    readonly property string artistName: player?.artist ?? ""
    readonly property string albumName: player?.album ?? ""
    readonly property string artwork: player?.artUrl ?? ""
    readonly property bool canToggle: !!player && (playing ? player.canPause : player.canPlay)

    Plasmoid.icon: playing ? "media-playback-playing" : "media-playback-paused"
    Plasmoid.status: hasMedia ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.HiddenStatus
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    toolTipMainText: hasMedia ? trackTitle : i18n("Aether Island")
    toolTipSubText: artistName
    toolTipTextFormat: Text.PlainText
    switchWidth: Kirigami.Units.gridUnit * 18
    switchHeight: Kirigami.Units.gridUnit * 10
    preferredRepresentation: compactRepresentation

    function togglePlayback() {
        if (!canToggle) return;
        if (playing) player.Pause();
        else player.Play();
    }

    function alphaColor(value, opacity) {
        return Qt.rgba(value.r, value.g, value.b, opacity);
    }

    Mpris.Mpris2Model { id: mediaModel }

    compactRepresentation: Item {
        id: compact
        implicitWidth: root.hasMedia ? Kirigami.Units.gridUnit * 13 : 0
        implicitHeight: Kirigami.Units.gridUnit * 2
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        visible: root.hasMedia

        Rectangle {
            anchors.fill: parent
            anchors.topMargin: 3
            anchors.bottomMargin: 3
            radius: height / 2
            color: root.alphaColor(Kirigami.Theme.textColor, 0.065)
            border.width: 1
            border.color: root.alphaColor(Kirigami.Theme.textColor, 0.09)
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 4
            spacing: 7

            Item {
                Layout.preferredWidth: 24
                Layout.preferredHeight: 24
                Kirigami.Icon {
                    anchors.fill: parent
                    source: "audio-x-generic"
                    visible: art.status !== Image.Ready
                }
                Image {
                    id: art
                    anchors.fill: parent
                    source: root.artwork
                    fillMode: Image.PreserveAspectCrop
                    sourceSize: Qt.size(48, 48)
                    asynchronous: true
                    cache: true
                    visible: status === Image.Ready
                }
            }

            PlasmaComponents.ToolButton {
                property bool wasExpanded: false
                Layout.fillWidth: true
                Layout.maximumWidth: Kirigami.Units.gridUnit * 8
                flat: true
                Accessible.name: i18n("Apri i controlli multimediali: %1", root.trackTitle)
                onPressed: wasExpanded = root.expanded
                onClicked: root.expanded = !wasExpanded
                contentItem: ColumnLayout {
                    spacing: 0
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.trackTitle
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        maximumLineCount: 1
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.artistName || (root.playing ? i18n("In riproduzione") : i18n("In pausa"))
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        font.pixelSize: 9
                        opacity: 0.72
                        maximumLineCount: 1
                    }
                }
            }

            PlasmaComponents.ToolButton {
                Layout.preferredWidth: 28
                Layout.preferredHeight: 28
                icon.name: root.playing ? "media-playback-pause" : "media-playback-start"
                icon.width: 16
                icon.height: 16
                enabled: root.canToggle
                Accessible.name: root.playing ? i18n("Pausa") : i18n("Riproduci")
                onClicked: root.togglePlayback()
            }
        }
    }

    fullRepresentation: Item {
        implicitWidth: Kirigami.Units.gridUnit * 24
        implicitHeight: Kirigami.Units.gridUnit * 20
        Layout.minimumWidth: Kirigami.Units.gridUnit * 20
        Layout.minimumHeight: Kirigami.Units.gridUnit * 17

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing * 2
            spacing: Kirigami.Units.smallSpacing

            RowLayout {
                Layout.fillWidth: true
                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    text: i18n("AETHER ISLAND")
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                    font.letterSpacing: 1.8
                    opacity: 0.65
                }
                PlasmaComponents.Label {
                    text: root.playing ? i18n("In riproduzione") : i18n("In pausa")
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                    color: Kirigami.Theme.highlightColor
                }
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.largeSpacing * 2
                Rectangle {
                    Layout.preferredWidth: 100
                    Layout.preferredHeight: 100
                    radius: 20
                    color: root.alphaColor(Kirigami.Theme.textColor, 0.06)
                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: 48
                        height: 48
                        source: "audio-x-generic"
                        visible: largeArt.status !== Image.Ready
                    }
                    Image {
                        id: largeArt
                        anchors.fill: parent
                        anchors.margins: 5
                        source: root.artwork
                        sourceSize: Qt.size(192, 192)
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        cache: true
                        visible: status === Image.Ready
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.trackTitle
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        maximumLineCount: 3
                        elide: Text.ElideRight
                        font.pixelSize: 17
                        font.weight: Font.DemiBold
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.artistName
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        opacity: 0.75
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.albumName
                        visible: text.length > 0
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        font.pointSize: Kirigami.Theme.smallFont.pointSize
                        opacity: 0.6
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.player?.identity ?? ""
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        font.pixelSize: 10
                        opacity: 0.6
                    }
                }
            }
            Item { Layout.fillHeight: true }
            // Index 0 is the native automatic player multiplexer. The model
            // follows an explicitly selected player until that player exits.
            PlasmaComponents.ComboBox {
                id: playerSelector
                Layout.fillWidth: true
                model: mediaModel
                textRole: "identity"
                currentIndex: mediaModel.currentIndex
                visible: count > 2
                Accessible.name: i18n("Scegli il lettore multimediale")
                onActivated: index => { mediaModel.currentIndex = index; }
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 20
                PlasmaComponents.ToolButton {
                    icon.name: "media-skip-backward"
                    enabled: root.player?.canGoPrevious ?? false
                    Accessible.name: i18n("Traccia precedente")
                    onClicked: root.player.Previous()
                }
                PlasmaComponents.ToolButton {
                    implicitWidth: 52
                    implicitHeight: 52
                    icon.name: root.playing ? "media-playback-pause" : "media-playback-start"
                    icon.width: 28
                    icon.height: 28
                    enabled: root.canToggle
                    Accessible.name: root.playing ? i18n("Pausa") : i18n("Riproduci")
                    onClicked: root.togglePlayback()
                }
                PlasmaComponents.ToolButton {
                    icon.name: "media-skip-forward"
                    enabled: root.player?.canGoNext ?? false
                    Accessible.name: i18n("Traccia successiva")
                    onClicked: root.player.Next()
                }
            }
            PlasmaComponents.Button {
                Layout.alignment: Qt.AlignHCenter
                text: i18n("Apri il lettore")
                icon.name: "go-up"
                flat: true
                visible: root.player?.canRaise ?? false
                onClicked: {
                    root.player.Raise();
                    root.expanded = false;
                }
            }
        }
    }
}
