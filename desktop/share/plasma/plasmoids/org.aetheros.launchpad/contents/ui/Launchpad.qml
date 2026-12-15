/* SPDX-License-Identifier: GPL-3.0-or-later */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.private.kicker as Kicker
import org.kde.kitemmodels as KItemModels
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.sessions as Sessions

FocusScope {
    id: launchpad
    signal dismiss()
    property int section: 0
    property var favoriteApplications: ["org.aetheros.Files.desktop", "firefox-esr.desktop",
                                        "org.aetheros.Control.desktop", "org.aetheros.Terminal.desktop",
                                        "org.kde.gwenview.desktop", "org.kde.kate.desktop",
                                        "org.kde.discover.desktop", "org.aetheros.Welcome.desktop"]
    property var installedApps: null
    readonly property color foreground: Kirigami.Theme.textColor
    readonly property color surface: Kirigami.Theme.backgroundColor
    readonly property bool dark: surface.r + surface.g + surface.b < 1.5

    function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha); }
    function focusSearch() { search.forceActiveFocus(Qt.PopupFocusReason); }
    function loadCatalogue() { installedApps = catalogue.modelForRow(0); }
    function launch(row) {
        if (row < 0 || !filtered.sourceModel) return;
        const source = filtered.mapToSource(filtered.index(row, 0));
        if (filtered.sourceModel.trigger(source.row, "", null)) dismiss();
    }
    Keys.onEscapePressed: {
        if (search.text.length > 0) search.clear();
        else dismiss();
    }

    Kicker.RootModel {
        id: catalogue
        flat: true
        sorted: true
        showSeparators: false
        showTopLevelItems: false
        showAllApps: true
        showAllAppsCategorized: false
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        showFavoritesPlaceholder: false
        onRefreshed: launchpad.loadCatalogue()
        Component.onCompleted: launchpad.loadCatalogue()
    }
    Kicker.FavoritesModel {
        id: essentials
        favorites: launchpad.favoriteApplications
    }
    Kicker.FavoritesModel {
        id: aetherApps
        favorites: ["org.aetheros.Files.desktop", "org.aetheros.Control.desktop",
                    "org.aetheros.Power.desktop", "org.aetheros.Update.desktop",
                    "org.aetheros.Recovery.desktop", "org.aetheros.Appearance.desktop",
                    "org.aetheros.Gaming.desktop", "org.aetheros.Welcome.desktop"]
    }
    KItemModels.KSortFilterProxyModel {
        id: filtered
        sourceModel: launchpad.section === 1 ? aetherApps : launchpad.section === 2 ? essentials : launchpad.installedApps
        filterRoleName: "display"
        filterString: search.text.trim()
        filterCaseSensitivity: Qt.CaseInsensitive
        onCountChanged: apps.currentIndex = count > 0 ? 0 : -1
    }
    Sessions.SessionManagement { id: session }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 18
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 3
                PlasmaComponents.Label {
                    text: i18n("Applicazioni")
                    font.pixelSize: 28
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.5
                }
                PlasmaComponents.Label {
                    text: i18n("Tutto il tuo mondo. A portata di mano.")
                    font.pixelSize: 12
                    color: Kirigami.Theme.disabledTextColor
                }
            }
            Item { Layout.fillWidth: true }
            SymbolButton {
                icon.name: "window-close"
                icon.color: Kirigami.Theme.textColor
                flat: true
                Accessible.name: i18n("Chiudi Launchpad")
                onClicked: launchpad.dismiss()
            }
        }

        PlasmaComponents.TextField {
            id: search
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            placeholderText: i18n("Cerca un’applicazione…")
            font.pixelSize: 14
            leftPadding: 43
            rightPadding: 42
            Accessible.name: i18n("Cerca applicazioni installate")
            selectByMouse: true
            background: Rectangle {
                radius: 14
                color: launchpad.tint(launchpad.foreground, launchpad.dark ? 0.06 : 0.045)
                border.width: 1
                border.color: launchpad.tint(search.activeFocus ? Kirigami.Theme.highlightColor : launchpad.foreground,
                                              search.activeFocus ? 0.8 : 0.09)
            }
            Kirigami.Icon {
                anchors.left: parent.left
                anchors.leftMargin: 15
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                source: "search"
                isMask: true
                color: launchpad.tint(launchpad.foreground, 0.55)
            }
            SymbolButton {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                width: 36
                height: 36
                visible: search.text.length > 0
                icon.name: "edit-clear"
                icon.color: Kirigami.Theme.textColor
                flat: true
                Accessible.name: i18n("Cancella la ricerca")
                onClicked: search.clear()
            }
            onAccepted: launchpad.launch(Math.max(0, apps.currentIndex))
            Keys.onDownPressed: {
                apps.forceActiveFocus(Qt.TabFocusReason);
                apps.currentIndex = Math.max(0, apps.currentIndex);
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 5
            Repeater {
                model: [i18n("Tutte"), i18n("Aether"), i18n("Essenziali")]
                delegate: PlasmaComponents.Button {
                    id: sectionButton
                    required property string modelData
                    required property int index
                    text: modelData
                    flat: true
                    checkable: true
                    checked: launchpad.section === index
                    leftPadding: 20
                    rightPadding: 20
                    implicitHeight: 32
                    font.pixelSize: 12
                    onClicked: launchpad.section = index
                    background: Rectangle {
                        radius: height / 2
                        color: sectionButton.checked ? launchpad.tint(Kirigami.Theme.highlightColor, 0.16)
                            : sectionButton.hovered ? launchpad.tint(launchpad.foreground, 0.05) : "transparent"
                        border.width: sectionButton.activeFocus ? 1 : 0
                        border.color: Kirigami.Theme.highlightColor
                    }
                }
            }
        }

        GridView {
            id: apps
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            cellWidth: width / Math.max(4, Math.floor(width / 105))
            cellHeight: 112
            boundsBehavior: Flickable.StopAtBounds
            model: filtered
            keyNavigationEnabled: true
            highlight: null
            currentIndex: -1
            QQC2.ScrollBar.vertical: QQC2.ScrollBar { }
            Keys.onReturnPressed: launchpad.launch(currentIndex)
            Keys.onEnterPressed: launchpad.launch(currentIndex)
            delegate: PlasmaComponents.AbstractButton {
                id: app
                required property int index
                required property var model
                width: apps.cellWidth
                height: apps.cellHeight
                hoverEnabled: true
                Accessible.name: model.display
                Accessible.description: model.description || ""
                onClicked: launchpad.launch(index)
                onPressed: apps.currentIndex = index
                background: Rectangle {
                    anchors.fill: parent
                    anchors.margins: 4
                    radius: 18
                    color: launchpad.tint(launchpad.foreground, app.down ? 0.11 : app.hovered ? 0.055 : 0)
                    border.width: apps.activeFocus && app.GridView.isCurrentItem ? 2 : 0
                    border.color: Kirigami.Theme.highlightColor
                }
                contentItem: ColumnLayout {
                    spacing: 7
                    Kirigami.Icon {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: 58
                        Layout.preferredHeight: 58
                        source: app.model.decoration
                        Accessible.ignored: true
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        Layout.leftMargin: 5
                        Layout.rightMargin: 5
                        text: app.model.display
                        textFormat: Text.PlainText
                        horizontalAlignment: Text.AlignHCenter
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                }
            }
            ColumnLayout {
                anchors.centerIn: parent
                visible: apps.count === 0
                spacing: 10
                Kirigami.Icon { Layout.alignment: Qt.AlignHCenter; source: "search"; width: 36; height: 36; opacity: 0.5 }
                PlasmaComponents.Label { text: i18n("Nessuna applicazione trovata"); opacity: 0.6 }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: launchpad.tint(launchpad.foreground, 0.07) }
        RowLayout {
            Layout.fillWidth: true
            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: i18np("%1 applicazione", "%1 applicazioni", filtered.count)
                font.pixelSize: 11
                opacity: 0.55
            }
            SymbolButton {
                text: i18n("Blocca")
                icon.name: "system-lock-screen"
                icon.color: Kirigami.Theme.textColor
                flat: true
                enabled: session.canLock
                onClicked: { launchpad.dismiss(); session.lock(); }
            }
            SymbolButton {
                text: i18n("Riposo")
                icon.name: "system-suspend"
                icon.color: Kirigami.Theme.textColor
                flat: true
                enabled: session.canSuspend
                onClicked: { launchpad.dismiss(); session.suspend(); }
            }
            SymbolButton {
                icon.name: "system-shutdown"
                icon.color: Kirigami.Theme.textColor
                flat: true
                enabled: session.canLogout
                Accessible.name: i18n("Opzioni di spegnimento e sessione")
                onClicked: { launchpad.dismiss(); session.requestLogoutPrompt(); }
            }
        }
    }
}
