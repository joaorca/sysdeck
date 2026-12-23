"""One test class for each finding of the review of 0.1.0: stopped arrays, repeated warnings, two copies of the widget,
stuck readings and the rest."""
import copy
import fcntl
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import demo
import test_js
from test_data import SCRIPT, UDISKS, Base
from test_js import NOW, UI

try:
    from PyQt6.QtCore import QCoreApplication, QUrl
    from PyQt6.QtQml import QQmlComponent, QQmlEngine
except ImportError:
    QQmlEngine = None


def script_module():
    spec = importlib.util.spec_from_file_location("sysdeck_data", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hot(**temps):
    data = demo.normal()
    for block, value in temps.items():
        data[block]["temp"] = value
    return data


class Logic(test_js.LogicTest):
    """The helpers of LogicTest without running its tests again."""

    def raid(self, data):
        return [c for c in self.cards(data) if c["id"] == "raid"][0]

    def alerts(self, sequence):
        """[(seconds, data)] -> the number of notifications of each step."""
        return [len(titles) for titles in self.steps(sequence)]


for name in [n for n in vars(test_js.LogicTest) if n.startswith("test_")]:
    setattr(Logic, name, None)


class Finding1StoppedArray(Base, Logic):
    def read(self):
        return self.machine.run("slow")["raid"]

    def stop(self):
        md = self.machine.root / "sys/block/md0/md"
        (md / "degraded").unlink()
        (md / "sync_action").unlink()
        self.machine.write("sys/block/md0/md/array_state", "inactive")

    def check(self, raid, pill, warned):
        data = demo.normal()
        data["raid"] = raid
        card = self.raid(data)
        self.assertEqual(card["pills"][0], pill)
        self.assertEqual("raid:md0" in self.warnings(data), warned)
        return data

    def test_inactive_is_red_and_notifies_at_once(self):
        self.machine.raid()
        self.stop()
        raid = self.read()
        self.assertEqual((raid["arrays"][0]["stopped"], raid["arrays"][0]["active"]), (True, None))
        data = self.check(raid, {"text": "stopped", "color": "#ff747b"}, True)
        self.assertEqual(self.alerts([(0, data), (3, data)]), [1, 0])

    def test_firmware_containers_and_cleared_arrays_are_not_shown(self):
        self.machine.write("proc/mdstat", "md127 : inactive sdb[1](S) sda[0](S)\n")
        for level, array_state in (("container", "inactive"), ("", "clear")):
            self.machine.write("sys/block/md127/md/level", level)
            self.machine.write("sys/block/md127/md/array_state", array_state)
            self.assertIsNone(self.read(), array_state)

    def test_unreadable_degraded_is_no_data_not_zero(self):
        self.machine.raid()
        (self.machine.root / "sys/block/md0/md/degraded").write_text("?")
        raid = self.read()
        self.assertIsNone(raid["arrays"][0]["active"])
        self.check(raid, {"text": "No data", "color": "#aeb6be"}, False)

    def test_level_without_redundancy_needs_no_degraded(self):
        for level in ("raid0", "linear"):
            self.machine.raid()
            self.machine.write("sys/block/md0/md/level", level)
            (self.machine.root / "sys/block/md0/md/degraded").unlink(missing_ok=True)
            raid = self.read()
            self.check(raid, {"text": "4 disks", "color": "#5ee0a0"}, False)


class Finding2MissingDiskByName(Base):
    def test_udisks_failure_never_calls_a_good_disk_out(self):
        self.machine.raid()
        self.machine.run("slow")
        state = self.machine.root / "state/raid.json"
        known = json.loads(state.read_text())["members"]
        self.machine.raid(out=("sda",))
        self.machine.command("busctl", "sys.exit(1)")
        array = self.machine.run("slow")["raid"]["arrays"][0]
        self.assertEqual((array["active"], [d["out"] for d in array["disks"]]), (3, [False] * 3))
        self.assertEqual(json.loads(state.read_text())["members"], known)

    def test_members_are_never_saved_without_serials(self):
        self.machine.raid()
        self.machine.command("busctl", "sys.exit(1)")
        self.machine.run("slow")
        self.assertEqual(json.loads((self.machine.root / "state/raid.json").read_text())["members"], {})


@unittest.skipIf(QQmlEngine is None, "PyQt6 is not installed")
class Qml(unittest.TestCase):
    """Loads a QML file of the widget that has no Plasma imports."""

    def load(self, name, storage=None):
        self.app = QCoreApplication.instance() or QCoreApplication([])
        engine = QQmlEngine()
        if storage:
            engine.setOfflineStoragePath(storage)
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(UI / name)))
        item = component.create()
        self.assertIsNotNone(item, component.errorString())
        self.keep = getattr(self, "keep", []) + [(engine, component, item)]
        return engine, item


