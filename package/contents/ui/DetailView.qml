// =============================================================
// title:       DetailView
// description: Detail of one card, in the place of the cards, with a back button
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       in Dashboard.qml, with view = Logic.detail(...)
// =============================================================
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "translations.js" as Tr

ColumnLayout {
    id: detail
    // {title, sub, pills, sections}
    required property var view
    required property string lang
    signal back()
    spacing: 10

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        Controls.AbstractButton {
            objectName: "back"
            implicitWidth: 18
            implicitHeight: 24
            text: Tr.tr(detail.lang, "Back")
            onClicked: detail.back()
            contentItem: Text {
                text: "‹"
                color: "#aab4be"
                font.pixelSize: 20
                font.weight: Font.Bold
                verticalAlignment: Text.AlignVCenter
                horizontalAlignment: Text.AlignHCenter
            }
            Accessible.name: text
        }
        Text {
            text: detail.view.title
            textFormat: Text.PlainText
            color: "#f1f3f5"
            font.pixelSize: 15
            font.weight: Font.Bold
        }
        Text {
            text: detail.view.sub
            textFormat: Text.PlainText
            color: "#aeb6be"
            font.pixelSize: 11
            elide: Text.ElideRight
            Layout.fillWidth: true
            Layout.minimumWidth: 0
        }
        Repeater {
            model: detail.view.pills
            Pill {
                required property var modelData
                label: modelData.text
                tint: modelData.color
            }
        }
    }

    Repeater {
        model: detail.view.sections

        ColumnLayout {
            id: section
            required property var modelData
            readonly property string kind: modelData.type
            Layout.fillWidth: true
            spacing: 6

            // title of the section; a "value" shows its value on the same row
            RowLayout {
                visible: !!section.modelData.title
                Layout.fillWidth: true
                Caption {
                    text: section.modelData.title || ""
                    Layout.fillWidth: true
                }
                Text {
                    visible: section.kind === "value"
                    text: section.kind === "value" ? section.modelData.text : ""
                    textFormat: Text.PlainText
                    color: section.kind === "value" ? section.modelData.color : "#aeb6be"
                    font.pixelSize: 13
                    font.weight: Font.Bold
                }
            }

            Loader {
                Layout.fillWidth: true
                visible: active
                active: section.kind !== "value"
                sourceComponent: section.kind === "chart" ? chartSection : section.kind === "cores" ? coresSection
                    : section.kind === "ranking" ? rankingSection : section.kind === "table" ? tableSection : textSection
            }

            Component {
                id: chartSection
                Item {
                    implicitHeight: 96
                    Sparkline {
                        id: plot
                        anchors.fill: parent
                        anchors.rightMargin: 36
                        grid: true
                        points: section.modelData.points
                        tint: section.modelData.color
                        lo: section.modelData.lo
                        hi: section.modelData.hi
                        Text {
                            visible: plot.points.length < 2
                            anchors.centerIn: parent
                            text: section.modelData.empty
                            color: "#aeb6be"
                            font.pixelSize: 11
                        }
                    }
                    Repeater {
                        model: section.modelData.labels
                        Text {
                            required property string modelData
                            required property int index
                            anchors.right: parent.right
                            y: index * 42 - (index === 0 ? 3 : 0)
                            text: modelData
                            color: "#9aa4ae"
                            font.pixelSize: 10
                        }
                    }
                }
            }

            Component {
                id: coresSection
                GridLayout {
                    id: cores
                    readonly property int count: section.modelData.values.length
                    columns: Math.max(1, Math.min(count, Math.floor((width + 8) / 44)))
                    columnSpacing: 8
                    rowSpacing: 8
                    Repeater {
                        model: section.modelData.values
                        Rectangle {
                            id: core
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            implicitHeight: 38
                            radius: 5
                            color: "#3a4148"
                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: Math.max(3, 38 * core.modelData.pct / 100)
                                radius: 2
                                color: core.modelData.color
                                opacity: core.modelData.pct > 30 ? 0.6 : 1
                            }
                            Text {
                                anchors.centerIn: parent
                                text: core.modelData.text
                                color: "#e8ecef"
                                font.pixelSize: 10
                            }
                        }
                    }
                }
            }

            Component {
                id: rankingSection
                ColumnLayout {
                    spacing: 8
                    Text {
                        visible: section.modelData.rows.length === 0
                        text: section.modelData.empty
                        color: "#aeb6be"
                        font.pixelSize: 11
                    }
                    Repeater {
                        model: section.modelData.rows
                        RowLayout {
                            id: program
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 10
                            Text {
                                text: program.modelData.name
                                textFormat: Text.PlainText
                                color: "#e8ecef"
                                font.pixelSize: 11
                                elide: Text.ElideRight
                                Layout.preferredWidth: 90
                                Layout.maximumWidth: 90
                            }
                            Rectangle {
                                id: programTrack
                                Layout.fillWidth: true
                                implicitHeight: 5
                                radius: 2.5
                                color: "#3a4148"
                                Rectangle {
                                    width: programTrack.width * program.modelData.frac
                                    height: 5
                                    radius: 2.5
                                    color: "#4fb3c8"
                                }
                            }
                            Text {
                                text: program.modelData.text
                                textFormat: Text.PlainText
                                color: "#aeb6be"
                                font.pixelSize: 11
                                horizontalAlignment: Text.AlignRight
                                Layout.preferredWidth: 52
                            }
                        }
                    }
                }
            }

            // columns of the same width, the first one a little wider when there are many
            Component {
                id: tableSection
                ColumnLayout {
                    id: table
                    readonly property bool headed: section.modelData.header.length > 0
                    readonly property var lines: (headed ? [section.modelData.header.map(t => ({text: t, color: "#9aa4ae"}))] : [])
                        .concat(section.modelData.rows)
                    spacing: 4
                    Repeater {
                        model: table.lines
                        RowLayout {
                            id: line
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            spacing: 8
                            Repeater {
                                model: line.modelData
                                Text {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumWidth: 0
                                    text: modelData.text
                                    textFormat: Text.PlainText
                                    color: modelData.color
                                    font.pixelSize: table.headed && line.index === 0 ? 10 : 11
                                    font.weight: table.headed && line.index === 0 ? Font.DemiBold : Font.Normal
                                    wrapMode: Text.Wrap
                                }
                            }
                        }
                    }
                }
            }

            Component {
                id: textSection
                Text {
                    text: section.modelData.text || ""
                    textFormat: Text.PlainText
                    color: "#aeb6be"
                    font.pixelSize: 11
                    wrapMode: Text.Wrap
                }
            }
        }
    }
}
