.pragma library
.import "translations.js" as Tr
// =============================================================
// title:       logic
// description: Turns the output of sysdeck_data.py into cards, details, warnings, alerts and footer, as pure functions
//              that can be tested without Plasma
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       import "logic.js" as Logic, then Logic.cards(data, config, lang)
// =============================================================
//
// No root, no Plasmoid and no Date.now(): the language comes in "lang" ("en" or "pt_BR"), the clock in "now"
// (milliseconds) and the settings in "config" (makeConfig). "data" is the merge of the fast and the slow output of
// the script: a missing or null block is a part this computer does not have, {error} is a read that failed.

var GREEN = "#5ee0a0", YELLOW = "#ffce68", RED = "#ff747b", GRAY = "#aeb6be", BLUE = "#4fb3c8";
var CARD_IDS = ["cpu", "memory", "gpu", "disks", "raid", "system", "battery"];
var KINDS = ["cpu", "gpu", "nvme", "hdd", "ram", "disk"];
// [yellow, red]: degrees for the four first, percent for RAM and disk space
var DEFAULT_LIMITS = { cpu: [75, 88], gpu: [80, 87], nvme: [70, 80], hdd: [50, 58], ram: [70, 85], disk: [70, 85] };
// colors of CPU and graphics card usage: only the color, never a warning
var USAGE_LIMITS = [70, 85];
// a temperature warns after this long at the red limit or above
var SUSTAIN_MS = 60000;
// a longer hole between two readings (suspend, a stuck script) breaks "for 60 seconds in a row"; under SUSTAIN_MS,
// so that the hole alone can never make the 60 seconds
var GAP_MS = 30000;
// a warned temperature ends its occurrence only this many degrees under the red limit
var SLACK_DEGREES = 5;
// readings a little under the limit for this long break the 60 seconds; a single one does not
var DIP_MS = 5000;
// a disk temperature older than this is not shown and does not warn
var SMART_MAX_AGE = 3600;
var HISTORY_MS = 3600000;

function isNumber(value) {
    return typeof value === "number" && isFinite(value);
}

function failed(block) {
    return !!block && block.error !== undefined && block.error !== null;
}

function present(block) {
    return block !== null && block !== undefined;
}

// settings: {limits: {cpu: [yellow, red], ...}, hidden: [card id], backupDays}
function makeConfig(values) {
    var v = values || {}, limits = {};
    for (var i = 0; i < KINDS.length; i++) {
        var kind = KINDS[i], given = (v.limits || {})[kind] || [];
        var red = given[1] > 0 ? given[1] : DEFAULT_LIMITS[kind][1];
        var yellow = given[0] > 0 ? given[0] : DEFAULT_LIMITS[kind][0];
        limits[kind] = [Math.min(yellow, red), red];
    }
    return { limits: limits, hidden: v.hidden || [], backupDays: v.backupDays > 0 ? v.backupDays : 35 };
}

function level(value, limits) {
    if (!isNumber(value))
        return GRAY;
    return value >= limits[1] ? RED : value >= limits[0] ? YELLOW : GREEN;
}

// ---------------------------------------------------------------- texts of numbers

function decimal(value, digits, lang) {
    if (!isNumber(value))
        return "—";
    var text = value.toFixed(digits);
    return lang === "pt_BR" ? text.replace(".", ",") : text;
}

function percent(value) {
    return isNumber(value) ? Math.round(value) + "%" : "—";
}

function degrees(value) {
    return isNumber(value) ? Math.round(value) + "°" : "—";
}

// binary units with the short names, as df -h and free -h
function size(bytes, lang) {
    if (!isNumber(bytes))
        return "—";
    var units = ["B", "KB", "MB", "GB", "TB", "PB"], i = 0, value = bytes;
    while (value >= 1000 && i < units.length - 1) {
        value /= 1024;
        i++;
    }
    var digits = i < 2 || value >= 100 || Math.abs(value - Math.round(value)) < 0.05 ? 0 : 1;
    return decimal(value, digits, lang) + " " + units[i];
}

function rate(bytes, lang) {
    return isNumber(bytes) ? size(bytes, lang) + "/s" : "—";
}

// download and upload in MB/s, as in the footer
function netText(net, lang) {
    if (!isNumber(net.down) || !isNumber(net.up))
        return "—";
    return "↓ " + decimal(net.down / 1048576, 1, lang) + "  ↑ " + decimal(net.up / 1048576, 1, lang) + " MB/s";
}

// memory sold with the computer: the kernel reports a little less than it
function installedGb(bytes) {
    var gib = bytes / 1073741824;
    var sizes = [2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 96, 128, 192, 256, 384, 512];
    for (var i = 0; i < sizes.length; i++) {
        if (gib <= sizes[i])
            return sizes[i];
    }
    return Math.round(gib);
}

// "3 s", "12 min", "5 h" or "8 d"
function span(seconds, lang) {
    var s = Math.max(0, Math.floor(seconds));
    if (s < 60)
        return Tr.tr(lang, "%1 s", [s]);
    if (s < 3600)
        return Tr.tr(lang, "%1 min", [Math.floor(s / 60)]);
    if (s < 86400)
        return Tr.tr(lang, "%1 h", [Math.floor(s / 3600)]);
    return Tr.tr(lang, "%1 d", [Math.floor(s / 86400)]);
}

function ago(seconds, lang) {
    return Tr.tr(lang, "%1 ago", [span(seconds, lang)]);
}