class Finding3And5SharedWarnings(Qml):
    def run_store(self, folder, seconds_list, copies=1):
        """A new engine (as after Plasma starts) with so many copies; the notifications of each call."""
        engine, _ = self.load("AlertStore.qml", folder)
        component = QQmlComponent(engine)
        ui = QUrl.fromLocalFile(str(UI)).toString()
        component.setData(f'''
import QtQml
import "{ui}"
import "{ui}/logic.js" as Logic
QtObject {{
    // Qt keeps one open connection for each database name in the process: a name for each folder
    property AlertStore one: AlertStore {{ name: "{Path(folder).name}" }}
    property AlertStore two: AlertStore {{ name: "{Path(folder).name}" }}
    function run(data, seconds, copies) {{
        return seconds.map(s => [one, two].slice(0, copies).map(
            store => store.step(JSON.parse(data), Logic.makeConfig({{}}), "en", {NOW} + s * 1000).length));
    }}
}}
'''.encode(), QUrl())
        item = component.create()
        self.assertIsNotNone(item, component.errorString())
        from PyQt6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject, Qt
        result = QMetaObject.invokeMethod(item, "run", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"),
                                          Q_ARG("QVariant", json.dumps(demo.problems())),
                                          Q_ARG("QVariant", seconds_list), Q_ARG("QVariant", copies))
        return result.toVariant() if hasattr(result, "toVariant") else result

    def test_not_again_after_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            first = self.run_store(folder, [0, 30, 60])
            self.assertGreater(sum(map(sum, first)), 0)
            self.assertEqual(self.run_store(folder, [600, 630, 660, 690]), [[0]] * 4)

    def test_only_one_copy_notifies(self):
        with tempfile.TemporaryDirectory() as folder:
            steps = self.run_store(folder, [0, 3, 30, 60, 63], copies=2)
            self.assertGreater(sum(one for one, _ in steps), 0)
            self.assertEqual(steps[0][1], 0)
            self.assertEqual([min(step) for step in steps], [0] * 5)


class RaidReadingsOfTwoCopies(Logic):
    @staticmethod
    def at(second, active):
        data = demo.normal()
        data["raid"]["arrays"][0]["active"] = active
        data["raid"]["readAt"] = NOW / 1000 + second
        return data

    def test_an_older_reading_does_not_end_the_occurrence(self):
        old, new = self.at(-39, 4), self.at(0, 3)
        sequence = [(t, d) for s in range(0, 39, 3) for t, d in ((s, new), (s + 1, old))]
        self.assertEqual(sum(self.alerts(sequence)), 1)

    def test_a_newer_reading_ends_it(self):
        sequence = [(0, self.at(0, 3)), (60, self.at(60, 4)), (120, self.at(120, 3))]
        self.assertEqual(list(self.alerts(sequence)), [1, 0, 1])


class Finding4TemperatureSlack(Logic):
    def test_state_does_not_change_after_the_warning(self):
        self.js("var state = {}")
        states = []
        for t in range(0, 300, 3):
            self.call(f"(state = alertStep(state, d, makeConfig({{}}), 'en', {NOW + t * 1000}).state, 0)",
                      d=hot(cpu=90 if t < 63 else 84))
            states.append(json.dumps(self.call("state"), sort_keys=True))
        self.assertEqual(len(set(states[22:])), 1)

    def test_a_single_reading_under_the_limit_keeps_the_count(self):
        sequence = [(t, hot(cpu=87.9 if t % 30 == 0 and t else 89)) for t in range(0, 601, 3)]
        self.assertEqual(sum(self.alerts(sequence)), 1)

    def test_occurrence_ends_only_five_degrees_under_the_red(self):
        warm, cool = hot(cpu=84), hot(cpu=82)
        sequence = [(t, hot(cpu=90)) for t in range(0, 61, 3)]
        sequence += [(t, warm) for t in range(63, 100, 3)] + [(t, hot(cpu=90)) for t in range(102, 200, 3)]
        self.assertEqual(sum(self.alerts(sequence)), 1)
        sequence += [(201, cool)] + [(t, hot(cpu=90)) for t in range(204, 300, 3)]
        self.assertEqual(sum(self.alerts(sequence)), 2)

    def test_readings_that_stay_under_break_the_count(self):
        sequence = [(t, hot(cpu=90 if t < 30 or t > 45 else 86)) for t in range(0, 91, 3)]
        self.assertEqual(sum(self.alerts(sequence)), 0)


