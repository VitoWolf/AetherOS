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

    compactRepresentation: PlasmaComponents.AbstractButton {
        id: launcherButton
        property bool wasExpanded: false
        readonly property bool inDock: Plasmoid.location === PlasmaCore.Types.BottomEdge && Plasmoid.configuration.layout !== "windows"
        readonly property int duration: Math.max(0, Math.min(250, Plasmoid.configuration.interactionDuration))
        readonly property bool enlarged: inDock && Plasmoid.configuration.magnification && duration > 0 && (hovered || activeFocus)
        implicitWidth: inDock ? 62 : 34
        implicitHeight: inDock ? 66 : 30
        Layout.minimumWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        hoverEnabled: true
        checkable: true
        checked: root.expanded
        Accessible.name: root.toolTipMainText
        onPressed: wasExpanded = root.expanded
        onClicked: root.expanded = !wasExpanded
        background: Rectangle {
            color: "transparent"
            radius: 10
            border.width: launcherButton.activeFocus ? 2 : 0
            border.color: Kirigami.Theme.highlightColor
        }
        contentItem: Item {
            Kirigami.Icon {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: launcherButton.inDock ? parent.bottom : undefined
                anchors.verticalCenter: launcherButton.inDock ? undefined : parent.verticalCenter
                anchors.bottomMargin: 9 + (launcherButton.enlarged ? 4 : 0)
                width: launcherButton.inDock ? (launcherButton.enlarged ? 61 : 46) : 20
                height: width
                source: launcherButton.inDock ? "aether-launchpad" : "aether"
                smooth: true
                                roundToIconSize: false
                Behavior on width { NumberAnimation { duration: launcherButton.duration; easing.type: Easing.OutCubic } }
                Behavior on anchors.bottomMargin { NumberAnimation { duration: launcherButton.duration; easing.type: Easing.OutCubic } }
            }
        }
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