function uptimeText(seconds, lang) {
    if (!isNumber(seconds))
        return "—";
    var days = Math.floor(seconds / 86400), hours = Math.floor(seconds % 86400 / 3600);
    var minutes = Math.floor(seconds % 3600 / 60);
    return days ? Tr.tr(lang, "%1 d %2 h", [days, hours]) : Tr.tr(lang, "%1 h %2 min", [hours, minutes]);
}

function backupDaysAgo(backup, now) {
    return Math.max(0, Math.floor((now / 1000 - backup.time) / 86400));
}

function daysText(days, lang) {
    return days === 0 ? Tr.tr(lang, "today") : days === 1 ? Tr.tr(lang, "1 day ago")
        : Tr.tr(lang, "%1 days ago", [days]);
}

function lastLine(text) {
    var lines = String(text === undefined || text === null ? "" : text).split("\n")
        .map(function (line) { return line.trim(); })
        .filter(function (line) { return line.length > 0; });
    return lines.length ? lines[lines.length - 1].substring(0, 200) : "";
}

// ---------------------------------------------------------------- disks and arrays

function mountName(mount, lang) {
    if (mount === "/")
        return Tr.tr(lang, "System");
    var name = String(mount).split("/").filter(function (p) { return p; }).pop() || String(mount);
    return name.charAt(0).toUpperCase() + name.slice(1);
}

function arrayTitle(array) {
    var found = /^raid(\d+)$/.exec(array.level || "");
    return found ? "RAID " + found[1] : "RAID";
}

function arrays(data) {
    return data.raid && data.raid.arrays ? data.raid.arrays : [];
}

// state of one disk of an array: {text, color}
function diskHealth(disk, lang) {
    if (disk.out)
        return { text: Tr.tr(lang, "out"), color: RED };
    if (disk.failing)
        return { text: Tr.tr(lang, "failing"), color: RED };
    if (disk.pending > 0)
        return { text: Tr.tr(lang, "%1 pending", [disk.pending]), color: YELLOW };
    if (disk.reallocated > 0)
        return { text: Tr.tr(lang, "%1 sect.", [disk.reallocated]), color: isNumber(disk.grownFrom) ? YELLOW : GRAY };
    if (!isNumber(disk.reallocated))
        return { text: Tr.tr(lang, "No data"), color: GRAY };
    return { text: Tr.tr(lang, "healthy"), color: GRAY };
}

function actionText(action, lang) {
    var known = { check: "checking", repair: "repairing", resync: "syncing", recover: "rebuilding",
        reshape: "reshaping" };
    return known.hasOwnProperty(action) ? Tr.tr(lang, known[action]) : "";
}

// "stopped", "degraded" (a disk out), "ok" or "unknown" (could not tell: never taken as healthy)
function arrayStatus(array) {
    if (array.stopped)
        return "stopped";
    if (!isNumber(array.active) || !isNumber(array.expected))
        return "unknown";
    return array.active < array.expected ? "degraded" : "ok";
}

function arrayPill(array, lang) {
    var status = arrayStatus(array);
    if (status === "stopped")
        return pill(Tr.tr(lang, "stopped"), RED);
    if (status === "unknown")
        return pill(Tr.tr(lang, "No data"), GRAY);
    return pill(array.redundant === false ? Tr.tr(lang, "%1 disks", [array.active])
        : Tr.tr(lang, "%1 of %2 disks", [array.active, array.expected]), status === "degraded" ? RED : GREEN);
}

// seconds since UDisks read the SMART data of the disk; null when unknown
function smartAge(disk, now) {
    return isNumber(disk.updated) ? Math.max(0, now / 1000 - disk.updated) : null;
}

// the temperature of a disk, or null when the reading is too old to mean anything
function diskTemp(disk, now) {
    var age = smartAge(disk, now);
    return isNumber(disk.temp) && (age === null || age <= SMART_MAX_AGE) ? disk.temp : null;
}

// ---------------------------------------------------------------- warnings

