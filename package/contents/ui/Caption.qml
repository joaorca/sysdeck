// =============================================================
// title:       Caption
// description: Small uppercase title of a value
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       in Card.qml and DetailView.qml
// =============================================================
import QtQuick

Text {
    textFormat: Text.PlainText
    color: "#9aa4ae"
    font.pixelSize: 10
    font.weight: Font.DemiBold
    font.capitalization: Font.AllUppercase
    font.letterSpacing: 1
    elide: Text.ElideRight
}
