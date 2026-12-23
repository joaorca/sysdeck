// =============================================================
// title:       UsageBar
// description: Label, percentage, bar and note of one value
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       in Card.qml, with bar = one of the bars of Logic.cards()
// =============================================================
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: usage
    // {label, pct, text, color, note}
    required property var bar
    readonly property real pct: typeof bar.pct === "number" ? Math.max(0, Math.min(100, bar.pct)) : 0
    spacing: 3

    RowLayout {
        Layout.fillWidth: true
        Caption {
            text: usage.bar.label
            Layout.fillWidth: true
            Layout.minimumWidth: 0
        }
        Text {
            text: usage.bar.text
            textFormat: Text.PlainText
            color: usage.bar.color
            font.pixelSize: 15
            font.weight: Font.Bold
        }
    }
    Rectangle {
        id: track
        Layout.fillWidth: true
        implicitHeight: 5
        radius: 2.5
        color: "#3a4148"
        Rectangle {
            width: track.width * usage.pct / 100
            height: track.height
            radius: 2.5
            gradient: Gradient {
                orientation: Gradient.Horizontal
                // green starts from blue; yellow and red from a darker shade of themselves
                GradientStop { position: 0; color: Qt.colorEqual(usage.bar.color, "#5ee0a0") ? "#4fb3c8" : Qt.darker(usage.bar.color, 1.3) }
                GradientStop { position: 1; color: usage.bar.color }
            }
        }
        Repeater {
            model: [0.25, 0.5, 0.75]
            Rectangle {
                required property real modelData
                x: track.width * modelData
                width: 1
                height: track.height
                color: "#20262b"
                opacity: 0.6
            }
        }
    }
    Text {
        Layout.fillWidth: true
        text: usage.bar.note
        textFormat: Text.PlainText
        color: "#aeb6be"
        font.pixelSize: 10
        elide: Text.ElideRight
    }
}
