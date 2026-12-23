// =============================================================
// title:       Card
// description: One card of the widget: a part of the computer; a click opens its detail
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       delegate of Dashboard.qml, with modelData = one of Logic.cards()
// =============================================================
import QtQuick
import QtQuick.Layouts
import "logic.js" as Logic

Rectangle {
    id: card
    required property var modelData
    required property real now
    signal opened(string key)

    objectName: "card"
    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.minimumWidth: 0
    implicitHeight: 88
    radius: 10
    color: hover.hovered ? "#3d454d" : "#343b42"
    border.width: modelData.alert ? 2 : 1
    border.color: modelData.alert ? modelData.alert : "#59626b"

    RowLayout {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 9
        spacing: 9

        Rectangle {
            Layout.alignment: Qt.AlignTop
            implicitWidth: 28
            implicitHeight: 28
            radius: 7
            color: "#24504a"
            Image {
                anchors.centerIn: parent
                width: 18
                height: 18
                sourceSize: Qt.size(36, 36)
                source: "../icons/" + card.modelData.icon + ".svg"
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.alignment: Qt.AlignTop
            spacing: 5

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Text {
                    objectName: "cardName"
                    text: card.modelData.name
                    textFormat: Text.PlainText
                    color: "#f1f3f5"
                    font.pixelSize: 13
                    font.weight: Font.Bold
                }
                Text {
                    text: card.modelData.sub
                    textFormat: Text.PlainText
                    color: "#aeb6be"
                    font.pixelSize: 11
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }
                Repeater {
                    model: card.modelData.pills
                    Pill {
                        required property var modelData
                        label: modelData.text
                        tint: modelData.color
                    }
                }
            }

            Text {
                objectName: "cardError"
                visible: card.modelData.error !== ""
                text: card.modelData.error
                textFormat: Text.PlainText
                color: "#aeb6be"
                font.pixelSize: 15
                font.weight: Font.Bold
                Layout.topMargin: 8
            }

            RowLayout {
                visible: card.modelData.bars.length > 0
                Layout.fillWidth: true
                spacing: 12
                Repeater {
                    model: card.modelData.bars
                    UsageBar {
                        required property var modelData
                        bar: modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.minimumWidth: 0
                        Layout.alignment: Qt.AlignTop
                    }
                }
                ColumnLayout {
                    visible: card.modelData.spark !== null
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.minimumWidth: 0
                    Layout.alignment: Qt.AlignTop
                    spacing: 3
                    Caption {
                        text: card.modelData.spark ? card.modelData.spark.label : ""
                        Layout.fillWidth: true
                        Layout.topMargin: 3
                    }
                    Sparkline {
                        id: spark
                        Layout.fillWidth: true
                        Layout.preferredHeight: 30
                        points: card.modelData.spark ? Logic.chartPoints(card.modelData.spark.points, card.now, 60) : []
                        tint: card.modelData.spark ? card.modelData.spark.color : "#5ee0a0"
                        lo: card.modelData.spark ? card.modelData.spark.lo : 0
                        hi: card.modelData.spark ? card.modelData.spark.hi : 1
                        Text {
                            visible: spark.points.length < 2
                            text: card.modelData.spark ? card.modelData.spark.empty : ""
                            color: "#aeb6be"
                            font.pixelSize: 10
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                }
            }

            RowLayout {
                visible: card.modelData.stats.length > 0
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: card.modelData.stats
                    ColumnLayout {
                        id: column
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.minimumWidth: 0
                        spacing: 1
                        Caption {
                            text: column.modelData.label
                            Layout.fillWidth: true
                            font.letterSpacing: 0.4
                            // device names stay in lowercase
                            font.capitalization: card.modelData.plain ? Font.MixedCase : Font.AllUppercase
                        }
                        Text {
                            text: column.modelData.value
                            textFormat: Text.PlainText
                            color: column.modelData.color
                            font.pixelSize: 15
                            font.weight: Font.Bold
                        }
                        Text {
                            text: column.modelData.note
                            textFormat: Text.PlainText
                            color: "#aeb6be"
                            font.pixelSize: 10
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }
                }
            }
        }
    }

    HoverHandler {
        id: hover
        cursorShape: Qt.PointingHandCursor
    }
    TapHandler {
        onTapped: card.opened(card.modelData.key)
    }
    activeFocusOnTab: true
    Keys.onReturnPressed: card.opened(card.modelData.key)
    Keys.onSpacePressed: card.opened(card.modelData.key)
    Accessible.role: Accessible.Button
    Accessible.name: card.modelData.name
    Accessible.onPressAction: card.opened(card.modelData.key)
}
