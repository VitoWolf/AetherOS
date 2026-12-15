import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id:page
    property var c:backend.colors
    property var battery:backend.power.battery||({})
    property var restart:backend.maintenance.restart||({})
    property var release:backend.maintenance.release||({})
    property var automation:backend.maintenance.automation||({})
    spacing:22
    Rectangle {
        width:parent.width;height:230;radius:22;clip:true;color:page.c.light?"#e6edfb":"#20283d"
        PrismArt { anchors.fill:parent;opacity:page.c.light?1:.42 }
        Rectangle { anchors.fill:parent;radius:22;color:"transparent";border.width:1;border.color:page.c.light?"#d0ddee":"#424960" }
        ColumnLayout {
            x:27;y:28;width:Math.max(300,parent.width*.67);spacing:12
            Text {text:backend.systemInfo.live?"BENVENUTO IN AETHER":"IL TUO AETHER · PRISM";color:page.c.light?"#4d658a":"#becff0";font.pixelSize:11;font.weight:Font.Medium;font.letterSpacing:1.6}
            Text {text:"Un nuovo spazio.\nTutto tuo.";color:page.c.light?"#273853":"#f1f5ff";font.pixelSize:37;font.weight:Font.DemiBold;font.letterSpacing:-1.7;lineHeight:.96;Layout.fillWidth:true}
            Text {text:"Più semplice da vivere. Più bello da usare.";color:page.c.light?"#506280":"#c4cce1";font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            RowLayout {spacing:8
                AButton {text:"Personalizza";iconName:"preferences-desktop-theme";primary:true;onClicked:backend.page="appearance"}
                AButton {text:"Scopri Aether";quiet:true;enabled:!!backend.actions.welcome;onClicked:backend.openAction("welcome")}
            }
        }
    }
    GlassCard {
        width:parent.width;implicitHeight:device.implicitHeight+38
        ColumnLayout {
            id:device;x:21;y:19;width:parent.width-42;spacing:18
            RowLayout {spacing:13
                IconBadge {name:"computer";accent:page.c.accent;Layout.preferredWidth:44;Layout.preferredHeight:44}
                ColumnLayout {Layout.fillWidth:true;spacing:5
                    Text {text:backend.systemInfo.device||"Il tuo computer";color:page.c.text;font.pixelSize:17;font.weight:Font.DemiBold;font.letterSpacing:-.4;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText}
                    Text {text:backend.systemInfo.live?"Sessione Live · prova prima di installare":"Aether OS · "+backend.systemInfo.controlVersion;color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;elide:Text.ElideRight}
                }
                AButton {text:"Dettagli";quiet:true;onClicked:backend.page="about"}
            }
            Divider {Layout.fillWidth:true}
            RowLayout {Layout.fillWidth:true;spacing:16
                ColumnLayout {Layout.fillWidth:true;Layout.preferredWidth:1;spacing:7
                    RowLayout {Icon {name:"battery";tint:page.c.green;Layout.preferredWidth:16;Layout.preferredHeight:16} Text {text:page.battery.present?"Batteria":"Alimentazione";color:page.c.secondary;font.pixelSize:12}}
                    Text {text:page.battery.present?F.number(page.battery.percent,0,"%"):(backend.power.profile?F.profile(backend.power.profile):"—");color:page.c.text;font.pixelSize:page.battery.present?27:18;font.weight:Font.DemiBold;font.letterSpacing:-.7;Layout.fillWidth:true;elide:Text.ElideRight}
                    Text {text:page.battery.present?F.batteryState(page.battery.status):"Profilo energetico attivo";color:page.c.tertiary;font.pixelSize:11;Layout.fillWidth:true;elide:Text.ElideRight}
                }
                Rectangle {Layout.preferredWidth:1;Layout.preferredHeight:52;color:page.c.border;opacity:.7}
                ColumnLayout {Layout.fillWidth:true;Layout.preferredWidth:1;spacing:7
                    RowLayout {Icon {name:"preferences-system-power-management";tint:page.c.amber;Layout.preferredWidth:16;Layout.preferredHeight:16} Text {text:"Assorbimento";color:page.c.secondary;font.pixelSize:12}}
                    Text {text:F.number(page.battery.power_w,1,"W");color:page.c.text;font.pixelSize:27;font.weight:Font.DemiBold;font.letterSpacing:-.7}
                    Text {text:F.known(page.battery.power_w)?"Misurato dalla batteria":"Disponibile durante la scarica";color:page.c.tertiary;font.pixelSize:11;Layout.fillWidth:true;elide:Text.ElideRight}
                }
                Rectangle {Layout.preferredWidth:1;Layout.preferredHeight:52;color:page.c.border;opacity:.7}
                ColumnLayout {Layout.fillWidth:true;Layout.preferredWidth:1;spacing:7
                    RowLayout {Icon {name:"media-flash-sd-mmc";tint:page.c.violet;Layout.preferredWidth:16;Layout.preferredHeight:16} Text {text:"Memoria in uso";color:page.c.secondary;font.pixelSize:12}}
                    Text {text:F.gib(backend.monitor.usedMiB);color:page.c.text;font.pixelSize:27;font.weight:Font.DemiBold;font.letterSpacing:-.7}
                    Text {text:"Di "+F.gib(backend.monitor.totalMiB);color:page.c.tertiary;font.pixelSize:11}
                }
            }
        }
    }
    SectionHeader {width:parent.width;text:"A portata di mano";detail:"Il tuo spazio, connesso"}
    GridLayout {
        width:parent.width;columns:2;columnSpacing:12;rowSpacing:12
        Repeater {
            model:[{title:"File",detail:"Le tue cartelle, in un nuovo spazio",icon:"system-file-manager",color:page.c.accent,target:"files",app:true},
                {title:"Centro di controllo",detail:"Rete, suono e luminosità",icon:"preferences-system",color:page.c.violet,target:"control"},
                {title:"Energia e batteria",detail:"Scegli il tuo equilibrio",icon:"battery",color:page.c.green,target:"power"},
                {title:"Applicazioni",detail:"Strumenti per ogni giorno",icon:"applications-all",color:page.c.cyan,target:"apps"}]
            delegate:Button {
                id:quick;required property var modelData
                Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:83;padding:17;hoverEnabled:true
                enabled:!modelData.app||!!backend.actions[modelData.target]
                Accessible.name:modelData.title
                onClicked:modelData.app?backend.openAction(modelData.target):backend.page=modelData.target
                background:GlassCard {radius:17;color:quick.hovered?page.c.surfaceRaised:page.c.surface;highlighted:quick.activeFocus}
                contentItem:RowLayout {spacing:13
                    IconBadge {name:quick.modelData.icon;accent:quick.modelData.color;Layout.preferredWidth:39;Layout.preferredHeight:39}
                    ColumnLayout {Layout.fillWidth:true;spacing:6
                        Text {text:quick.modelData.title;color:page.c.text;font.pixelSize:14;font.weight:Font.DemiBold;Layout.fillWidth:true;elide:Text.ElideRight}
                        Text {text:quick.modelData.detail;color:page.c.secondary;font.pixelSize:11;Layout.fillWidth:true;elide:Text.ElideRight}
                    }
                    Icon {name:"go-next";tint:page.c.tertiary;Layout.preferredWidth:13;Layout.preferredHeight:13}
                }
            }
        }
    }
    GlassCard {
        width:parent.width;implicitHeight:systemStatus.implicitHeight+40
        ColumnLayout {
            id:systemStatus;x:20;y:20;width:parent.width-40;spacing:14
            RowLayout {
                IconBadge {name:page.restart.required?"system-reboot":"system-software-update";accent:page.restart.required?page.c.amber:page.c.accent;Layout.preferredWidth:37;Layout.preferredHeight:37}
                ColumnLayout {Layout.fillWidth:true;spacing:5
                    Text {text:page.restart.required?"Pronto quando lo sei tu":"Sempre più Aether";color:page.c.text;font.pixelSize:16;font.weight:Font.DemiBold}
                    Text {text:page.restart.required?"Un riavvio completerà le modifiche.":page.automation.enabled?"Aggiornamenti Aether automatici attivi.":"Scegli come ricevere le prossime novità.";color:page.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                }
                AButton {text:"Aggiornamenti";quiet:true;onClicked:backend.page="updates"}
            }
            Text {text:backend.systemInfo.live?"Prova rete, audio, schermo e sospensione su questo computer prima di installare.":"Gli aggiornamenti verificati preservano file e preferenze. Il riavvio rimane una tua scelta.";color:page.c.tertiary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
            AButton {visible:!!backend.systemInfo.live;text:"Installa Aether OS";primary:true;enabled:!!backend.actions.installer;onClicked:backend.openAction("installer")}
        }
    }
}
