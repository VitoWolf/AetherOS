import QtQuick

Canvas {
    id: chart
    property var values: []
    property color lineColor: backend.colors.accent
    property color gridColor: backend.colors.border
    onValuesChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onLineColorChanged: requestPaint()
    onPaint: {
        var context = getContext("2d");
        context.clearRect(0, 0, width, height);
        context.lineWidth = 1;
        context.strokeStyle = gridColor;
        context.globalAlpha = 0.45;
        for (var level = 1; level < 4; ++level) {
            context.beginPath(); context.moveTo(0, height * level / 4); context.lineTo(width, height * level / 4); context.stroke();
        }
        context.globalAlpha = 1;
        if (!values || values.length < 2) return;
        function y(value) { return height - 4 - Math.max(0, Math.min(100, Number(value))) / 100 * (height - 8); }
        var step = width / Math.max(59, values.length - 1);
        var start = width - step * (values.length - 1);
        context.beginPath();
        context.moveTo(start, height);
        for (var i = 0; i < values.length; ++i) context.lineTo(start + i * step, y(values[i]));
        context.lineTo(width, height);
        context.closePath();
        var fill = context.createLinearGradient(0, 0, 0, height);
        fill.addColorStop(0, Qt.rgba(lineColor.r, lineColor.g, lineColor.b, 0.3));
        fill.addColorStop(1, Qt.rgba(lineColor.r, lineColor.g, lineColor.b, 0.02));
        context.fillStyle = fill;
        context.fill();
        context.beginPath();
        context.moveTo(start, y(values[0]));
        for (var j = 1; j < values.length; ++j) context.lineTo(start + j * step, y(values[j]));
        context.lineWidth = 2;
        context.lineJoin = "round";
        context.strokeStyle = lineColor;
        context.stroke();
    }
}
