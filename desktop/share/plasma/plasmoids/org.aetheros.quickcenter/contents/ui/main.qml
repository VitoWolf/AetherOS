/* SPDX-License-Identifier: GPL-3.0-or-later
 * The application model and settings launcher exist only while this popup is
 * open. No background process, timer, web view or shader drives this surface.
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    Plasmoid.icon: "aether-control"
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: compactRepresentation
    toolTipMainText: i18n("Centro rapido Aether")
    toolTipSubText: i18n("Controlli, energia, aspetto e strumenti di sistema")
    toolTipTextFormat: Text.PlainText
    switchWidth: Kirigami.Units.gridUnit * 26
    switchHeight: Kirigami.Units.gridUnit * 26

    compactRepresentation: PlasmaComponents.ToolButton {
        property bool wasExpanded: false
        implicitWidth: 34
        implicitHeight: 30
        Layout.minimumWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        flat: true
        checkable: true
        checked: root.expanded
        icon.name: "adjustlevels"
        icon.color: Kirigami.Theme.textColor
        icon.width: Kirigami.Units.iconSizes.smallMedium
        icon.height: Kirigami.Units.iconSizes.smallMedium
        Accessible.name: root.toolTipMainText
        onPressed: wasExpanded = root.expanded
        onClicked: root.expanded = !wasExpanded
    }

    fullRepresentation: Item {
        implicitWidth: 410
        implicitHeight: 720
        Layout.minimumWidth: 380
        Layout.minimumHeight: 500
        Loader {
            id: popupLoader
            anchors.fill: parent
            active: root.expanded
            source: "QuickCenter.qml"
            onLoaded: {
                item.stageEnabled = Qt.binding(() => Plasmoid.configuration.stageEnabled);
                item.desktopLayout = Qt.binding(() => Plasmoid.configuration.layout);
                item.forceActiveFocus(Qt.PopupFocusReason);
            }
        }
        Connections {
            target: popupLoader.item
            function onDismiss() { root.expanded = false; }
        }
    }
}
