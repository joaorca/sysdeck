"""Tests of package/contents/ui/logic.js and translations.js in the Qt engine of Plasma.

Runs in QJSEngine under a QCoreApplication, with the system PyQt6 (python3-pyqt6); skipped without it.
"""
import json
import re
import unittest
from pathlib import Path

import demo

UI = Path(__file__).resolve().parent.parent / "package/contents/ui"
try:
    from PyQt6.QtCore import QCoreApplication
    from PyQt6.QtQml import QJSEngine
except ImportError:
    QJSEngine = None

NOW = demo.NOW * 1000


def plain(path):
    """A library file without its QML directives."""
    return re.sub(r"^\.(pragma|import).*$", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE)


@unittest.skipIf(QJSEngine is None, "PyQt6 is not installed")
class LogicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])
        cls.engine = QJSEngine()
        functions = re.findall(r"^function (\w+)", (UI / "translations.js").read_text(encoding="utf-8"), re.MULTILINE)
        cls.js(f"var Tr = (function() {{ {plain(UI / 'translations.js')}\n return {{CATALOG: CATALOG, "
               + ", ".join(f"{name}: {name}" for name in functions) + "}; })();")
        cls.js(plain(UI / "logic.js"))

    @classmethod
    def js(cls, code):
        value = cls.engine.evaluate(code)
        if value.isError():
            raise AssertionError(f"{value.toString()} (line {value.property('lineNumber').toInt()})")
        return value

    def call(self, expression, **values):
        for name, value in values.items():
            self.js(f"var {name} = {json.dumps(value)};")
        return json.loads(self.js(f"JSON.stringify({expression})").toString())

    def cards(self, data, lang="en", config=None):
        return self.call(f"cards(d, makeConfig(c), '{lang}', {NOW}, {{}})", d=data, c=config or {})

    def warnings(self, data):
        return [w["key"] for w in self.call(f"warnings(d, makeConfig({{}}), 'en', {NOW})", d=data)]

    def test_cards_of_a_desktop(self):
        ids = [c["id"] for c in self.cards(demo.normal())]
        self.assertEqual(ids, ["cpu", "memory", "gpu", "disks", "raid", "system"])

    def test_cards_of_a_laptop(self):
        cards = self.cards(demo.laptop())
        self.assertEqual([c["id"] for c in cards], ["cpu", "memory", "disks", "system", "battery"])
        self.assertEqual({c["id"]: c["error"] for c in cards if c["error"]}, {"system": "No data"})

    def test_hidden_cards(self):
        ids = [c["id"] for c in self.cards(demo.normal(), config={"hidden": ["gpu", "raid"]})]
        self.assertEqual(ids, ["cpu", "memory", "disks", "system"])

    def test_every_detail(self):
        for data in (demo.normal(), demo.problems(), demo.laptop()):
            for card in self.cards(data):
                for lang in ("en", "pt_BR"):
                    view = self.call(f"detail(k, d, makeConfig({{}}), '{lang}', {NOW}, h)", k=card["key"], d=data,
                                     h=demo.history())
                    self.assertTrue(view["sections"], card["key"])
                    self.assertNotRegex(json.dumps(view), r"undefined|NaN")
        self.assertIsNone(self.call(f"detail('gpu', d, makeConfig({{}}), 'en', {NOW}, {{}})", d=demo.laptop()))

    def test_blocks_that_failed_or_are_empty(self):
        data = {name: {"error": "x"} for name in
                ("cpu", "memory", "gpu", "disks", "raid", "system", "battery", "net", "vpn", "mouse", "backup")}
        self.assertEqual({c["error"] for c in self.cards(data)}, {"No data"})
        self.assertEqual(self.warnings(data), [])
        self.assertEqual(self.cards({}), [])

    def test_no_warning_on_a_healthy_machine(self):
        data = demo.normal()
        data["cpu"]["usage"] = data["gpu"]["usage"] = 100
        self.assertEqual(self.warnings(data), [])

    def test_warnings(self):
        self.assertEqual(sorted(self.warnings(demo.problems())), sorted([
            "temp:cpu", "raid:md0", "full:/", "sectors:DEMO-SDB", "ram", "failed", "reboot", "backup"]))

    def test_limits_come_from_the_settings(self):
        self.js(f"var d = {json.dumps(demo.normal())};")
        keys = self.call(f"warnings(d, makeConfig({{limits: {{cpu: [40, 50]}}}}), 'en', {NOW}).map(w => w.key)")
        self.assertEqual(keys, ["temp:cpu"])

    def steps(self, sequence):
        """Runs alertStep over [(seconds, data)] and returns the titles of each step."""
        self.js("var state = {};")
        titles = []
        for seconds, data in sequence:
            self.js(f"var d = {json.dumps(data)}; var r = alertStep(state, d, makeConfig({{}}), 'en', "
                    f"{NOW + seconds * 1000}); state = r.state;")
            titles.append(self.call("r.notices.map(n => n.title)"))
        return titles

    def test_temperature_warns_after_60_seconds_once(self):
        hot, cool = demo.normal(), demo.normal()
        hot["cpu"]["temp"] = 91
        titles = self.steps([(0, hot), (30, hot), (59, hot), (60, hot), (90, hot), (120, cool), (130, hot),
                             (160, hot), (189, hot), (190, hot)])
        self.assertEqual([len(t) for t in titles], [0, 0, 0, 1, 0, 0, 0, 0, 0, 1])
        self.assertEqual(titles[3], ["Processor is too hot"])

    def test_a_pause_breaks_the_60_seconds(self):
        hot = demo.normal()
        hot["cpu"]["temp"] = 91
        self.assertEqual(self.steps([(0, hot), (3600, hot)]), [[], []])

    def test_array_full_disk_and_sectors_warn_at_once_and_once(self):
        data = demo.problems()
        data["cpu"]["temp"] = 50
        data["raid"]["arrays"][0]["disks"][1]["grewNow"] = True
        later = json.loads(json.dumps(data))
        later["raid"]["arrays"][0]["disks"][1]["grewNow"] = False
        titles = self.steps([(0, data), (3, later), (63, later), (66, data)])
        self.assertEqual(sorted(titles[0]),
                         ["Disk sdb: more reallocated sectors", "RAID 5 lost a disk", "System is almost full"])
        self.assertEqual(titles[1:], [[], [], []])

    def test_high_usage_does_not_notify(self):
        data = demo.normal()
        data["cpu"]["usage"] = data["gpu"]["usage"] = 100
        self.assertEqual(self.steps([(0, data), (90, data)]), [[], []])

    def test_footer(self):
        def labels(data):
            return [f["label"] for f in self.call(f"footer(d, makeConfig({{}}), 'en', {NOW})", d=data)]

        self.assertEqual(labels(demo.normal()), ["Internet", "VPN", "Mouse", "Backup"])
        self.assertEqual(labels(demo.laptop()), ["Internet", "VPN"])

    def test_compact_items(self):
        items = self.call("compactItems(d, makeConfig({}), 'en')", d=demo.normal())
        self.assertEqual([(i["label"], i["text"], i["temp"]) for i in items],
                         [("CPU", "7%", "55°"), ("RAM", "20%", ""), ("GPU", "6%", "48°")])
        self.assertEqual([i["label"] for i in self.call("compactItems(d, makeConfig({}), 'en')", d={})],
                         ["CPU", "RAM"])

    def test_history(self):
        samples = [[NOW - 4000_000, 1], [NOW - 3000, 2]]
        self.assertEqual(self.call(f"pushSample(s, 3, {NOW})", s=samples), [[NOW - 3000, 2], [NOW, 3]])
        self.assertEqual(self.call(f"pushSample(s, null, {NOW})", s=samples), [[NOW - 3000, 2]])
        many = [[NOW - (1200 - i) * 3000, 50] for i in range(1201)]
        points = self.call(f"chartPoints(s, {NOW}, 60)", s=many)
        self.assertLessEqual(len(points), 60)
        self.assertTrue(all(0 <= x <= 1 and v == 50 for x, v in points))

    def test_texts_of_numbers(self):
        self.assertEqual(self.call("[size(1536 * 1048576, 'pt_BR'), size(0, 'en'), installedGb(31.2 * 1073741824),"
                                   " ago(7200, 'pt_BR')]"), ["1,5 GB", "0 B", 32, "há 2 h"])