// What is wrong now, the worst first: [{key, card, color, text}]. "key" stays the same while the problem lasts.
function warnings(data, config, lang, now) {
    var list = [], limits = config.limits;
    // target: the key of the card whose detail a click on the warning opens
    function add(key, card, color, text, target) {
        list.push({ key: key, card: card, color: color, text: text, target: target || card });
    }
    temperatures(data, now).forEach(function (t) {
        if (t.value >= limits[t.kind][1])
            add("temp:" + t.id, t.card, RED,
                Tr.tr(lang, "%1 at %2", [temperatureName(t, lang), degrees(t.value)]), t.target);
    });
    arrays(data).forEach(function (a, i) {
        if (a.error)
            return;
        var status = arrayStatus(a), target = "raid:" + i;
        if (status === "stopped")
            add("raid:" + a.name, "raid", RED, Tr.tr(lang, "%1 is stopped", [arrayTitle(a)]), target);
        else if (status === "degraded")
            add("raid:" + a.name, "raid", RED,
                Tr.tr(lang, "%1: %2 of %3 disks", [arrayTitle(a), a.active, a.expected]), target);
        (a.disks || []).forEach(function (d) {
            if (d.failing)
                add("smart:" + (d.serial || d.device), "raid", RED, Tr.tr(lang, "Disk %1 is failing", [d.device]),
                    target);
            if (isNumber(d.grownFrom))
                add("sectors:" + (d.serial || d.device), "raid", YELLOW,
                    Tr.tr(lang, "Disk %1: reallocated sectors went from %2 to %3",
                        [d.device, d.grownFrom, d.reallocated]), target);
        });
    });
    if (data.disks && data.disks.mounts) {
        data.disks.mounts.forEach(function (m) {
            if (m.pct >= limits.disk[1])
                add("full:" + m.mount, "disks", RED,
                    Tr.tr(lang, "%1 is %2 full", [mountName(m.mount, lang), percent(m.pct)]));
        });
    }
    if (data.memory && data.memory.pct >= limits.ram[1])
        add("ram", "memory", RED, Tr.tr(lang, "RAM at %1", [percent(data.memory.pct)]));
    var system = data.system;
    if (system && !system.error) {
        var units = system.failed && system.failed.units;
        if (units && units.length)
            add("failed", "system", YELLOW, units.length === 1 ? Tr.tr(lang, "1 service failed: %1", [units[0].name])
                : Tr.tr(lang, "%1 services failed", [units.length]));
        if (system.reboot && system.reboot.needed)
            add("reboot", "system", YELLOW, hasKernel(system.reboot)
                ? Tr.tr(lang, "New kernel installed: restart when you can")
                : Tr.tr(lang, "Core libraries updated: restart when you can"));
    }
    if (data.backup && isNumber(data.backup.time) && backupDaysAgo(data.backup, now) > config.backupDays)
        add("backup", "", YELLOW, Tr.tr(lang, "Last backup was %1", [daysText(backupDaysAgo(data.backup, now), lang)]));
    // stable order within each color
    return list.filter(function (w) { return w.color === RED; })
        .concat(list.filter(function (w) { return w.color !== RED; }));
}

function hasKernel(reboot) {
    return (reboot.packages || []).some(function (p) { return p.indexOf("kernel") === 0; });
}

// when each warning was first seen: {key: now}; a warning that is gone is forgotten
function firstSeen(previous, list, now) {
    var next = {};
    list.forEach(function (w) {
        next[w.key] = previous && previous[w.key] !== undefined ? previous[w.key] : now;
    });
    return next;
}

// every temperature that has a fresh reading: [{id, kind, card, target, value, device}]
function temperatures(data, now) {
    var found = [];
    function add(id, kind, card, value, device, target) {
        if (isNumber(value))
            found.push({ id: id, kind: kind, card: card, target: target || card, value: value, device: device });
    }
    add("cpu", "cpu", "cpu", data.cpu && data.cpu.temp);
    add("gpu", "gpu", "gpu", data.gpu && data.gpu.temp);
    add("nvme", "nvme", "disks", data.disks && data.disks.nvmeTemp);
    arrays(data).forEach(function (a, i) {
        (a.disks || []).forEach(function (d) {
            add("hdd:" + (d.serial || d.device), "hdd", "raid", diskTemp(d, now), d.device, "raid:" + i);
        });
    });
    return found;
}

function temperatureName(t, lang) {
    if (t.kind === "cpu")
        return Tr.tr(lang, "Processor");
    if (t.kind === "gpu")
        return Tr.tr(lang, "Graphics card");
    if (t.kind === "nvme")
        return "NVMe";
    return Tr.tr(lang, "Disk %1", [t.device]);
}

// ---------------------------------------------------------------- notifications

