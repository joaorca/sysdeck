// =============================================================
// title:       main
// description: Plasma 6 widget with the state of this computer: processor, memory, graphics card, disks, RAID, system and battery, with temperatures and notifications
// author:      João R C Almeida
// created:     2026-12-23
// type:        read (runs sysdeck_data.py, sends notifications)
// usage:       install package/ with kpackagetool6
// =============================================================
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.notification
import "translations.js" as Tr
import "logic.js" as Logic

PlasmoidItem {
    id: root
    // default and minimum size of the widget
    readonly property int fullWidth: 620
    readonly property int fullHeight: 430
    readonly property int minWidth: 240
    readonly property int minHeight: 300
    // width of the popup in a panel: two columns of cards plus the margins and the scroll bar
    readonly property int popupWidth: 640
    readonly property bool inPanel: Plasmoid.formFactor === PlasmaCore.Types.Horizontal
        || Plasmoid.formFactor === PlasmaCore.Types.Vertical
    width: inPanel ? undefined : fullWidth
    height: inPanel ? undefined : fullHeight
    Layout.minimumWidth: inPanel ? 0 : minWidth
    Layout.minimumHeight: inPanel ? 0 : minHeight
    preferredRepresentation: inPanel ? compactRepresentation : fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    // language of the texts: the widget setting ("system", "en" or "pt_BR"); "system" follows the Plasma language
    readonly property string lang: Tr.resolve(Plasmoid.configuration.language, Qt.locale().uiLanguages)
    readonly property var config: Logic.makeConfig({
        limits: {
            cpu: [Plasmoid.configuration.cpuWarn, Plasmoid.configuration.cpuCritical],
            gpu: [Plasmoid.configuration.gpuWarn, Plasmoid.configuration.gpuCritical],
            nvme: [Plasmoid.configuration.nvmeWarn, Plasmoid.configuration.nvmeCritical],
            hdd: [Plasmoid.configuration.hddWarn, Plasmoid.configuration.hddCritical],
            ram: [Plasmoid.configuration.ramWarn, Plasmoid.configuration.ramCritical],
            disk: [Plasmoid.configuration.diskWarn, Plasmoid.configuration.diskCritical]
        },
        hidden: Plasmoid.configuration.hiddenCards,
        backupDays: Plasmoid.configuration.backupDays
    })
    // what the script is asked to read
    readonly property string mountSetting: Plasmoid.configuration.mounts
    readonly property string ignoreSetting: Plasmoid.configuration.ignoreUnits
    readonly property string backupSetting: Plasmoid.configuration.backupFile

    // the last fast and slow readings, merged
    property var sample: ({})
    property var history: ({cpu: [], memory: [], gpu: []})
    property var seen: ({})
    property bool slowPending: false
    property bool forceSlow: false
    property string readError: ""
    readonly property string errorMessage: fast.stale || slow.stale
        ? Tr.tr(lang, "The readings stopped: no new data") + (readError ? " (" + readError + ")" : "") : readError
    property real updatedAt: 0
    property real now: Date.now()
    // false while the widget is being created: the change handlers below also run then
    property bool started: false
    readonly property string helperPath: decodeURIComponent(Qt.resolvedUrl("../code/sysdeck_data.py").toString().replace(/^file:\/\//, ""))

    toolTipMainText: ""
    toolTipSubText: ""
    onMountSettingChanged: settingsChanged()
    onIgnoreSettingChanged: settingsChanged()
    onBackupSettingChanged: settingsChanged()
    Component.onCompleted: started = true

    function command(mode, force, limit) {
        return Logic.readCommand(mode, {helper: helperPath, instance: String(Plasmoid.id), mounts: mountSetting,
            ignore: ignoreSetting, backup: backupSetting}, force, limit);
    }

    function readFast() {
        fast.command = command("fast", false, 60);
        fast.start(Date.now());
    }

    function readSlow(force) {
        if (slow.running) return;
        slow.command = command("slow", force === true, 120);
        slow.start(Date.now());
    }

    function settingsChanged() {
        if (!started) return;
        if (slow.running) slowPending = true;
        else readSlow(false);
    }

    function receive(payload) {
        const merged = Object.assign({}, sample, payload);
        delete merged.mode;
        sample = merged;
        now = Date.now();
        readError = "";
        if (payload.mode === "fast") {
            updatedAt = now;
            history = {
                cpu: Logic.pushSample(history.cpu, sample.cpu ? sample.cpu.temp : null, now),
                memory: Logic.pushSample(history.memory, sample.memory ? sample.memory.pct : null, now),
                gpu: Logic.pushSample(history.gpu, sample.gpu ? sample.gpu.temp : null, now)
            };
        }
        seen = Logic.firstSeen(seen, Logic.warnings(sample, config, lang, now), now);
        store.step(sample, config, lang, now).forEach(notify);
    }

    function failedRead(detail) {
        readError = Tr.tr(lang, "Could not read the data: %1", [Logic.lastLine(detail)]);
    }

    AlertStore {
        id: store
    }

    Reader {
        id: fast
        limit: 15000
        onLaunch: source => executable.connectSource(source)
        onCancel: source => executable.disconnectSource(source)
        onAnswered: payload => root.receive(payload)
        onFailed: detail => root.failedRead(detail)
        onStaleChanged: if (stale) root.sample = Logic.staleSample(root.sample, Logic.FAST_BLOCKS)
    }

    Reader {
        id: slow
        // one reading a minute, and dnf may take a while
        limit: 200000
        onWoke: root.readSlow(false)
        onLaunch: source => executable.connectSource(source)
        onCancel: source => executable.disconnectSource(source)
        onAnswered: payload => root.receive(payload)
        onFailed: detail => root.failedRead(detail)
        onStaleChanged: if (stale) root.sample = Logic.staleSample(root.sample, Logic.SLOW_BLOCKS)
    }

    function notify(notice) {
        // a new object for each notification: reusing one may only update an old one that is still open
        const object = notificationComponent.createObject(root, {title: notice.title, text: notice.text});
        if (object) object.sendEvent();
    }

    Component {
        id: notificationComponent
        Notification {
            componentName: "plasma_workspace"
            eventId: "notification"
            iconName: "dialog-warning"
            onClosed: destroy()
        }
    }

    Plasma5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            disconnectSource(sourceName);
            const now = Date.now();
            const wasSlow = sourceName === slow.source;
            (wasSlow ? slow : fast).answer(sourceName, data.stdout, data.stderr, now);
            if (wasSlow && root.slowPending) {
                root.slowPending = false;
                root.readSlow(false);
            }
        }
    }

    Timer {
        interval: 3000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            root.now = Date.now();
            slow.check(root.now);
            root.readFast();
        }
    }

    Timer {
        interval: 60000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.readSlow(false)
    }

    // in a panel: a click opens or closes the popup; the state is kept on press, so that the click that closes the
    // popup does not open it again
    compactRepresentation: MouseArea {
        property bool wasExpanded: false
        implicitWidth: compact.implicitWidth
        implicitHeight: compact.implicitHeight
        Layout.minimumWidth: compact.Layout.minimumWidth
        Layout.preferredWidth: compact.Layout.preferredWidth
        Layout.maximumWidth: compact.Layout.maximumWidth
        Layout.minimumHeight: compact.Layout.minimumHeight
        Layout.preferredHeight: compact.Layout.preferredHeight
        Layout.maximumHeight: compact.Layout.maximumHeight
        Layout.fillWidth: compact.Layout.fillWidth
        Layout.fillHeight: compact.Layout.fillHeight
        Accessible.role: Accessible.Button
        Accessible.name: "sysdeck"
        Accessible.description: Logic.compactItems(root.sample, root.config, root.lang)
            .map(i => i.label + " " + i.text + " " + i.temp).join(", ")
        onPressed: wasExpanded = root.expanded
        onClicked: root.expanded = !wasExpanded

        CompactView {
            id: compact
            anchors.fill: parent
            items: Logic.compactItems(root.sample, root.config, root.lang)
            vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
        }
    }

    fullRepresentation: Rectangle {
        implicitWidth: root.inPanel ? root.popupWidth : root.fullWidth
        implicitHeight: root.fullHeight
        // in a panel, also the minimum: Plasma keeps the size of the popup from its first opening
        Layout.minimumWidth: root.inPanel ? root.popupWidth : root.minWidth
        Layout.minimumHeight: root.inPanel ? root.fullHeight : root.minHeight
        color: "#ed20262b"
        radius: 18
        border.color: "#526068"
        border.width: 1

        Dashboard {
            anchors.fill: parent
            anchors.margins: 12
            sample: root.sample
            config: root.config
            history: root.history
            seen: root.seen
            lang: root.lang
            now: root.now
            running: slow.running
            errorMessage: root.errorMessage
            updatedAt: root.updatedAt
            onRefreshRequested: {
                root.readFast();
                root.readSlow(true);
            }
        }
    }
}
