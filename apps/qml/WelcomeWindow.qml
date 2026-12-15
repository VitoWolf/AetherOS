import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "Format.js" as F

ApplicationWindow {
    id:window
    objectName:"aetherWelcomeWindow"
    width:1040;height:730;minimumWidth:820;minimumHeight:640
    visible:true;color:"transparent";flags:Qt.Window|Qt.FramelessWindowHint
    title:"Benvenuto in Aether"
    font.family:(backend.designSystem.typography||{}).family||"Inter";font.pixelSize:14
    palette.window: c.background
    palette.base: c.surface
    palette.button: c.surface
    palette.mid: c.border
    palette.placeholderText: c.tertiary
    readonly property var c:backend.colors
    property int step:0
    palette.text:c.text;palette.windowText:c.text;palette.buttonText:c.text;palette.highlight:c.accent
    onClosing:function(event){if(backend.busy){event.accepted=false;operationDialog.open()}}
    Rectangle {
        id:shell;anchors.fill:parent;radius:window.visibility===Window.Maximized?0:24;color:window.c.background;border.width:1;border.color:window.c.border
        MouseArea {x:0;y:0;width:parent.width;height:66;onPressed:window.startSystemMove();onDoubleClicked:window.visibility===Window.Maximized?window.showNormal():window.showMaximized()}
        WindowButtons {x:23;y:25;targetWindow:window}
        Text {anchors.horizontalCenter:parent.horizontalCenter;y:24;text:"Benvenuto in Aether";color:window.c.secondary;font.pixelSize:13;font.weight:Font.Medium}
        Row {anchors.right:parent.right;anchors.rightMargin:27;y:28;spacing:7
            Repeater {model:3;Rectangle {required property int index;width:6;height:6;radius:3;color:window.step===index?window.c.accent:window.c.border}}
        }
        Loader {id:welcomePage;x:38;y:83;width:parent.width-76;height:parent.height-174;sourceComponent:window.step===0?introduction:window.step===1?personalize:ready}
        RowLayout {
            x:38;anchors.bottom:parent.bottom;anchors.bottomMargin:27;width:parent.width-76;spacing:12
            AButton {text:"Indietro";quiet:true;visible:window.step>0;onClicked:window.step--}
            Text {text:backend.busy?"Autorizzazione o modifica in corso…":window.step===0?"Un design nuovo. Le tue abitudini, al centro.":window.step===1?"Le scelte possono essere cambiate in qualsiasi momento.":"I tuoi documenti e le tue preferenze restano tuoi.";color:window.c.tertiary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            AButton {text:backend.busy?"Dettagli":window.step<2?"Continua":"Inizia a esplorare";primary:true;iconName:window.step<2?"go-next":"check";onClicked:{if(backend.busy){operationDialog.open();return;}if(window.step<2)window.step++;else{backend.openAction("files");window.close();}}}
        }
    }
    Component {
        id:introduction
        ColumnLayout {
            spacing:22
            Rectangle {
                Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:175;radius:22;clip:true;color:window.c.light?"#dfe9fb":"#20283d"
                PrismArt {anchors.fill:parent;opacity:window.c.light?1:.4}
                Column {x:30;anchors.verticalCenter:parent.verticalCenter;spacing:14
                    Image {source:"qrc:/data/aether.svg";width:54;height:54;sourceSize.width:108;sourceSize.height:108}
                    Text {text:"Ciao, Aether.";color:window.c.light?"#273853":"#f1f5ff";font.pixelSize:42;font.weight:Font.DemiBold;font.letterSpacing:-2}
                    Text {text:"Il tuo computer, con una nuova prospettiva.";color:window.c.light?"#506280":"#c4cce1";font.pixelSize:14}
                }
            }
            GlassCard {Layout.fillWidth:true;implicitHeight:installationIntro.implicitHeight+32;visible:!!backend.systemInfo.live
                RowLayout {id:installationIntro;x:16;y:16;width:parent.width-32;spacing:18
                    IconBadge {name:"download";accent:window.c.accent;Layout.preferredWidth:42;Layout.preferredHeight:42}
                    ColumnLayout {Layout.fillWidth:true;spacing:6
                        Text {text:"Ti piace qui? Fallo diventare il tuo computer.";color:window.c.text;font.pixelSize:15;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                        Text {text:"La Live si usa senza password. Nell'installer scegli il tuo account, con password da 4 caratteri oppure accesso automatico senza password.";color:window.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    }
                    AButton {text:"Installa Aether OS";primary:true;iconName:"download";enabled:!!backend.actions.installer;onClicked:backend.openAction("installer")}
                }
            }
            RowLayout {Layout.fillWidth:true;spacing:17
                Repeater {model:[{name:"Prism",detail:"Materiali delicati, spazi chiari.\nUn desktop che si sente tuo.",icon:"preferences-desktop-theme",accent:window.c.violet},{name:"File",detail:"Cartelle, dischi e server.\nTutti i tuoi file, insieme.",icon:"system-file-manager",accent:window.c.accent},{name:"Tranquillità",detail:"Aggiornamenti Aether verificati.\nIl controllo rimane nelle tue mani.",icon:"security-high",accent:window.c.green}]
                    delegate:ColumnLayout {required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1;spacing:11
                        IconBadge {name:modelData.icon;accent:modelData.accent;width:38;height:38}
                        Text {text:modelData.name;color:window.c.text;font.pixelSize:17;font.weight:Font.DemiBold}
                        Text {text:modelData.detail;color:window.c.secondary;font.pixelSize:12;lineHeight:1.35;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                    }
                }
            }
        }
    }
    Component {
        id:personalize
        Flickable {
            contentWidth:width;contentHeight:settings.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
            ScrollBar.vertical:ScrollBar {policy:ScrollBar.AsNeeded}
            Column {
                id:settings;width:parent.width-7;spacing:20
                PageHeading {width:parent.width;eyebrow:"IL TUO STILE";title:"Fallo sentire tuo.";subtitle:"Scegli una luce, poi il ritmo del tuo computer."}
                RowLayout {width:parent.width;spacing:13
                    Repeater {model:[{key:"light",label:"Luce",bg:"#edf1f8",sidebar:"#dde6f2",surface:"#ffffff",text:"#23324a"},{key:"dark",label:"Notte",bg:"#101116",sidebar:"#1c2433",surface:"#2b3345",text:"#eaf0ff"},{key:"oled",label:"Nero OLED",bg:"#000000",sidebar:"#0c0d12",surface:"#17191f",text:"#eaf0ff"}]
                        delegate:Button {id:theme;required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:180;padding:13;hoverEnabled:true;enabled:!!backend.actions.appearance
                            Accessible.name:"Tema "+modelData.label
                            background:GlassCard {highlighted:backend.theme===theme.modelData.key||theme.activeFocus}
                            onClicked:backend.setTheme(modelData.key)
                            contentItem:ColumnLayout {spacing:12
                                Rectangle {Layout.fillWidth:true;Layout.fillHeight:true;radius:10;color:theme.modelData.bg;border.width:1;border.color:theme.modelData.sidebar
                                    Rectangle {x:8;y:8;width:parent.width*.28;height:parent.height-16;radius:6;color:theme.modelData.sidebar
                                        Row {x:6;y:7;spacing:3;Repeater {model:["#ff6059","#ffbd2e","#28c840"];Rectangle {required property string modelData;width:4;height:4;radius:2;color:modelData}}}
                                    }
                                    Rectangle {x:parent.width*.37;y:16;width:parent.width*.51;height:parent.height*.25;radius:6;color:theme.modelData.surface}
                                    Rectangle {x:parent.width*.37;y:parent.height*.44;width:parent.width*.23;height:parent.height*.36;radius:6;color:theme.modelData.surface}
                                    Rectangle {x:parent.width*.65;y:parent.height*.44;width:parent.width*.23;height:parent.height*.36;radius:6;color:theme.modelData.surface}
                                }
                                RowLayout {Text {text:theme.modelData.label;color:window.c.text;font.pixelSize:14;font.weight:Font.DemiBold;Layout.fillWidth:true}Icon {name:"check";tint:window.c.accent;Layout.preferredWidth:17;Layout.preferredHeight:17;visible:backend.theme===theme.modelData.key}}
                            }
                        }
                    }
                }
                SectionHeader {width:parent.width;text:"La giusta energia";detail:F.profile(backend.power.profile)}
                RowLayout {width:parent.width;spacing:12
                    Repeater {model:[{key:"ultra",name:"Massima autonomia",detail:"Effetti essenziali, potenza contenuta.",icon:"battery"},{key:"efficiency",name:"Efficienza",detail:"Una scelta equilibrata per ogni giorno.",icon:"preferences-system-power-management"},{key:"balanced",name:"Bilanciato",detail:"Reattività quando serve.",icon:"utilities-system-monitor"}]
                        delegate:Button {id:profile;required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:110;padding:16;hoverEnabled:true;enabled:!!backend.actions.power&&!backend.busy
                            Accessible.name:modelData.name
                            background:GlassCard {highlighted:backend.power.profile===profile.modelData.key||profile.activeFocus}
                            contentItem:ColumnLayout {spacing:10
                                RowLayout {Icon {name:profile.modelData.icon;tint:window.c.green;Layout.preferredWidth:19;Layout.preferredHeight:19}Text {text:profile.modelData.name;color:window.c.text;font.pixelSize:13;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap}}
                                Text {text:profile.modelData.detail;color:window.c.secondary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
                            }
                            onClicked:backend.setProfile(modelData.key)
                        }
                    }
                }
            }
        }
    }
    Component {
        id:ready
        ColumnLayout {
            spacing:21
            RowLayout {spacing:20;Layout.fillWidth:true
                Image {source:"qrc:/data/aether.svg";Layout.preferredWidth:72;Layout.preferredHeight:72;sourceSize.width:144;sourceSize.height:144}
                PageHeading {title:"Pronto a partire.";subtitle:"Un ambiente nuovo, con tutto al suo posto.";Layout.fillWidth:true}
            }
            GlassCard {Layout.fillWidth:true;implicitHeight:138
                ColumnLayout {anchors.fill:parent;anchors.margins:22;spacing:13
                    RowLayout {IconBadge {name:"system-software-update";accent:window.c.accent;width:37;height:37}Text {text:"Le prossime novità arrivano da qui";color:window.c.text;font.pixelSize:17;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap}}
                    Text {text:"In Aggiornamenti puoi scegliere controlli, download o installazione automatica dei componenti Aether. L'attivazione è facoltativa e non impone riavvii.";color:window.c.secondary;font.pixelSize:13;Layout.fillWidth:true;wrapMode:Text.WordWrap;lineHeight:1.3}
                }
            }
            GridLayout {Layout.fillWidth:true;columns:2;columnSpacing:12;rowSpacing:12
                Repeater {model:[{name:"Apri i tuoi file",detail:"Cartelle, preferiti e anteprime",icon:"system-file-manager",action:"files",page:""},{name:"Personalizza il desktop",detail:"Luce, materiali e sfondo",icon:"preferences-desktop-theme",action:"",page:"appearance"},{name:"Configura aggiornamenti",detail:"Scegli quanto automatizzare",icon:"system-software-update",action:"",page:"updates"},{name:"Esplora applicazioni",detail:"Strumenti per il tuo lavoro",icon:"applications-all",action:"",page:"apps"}]
                    delegate:Button {id:launch;required property var modelData;Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:82;padding:17;hoverEnabled:true;Accessible.name:modelData.name
                        background:GlassCard {color:launch.hovered?window.c.surfaceRaised:window.c.surface;highlighted:launch.activeFocus}
                        contentItem:RowLayout {spacing:13;IconBadge {name:launch.modelData.icon;accent:window.c.accent;Layout.preferredWidth:35;Layout.preferredHeight:35}ColumnLayout {Layout.fillWidth:true;spacing:5;Text {text:launch.modelData.name;color:window.c.text;font.pixelSize:14;font.weight:Font.DemiBold;Layout.fillWidth:true;elide:Text.ElideRight}Text {text:launch.modelData.detail;color:window.c.secondary;font.pixelSize:12;Layout.fillWidth:true;elide:Text.ElideRight}}Icon {name:"go-next";tint:window.c.tertiary;Layout.preferredWidth:14;Layout.preferredHeight:14}}
                        onClicked:if(modelData.action)backend.openAction(modelData.action);else backend.openControl(modelData.page)
                    }
                }
            }
            Text {text:"Meta + Spazio  ·  Cerca     Alt + Tab  ·  Cambia finestra     Meta + W  ·  Panoramica";color:window.c.tertiary;font.pixelSize:12;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Item {Layout.fillHeight:true}
        }
    }
    Rectangle {z:10;x:38;y:window.height-height-80;width:window.width-76;height:notice.implicitHeight+26;radius:12;color:window.c.surfaceRaised;border.width:1;border.color:backend.notificationError?window.c.amber:window.c.border;visible:backend.notification!==""
        Text {id:notice;x:14;y:13;width:parent.width-55;text:backend.notification;color:window.c.text;font.pixelSize:13;wrapMode:Text.WordWrap;textFormat:Text.PlainText}
        AButton {anchors.right:parent.right;anchors.top:parent.top;anchors.margins:6;iconName:"window-close";quiet:true;implicitWidth:28;implicitHeight:28;Accessible.name:"Chiudi messaggio";onClicked:backend.clearNotification()}
    }
    Dialog {id:operationDialog;parent:Overlay.overlay;anchors.centerIn:parent;width:Math.min(700,window.width-80);height:Math.min(480,window.height-80);modal:true;padding:24;background:GlassCard {color:window.c.surfaceRaised}
        contentItem:ColumnLayout {spacing:16
            Text {text:backend.operationTitle||"Operazione in corso";color:window.c.text;font.pixelSize:21;font.weight:Font.DemiBold;Layout.fillWidth:true;wrapMode:Text.WordWrap;textFormat:Text.PlainText}
            ProgressBar {Layout.fillWidth:true;indeterminate:backend.busy;visible:backend.busy}
            ScrollView {Layout.fillWidth:true;Layout.fillHeight:true;TextArea {readOnly:true;text:backend.operationLog||"In attesa dell'autorizzazione…";color:window.c.secondary;font.family:"monospace";font.pixelSize:12;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;background:Rectangle {color:window.c.background;radius:10}}}
            AButton {text:"Chiudi";Layout.alignment:Qt.AlignRight;onClicked:operationDialog.close()}
        }
    }
    WindowResize {targetWindow:window}
}
