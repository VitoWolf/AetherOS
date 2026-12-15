/* SPDX-License-Identifier: GPL-3.0-or-later
 * Every control is backed by the native desktop API. Loaded only while open;
 * no periodic scan, web engine, decorative timer or simulated device state.
 */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.private.kicker as Kicker
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCMUtils
import org.kde.config as KConfig

FocusScope {
    id: center
    signal dismiss()
    property bool stageEnabled: false
    property string desktopLayout: "mac"
    Keys.onEscapePressed: dismiss()
    function tint(color, opacity) { return Qt.rgba(color.r, color.g, color.b, opacity); }

    Kicker.FavoritesModel {
        id: applications
        favorites: ["org.aetheros.Control.desktop", "org.aetheros.Power.desktop",
                    "org.aetheros.Appearance.desktop", "org.aetheros.Update.desktop",
                    "org.aetheros.Recovery.desktop", "org.aetheros.Gaming.desktop"]
    }

    Kicker.FavoritesModel { id: stageAction; favorites: ["org.aetheros.Stage.desktop"] }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 14
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                PlasmaComponents.Label {
                    text: i18n("Centro di controllo")
                    font.pixelSize: 21
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.5
                }
                PlasmaComponents.Label { text: i18n("Il tuo spazio, a portata di mano."); font.pixelSize: 11; opacity: 0.6 }
            }
            Item { Layout.fillWidth: true }
            SymbolButton {
                icon.name: "window-close"
                icon.color: Kirigami.Theme.textColor
                flat: true
                Accessible.name: i18n("Chiudi il centro di controllo")
                onClicked: center.dismiss()
            }
        }

        QQC2.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentItem: Flickable {
                id: scroller
                contentWidth: width
                contentHeight: controls.implicitHeight
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                ColumnLayout {
                    id: controls
                    width: scroller.width
                    spacing: 10
                    Loader {
                        id: connectivity
                        Layout.fillWidth: true
                        Layout.preferredHeight: status === Loader.Ready ? item.implicitHeight : 0
                        source: "Connectivity.qml"
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        PlasmaComponents.AbstractButton {
                            id: stageTile
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            implicitHeight: 88
                            hoverEnabled: true
                            Accessible.name: center.stageEnabled ? i18n("Disattiva Aether Stage") : i18n("Attiva Aether Stage")
                            onClicked: { if (stageAction.trigger(0, "", null)) center.dismiss(); }
                            background: GlassSurface { highlighted: center.stageEnabled || stageTile.hovered; border.width: stageTile.activeFocus ? 2 : 1 }
                            contentItem: ColumnLayout {
                                spacing: 5
                                Kirigami.Icon { Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 25; Layout.preferredHeight: 25; source: "view-grid"; color: center.stageEnabled ? Kirigami.Theme.highlightColor : Kirigami.Theme.textColor }
                                PlasmaComponents.Label { Layout.alignment: Qt.AlignHCenter; text: "Aether Stage"; font.pixelSize: 11; font.weight: Font.DemiBold }
                                PlasmaComponents.Label { Layout.alignment: Qt.AlignHCenter; text: center.stageEnabled ? i18n("Attivo") : i18n("Gruppi di finestre"); font.pixelSize: 10; opacity: 0.6 }
                            }
                        }
                        PlasmaComponents.AbstractButton {
                            id: displayTile
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            implicitHeight: 88
                            hoverEnabled: true
                            Accessible.name: i18n("Apri le impostazioni dello schermo")
                            onClicked: { KCMUtils.KCMLauncher.openSystemSettings("kcm_kscreen"); center.dismiss(); }
                            background: GlassSurface { highlighted: displayTile.hovered; border.width: displayTile.activeFocus ? 2 : 1 }
                            contentItem: ColumnLayout {
                                spacing: 5
                                Kirigami.Icon { Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 25; Layout.preferredHeight: 25; source: "video-display" }
                                PlasmaComponents.Label { Layout.alignment: Qt.AlignHCenter; text: i18n("Schermi"); font.pixelSize: 11; font.weight: Font.DemiBold }
                                PlasmaComponents.Label { Layout.alignment: Qt.AlignHCenter; text: i18n("Risoluzione e disposizione"); font.pixelSize: 10; opacity: 0.6 }
                            }
                        }
                    }
                    Loader {
                        id: brightness
                        Layout.fillWidth: true
                        Layout.preferredHeight: status === Loader.Ready ? item.implicitHeight : 0
                        source: "BrightnessControl.qml"
                    }
                    Loader {
                        id: audio
                        Layout.fillWidth: true
                        Layout.preferredHeight: status === Loader.Ready ? item.implicitHeight : 0
                        source: "AudioControl.qml"
                    }
                    Loader {
                        Layout.fillWidth: true
                        Layout.preferredHeight: status === Loader.Ready ? item.implicitHeight : 0
                        source: "MediaControl.qml"
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        visible: [connectivity.status, brightness.status, audio.status].includes(Loader.Error)
                        text: i18n("Un controllo non è disponibile. Apri le impostazioni complete qui sotto.")
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        Layout.topMargin: 2
                        columns: 3
                        columnSpacing: 8
                        rowSpacing: 8
                        Repeater {
                            model: applications
                            delegate: PlasmaComponents.AbstractButton {
                                id: applicationTile
                                required property int index
                                required property var model
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                implicitHeight: 74
                                hoverEnabled: true
                                Accessible.name: model.display
                                Accessible.description: model.description
                                onClicked: { if (applications.trigger(index, "", null)) center.dismiss(); }
                                background: GlassSurface {
                                    highlighted: applicationTile.hovered || applicationTile.down
                                    border.width: applicationTile.activeFocus ? 2 : 1
                                    border.color: applicationTile.activeFocus ? Kirigami.Theme.highlightColor : center.tint(Kirigami.Theme.textColor, 0.08)
                                }
                                contentItem: ColumnLayout {
                                    spacing: 5
                                    Kirigami.Icon {
                                        Layout.alignment: Qt.AlignHCenter
                                        Layout.preferredWidth: 28
                                        Layout.preferredHeight: 28
                                        source: applicationTile.model.decoration
                                        Accessible.ignored: true
                                    }
                                    PlasmaComponents.Label {
                                        Layout.fillWidth: true
                                        text: applicationTile.model.display.replace(/^Aether\s+|\s+Aether$/gi, "").replace("Centro di controllo", "Impostazioni")
                                        textFormat: Text.PlainText
                                        horizontalAlignment: Text.AlignHCenter
                                        font.pixelSize: 10
                                        wrapMode: Text.Wrap
                                        maximumLineCount: 2
                                        elide: Text.ElideRight
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: [
                    {title: i18n("Rete"), icon: "network-wireless", kcm: "kcm_networkmanagement"},
                    {title: i18n("Bluetooth"), icon: "preferences-system-bluetooth", kcm: "kcm_bluetooth"},
                    {title: i18n("Schermo"), icon: "video-display", kcm: "kcm_kscreen"},
                    {title: i18n("Audio"), icon: "audio-volume-high", kcm: "kcm_pulseaudio"}
                ]
                delegate: SymbolButton {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    text: modelData.title
                    flat: true
                    font.pixelSize: 10
                    enabled: KConfig.KAuthorized.authorizeControlModule(modelData.kcm)
                    Accessible.name: i18n("Apri le impostazioni: %1", modelData.title)
                    onClicked: { KCMUtils.KCMLauncher.openSystemSettings(modelData.kcm); center.dismiss(); }
                }
            }
        }
    }
}
