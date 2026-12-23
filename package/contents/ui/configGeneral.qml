// =============================================================
// title:       configGeneral
// description: General page of the sysdeck settings: language, limits, mounts, ignored services, cards and backup
// author:      João R C Almeida
// created:     2026-12-23
// type:        write (widget settings, through the Plasma settings dialog)
// usage:       loaded by Plasma (contents/config/config.qml)
// =============================================================
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM
import org.kde.plasma.plasmoid
import "translations.js" as Tr

KCM.SimpleKCM {
    id: page

    // filled and read back by the Plasma settings dialog (contents/config/main.xml); the Default ones come with them
    property string cfg_language
    property string cfg_languageDefault
    property int cfg_cpuWarn
    property int cfg_cpuWarnDefault
    property int cfg_cpuCritical
    property int cfg_cpuCriticalDefault
    property int cfg_gpuWarn
    property int cfg_gpuWarnDefault
    property int cfg_gpuCritical
    property int cfg_gpuCriticalDefault
    property int cfg_nvmeWarn
    property int cfg_nvmeWarnDefault
    property int cfg_nvmeCritical
    property int cfg_nvmeCriticalDefault
    property int cfg_hddWarn
    property int cfg_hddWarnDefault
    property int cfg_hddCritical
    property int cfg_hddCriticalDefault
    property int cfg_ramWarn
    property int cfg_ramWarnDefault
    property int cfg_ramCritical
    property int cfg_ramCriticalDefault
    property int cfg_diskWarn
    property int cfg_diskWarnDefault
    property int cfg_diskCritical
    property int cfg_diskCriticalDefault
    property alias cfg_mounts: mountsField.text
    property string cfg_mountsDefault
    property alias cfg_ignoreUnits: ignoreField.text
    property string cfg_ignoreUnitsDefault
    property var cfg_hiddenCards: []
    property var cfg_hiddenCardsDefault
    property alias cfg_backupFile: backupField.text
    property string cfg_backupFileDefault
    property alias cfg_backupDays: backupBox.value
    property int cfg_backupDaysDefault

    // texts in the language the widget uses now (the saved setting)
    readonly property string lang: Tr.resolve(Plasmoid.configuration.language, Qt.locale().uiLanguages)

    function showCard(id, shown) {
        const hidden = Array.from(cfg_hiddenCards).filter(other => other !== id);
        if (!shown)
            hidden.push(id);
        cfg_hiddenCards = hidden;
    }

    Kirigami.FormLayout {
        QQC2.ComboBox {
            Kirigami.FormData.label: Tr.tr(page.lang, "Language:")
            textRole: "text"
            valueRole: "value"
            implicitContentWidthPolicy: QQC2.ComboBox.WidestText
            model: [
                { text: Tr.tr(page.lang, "System default"), value: "system" },
                { text: "English", value: "en" },
                { text: "Português (Brasil)", value: "pt_BR" }
            ]
            onActivated: page.cfg_language = currentValue
            // a new model (the texts changed language) puts the index back at 0: point it at the setting again
            onModelChanged: currentIndex = indexOfValue(page.cfg_language)
            Component.onCompleted: currentIndex = indexOfValue(page.cfg_language)
        }

        QQC2.Label {
            Kirigami.FormData.label: Tr.tr(page.lang, "Limits (yellow, red):")
            text: ""
        }

        RowLayout {
            Kirigami.FormData.label: Tr.tr(page.lang, "Processor (°C):")
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_cpuWarn; onValueModified: page.cfg_cpuWarn = value }
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_cpuCritical; onValueModified: page.cfg_cpuCritical = value }
        }

        RowLayout {
            Kirigami.FormData.label: Tr.tr(page.lang, "Graphics card (°C):")
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_gpuWarn; onValueModified: page.cfg_gpuWarn = value }
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_gpuCritical; onValueModified: page.cfg_gpuCritical = value }
        }

        RowLayout {
            Kirigami.FormData.label: Tr.tr(page.lang, "NVMe (°C):")
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_nvmeWarn; onValueModified: page.cfg_nvmeWarn = value }
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_nvmeCritical; onValueModified: page.cfg_nvmeCritical = value }
        }

        RowLayout {
            Kirigami.FormData.label: Tr.tr(page.lang, "Hard disks (°C):")
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_hddWarn; onValueModified: page.cfg_hddWarn = value }
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_hddCritical; onValueModified: page.cfg_hddCritical = value }
        }

        RowLayout {
            Kirigami.FormData.label: Tr.tr(page.lang, "RAM in use (%):")
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_ramWarn; onValueModified: page.cfg_ramWarn = value }
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_ramCritical; onValueModified: page.cfg_ramCritical = value }
        }

        RowLayout {
            Kirigami.FormData.label: Tr.tr(page.lang, "Disk space in use (%):")
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_diskWarn; onValueModified: page.cfg_diskWarn = value }
            QQC2.SpinBox { from: 1; to: 120; value: page.cfg_diskCritical; onValueModified: page.cfg_diskCritical = value }
        }

        QQC2.TextField {
            id: mountsField
            Kirigami.FormData.label: Tr.tr(page.lang, "Mount points:")
            placeholderText: Tr.tr(page.lang, "separated by commas; shown only when mounted")
        }

        QQC2.TextField {
            id: ignoreField
            Kirigami.FormData.label: Tr.tr(page.lang, "Services to ignore:")
            placeholderText: Tr.tr(page.lang, "patterns separated by commas")
        }

        QQC2.CheckBox {
            Kirigami.FormData.label: Tr.tr(page.lang, "Cards:")
            text: Tr.tr(page.lang, "Processor")
            checked: page.cfg_hiddenCards.indexOf("cpu") < 0
            onToggled: page.showCard("cpu", checked)
        }

        QQC2.CheckBox {
            text: Tr.tr(page.lang, "Memory")
            checked: page.cfg_hiddenCards.indexOf("memory") < 0
            onToggled: page.showCard("memory", checked)
        }

        QQC2.CheckBox {
            text: Tr.tr(page.lang, "Graphics card")
            checked: page.cfg_hiddenCards.indexOf("gpu") < 0
            onToggled: page.showCard("gpu", checked)
        }

        QQC2.CheckBox {
            text: Tr.tr(page.lang, "Disks")
            checked: page.cfg_hiddenCards.indexOf("disks") < 0
            onToggled: page.showCard("disks", checked)
        }

        QQC2.CheckBox {
            text: "RAID"
            checked: page.cfg_hiddenCards.indexOf("raid") < 0
            onToggled: page.showCard("raid", checked)
        }

        QQC2.CheckBox {
            text: Tr.tr(page.lang, "System")
            checked: page.cfg_hiddenCards.indexOf("system") < 0
            onToggled: page.showCard("system", checked)
        }

        QQC2.CheckBox {
            text: Tr.tr(page.lang, "Battery")
            checked: page.cfg_hiddenCards.indexOf("battery") < 0
            onToggled: page.showCard("battery", checked)
        }

        QQC2.TextField {
            id: backupField
            Kirigami.FormData.label: Tr.tr(page.lang, "Last backup file:")
            Layout.fillWidth: true
        }

        QQC2.Label {
            Layout.fillWidth: true
            text: Tr.tr(page.lang, "file whose modification date is the last backup; empty hides it")
            wrapMode: Text.Wrap
            font: Kirigami.Theme.smallFont
        }

        QQC2.SpinBox {
            id: backupBox
            Kirigami.FormData.label: Tr.tr(page.lang, "Backup turns yellow after (days):")
            from: 1
            to: 3650
        }
    }
}
