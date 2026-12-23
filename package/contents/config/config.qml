// =============================================================
// title:       config
// description: Pages of the sysdeck settings dialog
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       loaded by Plasma
// =============================================================
import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.configuration
import "../ui/translations.js" as Tr

ConfigModel {
    ConfigCategory {
        name: Tr.tr(Tr.resolve(Plasmoid.configuration.language, Qt.locale().uiLanguages), "General")
        icon: "configure"
        source: "configGeneral.qml"
    }
}