// One notification for each occurrence, and an occurrence only ends when a good reading shows that it is over: a
// missing or failed reading changes nothing. state is the "state" of the previous call ({} at the start), kept on disk
// and shared by the copies of the widget (AlertStore.qml); returns {state, notices: [{key, title, text}]}.
// Temperatures: at the red limit or above for 60 seconds in a row, over SLACK_DEGREES under it to end. Array stopped or
// with a disk out, disk full and grown reallocated sectors: at once. The limit is part of the key, so that two copies
// with different limits do not end each other's occurrences.
function alertStep(state, data, config, lang, now) {
    var before = state || {}, next = {}, notices = [], limits = config.limits;
    function notice(key, title, text) {
        notices.push({ key: key, title: title, text: text });
    }
    Object.keys(before).forEach(function (key) { next[key] = before[key]; });
    var seen = {};
    temperatures(data, now).forEach(function (t) {
        var red = limits[t.kind][1], key = "temp:" + t.id + ":" + red;
        seen[key] = true;
        var old = before[key];
        // already warned and not over yet: nothing changes, so nothing is written to the disk
        if (old && old.sent === true && t.value >= red - SLACK_DEGREES)
            return;
        var running = !!old && now - old.last <= GAP_MS;
        if (t.value >= red) {
            var entry = { since: running ? old.since : now, last: now, sent: false };
            if (now - entry.since >= SUSTAIN_MS) {
                entry.sent = true;
                notice(key, Tr.tr(lang, "%1 is too hot", [temperatureName(t, lang)]),
                    Tr.tr(lang, "%1 for over a minute (limit %2)", [degrees(t.value), degrees(red)]));
            }
            next[key] = entry;
        } else if (old && t.value >= red - SLACK_DEGREES) {
            var low = running && isNumber(old.low) ? old.low : now;
            if (running && now - low < DIP_MS)
                next[key] = { since: old.since, last: now, sent: false, low: low };
            else
                delete next[key];
        } else {
            delete next[key];
        }
    });
    // without a reading the run of 60 seconds is broken, but a warning already sent stays sent
    Object.keys(before).forEach(function (key) {
        if (key.indexOf("temp:") === 0 && !seen[key] && !before[key].sent)
            delete next[key];
    });
    // each copy has its own slow reading, up to a minute apart: only one newer than the last one used counts, or an
    // old reading would end an occurrence and the next one would warn again (a time in the future is a clock set back)
    var readAt = data.raid ? data.raid.readAt : undefined, used = before.raidAt;
    var fresh = !isNumber(readAt) || !isNumber(used) || readAt > used || used > now / 1000 + 60;
    if (fresh && isNumber(readAt))
        next.raidAt = readAt;
    (fresh ? arrays(data) : []).forEach(function (a) {
        if (a.error)
            return;
        var key = "raid:" + a.name, status = arrayStatus(a);
        if (status === "stopped") {
            if (before[key] !== "stopped")
                notice(key, Tr.tr(lang, "%1 is stopped", [arrayTitle(a)]),
                    Tr.tr(lang, "The array %1 is not running", [a.name]));
            next[key] = "stopped";
        } else if (status === "degraded") {
            var missing = a.expected - a.active;
            if (!(before[key] >= missing))
                notice(key, Tr.tr(lang, "%1 lost a disk", [arrayTitle(a)]),
                    Tr.tr(lang, "%1 of %2 disks working", [a.active, a.expected]));
            next[key] = missing;
        } else if (status === "ok") {
            delete next[key];
        }
        (a.disks || []).forEach(function (d) {
            if (!isNumber(d.grownFrom))
                return;
            var sectors = "sectors:" + (d.serial || d.device) + ":" + d.reallocated;
            if (!before[sectors])
                notice(sectors, Tr.tr(lang, "Disk %1: more reallocated sectors", [d.device]),
                    Tr.tr(lang, "From %1 to %2", [d.grownFrom, d.reallocated]));
            next[sectors] = true;
        });
    });
    var mounts = data.disks && data.disks.mounts ? data.disks.mounts : [];
    mounts.forEach(function (m) {
        var key = "full:" + m.mount + ":" + limits.disk[1];
        if (m.pct >= limits.disk[1]) {
            if (!before[key])
                notice(key, Tr.tr(lang, "%1 is almost full", [mountName(m.mount, lang)]),
                    Tr.tr(lang, "%1 used, %2 free", [percent(m.pct), size(m.free, lang)]));
            next[key] = true;
        } else if (isNumber(m.pct) && m.pct < limits.disk[1] - 1) {
            // one point of slack, so that a disk at the limit does not warn again and again
            delete next[key];
        }
    });
    return { state: next, notices: notices };
}

// ---------------------------------------------------------------- cards

// usageOnly: the color says how busy, not that something is wrong; it does not color the border of the card
function bar(label, pct, limits, note, usageOnly) {
    return { label: label, pct: isNumber(pct) ? pct : null, text: percent(pct),
        color: !isNumber(pct) || pct < 0.5 ? GRAY : level(pct, limits), note: note, usageOnly: usageOnly === true };
}

function pill(text, color) {
    return { text: text, color: color };
}

function stat(label, value, color, note) {
    return { label: label, value: value, color: color, note: note };
}

function card(id, icon, name, lang) {
    return { id: id, icon: icon, name: name, sub: "", alert: "", pills: [], bars: [], stats: [], spark: null,
        error: "", plain: false };
}

function broken(c, block, lang) {
    c.error = Tr.tr(lang, "No data");
    c.detail = String(block.error);
    return c;
}

function cpuCard(data, config, lang, history) {
    var b = data.cpu, c = card("cpu", "cpu", Tr.tr(lang, "Processor"), lang);
    if (failed(b))
        return broken(c, b, lang);
    c.sub = b.model || "";
    c.pills = [pill(degrees(b.temp), level(b.temp, config.limits.cpu))];
    var first = (b.programs || [])[0];
    c.bars = [bar(Tr.tr(lang, "Usage"), b.usage, USAGE_LIMITS,
        first ? first.name + ", " + percent(first.pct) : "", true)];
    c.spark = { label: Tr.tr(lang, "Temperature"), points: (history || {}).cpu || [], lo: 30, hi: 90,
        color: level(b.temp, config.limits.cpu),
        empty: isNumber(b.temp) ? Tr.tr(lang, "Collecting…") : Tr.tr(lang, "No data") };
    return c;
}

function memoryCard(data, config, lang) {
    var b = data.memory, c = card("memory", "mem", Tr.tr(lang, "Memory"), lang);
    if (failed(b))
        return broken(c, b, lang);
    c.sub = installedGb(b.total) + " GB";
    var first = (b.programs || [])[0];
    c.bars = [bar("RAM", b.pct, config.limits.ram, first ? first.name + ", " + size(first.bytes, lang) : "")];
    if (b.swapTotal > 0)
        c.bars.push(bar("Swap", 100 * b.swapUsed / b.swapTotal, config.limits.ram,
            Tr.tr(lang, "%1 of %2", [size(b.swapUsed, lang), size(b.swapTotal, lang)])));
    return c;
}

