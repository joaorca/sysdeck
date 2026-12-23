// =============================================================
// title:       Dashboard
// description: The whole content of the widget: header, warning strip, cards or one detail, and footer
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       in the fullRepresentation of main.qml and in tests/check-qml.py
// =============================================================
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "translations.js" as Tr
import "logic.js" as Logic

ColumnLayout {
    id: dashboard
    // the merged output of sysdeck_data.py, the settings (Logic.makeConfig) and the history of the last hour
    required property var sample
    required property var config
    required property var history
    required property string lang
    required property real now
    property bool running: false
    property string errorMessage: ""
    property real updatedAt: 0
    // key of the card shown in detail; "" shows the cards
    property string detailKey: ""
    // when each warning was first seen
    property var seen: ({})
    signal refreshRequested()

    readonly property var warnings: Logic.warnings(sample, config, lang, now)
    readonly property var cardList: Logic.cards(sample, config, lang, now, history)
    readonly property var detailData: detailKey ? Logic.detail(detailKey, sample, config, lang, now, history) : null
    readonly property var footerList: Logic.footer(sample, config, lang, now)
    // height of everything without scrolling
    readonly property real wantedHeight: (detailData ? (detailLoader.item ? detailLoader.item.implicitHeight : 0)
        : header.implicitHeight + (strip.visible ? strip.implicitHeight + spacing : 0) + grid.implicitHeight
          + (foot.visible ? foot.implicitHeight + spacing : 0) + spacing)

    spacing: 8

    Header {
        id: header
        objectName: "header"
        visible: !dashboard.detailData
        Layout.fillWidth: true
        lang: dashboard.lang
        now: dashboard.now
        running: dashboard.running
        warnings: dashboard.warnings
        errorMessage: dashboard.errorMessage
        updatedAt: dashboard.updatedAt
        onRefreshRequested: dashboard.refreshRequested()
    }

    Text {
        visible: dashboard.errorMessage.length > 0
        text: dashboard.errorMessage
        textFormat: Text.PlainText
        color: "#ff8080"
        wrapMode: Text.Wrap
        font.pixelSize: 12
        Layout.fillWidth: true
    }

    // warnings in words: only when something is wrong. A click opens the detail of the first one that has a card
    Rectangle {
        id: strip
        objectName: "strip"
        readonly property var first: dashboard.warnings.length ? dashboard.warnings[0] : null
        readonly property color tint: first ? first.color : "#ffce68"
        readonly property real age: first && dashboard.seen[first.key] !== undefined
            ? (dashboard.now - dashboard.seen[first.key]) / 1000 : 0
        // width left for the texts; from the strip and not from the text itself, whose width would depend on the result
        readonly property real room: width - 20 - (age >= 60 ? ageText.implicitWidth + 8 : 0) - 2
        function open() {
            const found = dashboard.warnings.find(w => w.target !== "");
            if (found) dashboard.detailKey = found.target;
        }
        visible: first !== null && !dashboard.detailData
        Layout.fillWidth: true
        implicitHeight: Math.max(30, words.implicitHeight + 12)
        radius: 8
        color: Qt.rgba(tint.r, tint.g, tint.b, 0.12)
        border.width: 1
        border.color: Qt.rgba(tint.r, tint.g, tint.b, 0.5)
        FontMetrics {
            id: metrics
            font: words.font
        }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            spacing: 8
            Text {
                id: words
                objectName: "stripText"
                text: Logic.fitWarnings(dashboard.warnings.map(w => w.text), strip.room,
                    t => metrics.advanceWidth(t))
                textFormat: Text.PlainText
                color: strip.tint
                font.pixelSize: 11
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
                Layout.fillWidth: true
                Layout.preferredWidth: 0
            }
            Text {
                id: ageText
                visible: strip.age >= 60
                text: Logic.ago(strip.age, dashboard.lang)
                color: "#aeb6be"
                font.pixelSize: 10
            }
        }
        HoverHandler {
            id: stripHover
            cursorShape: Qt.PointingHandCursor
        }
        TapHandler {
            onTapped: strip.open()
        }
        Accessible.role: Accessible.Button
        Accessible.name: words.text
        Accessible.onPressAction: strip.open()
        Controls.ToolTip.visible: stripHover.hovered
        Controls.ToolTip.text: dashboard.warnings.map(w => w.text).join("\n")
    }

    Controls.ScrollView {
        id: scroll
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        contentWidth: availableWidth
        contentHeight: dashboard.detailData ? detailLoader.implicitHeight : grid.implicitHeight
        Controls.ScrollBar.horizontal.policy: Controls.ScrollBar.AlwaysOff

        Item {
            width: scroll.availableWidth
            implicitHeight: scroll.contentHeight

            // cards of at least 290 px: the number of columns follows the width of the widget
            GridLayout {
                id: grid
                objectName: "grid"
                visible: !dashboard.detailData
                width: parent.width
                // the cards share the height that is left, all alike
                height: Math.max(implicitHeight, scroll.availableHeight)
                columns: Math.max(1, Math.floor((width + 8) / 298))
                columnSpacing: 8
                rowSpacing: 8
                Repeater {
                    model: dashboard.cardList
                    Card {
                        now: dashboard.now
                        Layout.preferredWidth: (grid.width - (grid.columns - 1) * 8) / grid.columns
                        Layout.maximumWidth: (grid.width - (grid.columns - 1) * 8) / grid.columns
                        onOpened: key => dashboard.detailKey = key
                    }
                }
            }

            Loader {
                id: detailLoader
                width: parent.width
                active: dashboard.detailData !== null
                sourceComponent: DetailView {
                    view: dashboard.detailData || ({title: "", sub: "", pills: [], sections: []})
                    lang: dashboard.lang
                    onBack: dashboard.detailKey = ""
                }
            }
        }
    }

    Rectangle {
        id: foot
        objectName: "footer"
        visible: dashboard.footerList.length > 0 && !dashboard.detailData
        Layout.fillWidth: true
        implicitHeight: items.implicitHeight + 12
        radius: 10
        color: "#2a3036"
        border.width: 1
        border.color: "#454d55"
        GridLayout {
            id: items
            x: 12
            y: 6
            width: parent.width - 24
            columns: width >= 360 ? 4 : 2
            columnSpacing: 8
            rowSpacing: 4
            Repeater {
                model: dashboard.footerList
                ColumnLayout {
                    id: entry
                    required property var modelData
                    required property int index
                    // in two columns the download and upload take a whole row when they do not fit in one
                    Layout.columnSpan: items.columns === 2 && index === 0 && items.width < 240 ? 2 : 1
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    Layout.minimumWidth: 0
                    spacing: 0
                    Caption {
                        text: entry.modelData.label
                        font.pixelSize: 9
                        font.letterSpacing: 0
                        Layout.fillWidth: true
                    }
                    Text {
                        text: entry.modelData.value
                        textFormat: Text.PlainText
                        color: entry.modelData.color
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }
            }
        }
    }
}
