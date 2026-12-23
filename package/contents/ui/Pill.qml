// =============================================================
// title:       Pill
// description: Small rounded label in one color
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       in Card.qml, Header.qml and DetailView.qml
// =============================================================
import QtQuick

Rectangle {
    id: pill
    objectName: "pill"
    property string label: ""
    property color tint: "#aeb6be"
    implicitWidth: Math.ceil(content.implicitWidth) + 12
    implicitHeight: 17
    radius: 8.5
    color: Qt.rgba(tint.r, tint.g, tint.b, 0.18)
    border.width: 1
    border.color: Qt.rgba(tint.r, tint.g, tint.b, 0.6)

    Text {
        id: content
        anchors.centerIn: parent
        text: pill.label
        textFormat: Text.PlainText
        color: pill.tint
        font.pixelSize: 10
        font.weight: Font.DemiBold
    }
}
