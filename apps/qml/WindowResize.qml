import QtQuick
import QtQuick.Window

Item {
    id: handles
    required property var targetWindow
    anchors.fill: parent
    z: 90
    Repeater {
        model: [
            {x:0,y:8,w:6,h:handles.height-16,e:Qt.LeftEdge,c:Qt.SizeHorCursor},
            {x:handles.width-6,y:8,w:6,h:handles.height-16,e:Qt.RightEdge,c:Qt.SizeHorCursor},
            {x:8,y:0,w:handles.width-16,h:6,e:Qt.TopEdge,c:Qt.SizeVerCursor},
            {x:8,y:handles.height-6,w:handles.width-16,h:6,e:Qt.BottomEdge,c:Qt.SizeVerCursor},
            {x:0,y:0,w:11,h:11,e:Qt.TopEdge|Qt.LeftEdge,c:Qt.SizeFDiagCursor},
            {x:handles.width-11,y:0,w:11,h:11,e:Qt.TopEdge|Qt.RightEdge,c:Qt.SizeBDiagCursor},
            {x:0,y:handles.height-11,w:11,h:11,e:Qt.BottomEdge|Qt.LeftEdge,c:Qt.SizeBDiagCursor},
            {x:handles.width-11,y:handles.height-11,w:11,h:11,e:Qt.BottomEdge|Qt.RightEdge,c:Qt.SizeFDiagCursor}
        ]
        delegate: MouseArea {
            required property var modelData
            x:modelData.x; y:modelData.y; width:modelData.w; height:modelData.h
            enabled: handles.targetWindow.visibility !== Window.Maximized
            cursorShape: modelData.c
            onPressed: handles.targetWindow.startSystemResize(modelData.e)
        }
    }
}