function gpuCard(data, config, lang) {
    var b = data.gpu, c = card("gpu", "gpu", Tr.tr(lang, "Graphics card"), lang);
    if (failed(b))
        return broken(c, b, lang);
    c.sub = b.name || "";
    c.pills = [pill(degrees(b.temp), level(b.temp, config.limits.gpu))];
    var memory = isNumber(b.memUsed) && b.memTotal > 0 ? 100 * b.memUsed / b.memTotal : null;
    c.bars = [bar(Tr.tr(lang, "Usage"), b.usage, USAGE_LIMITS,
            !isNumber(b.usage) ? "" : b.usage < 10 ? Tr.tr(lang, "Idle") : Tr.tr(lang, "In use"), true),
        bar(Tr.tr(lang, "Memory"), memory, USAGE_LIMITS,
            memory === null ? "" : Tr.tr(lang, "%1 of %2", [size(b.memUsed, lang), size(b.memTotal, lang)]), true)];
    return c;
}

function disksCard(data, config, lang) {
    var b = data.disks, c = card("disks", "disk", Tr.tr(lang, "Disks"), lang);
    if (failed(b))
        return broken(c, b, lang);
    var kinds = [];
    if (b.hasNvme)
        kinds.push("NVMe");
    if (arrays(data).length)
        kinds.push("RAID");
    c.sub = kinds.join(Tr.tr(lang, " and "));
    if (b.hasNvme)
        c.pills = [pill("NVMe " + degrees(b.nvmeTemp), level(b.nvmeTemp, config.limits.nvme))];
    c.bars = (b.mounts || []).slice(0, 2).map(function (m) {
        return bar(mountName(m.mount, lang), m.pct, config.limits.disk,
            m.error ? Tr.tr(lang, "No data") : Tr.tr(lang, "%1 free", [size(m.free, lang)]));
    });
    return c;
}

function raidCard(array, index, config, lang, now) {
    var c = card("raid", "raid", "RAID", lang);
    c.key = "raid:" + index;
    if (failed(array))
        return broken(c, array, lang);
    c.name = arrayTitle(array);
    c.plain = true;
    var action = actionText(array.action, lang);
    c.sub = action ? action + (isNumber(array.progress) ? " " + decimal(array.progress, 0, lang) + "%" : "")
        : array.mount || array.name;
    c.pills = [arrayPill(array, lang)];
    c.stats = (array.disks || []).map(function (d) {
        var health = diskHealth(d, lang);
        var temp = diskTemp(d, now);
        return stat(d.device, degrees(temp), level(temp, config.limits.hdd), health.text);
    });
    return c;
}

function systemCard(data, lang, now) {
    var b = data.system, c = card("system", "sys", Tr.tr(lang, "System"), lang);
    if (failed(b))
        return broken(c, b, lang);
    c.sub = b.os || "";
    var updates = b.updates, units = b.failed, reboot = b.reboot;
    // without dnf (null) the two columns about packages are left out
    if (updates)
        c.stats.push(updates.error ? stat(Tr.tr(lang, "Updates"), "—", GRAY, Tr.tr(lang, "No data"))
            : stat(Tr.tr(lang, "Updates"), String(updates.count), GRAY,
                isNumber(updates.readAt) ? Tr.tr(lang, "read %1", [ago(now / 1000 - updates.readAt, lang)]) : ""));
    if (units)
        c.stats.push(units.error ? stat(Tr.tr(lang, "Failures"), "—", GRAY, Tr.tr(lang, "No data"))
            : stat(Tr.tr(lang, "Failures"), String(units.units.length), units.units.length ? YELLOW : GREEN,
                units.units.length === 1 ? Tr.tr(lang, "service") : Tr.tr(lang, "services")));
    if (reboot)
        c.stats.push(reboot.error ? stat(Tr.tr(lang, "Restart"), "—", GRAY, Tr.tr(lang, "No data"))
            : stat(Tr.tr(lang, "Restart"), reboot.needed ? Tr.tr(lang, "Yes") : Tr.tr(lang, "No"),
                reboot.needed ? YELLOW : GREEN,
                !reboot.needed ? "" : hasKernel(reboot) ? Tr.tr(lang, "new kernel") : Tr.tr(lang, "libraries")));
    return c;
}

function batteryStatus(status, lang) {
    var known = { "Charging": "Charging", "Discharging": "On battery", "Full": "Full", "Not charging": "Plugged in" };
    return known.hasOwnProperty(status) ? Tr.tr(lang, known[status]) : "";
}

function batteryCard(data, lang) {
    var b = data.battery, c = card("battery", "battery", Tr.tr(lang, "Battery"), lang);
    if (failed(b))
        return broken(c, b, lang);
    var charge = bar(Tr.tr(lang, "Charge"), b.pct, USAGE_LIMITS, batteryStatus(b.status, lang));
    // here less is worse
    charge.color = !isNumber(b.pct) ? GRAY : b.pct <= 10 ? RED : b.pct <= 25 ? YELLOW : GREEN;
    c.bars = [charge];
    if (isNumber(b.wear))
        c.bars.push(bar(Tr.tr(lang, "Wear"), b.wear, [20, 40], Tr.tr(lang, "of the design capacity")));
    return c;
}

// the color of the border: the worst state shown on the card, "" when all is well
function worst(c, found) {
    var colors = found.filter(function (w) { return w.target === c.key; }).map(function (w) { return w.color; });
    c.bars.forEach(function (b) {
        if (!b.usageOnly)
            colors.push(b.color);
    });
    c.pills.concat(c.stats).forEach(function (p) { colors.push(p.color); });
    return colors.indexOf(RED) >= 0 ? RED : colors.indexOf(YELLOW) >= 0 ? YELLOW : "";
}

