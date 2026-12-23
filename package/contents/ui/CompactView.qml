// =============================================================
// title:       CompactView
// description: Compact form in a panel: CPU and temperature, RAM, graphics card and temperature
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       in the compactRepresentation of main.qml, with items = Logic.compactItems(...)
// =============================================================
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Item {
    id: view
    // [{key, label, text, pct, color, temp, tempColor}]
    property var items: []
    property bool vertical: false
    property color labelColor: Kirigami.Theme.textColor
    readonly property int margin: 4
    readonly property real length: (vertical ? blocks.implicitHeight : blocks.implicitWidth) + 2 * margin

    implicitWidth: vertical ? 40 : length
    implicitHeight: vertical ? length : blocks.implicitHeight
    Layout.minimumWidth: vertical ? 0 : length
    Layout.preferredWidth: vertical ? -1 : length
    Layout.maximumWidth: vertical ? Number.POSITIVE_INFINITY : length
    Layout.minimumHeight: vertical ? length : 0
    Layout.preferredHeight: vertical ? length : -1
    Layout.maximumHeight: vertical ? length : Number.POSITIVE_INFINITY
    Layout.fillWidth: vertical
    Layout.fillHeight: !vertical

    component Value: Text {
        textFormat: Text.PlainText
        font.pixelSize: 13
        font.weight: Font.Bold
        horizontalAlignment: view.vertical ? Text.AlignHCenter : Text.AlignLeft
        fontSizeMode: view.vertical ? Text.HorizontalFit : Text.FixedSize
        minimumPixelSize: 8
    }

    Grid {
        id: blocks
        columns: view.vertical ? 1 : Math.max(1, (view.items || []).length)
        spacing: view.vertical ? 6 : 12
        x: view.vertical ? 2 : view.margin
        y: view.vertical ? view.margin : (view.height - height) / 2

        Repeater {
            model: view.items || []

            Grid {
                id: block
                objectName: "compactBlock"
                required property var modelData
                readonly property real pct: typeof modelData.pct === "number" ? Math.max(0, Math.min(100, modelData.pct)) : 0
                readonly property real blockWidth: view.width - 4
                columns: view.vertical ? 1 : 3
                columnSpacing: 6
                verticalItemAlignment: Grid.AlignVCenter

                Text {
                    objectName: "compactLabel"
                    text: block.modelData.label
                    color: view.labelColor
                    opacity: 0.7
                    font.pixelSize: 10
                    width: view.vertical ? block.blockWidth : implicitWidth
                    horizontalAlignment: view.vertical ? Text.AlignHCenter : Text.AlignLeft
                }
                Column {
                    spacing: 2
                    Value {
                        objectName: "compactValue"
                        text: block.modelData.text
                        color: block.modelData.color
                        width: view.vertical ? block.blockWidth : implicitWidth
                    }
                    Rectangle {
                        id: track
                        width: view.vertical ? Math.min(34, block.blockWidth) : 34
                        x: view.vertical ? (block.blockWidth - width) / 2 : 0
                        height: 4
                        radius: 2
                        color: "#3a4148"
                        Rectangle {
                            width: track.width * block.pct / 100
                            height: 4
                            radius: 2
                            color: block.modelData.color
                        }
                    }
                }
                Value {
                    objectName: "compactTemp"
                    visible: block.modelData.temp !== ""
                    text: block.modelData.temp
                    color: block.modelData.tempColor
                    width: view.vertical ? block.blockWidth : implicitWidth
                }
            }
        }
    }
}
