/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.private.brightnesscontrolplugin as Brightness
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCMUtils

ColumnLayout {
    id: screenControls
    spacing: 8
    Brightness.ScreenBrightnessControl { id: controller; isSilent: true }
    Repeater {
        model: controller.displays
        delegate: GlassSurface {
            id: display
            required property string displayName
            required property string label
            required property int brightness
            required property int maxBrightness
            Layout.fillWidth: true
            implicitHeight: 112
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 4
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Icon { source: "aether-brightness-symbolic"; isMask: true; color: Kirigami.Theme.textColor; width: 20; height: 20 }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: i18n("Luminosità")
                        textFormat: Text.PlainText
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    PlasmaComponents.Label {
                        text: display.maxBrightness > 0 ? Math.round(100 * display.brightness / display.maxBrightness) + "%" : "—"
                        font.pixelSize: 11
                    }
                }
                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    text: display.label
                    textFormat: Text.PlainText
                    font.pixelSize: 10
                    opacity: 0.6
                    elide: Text.ElideRight
                    visible: text.length > 0
                }
                VdsSlider {
                    id: brightnessSlider
                    Layout.fillWidth: true
                    enabled: display.maxBrightness > 0
                    from: 0
                    to: Math.max(1, display.maxBrightness)
                    stepSize: Math.max(1, display.maxBrightness / 100)
                    value: display.brightness
                    Accessible.name: i18n("Luminosità di %1", display.label)
                    onMoved: controller.setBrightness(display.displayName, Math.round(value))
                    onPressedChanged: { if (!pressed) value = Qt.binding(() => display.brightness); }
                }
            }
        }
    }
    GlassSurface {
        Layout.fillWidth: true
        implicitHeight: 62
        visible: !controller.isBrightnessAvailable
        RowLayout {
            anchors.fill: parent
            anchors.margins: 14
            Kirigami.Icon { source: "aether-brightness-symbolic"; isMask: true; color: Kirigami.Theme.textColor; width: 20; height: 20; opacity: 0.5 }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                PlasmaComponents.Label { text: i18n("Luminosità"); font.pixelSize: 12; font.weight: Font.DemiBold }
                PlasmaComponents.Label { text: i18n("Controllo hardware non disponibile"); font.pixelSize: 10; opacity: 0.6 }
            }
            SymbolButton {
                icon.name: "go-next"
                icon.color: Kirigami.Theme.textColor
                flat: true
                Accessible.name: i18n("Impostazioni schermo")
                onClicked: KCMUtils.KCMLauncher.openSystemSettings("kcm_kscreen")
            }
        }
    }
}
