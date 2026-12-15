/* SPDX-License-Identifier: GPL-3.0-or-later
 * The catalogue is created only while the launcher is open. KService performs
 * native application discovery and execution; no web view, scan loop or shell.
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    Plasmoid.icon: "aether-launchpad"
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: compactRepresentation
    toolTipMainText: i18n("Applicazioni")
    toolTipSubText: i18n("Apri Aether Launchpad")
    toolTipTextFormat: Text.PlainText
    switchWidth: Kirigami.Units.gridUnit * 36
    switchHeight: Kirigami.Units.gridUnit * 34

    compactRepresentation: PlasmaComponents.ToolButton {
        property bool wasExpanded: false
        readonly property bool inDock: Plasmoid.location === PlasmaCore.Types.BottomEdge
        implicitWidth: inDock ? 54 : 32
        implicitHeight: inDock ? 54 : 32
        Layout.minimumWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        flat: true
        icon.name: inDock ? "aether-launchpad" : "aether"
        icon.width: inDock ? 46 : 24
        icon.height: inDock ? 46 : 24
        checkable: true
        checked: root.expanded
        Accessible.name: root.toolTipMainText
        onPressed: wasExpanded = root.expanded
        onClicked: root.expanded = !wasExpanded
    }

    fullRepresentation: Item {
        implicitWidth: 720
        implicitHeight: 620
        Layout.minimumWidth: 560
        Layout.minimumHeight: 500
        Loader {
            id: catalogue
            anchors.fill: parent
            active: root.expanded
            source: "Launchpad.qml"
            onLoaded: {
                if (Plasmoid.configuration.favorites.length > 0)
                    item.favoriteApplications = Plasmoid.configuration.favorites;
                item.focusSearch();
            }
        }
        Connections {
            target: catalogue.item
            function onDismiss() { root.expanded = false; }
        }
    }
}
