/* SPDX-License-Identifier: GPL-3.0-or-later
 * Original Aether sign-in surface. SDDM owns authentication, sessions and
 * privileged power operations. No credential persistence, web content,
 * backdrop shader, timer or decorative animation runs in the greeter.
 */
import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls as Controls

Rectangle {
    id: screen
    color: colors.background
    property bool busy: false
    property string failure: ""
    property string powerAction: ""
    readonly property string loginName: username.editText.trim()
    VdsColors { id: colors }

    function submitLogin() {
        if (busy || loginName.length === 0 || sessions.currentIndex < 0) return;
        failure = "";
        busy = true;
        sddm.login(loginName, password.text, sessions.currentIndex);
    }
    function requestPower(action) { powerAction = action; powerDialog.open(); }
    Connections {
        target: sddm
        function onLoginFailed() {
            screen.busy = false;
            screen.failure = qsTr("Accesso non riuscito. Controlla utente e password.");
            password.clear();
            password.forceActiveFocus();
        }
        function onLoginSucceeded() { password.clear(); }
    }

    Image {
        anchors.fill: parent
        source: config.background || "/usr/share/wallpapers/Aether/contents/images/3840x2160.svg"
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize.width: Math.ceil(screen.width * Screen.devicePixelRatio)
        sourceSize.height: Math.ceil(screen.height * Screen.devicePixelRatio)
        cache: true
    }
    Rectangle { anchors.fill: parent; color: "#edf1fc"; opacity: 0.13 }
    RowLayout {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 28
        Image { source: config.logo || "/usr/share/icons/hicolor/scalable/apps/aether.svg"; sourceSize.width: 28; sourceSize.height: 28; Layout.preferredWidth: 28; Layout.preferredHeight: 28 }
        Text { text: "Aether"; color: colors.text; font.family: "Inter"; font.pixelSize: 17; font.weight: Font.DemiBold }
        Item { Layout.fillWidth: true }
        Text { text: sddm.hostName || sddm.hostname || ""; color: colors.muted; font.family: "Inter"; font.pixelSize: 12; textFormat: Text.PlainText }
    }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(420, screen.width - 40)
        height: loginContents.implicitHeight + 60
        radius: 30
        color: "#ddffffff"
        border.width: 1
        border.color: "#e5ffffff"
        Rectangle { z: -1; x: -1; y: 8; width: parent.width + 2; height: parent.height + 2; radius: parent.radius + 1; color: "#0c18254c" }
        Rectangle { z: -2; x: -5; y: 13; width: parent.width + 10; height: parent.height + 5; radius: parent.radius + 4; color: "#0718254c" }
        ColumnLayout {
            id: loginContents
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 30
            spacing: 16
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 80
                Layout.preferredHeight: 80
                radius: 40
                color: "#e8effb"
                border.width: 1; border.color: "#ffffff"
                Text { anchors.centerIn: parent; text: screen.loginName.length > 0 ? screen.loginName.charAt(0).toUpperCase() : "A"; color: colors.accent; font.family: "Inter"; font.pixelSize: 34; font.weight: Font.Medium }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 5
                Text { Layout.fillWidth: true; text: qsTr("Bentornato."); color: colors.text; horizontalAlignment: Text.AlignHCenter; font.family: "Inter"; font.pixelSize: 28; font.weight: Font.DemiBold; font.letterSpacing: -0.5 }
                Text { Layout.fillWidth: true; text: screen.busy ? qsTr("Accesso alla tua sessione…") : qsTr("Il tuo spazio. Pronto per te."); color: colors.muted; horizontalAlignment: Text.AlignHCenter; font.family: "Inter"; font.pixelSize: 12 }
            }
            Controls.ComboBox {
                id: username
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                model: userModel
                textRole: "name"
                editable: true
                currentIndex: userModel.lastIndex >= 0 ? userModel.lastIndex : (userModel.count > 0 ? 0 : -1)
                enabled: !screen.busy
                font.family: "Inter"
                font.pixelSize: 13
                palette.text: colors.text
                palette.buttonText: colors.text
                palette.base: "white"
                palette.highlight: colors.accent
                Accessible.name: qsTr("Nome utente")
                onAccepted: password.forceActiveFocus()
                contentItem: Controls.TextField {
                    text: username.editText
                    color: colors.text
                    font: username.font
                    leftPadding: 14
                    rightPadding: username.count > 1 ? 36 : 14
                    verticalAlignment: Text.AlignVCenter
                    selectByMouse: true
                    background: null
                    placeholderText: qsTr("Nome utente")
                    onTextEdited: username.editText = text
                    onAccepted: password.forceActiveFocus()
                }
                indicator: Text {
                    visible: username.count > 1
                    x: username.width - width - 12
                    y: (username.height - height) / 2
                    text: "⌄"
                    color: colors.muted
                    font.pixelSize: 20
                }
                background: Rectangle { radius: 12; color: "#b3ffffff"; border.width: 1; border.color: username.activeFocus ? colors.accent : "#d8dfe9" }
            }
            Controls.TextField {
                id: password
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                placeholderText: qsTr("Password")
                echoMode: TextInput.Password
                enabled: !screen.busy
                focus: true
                leftPadding: 14
                rightPadding: 14
                color: colors.text
                placeholderTextColor: colors.muted
                font.family: "Inter"
                font.pixelSize: 13
                selectByMouse: true
                Accessible.name: qsTr("Password")
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                onAccepted: screen.submitLogin()
                background: Rectangle { radius: 12; color: "#b3ffffff"; border.width: 1; border.color: password.activeFocus ? colors.accent : "#d8dfe9" }
            }
            Text {
                Layout.fillWidth: true
                visible: keyboard.capsLock
                text: qsTr("Bloc Maiusc attivo")
                color: colors.muted
                font.family: "Inter"; font.pixelSize: 11
                horizontalAlignment: Text.AlignHCenter
            }
            Text {
                Layout.fillWidth: true
                visible: screen.failure.length > 0 || sessions.count === 0
                text: sessions.count === 0 ? qsTr("Nessuna sessione desktop disponibile.") : screen.failure
                color: "#b73e4e"
                font.family: "Inter"; font.pixelSize: 11
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
                Accessible.role: Accessible.AlertMessage
            }
            Controls.Button {
                id: signin
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                text: screen.busy ? qsTr("Accesso…") : qsTr("Accedi")
                enabled: !screen.busy && screen.loginName.length > 0 && sessions.currentIndex >= 0
                onClicked: screen.submitLogin()
                contentItem: Text { text: signin.text; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.DemiBold; color: "white"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                background: Rectangle { radius: 12; color: colors.accent; opacity: signin.enabled ? (signin.down ? 0.8 : 1) : 0.4; border.width: signin.activeFocus ? 2 : 0; border.color: colors.text }
            }
            Controls.ComboBox {
                id: sessions
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                model: sessionModel
                textRole: "name"
                currentIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : (sessionModel.count > 0 ? 0 : -1)
                visible: count > 1
                enabled: !screen.busy
                font.family: "Inter"; font.pixelSize: 11
                palette.text: colors.muted
                palette.buttonText: colors.muted
                Accessible.name: qsTr("Sessione desktop")
                background: Rectangle { radius: 10; color: "#55ffffff"; border.width: sessions.activeFocus ? 1 : 0; border.color: colors.accent }
            }
        }
    }

    RowLayout {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 24
        spacing: 10
        Controls.ComboBox {
            id: layouts
            model: keyboard.layouts
            textRole: "longName"
            currentIndex: keyboard.currentLayout
            visible: keyboard.layouts.length > 1
            Layout.maximumWidth: 180
            implicitHeight: 36
            font.family: "Inter"; font.pixelSize: 11
            palette.text: colors.text
            palette.buttonText: colors.text
            Accessible.name: qsTr("Layout tastiera")
            onActivated: keyboard.currentLayout = currentIndex
            background: Rectangle { radius: 18; color: "#bfffffff"; border.width: layouts.activeFocus ? 1 : 0; border.color: colors.accent }
        }
        Repeater {
            model: [
                {title: qsTr("Riposo"), action: "suspend", available: sddm.canSuspend},
                {title: qsTr("Riavvia"), action: "reboot", available: sddm.canReboot},
                {title: qsTr("Spegni"), action: "poweroff", available: sddm.canPowerOff}
            ]
            delegate: Controls.Button {
                id: power
                required property var modelData
                text: modelData.title
                enabled: modelData.available && !screen.busy
                implicitHeight: 36
                leftPadding: 18; rightPadding: 18
                contentItem: Text { text: power.text; color: colors.text; opacity: power.enabled ? 1 : 0.4; font.family: "Inter"; font.pixelSize: 11; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                background: Rectangle { radius: 18; color: "#bfffffff"; border.width: power.activeFocus ? 1 : 0; border.color: colors.accent }
                onClicked: { if (modelData.action === "suspend") sddm.suspend(); else screen.requestPower(modelData.action); }
            }
        }
    }
    Controls.Dialog {
        id: powerDialog
        anchors.centerIn: parent
        modal: true
        title: screen.powerAction === "reboot" ? qsTr("Riavviare il computer?") : qsTr("Spegnere il computer?")
        standardButtons: Controls.Dialog.Yes | Controls.Dialog.Cancel
        onAccepted: { if (screen.powerAction === "reboot") sddm.reboot(); else sddm.powerOff(); }
    }
}
