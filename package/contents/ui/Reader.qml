// =============================================================
// title:       Reader
// description: Runs one kind of reading (fast or slow) and watches it: a stuck one is given up and the data marked stale
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       in main.qml; launch and cancel go to the executable DataSource
// =============================================================
import QtQuick

QtObject {
    id: reader
    // the command, without the attempt number
    property string command: ""
    // milliseconds without a good answer after which the data is stale and a stuck reading is given up
    property real limit: 15000
    property bool running: false
    property bool stale: false
    // time of the last good answer (or of the first start) and of the reading that is running
    property real lastGood: 0
    property real startedAt: 0
    // time of the last check, called every few seconds; a longer hole is a suspended computer, not a stuck reading
    property real lastCheck: 0
    readonly property real hole: 10000
    // source of the running reading; the attempt number changes it after one is given up, so that a new one starts
    property string source: ""
    property int attempt: 0
    signal launch(string source)
    signal cancel(string source)
    signal answered(var payload)
    signal failed(string detail)
    // the computer woke up (or the clock was set): time to read again
    signal woke()

    function start(now) {
        check(now);
        if (running) return;
        if (!lastGood) lastGood = now;
        running = true;
        startedAt = now;
        source = command + (attempt ? " # " + attempt : "");
        launch(source);
    }

    function check(now) {
        const gap = lastCheck ? now - lastCheck : 0;
        lastCheck = now;
        if (gap > hole || gap < 0) {
            // the time asleep does not count
            if (lastGood) lastGood += gap;
            startedAt += gap;
            woke();
        }
        if (running && now - startedAt > limit) {
            const stuck = source;
            running = false;
            source = "";
            attempt++;
            cancel(stuck);
        }
        if (lastGood && now - lastGood > limit) stale = true;
    }

    // the answer of the DataSource; one of a reading already given up is ignored
    function answer(from, stdout, stderr, now) {
        if (from !== source) return;
        running = false;
        source = "";
        let payload = null;
        try {
            payload = JSON.parse(stdout);
        } catch (error) {
            failed(String(stderr || error));
            return;
        }
        // "busy": the previous reading is still stuck in the system
        if (payload.error) {
            failed(payload.error.code);
            return;
        }
        lastGood = now;
        stale = false;
        answered(payload);
    }
}