class TranslationTest(unittest.TestCase):
    def test_every_text_has_a_translation_and_every_translation_is_used(self):
        catalog = (UI / "translations.js").read_text(encoding="utf-8")
        block = catalog[catalog.index('"pt_BR": {'):catalog.index("\n    }\n};")]
        entries = re.findall(r'^        "((?:[^"\\]|\\.)*)": "((?:[^"\\]|\\.)*)",?$', block, re.MULTILINE)
        keys = {key for key, _ in entries}
        self.assertEqual(len(keys), len(entries), "a key is repeated")
        sources = "".join(p.read_text(encoding="utf-8") for p in UI.parent.rglob("*")
                          if p.suffix in (".qml", ".js") and p.name != "translations.js")
        # the first argument of Tr.tr(lang, "…")
        called = set(re.findall(r'Tr\.tr\([^"()]*(?:\([^()]*\))?[^"()]*,\s*"((?:[^"\\]|\\.)*)"', sources))
        self.assertEqual(called - keys, set(), "texts without a pt_BR translation")
        # keys chosen at run time (status of the battery, action of the array) appear as plain strings
        unused = {key for key in keys - called if f'"{key}"' not in sources}
        self.assertEqual(unused, set(), "translations that no text uses")

    def test_placeholders_match(self):
        catalog = (UI / "translations.js").read_text(encoding="utf-8")
        for key, text in re.findall(r'^        "((?:[^"\\]|\\.)*)": "((?:[^"\\]|\\.)*)",?$', catalog, re.MULTILINE):
            self.assertEqual(sorted(re.findall(r"%\d", key)), sorted(re.findall(r"%\d", text)), key)


if __name__ == "__main__":
    unittest.main()
