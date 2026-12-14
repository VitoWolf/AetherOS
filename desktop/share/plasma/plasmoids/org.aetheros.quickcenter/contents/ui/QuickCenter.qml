/* SPDX-License-Identifier: GPL-3.0-or-later
 * Kicker resolves installed desktop files and launches them through KDE's
 * application service. Missing applications are omitted by the native model.
 * These tiles are shortcuts, never simulated Wi-Fi/power toggle states.
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.private.kicker as Kicker
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCMUtils
import org.kde.config as KConfig

FocusScope {
    id: center
    signal dismiss()
    Keys.onEscapePressed: dismiss()

    function tint(color, opacity) {
        return Qt.rgba(color.r, color.g, color.b, opacity);
    }

    Kicker.FavoritesModel {
        id: applications
        favorites: ["org.aetheros.Control.desktop", "org.aetheros.Power.desktop",
                    "org.aetheros.Appearance.desktop", "org.aetheros.Update.desktop",
                    "org.aetheros.Recovery.desktop", "org.aetheros.Gaming.desktop"]
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing * 2
        spacing: Kirigami.Units.largeSpacing

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing
            Kirigami.Icon {
                source: "aether"
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                Accessible.ignored: true
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                PlasmaComponents.Label {
                    text: i18n("Centro rapido")
                    font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.35
                    font.weight: Font.DemiBold
                }
                PlasmaComponents.Label {
                    text: i18n("Il tuo spazio Aether")
                    opacity: 0.65
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                }
            }
            PlasmaComponents.ToolButton {
                icon.name: "window-close"
                icon.color: Kirigami.Theme.textColor
                flat: true
                Accessible.name: i18n("Chiudi il centro rapido")
                onClicked: center.dismiss()
            }
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: 2
            columnSpacing: Kirigami.Units.smallSpacing * 2
            rowSpacing: columnSpacing
            Repeater {
                model: applications
                delegate: PlasmaComponents.Button {
                    id: applicationTile
                    required property int index
                    required property var model
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: Kirigami.Units.gridUnit * 3.5
                    Layout.preferredWidth: 1
                    leftPadding: Kirigami.Units.largeSpacing
                    rightPadding: Kirigami.Units.largeSpacing
                    hoverEnabled: true
                    Accessible.name: model.display
                    Accessible.description: model.description
                    onClicked: {
                        if (applications.trigger(index, "", null)) center.dismiss();
                    }
                    background: Rectangle {
                        radius: 16
                        color: center.tint(Kirigami.Theme.highlightColor, applicationTile.down ? 0.23
                                           : applicationTile.hovered ? 0.15 : 0.07)
                        border.width: 1
                        border.color: center.tint(applicationTile.activeFocus ? Kirigami.Theme.highlightColor
                                                  : Kirigami.Theme.textColor,
                                                  applicationTile.activeFocus ? 0.9 : 0.08)
                    }
                    contentItem: RowLayout {
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            Layout.preferredWidth: 32
                            Layout.preferredHeight: 32
                            source: applicationTile.model.decoration
                            Accessible.ignored: true
                        }
                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: applicationTile.model.display.replace(/^Aether\s+|\s+Aether$/gi, "")
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            font.weight: Font.DemiBold
                        }
                    }
                }
            }
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            visible: applications.count === 0
            text: i18n("Le applicazioni Aether non sono disponibili. Puoi usare le impostazioni qui sotto.")
            wrapMode: Text.Wrap
        }

        PlasmaComponents.Label {
            text: i18n("IMPOSTAZIONI")
            font.pointSize: Kirigami.Theme.smallFont.pointSize
            font.letterSpacing: 1.4
            opacity: 0.65
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: Kirigami.Units.smallSpacing * 2
            rowSpacing: columnSpacing
            Repeater {
                model: [
                    {title: i18n("Rete"), icon: "network-wireless", kcm: "kcm_networkmanagement"},
                    {title: i18n("Bluetooth"), icon: "preferences-system-bluetooth", kcm: "kcm_bluetooth"},
                    {title: i18n("Schermo"), icon: "video-display", kcm: "kcm_kscreen"},
                    {title: i18n("Audio"), icon: "audio-volume-high", kcm: "kcm_pulseaudio"}
                ]
                delegate: PlasmaComponents.Button {
                    id: settingTile
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.minimumHeight: Kirigami.Units.gridUnit * 2.5
                    text: modelData.title
                    icon.name: modelData.icon
                    icon.color: Kirigami.Theme.textColor
                    leftPadding: Kirigami.Units.largeSpacing
                    rightPadding: Kirigami.Units.largeSpacing
                    enabled: KConfig.KAuthorized.authorizeControlModule(modelData.kcm)
                    Accessible.description: i18n("Apri le impostazioni: %1", modelData.title)
                    onClicked: {
                        KCMUtils.KCMLauncher.openSystemSettings(modelData.kcm);
                        center.dismiss();
                    }
                    background: Rectangle {
                        radius: 12
                        color: center.tint(Kirigami.Theme.textColor, settingTile.hovered ? 0.10 : 0.045)
                        border.width: settingTile.activeFocus ? 1 : 0
                        border.color: Kirigami.Theme.highlightColor
                    }
                }
            }
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            text: i18n("Wi-Fi, volume e luminosità sono nel Centro di controllo.")
            wrapMode: Text.Wrap
            font.pointSize: Kirigami.Theme.smallFont.pointSize
            opacity: 0.6
        }
    }
}
