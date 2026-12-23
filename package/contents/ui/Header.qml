// =============================================================
// title:       Header
// description: Title row: status dot, title, number of warnings, age of the reading and the refresh button
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       at the top of Dashboard.qml
// =============================================================
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "translations.js" as Tr
import "logic.js" as Logic

RowLayout {
    id: header
    required property string lang
    required property real now
    required property bool running
    required property var warnings
    required property string errorMessage
    required property real updatedAt
    signal refreshRequested()
    readonly property color statusColor: errorMessage || (warnings.length && Qt.colorEqual(warnings[0].color, "#ff747b")) ? "#ff747b"
        : warnings.length ? "#ffce68" : "#5ee0a0"
    spacing: 8

    Rectangle {
        implicitWidth: 9
        implicitHeight: 9
        radius: 4.5
        color: header.statusColor
    }
    Text {
        text: Tr.tr(header.lang, "Machine")
        color: "#aab4be"
        font.pixelSize: 13
        font.weight: Font.Bold
        font.capitalization: Font.AllUppercase
        font.letterSpacing: 2
    }
    Pill {
        visible: header.warnings.length > 0
        label: header.warnings.length === 1 ? Tr.tr(header.lang, "1 warning")
            : Tr.tr(header.lang, "%1 warnings", [header.warnings.length])
        tint: header.statusColor
    }
    Text {
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        horizontalAlignment: Text.AlignRight
        // whole or not at all
        opacity: width >= Math.floor(implicitWidth) ? 1 : 0
        elide: Text.ElideRight
        text: header.updatedAt ? Logic.ago((header.now - header.updatedAt) / 1000, header.lang)
            : header.running ? Tr.tr(header.lang, "Updating…") : Tr.tr(header.lang, "Loading…")
        textFormat: Text.PlainText
        color: "#8f99a3"
        font.pixelSize: 11
    }
    Controls.AbstractButton {
        id: refresh
        implicitWidth: 24
        implicitHeight: 24
        text: Tr.tr(header.lang, "Refresh now")
        opacity: header.running ? 0.4 : 1
        enabled: !header.running
        onClicked: header.refreshRequested()
        contentItem: Item {
            Image {
                anchors.centerIn: parent
                width: 16
                height: 16
                sourceSize: Qt.size(32, 32)
                source: "../icons/refresh.svg"
            }
        }
        Controls.ToolTip.visible: hovered
        Controls.ToolTip.text: text
        Accessible.name: text
    }
}