// the cards of this computer, in a fixed order; a part it does not have, or a hidden card, is left out
function cards(data, config, lang, now, history) {
    var list = [];
    if (present(data.cpu))
        list.push(cpuCard(data, config, lang, history));
    if (present(data.memory))
        list.push(memoryCard(data, config, lang));
    if (present(data.gpu))
        list.push(gpuCard(data, config, lang));
    if (present(data.disks))
        list.push(disksCard(data, config, lang));
    if (failed(data.raid))
        list.push(broken(card("raid", "raid", "RAID", lang), data.raid, lang));
    else
        arrays(data).forEach(function (a, i) { list.push(raidCard(a, i, config, lang, now)); });
    if (present(data.system))
        list.push(systemCard(data, lang, now));
    if (present(data.battery))
        list.push(batteryCard(data, lang));
    var found = warnings(data, config, lang, now);
    list.forEach(function (c) {
        c.key = c.key || c.id;
        c.alert = worst(c, found);
    });
    return list.filter(function (c) { return config.hidden.indexOf(c.id) < 0; });
}

// ---------------------------------------------------------------- footer and compact form

// [{label, value, color}]; a part that does not exist is left out
function footer(data, config, lang, now) {
    var list = [];
    function add(label, block, make) {
        if (!present(block))
            return;
        if (failed(block))
            list.push({ label: label, value: Tr.tr(lang, "No data"), color: GRAY });
        else {
            var made = make(block);
            list.push({ label: label, value: made[0], color: made[1] });
        }
    }
    add(Tr.tr(lang, "Internet"), data.net, function (n) {
        return n.online ? [netText(n, lang), GREEN] : [Tr.tr(lang, "offline"), YELLOW];
    });
    add("VPN", data.vpn, function (v) {
        return v.up ? [Tr.tr(lang, "on"), GREEN] : [Tr.tr(lang, "off"), GRAY];
    });
    var device = data.mouse, label = "Mouse";
    if (present(device) && !failed(device) && device.mouse === false)
        label = device.name || Tr.tr(lang, "Device");
    add(label, device, function (m) {
        return [percent(m.pct), m.pct <= 10 ? RED : m.pct <= 25 ? YELLOW : GREEN];
    });
    add("Backup", data.backup, function (b) {
        var days = backupDaysAgo(b, now);
        return [daysText(days, lang), days > config.backupDays ? YELLOW : GREEN];
    });
    return list;
}

// the blocks of the panel: [{key, label, text, pct, color, temp, tempColor}]
function compactItems(data, config, lang) {
    var list = [];
    function add(key, label, pct, limits, temp, tempLimits) {
        list.push({ key: key, label: label, text: percent(pct), pct: isNumber(pct) ? pct : null,
            color: !isNumber(pct) ? GRAY : level(pct, limits),
            temp: tempLimits ? degrees(temp) : "", tempColor: tempLimits ? level(temp, tempLimits) : GRAY });
    }
    var cpu = data.cpu || {}, memory = data.memory || {};
    add("cpu", "CPU", cpu.usage, USAGE_LIMITS, cpu.temp, config.limits.cpu);
    add("ram", "RAM", memory.pct, config.limits.ram);
    if (present(data.gpu))
        add("gpu", "GPU", data.gpu.usage, USAGE_LIMITS, data.gpu.temp, config.limits.gpu);
    return list;
}

// ---------------------------------------------------------------- warning strip and readings

// The texts in order, joined by " · ", as many whole ones as fit in the width, then "+N"; the first one is always
// there. measure(text) is the width of a text on screen.
function fitWarnings(texts, width, measure) {
    for (var count = texts.length; count > 0; count--) {
        var text = texts.slice(0, count).join(" · ") + (count < texts.length ? "  +" + (texts.length - count) : "");
        if (count === 1 || measure(text) <= width)
            return text;
    }
    return "";
}

var FAST_BLOCKS = ["cpu", "memory", "gpu", "disks", "net", "vpn", "mouse", "battery"];
var SLOW_BLOCKS = ["raid", "system", "backup"];

// old values must not pass for current ones: every block that was there becomes a failed read
function staleSample(sample, names) {
    var next = {};
    Object.keys(sample).forEach(function (key) {
        next[key] = names.indexOf(key) >= 0 && present(sample[key]) ? { error: "no new reading" } : sample[key];
    });
    return next;
}

