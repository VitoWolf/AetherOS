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
        anchors.margins: 22
        spacing: 14
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                PlasmaComponents.Label {
                    text: i18n("Centro di controllo")
                    font.pixelSize: 25
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.5
                }
                PlasmaComponents.Label { text: i18n("Connessioni, finestre e dispositivi"); font.pixelSize: 12; opacity: 0.65 }
            }
            Item { Layout.fillWidth: true }
            SymbolButton {
                icon.name: "configure"
                icon.color: Kirigami.Theme.textColor
                flat: true
                Accessible.name: i18n("Apri Impostazioni Aether")
                onClicked: { if (applications.trigger(0, "", null)) center.dismiss(); }
            }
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
                            implicitHeight: 112
                            hoverEnabled: true
                            Accessible.name: center.stageEnabled ? i18n("Disattiva Aether Stage") : i18n("Attiva Aether Stage")
                            onClicked: { if (stageAction.trigger(0, "", null)) center.dismiss(); }
                            background: GlassSurface { highlighted: center.stageEnabled || stageTile.hovered; border.width: stageTile.activeFocus ? 2 : 1 }
                            contentItem: ColumnLayout {
                                spacing: 9
                                Kirigami.Icon { Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 31; Layout.preferredHeight: 31; source: "aether-stage-symbolic"; isMask: true; roundToIconSize: false; color: center.stageEnabled ? Kirigami.Theme.highlightColor : Kirigami.Theme.textColor }
                                PlasmaComponents.Label { Layout.alignment: Qt.AlignHCenter; text: "Aether Stage"; font.pixelSize: 11; font.weight: Font.DemiBold }
                                PlasmaComponents.Label { Layout.alignment: Qt.AlignHCenter; text: center.stageEnabled ? i18n("Attivo") : i18n("Gruppi di finestre"); font.pixelSize: 10; opacity: 0.6 }
                            }
                        }
                        PlasmaComponents.AbstractButton {
                            id: displayTile
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            implicitHeight: 112
                            hoverEnabled: true
                            Accessible.name: i18n("Apri le impostazioni dello schermo")
                            onClicked: { KCMUtils.KCMLauncher.openSystemSettings("kcm_kscreen"); center.dismiss(); }
                            background: GlassSurface { highlighted: displayTile.hovered; border.width: displayTile.activeFocus ? 2 : 1 }
                            contentItem: ColumnLayout {
                                spacing: 9
                                Kirigami.Icon { Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 31; Layout.preferredHeight: 31; source: "aether-display-symbolic"; isMask: true; roundToIconSize: false }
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
                    icon.name: modelData.icon
                    icon.color: Kirigami.Theme.textColor
                    icon.width: 14
                    icon.height: 14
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
