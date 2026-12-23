// =============================================================
// title:       Sparkline
// description: Filled line chart of a history
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       points = [[x from 0 to 1, value]], lo and hi = values at the bottom and at the top
// =============================================================
import QtQuick

Canvas {
    id: chart
    property var points: []
    property color tint: "#5ee0a0"
    property real lo: 0
    property real hi: 100
    // horizontal lines at each quarter
    property bool grid: false

    onPointsChanged: requestPaint()
    onTintChanged: requestPaint()
    onLoChanged: requestPaint()
    onHiChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    onPaint: {
        const context = getContext("2d"), w = width, h = height, list = points || [];
        context.reset();
        if (grid) {
            context.strokeStyle = "#3a4148";
            context.lineWidth = 1;
            for (let q = 0; q <= 4; q++) {
                const line = Math.round(q * (h - 1) / 4) + 0.5;
                context.beginPath();
                context.moveTo(0, line);
                context.lineTo(w, line);
                context.stroke();
            }
        }
        if (list.length < 2)
            return;
        const x = p => p[0] * w;
        const y = p => h - 2 - (Math.max(lo, Math.min(hi, p[1])) - lo) / (hi - lo) * (h - 4);
        context.beginPath();
        context.moveTo(x(list[0]), y(list[0]));
        for (let i = 1; i < list.length; i++)
            context.lineTo(x(list[i]), y(list[i]));
        context.strokeStyle = tint;
        context.lineWidth = 1.5;
        context.stroke();
        context.lineTo(x(list[list.length - 1]), h);
        context.lineTo(x(list[0]), h);
        context.closePath();
        context.fillStyle = Qt.rgba(tint.r, tint.g, tint.b, 0.16);
        context.fill();
    }
}
