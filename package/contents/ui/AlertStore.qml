// =============================================================
// title:       AlertStore
// description: The warnings already sent, on disk and shared by the copies of the widget, so that each occurrence notifies once
// author:      João R C Almeida
// created:     2026-12-23
// type:        write (Qt offline storage)
// usage:       in main.qml: store.step(sample, config, lang, now) returns the notifications to send
// =============================================================
import QtQuick
import QtQuick.LocalStorage
import "logic.js" as Logic

QtObject {
    id: store
    property string name: "sysdeck"
    // used only if the database cannot be opened: the warnings then last as long as Plasma
    property var memory: ({})

    // reads the state, runs Logic.alertStep and writes it back in one transaction: every copy of the widget runs in
    // the same thread of Plasma, so only one of them sees an occurrence as new
    function step(sample, config, lang, now) {
        let notices = [];
        try {
            const database = LocalStorage.openDatabaseSync(store.name, "1.0", "sysdeck warnings", 100000);
            database.transaction(tx => {
                tx.executeSql("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, value TEXT)");
                const rows = tx.executeSql("SELECT value FROM state WHERE id = 1").rows;
                let before = {};
                const stored = rows.length ? rows.item(0).value : "{}";
                try {
                    before = JSON.parse(stored);
                } catch (error) {
                    console.warn("sysdeck: state of the warnings unreadable, starting again");
                }
                const result = Logic.alertStep(before, sample, config, lang, now);
                // a reading every few seconds: the disk is written only when something changed
                const value = JSON.stringify(result.state);
                if (value !== stored)
                    tx.executeSql("INSERT OR REPLACE INTO state (id, value) VALUES (1, ?)", [value]);
                notices = result.notices;
            });
        } catch (error) {
            console.warn("sysdeck: warnings not saved: " + error);
            const result = Logic.alertStep(store.memory, sample, config, lang, now);
            store.memory = result.state;
            notices = result.notices;
        }
        return notices;
    }
}
