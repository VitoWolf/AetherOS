import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var power: backend.power
    property var battery: power.battery || ({})
    property var cpu: power.cpu || ({})
    property var powerBackend: power.backend || ({})
    property var sleepInfo: power.sleep || ({})
    property var thermal: power.thermal || ({})
    property var pressure: power.pressure || ({})
    property var firstBattery: (power.batteries || [])[0] || ({})
    spacing: 22
    PageHeading { width: parent.width; title: "Ogni watt conta."; subtitle: "Dati reali e profili energetici, senza attività superflue in background."; Layout.fillWidth: true }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: 208
        RowLayout {
            anchors.fill: parent
            anchors.margins: 26
            spacing: 30
            Canvas {
                id: ring
                Layout.preferredWidth: 140
                Layout.preferredHeight: 140
                property real percent: F.known(page.battery.percent) ? page.battery.percent : 0
                property color strokeColor: page.c.green
                onPercentChanged: requestPaint()
                onStrokeColorChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d");
                    ctx.clearRect(0, 0, width, height);
                    ctx.lineWidth = 9;
                    ctx.strokeStyle = page.c.border;
                    ctx.beginPath(); ctx.arc(70, 70, 60, 0, Math.PI * 2); ctx.stroke();
                    if (page.battery.present) {
                        ctx.strokeStyle = strokeColor;
                        ctx.lineCap = "round";
                        ctx.beginPath(); ctx.arc(70, 70, 60, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * percent / 100); ctx.stroke();
                    }
                }
                Column {
                    anchors.centerIn: parent
                    spacing: 4
                    Text { text: page.battery.present ? F.number(page.battery.percent, 0, "%") : "—"; color: page.c.text; font.pixelSize: 30; font.weight: Font.DemiBold; anchors.horizontalCenter: parent.horizontalCenter }
                    Text { text: "BATTERIA"; color: page.c.tertiary; font.pixelSize: 10; font.letterSpacing: 1.4; anchors.horizontalCenter: parent.horizontalCenter }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 10
                Text { text: F.source(page.power.power_source); color: page.c.green; font.pixelSize: 13; font.weight: Font.Medium }
                Text { text: page.battery.present ? F.batteryState(page.battery.status) : "Nessuna batteria rilevata"; color: page.c.text; font.pixelSize: 24; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                Text { text: page.battery.present ? "Autonomia stimata: " + F.hours(page.battery.estimated_hours) : "Puoi comunque gestire i profili della CPU e le preferenze energetiche."; color: page.c.secondary; font.pixelSize: 14; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                Text { text: page.battery.present ? "La stima cambia con il carico di lavoro e la luminosità." : "I dati mancanti vengono mostrati come non disponibili."; color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            }
        }
    }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        spacing: 12
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Scarica totale"; value: F.number(page.battery.power_w, 1, "W"); subtitle: "Solo quando la batteria si scarica"; valueColor: page.c.green }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Energia residua"; value: F.number(page.battery.energy_now_wh, 1, "Wh"); subtitle: "Carica effettivamente disponibile" }
        MetricCard { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Salute batteria"; value: F.number(page.battery.health_percent, 0, "%"); subtitle: "Capacità attuale rispetto al progetto" }
    }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        Text { text: "Scegli il tuo equilibrio"; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true }
        Text { text: backend.busy ? "Applicazione in corso…" : F.profile(page.power.profile); color: page.c.accent; font.pixelSize: 13 }
    }

    GridLayout { width: parent.width;
        Layout.fillWidth: true
        columns: 2
        columnSpacing: 14
        rowSpacing: 14
        Repeater {
            model: [
                {key:"ultra", name:"Ultra Endurance", icon:"battery-profile-powersave", tag:"AUTONOMIA", description:"Effetti essenziali e risposta meno aggressiva. Per prolungare il tempo lontano dalla presa."},
                {key:"efficiency", name:"Efficienza", icon:"battery", tag:"QUOTIDIANO", description:"Un desktop curato con impostazioni orientate al risparmio. Il punto di partenza a batteria."},
                {key:"balanced", name:"Bilanciato", icon:"battery-profile-balanced", tag:"VERSATILE", description:"Prestazioni disponibili quando servono, senza preferire sempre la massima velocità."},
                {key:"performance", name:"Prestazioni", icon:"battery-profile-performance", tag:"CARICHI PESANTI", description:"Privilegia la reattività. L'assorbimento e la temperatura possono aumentare."}
            ]
            delegate: Button {
                id: profile
                required property var modelData
                readonly property bool selected: page.power.profile === modelData.key
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 170
                padding: 21
                hoverEnabled: true
                enabled: !backend.busy && !!page.power.available && !!page.powerBackend.available
                Accessible.name: modelData.name
                onClicked: backend.setProfile(modelData.key)
                background: GlassCard { highlighted: profile.selected || profile.hovered; opacity: profile.enabled ? 1 : 0.6 }
                contentItem: ColumnLayout {
                    spacing: 10
                    RowLayout {
                        Text { text: profile.modelData.tag; color: profile.selected ? page.c.accent : page.c.tertiary; font.pixelSize: 10; font.letterSpacing: 1.2; Layout.fillWidth: true }
                        Rectangle { width: 15; height: 15; radius: 8; color: profile.selected ? page.c.accent : "transparent"; border.width: 1; border.color: profile.selected ? page.c.accent : page.c.tertiary; Rectangle { anchors.centerIn: parent; width: 5; height: 5; radius: 3; color: page.c.background; visible: profile.selected } }
                    }
                    Text { text: profile.modelData.name; color: page.c.text; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Text { text: profile.modelData.description; color: page.c.secondary; font.pixelSize: 12; lineHeight: 1.2; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                    Item { Layout.fillHeight: true }
                }
            }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: details.implicitHeight + 44
        ColumnLayout {
            id: details
            x: 22; y: 22; width: parent.width - 44
            spacing: 15
            Text { text: "Questo hardware"; color: page.c.text; font.pixelSize: 16; font.weight: Font.DemiBold }
            InfoRow { label: "Driver della CPU"; value: page.cpu.driver || "Non esposto"; Layout.fillWidth: true }
            InfoRow { label: "Preferenza energetica"; value: page.cpu.epp || "Non esposta"; Layout.fillWidth: true }
            InfoRow { label: "Capacità a carica completa"; value: F.number(page.battery.energy_full_wh, 1, "Wh"); Layout.fillWidth: true }
            InfoRow { label: "Temperatura CPU rilevata"; value: F.number(page.thermal.cpu_max_c, 1, "°C"); Layout.fillWidth: true }
            InfoRow { label: "Cicli batteria"; value: F.number(page.firstBattery.cycle_count, 0, ""); Layout.fillWidth: true }
            InfoRow { label: "Attesa risorse memoria (10 s)"; value: F.number(((page.pressure.memory || {}).some || {}).avg10_percent, 1, "%"); Layout.fillWidth: true }
            InfoRow { label: "Capacità di progetto"; value: F.number(page.battery.energy_full_design_wh, 1, "Wh"); Layout.fillWidth: true }
            InfoRow { label: "Sospensione"; value: page.sleepInfo.current_mode || "Non rilevata"; Layout.fillWidth: true }
            Divider { Layout.fillWidth: true }
            RowLayout {
                AButton { text: "Sospensione e coperchio"; enabled: backend.actions["sleep-settings"]; onClicked: backend.openAction("sleep-settings") }
                AButton { text: "Iberna"; enabled: !!page.sleepInfo.hibernate_available; onClicked: backend.sessionAction("hibernate") }
                Item { Layout.fillWidth: true }
                AButton { text: "Esporta diagnosi"; iconName: "document-save"; enabled: backend.actions.power; onClicked: backend.exportDiagnostics() }
            }
            Text { text: page.power.available ? "Ultima lettura " + (page.power.sampledAt || "—") + ". Il monitoraggio si ferma quando questa finestra è in secondo piano." : page.power.error || "Servizio energetico non disponibile."; color: page.power.available ? page.c.tertiary : page.c.amber; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
            Text { visible: !!page.powerBackend.conflicts && page.powerBackend.conflicts.length > 0; text: "Gestori energetici concorrenti rilevati: " + (page.powerBackend.conflicts || []).join(", "); color: page.c.amber; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        }
    }
}
