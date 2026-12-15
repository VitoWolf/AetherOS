/* SPDX-License-Identifier: GPL-3.0-or-later
 * The application model and settings launcher exist only while this popup is
 * open. No background process, timer, web view or shader drives this surface.
 */
import QtQuick
import QtQuick.Window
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
        icon.name: "aether-control-center-symbolic"
        icon.color: Kirigami.Theme.textColor
        icon.width: Kirigami.Units.iconSizes.smallMedium
        icon.height: Kirigami.Units.iconSizes.smallMedium
        Accessible.name: root.toolTipMainText
        onPressed: wasExpanded = root.expanded
        onClicked: root.expanded = !wasExpanded
    }

    onExpandedChanged: expanded => { if (expanded) Qt.callLater(function() { if (root.fullRepresentationItem) root.fullRepresentationItem.placePopup(); }); }
    fullRepresentation: Item {
        id: popupContent
        implicitWidth: 410
        implicitHeight: Math.min(720, Plasmoid.containment.screenGeometry.height - 100)
        Layout.minimumWidth: 360
        Layout.minimumHeight: Math.min(500, Plasmoid.containment.screenGeometry.height - 100)
        function placePopup() {
            const popup = popupContent.Window.window;
            const anchor = root.compactRepresentationItem;
            if (!popup || !anchor || !root.expanded) return;
            const screen = Plasmoid.containment.screenGeometry;
            const position = anchor.mapToGlobal(0, 0);
            popup.x = Math.max(screen.x + 12, screen.x + screen.width - popup.width - 12);
            const requestedY = Plasmoid.location === PlasmaCore.Types.BottomEdge ? position.y - popup.height - 12 : position.y + anchor.height + 12;
            popup.y = Math.max(screen.y + 12, Math.min(requestedY, screen.y + screen.height - popup.height - 12));
        }
        Connections {
            target: popupContent.Window.window
            function onWidthChanged() { Qt.callLater(popupContent.placePopup); }
            function onHeightChanged() { Qt.callLater(popupContent.placePopup); }
        }
        Loader {
            id: popupLoader
            anchors.fill: parent
            active: root.expanded
            source: "QuickCenter.qml"
            onLoaded: {
                item.stageEnabled = Qt.binding(() => Plasmoid.configuration.stageEnabled);
                item.desktopLayout = Qt.binding(() => Plasmoid.configuration.layout);
                item.forceActiveFocus(Qt.PopupFocusReason);
                Qt.callLater(popupContent.placePopup);
            }
        }
        Connections {
            target: popupLoader.item
            function onDismiss() { root.expanded = false; }
        }
    }
}