function quote(text) {
    return "'" + String(text).replace(/'/g, "'\\''") + "'";
}

// command line of a reading; "--name=value", so that a value starting with "-" is not taken as an option. A script
// that hangs is killed after "limit" seconds.
// settings: {helper, instance, mounts, ignore, backup}
function readCommand(mode, settings, force, limit) {
    function list(text) {
        var found = String(text).split(",").map(function (t) { return t.trim(); })
            .filter(function (t) { return t.length > 0; });
        // an empty list still passes one empty value, so that the script does not fall back to its default
        return found.length ? found : [""];
    }
    var parts = ["timeout", "-k", "5", String(limit), "python3", quote(settings.helper), mode,
        quote("--instance=" + settings.instance)];
    if (mode === "fast") {
        list(settings.mounts).forEach(function (m) { parts.push(quote("--mount=" + m)); });
    } else {
        list(settings.ignore).forEach(function (p) { parts.push(quote("--ignore=" + p)); });
        parts.push(quote("--backup=" + String(settings.backup).trim()));
        if (force)
            parts.push("--force");
    }
    return parts.join(" ");
}

// ---------------------------------------------------------------- history and details

// samples [[milliseconds, value]] of the last hour, kept only in memory
function pushSample(samples, value, now) {
    var list = (samples || []).filter(function (s) { return now - s[0] <= HISTORY_MS && s[0] <= now; });
    if (isNumber(value))
        list.push([now, value]);
    return list;
}

// points [[0..1 along the hour, value]] for a chart that ends at "now", at most "count" of them (averaged)
function chartPoints(samples, now, count) {
    var list = samples || [];
    if (list.length < 2)
        return [];
    // until there is an hour of history, the chart covers what there is
    var start = Math.max(now - HISTORY_MS, list[0][0]);
    var width = Math.max(1, now - start);
    var buckets = [], n = count || 120;
    list.forEach(function (s) {
        var i = Math.min(n - 1, Math.max(0, Math.floor((s[0] - start) / width * n)));
        var b = buckets[i] || (buckets[i] = { x: 0, v: 0, n: 0 });
        b.x += (s[0] - start) / width;
        b.v += s[1];
        b.n++;
    });
    return buckets.filter(function (b) { return !!b; })
        .map(function (b) { return [Math.max(0, Math.min(1, b.x / b.n)), b.v / b.n]; });
}

function chart(title, samples, now, lo, hi, color, unit, lang) {
    var points = chartPoints(samples, now, 120);
    points.forEach(function (p) {
        lo = Math.min(lo, Math.floor(p[1] / 10) * 10);
        hi = Math.max(hi, Math.ceil(p[1] / 10) * 10);
    });
    return { type: "chart", title: title, points: points, lo: lo, hi: hi, color: color,
        labels: [hi + unit, Math.round((hi + lo) / 2) + unit, lo + unit], empty: Tr.tr(lang, "Collecting…") };
}

function cell(text, color) {
    return { text: text, color: color || "#e8ecef" };
}

function table(title, header, rows) {
    return { type: "table", title: title, header: header, rows: rows };
}

function ranking(rows, value, lang) {
    var max = rows.reduce(function (m, r) { return Math.max(m, r[value.key]); }, 0);
    return { type: "ranking", title: Tr.tr(lang, "Top programs"), empty: Tr.tr(lang, "Collecting…"),
        rows: rows.map(function (r) {
            return { name: r.name, text: value.text(r[value.key]), frac: max > 0 ? r[value.key] / max : 0 };
        }) };
}

function waiting(pressure, lang) {
    return { type: "value", title: Tr.tr(lang, "Waiting time (programs stuck in line)"),
        text: isNumber(pressure) ? decimal(pressure, pressure > 0 && pressure < 10 ? 1 : 0, lang) + "%" : "—",
        color: !isNumber(pressure) ? GRAY : pressure >= 25 ? RED : pressure >= 10 ? YELLOW : GREEN };
}

// the detail of one card: {title, sub, pills, sections}; null when the card is gone
function detail(key, data, config, lang, now, history) {
    var all = cards(data, { limits: config.limits, hidden: [], backupDays: config.backupDays }, lang, now, history);
    var c = all.filter(function (x) { return x.key === key; })[0];
    if (!c)
        return null;
    var view = { title: c.name, sub: c.sub, pills: c.pills.slice(), sections: [] }, s = view.sections;
    var h = history || {};
    if (c.error) {
        s.push({ type: "value", title: c.error, text: "", color: GRAY });
        s.push({ type: "text", text: c.detail || "" });
        return view;
    }
    if (c.id === "cpu") {
        var cpu = data.cpu;
        view.sub = [cpu.model, Tr.tr(lang, "%1 cores", [cpu.coreCount])].filter(function (x) { return x; }).join(" · ");
        view.pills = [pill(Tr.tr(lang, "usage %1", [percent(cpu.usage)]), BLUE)].concat(c.pills);
        s.push(chart(Tr.tr(lang, "Temperature, last hour"), h.cpu, now, 30, 90, level(cpu.temp, config.limits.cpu),
            "°", lang));
        s.push({ type: "cores", title: Tr.tr(lang, "Usage per core"), values: (cpu.cores || []).map(function (v) {
            return { pct: isNumber(v) ? v : 0, text: percent(v), color: level(v, USAGE_LIMITS) };
        }) });
        s.push(ranking(cpu.programs || [], { key: "pct", text: function (v) { return decimal(v, 1, lang) + "%"; } },
            lang));
        s.push(waiting(cpu.pressure, lang));
    } else if (c.id === "memory") {
        var memory = data.memory;
        view.sub = Tr.tr(lang, "%1 of %2", [size(memory.used, lang), size(memory.total, lang)]);
        view.pills = [pill("RAM " + percent(memory.pct), BLUE)];
        s.push(chart(Tr.tr(lang, "RAM, last hour"), h.memory, now, 0, 100, level(memory.pct, config.limits.ram),
            "%", lang));
        s.push(ranking(memory.programs || [], { key: "bytes", text: function (v) { return size(v, lang); } }, lang));
        s.push(waiting(memory.pressure, lang));
    } else if (c.id === "gpu") {
        var gpu = data.gpu;
        s.push(chart(Tr.tr(lang, "Temperature, last hour"), h.gpu, now, 30, 90, level(gpu.temp, config.limits.gpu),
            "°", lang));
        s.push(table("", [], [
            [cell(Tr.tr(lang, "Usage")), cell(percent(gpu.usage))],
            [cell(Tr.tr(lang, "Power draw")), cell(isNumber(gpu.watts) ? decimal(gpu.watts, 0, lang) + " W" : "—")],
            [cell(Tr.tr(lang, "Memory")), cell(Tr.tr(lang, "%1 of %2",
                [size(gpu.memUsed, lang), size(gpu.memTotal, lang)]))]]));
    } else if (c.id === "disks") {
        var disks = data.disks;
        var rows = [[cell(Tr.tr(lang, "Reading")), cell(rate(disks.read, lang))],
            [cell(Tr.tr(lang, "Writing")), cell(rate(disks.write, lang))]];
        if (disks.hasNvme)
            rows.push([cell(Tr.tr(lang, "NVMe temperature")),
                cell(degrees(disks.nvmeTemp), level(disks.nvmeTemp, config.limits.nvme))]);
        s.push(table("", [], rows));
        s.push(table(Tr.tr(lang, "Space"), ["", Tr.tr(lang, "Used"), Tr.tr(lang, "Free"), Tr.tr(lang, "Total")],
            (disks.mounts || []).map(function (m) {
                if (m.error)
                    return [cell(m.mount), cell(Tr.tr(lang, "No data"), GRAY), cell(""), cell("")];
                return [cell(m.mount), cell(size(m.used, lang) + " (" + percent(m.pct) + ")",
                    level(m.pct, config.limits.disk)), cell(size(m.free, lang)), cell(size(m.total, lang))];
            })));
    } else if (c.id === "raid") {
        var array = arrays(data)[Number(key.split(":")[1])];
        view.sub = [array.mount, array.name].filter(function (x) { return x; }).join(" · ");
        var action = actionText(array.action, lang);
        s.push({ type: "value", title: Tr.tr(lang, "Verification"),
            text: action ? action + (isNumber(array.progress) ? " " + decimal(array.progress, 1, lang) + "%" : "")
                : Tr.tr(lang, "none running"), color: action ? BLUE : GRAY });
        view.pills = [arrayPill(array, lang)];
        s.push(table("", [Tr.tr(lang, "Disk"), Tr.tr(lang, "Temp."), Tr.tr(lang, "Hours"), Tr.tr(lang, "Realloc."),
            Tr.tr(lang, "Pending"), Tr.tr(lang, "State"), Tr.tr(lang, "Read")], (array.disks || []).map(function (d) {
                var health = diskHealth(d, lang), temp = diskTemp(d, now), age = smartAge(d, now);
                return [cell(d.device), cell(degrees(temp), level(temp, config.limits.hdd)),
                    cell(isNumber(d.hours) ? String(d.hours) : "—"),
                    cell(isNumber(d.reallocated) ? String(d.reallocated) : "—"),
                    cell(isNumber(d.pending) ? String(d.pending) : "—"), cell(health.text, health.color),
                    cell(age === null ? "—" : ago(age, lang), GRAY)];
            })));
        s.push(table(Tr.tr(lang, "Serial numbers"), [], (array.disks || []).map(function (d) {
            return [cell(d.device), cell(d.serial || "—", GRAY)];
        })));
        if (array.disksError)
            s.push({ type: "text", text: Tr.tr(lang, "No data") + ": " + array.disksError });
    } else if (c.id === "system") {
        var system = data.system, units = system.failed, updates = system.updates, reboot = system.reboot;
        var names = !units || units.error ? [[cell(Tr.tr(lang, "No data"), GRAY)]]
            : !units.units.length ? [[cell(Tr.tr(lang, "No failed services"), GREEN)]]
            : units.units.map(function (u) {
                return [cell(u.name + (u.user ? " (" + Tr.tr(lang, "user") + ")" : ""), YELLOW)];
            });
        s.push(table(Tr.tr(lang, "Failed services"), [], names));
        var list = [];
        if (updates)
            list.push([cell(Tr.tr(lang, "Updates")), cell(updates.error ? Tr.tr(lang, "No data")
                : isNumber(updates.readAt)
                    ? Tr.tr(lang, "%1, read %2", [updates.count, ago(now / 1000 - updates.readAt, lang)])
                    : String(updates.count))]);
        if (reboot)
            list.push([cell(Tr.tr(lang, "Restart")), cell(reboot.error ? Tr.tr(lang, "No data")
                : !reboot.needed ? Tr.tr(lang, "No")
                : Tr.tr(lang, "Yes") + (reboot.packages.length ? ": " + reboot.packages.join(", ") : ""))]);
        list.push([cell(Tr.tr(lang, "Up for")), cell(uptimeText(data.uptime, lang))]);
        s.push(table("", [], list));
    } else if (c.id === "battery") {
        var battery = data.battery;
        s.push(table("", [], [
            [cell(Tr.tr(lang, "Charge")), cell(percent(battery.pct))],
            [cell(Tr.tr(lang, "State")), cell(batteryStatus(battery.status, lang) || "—")],
            [cell(Tr.tr(lang, "Wear")), cell(isNumber(battery.wear) ? decimal(battery.wear, 1, lang) + "%" : "—")],
            [cell(Tr.tr(lang, "Cycles")), cell(isNumber(battery.cycles) ? String(battery.cycles) : "—")]]));
    }
    return view;
}