class Finding5TwoCopies(Base):
    def test_each_copy_has_its_counters(self):
        self.machine.run("fast", "--instance=1")
        self.machine.counters(busy=120, uptime=1002.0)
        self.machine.run("fast", "--instance=2")
        self.assertEqual(self.machine.run("fast", "--instance=1")["cpu"]["usage"], 40.0)

    def test_instance_cannot_leave_the_folder(self):
        self.machine.run("fast", "--instance=../../escaped")
        self.assertEqual(sorted(p.name for p in (self.machine.root / "run").glob("*.json")), ["counters.json"])
        self.assertEqual(list(self.machine.root.glob("*escaped*")), [])

    def test_only_one_of_two_reads_sees_the_growth(self):
        self.machine.raid(sectors=168)
        self.machine.run("slow")
        for sectors in range(169, 173):
            self.machine.udisks(sectors)
            with ThreadPoolExecutor(2) as pool:
                outputs = list(pool.map(lambda i: self.machine.run("slow", f"--instance={i}"), (1, 2)))
            self.assertEqual(sum(o["raid"]["arrays"][0]["disks"][1]["grewNow"] for o in outputs), 1)


class Finding6StuckReadings(Base, Qml):
    def test_statvfs_that_hangs_gives_up(self):
        module = script_module()
        with mock.patch.object(module.os, "statvfs", lambda mount: time.sleep(5)):
            started = time.monotonic()
            with self.assertRaises(TimeoutError):
                module.space("/", 0.2)
            self.assertLess(time.monotonic() - started, 2)

    def test_a_stuck_reading_is_not_joined_by_another(self):
        folder = self.machine.root / "run"
        folder.mkdir()
        with open(folder / "fast.lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertEqual(self.machine.run("fast"), {"mode": "fast", "error": {"code": "busy"}})
        self.assertIn("cpu", self.machine.run("fast"))

    def test_watchdog(self):
        engine, reader = self.load("Reader.qml")
        launched, cancelled, failed = [], [], []
        reader.launch.connect(launched.append)
        reader.cancel.connect(cancelled.append)
        reader.failed.connect(failed.append)
        reader.setProperty("command", "read")
        from PyQt6.QtCore import Q_ARG, QMetaObject

        def call(method, *args):
            QMetaObject.invokeMethod(reader, method, *[Q_ARG("QVariant", a) for a in args])

        call("start", 1000)
        call("start", 4000)
        for tick in range(7000, 16001, 3000):
            call("check", tick)
        self.assertEqual((launched, reader.property("stale")), (["read"], False))
        call("start", 17000)
        # given up, marked stale, and a new one with another source
        self.assertEqual((cancelled, launched, reader.property("stale")), (["read"], ["read", "read # 1"], True))
        call("answer", "read", '{"mode":"fast"}', "", 17500)
        self.assertTrue(reader.property("stale"))
        call("answer", "read # 1", "", "killed", 18000)
        self.assertEqual((failed, reader.property("stale")), (["killed"], True))
        call("start", 19000)
        call("answer", "read # 1", '{"mode":"fast"}', "", 19500)
        self.assertFalse(reader.property("stale"))

    def test_a_suspended_computer_is_not_a_stuck_reading(self):
        _, reader = self.load("Reader.qml")
        woke, cancelled = [], []
        reader.woke.connect(lambda: woke.append(True))
        reader.cancel.connect(cancelled.append)
        from PyQt6.QtCore import Q_ARG, QMetaObject

        def check(now):
            QMetaObject.invokeMethod(reader, "check", Q_ARG("QVariant", now))

        QMetaObject.invokeMethod(reader, "start", Q_ARG("QVariant", 1000))
        check(4000)
        check(3604000)
        self.assertEqual((len(woke), cancelled, reader.property("stale")), (1, [], False))
        # still stuck after waking up: given up as usual
        for tick in range(3607000, 3620000, 3000):
            check(tick)
        self.assertEqual((len(woke), len(cancelled), reader.property("stale")), (1, 1, True))

    def test_stale_values_become_no_data(self):
        logic = Logic("alerts")
        Logic.setUpClass()
        data = logic.call("staleSample(d, FAST_BLOCKS)", d=demo.normal())
        errors = {c["id"] for c in logic.cards(data) if c["error"]}
        self.assertEqual(errors, {"cpu", "memory", "gpu", "disks"})


class Finding7OldSmartData(Logic):
    def test_old_temperature_is_not_shown_and_does_not_warn(self):
        data = demo.normal()
        for disk in data["raid"]["arrays"][0]["disks"]:
            disk.update(updated=demo.NOW - 7200, temp=59)
        self.assertEqual({s["value"] for s in self.raid(data)["stats"]}, {"—"})
        self.assertEqual(self.warnings(data), [])
        self.assertEqual(sum(self.alerts([(t, data) for t in range(0, 91, 3)])), 0)
        view = self.call(f"detail('raid:0', d, makeConfig({{}}), 'en', {NOW}, {{}})", d=data)
        self.assertEqual(view["sections"][1]["rows"][0][-1]["text"], "2 h ago")


class Finding8Suspend(Logic):
    def test_a_hole_never_counts_as_sixty_seconds(self):
        for hole in (60, 100, 150):
            self.assertEqual(self.alerts([(0, hot(cpu=91)), (hole, hot(cpu=91))]), [0, 0], hole)


class Finding9ReadingThatComesBack(Logic):
    def test_not_repeated_after_the_reading_was_lost(self):
        lost = demo.normal()
        lost["gpu"] = {"error": "x"}
        sequence = [(t, hot(gpu=90)) for t in range(0, 64, 3)] + [(t, lost) for t in range(66, 240, 3)]
        sequence += [(t, hot(gpu=90)) for t in range(240, 320, 3)]
        self.assertEqual(sum(self.alerts(sequence)), 1)


class Finding10Reshape(Base):
    def test_raid_disks_with_the_old_count(self):
        self.machine.raid(action="reshape")
        self.machine.write("sys/block/md0/md/raid_disks", "5 (4)")
        self.machine.write("sys/block/md0/md/degraded", "1")
        array = self.machine.run("slow")["raid"]["arrays"][0]
        self.assertEqual((array["expected"], array["active"]), (5, 4))


class Finding11TemporaryFiles(unittest.TestCase):
    def test_a_failed_write_leaves_nothing(self):
        module = script_module()
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(module.json, "dump", side_effect=OSError(28, "No space left on device")):
                with self.assertRaises(OSError):
                    module.save_json(Path(folder) / "state.json", {})
            self.assertEqual(os.listdir(folder), [])


class Finding12CpuWithoutModel(Base):
    def test_the_card_stays(self):
        self.machine.write("proc/cpuinfo", "Features : fp\n")
        cpu = self.machine.run("fast")["cpu"]
        self.assertIsNone(cpu["model"])
        self.assertEqual(cpu["temp"], 55.5)


class Finding13ValuesThatStartWithADash(Base, Logic):
    def test_command_of_the_widget_runs_with_them(self):
        self.machine.write("last", "")
        settings = {"helper": str(SCRIPT), "instance": "7", "mounts": "-x, /a b", "ignore": "-*", "backup": "-it's"}
        for mode in ("fast", "slow"):
            command = self.call(f"readCommand('{mode}', s, false, 60)", s=settings)
            self.assertIn("=-", command)
            # the same command line, in a shell, against the fake machine; only the parsing is checked
            done = subprocess.run(["/bin/sh", "-c", command + " --help"], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.machine.run("fast", "--mount=-x")["mode"], "fast")


class Finding14WirelessDevices(Base, Logic):
    def device(self, model):
        base = "sys/class/power_supply/hidpp_battery_0"
        for name, text in {"capacity": "60", "scope": "Device", "model_name": model}.items():
            self.machine.write(f"{base}/{name}", text)
        data = demo.normal()
        data["mouse"] = self.machine.run("fast")["mouse"]
        labels = [f["label"] for f in self.call(f"footer(d, makeConfig({{}}), 'en', {NOW})", d=data)]
        return data["mouse"]["mouse"], labels[2]

    def test_mice_by_model_name(self):
        for model in ("MX Anywhere 3", "MX Master 3", "USB Optical Mouse", "MX Vertical"):
            self.assertEqual(self.device(model), (True, "Mouse"), model)

    def test_other_devices_keep_their_name(self):
        for model in ("MX Keys", "Wireless Headset"):
            self.assertEqual(self.device(model), (False, model), model)


class VisualWarningStrip(Logic):
    def test_as_many_whole_texts_as_fit(self):
        def fit(width):
            return self.call(f"fitWarnings(['aaaa', 'bbbb', 'cccc'], {width}, t => t.length)")

        self.assertEqual(fit(100), "aaaa · bbbb · cccc")
        self.assertEqual(fit(16), "aaaa · bbbb  +1")
        self.assertEqual(fit(1), "aaaa  +2")

    def test_each_warning_knows_its_card(self):
        found = self.call(f"warnings(d, makeConfig({{}}), 'en', {NOW}).map(w => w.target)", d=demo.problems())
        self.assertEqual(set(found), {"cpu", "raid:0", "disks", "memory", "system", ""})


class VisualCardBorder(Logic):
    def border(self, data):
        return {c["id"]: c["alert"] for c in self.cards(data)}

    def test_the_worst_state_of_the_card(self):
        self.assertEqual(self.border(demo.problems())["memory"], "#ff747b")
        self.assertEqual(self.border(hot(cpu=80))["cpu"], "#ffce68")
        data = demo.normal()
        data["memory"]["pct"] = 75
        self.assertEqual(self.border(data)["memory"], "#ffce68")

    def test_busy_processor_has_no_border(self):
        data = demo.normal()
        data["cpu"]["usage"] = data["gpu"]["usage"] = 100
        self.assertEqual(set(self.border(data).values()), {""})


if __name__ == "__main__":
    unittest.main()
