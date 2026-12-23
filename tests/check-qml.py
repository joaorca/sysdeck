#!/usr/bin/env python3
# title:       check-qml
# description: Compiles the QML of the widget and draws it off screen to find anything cut or past an edge
# author:      João R C Almeida
# created:     2026-12-23
# type:        read (only writes the images in the output folder)
# usage:       python3 tests/check-qml.py [--lang en|pt_BR] [--demo] [--out FOLDER]
#
# No install and no Plasma: the system PyQt6 (python3-pyqt6) in offscreen mode.
# 1. Compiles every QML file of the package, with the Plasma modules.
# 2. Draws the Dashboard (the whole content of main.qml) with the data of tests/demo.py: normal, with problems, a
#    laptop with a failed read, one detail per card, and the narrowest size; then the compact form of a panel.
# 3. Fails when a text is past the edge of the widget or of its card, a card name or a value is truncated, a text shows
#    null, undefined or NaN, the normal screen needs scrolling at the default size, or Qt logs a runtime error.
# With --demo, only the images of the README, in docs/ (or --out). Only compiled, not run: the rest of main.qml
# (DataSource, timers, notifications) and the settings page.
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QT_SCALE_FACTOR", "2")
os.environ["QT_FORCE_STDERR_LOGGING"] = "1"
sys.dont_write_bytecode = True
from PyQt6.QtCore import QMetaObject, QPointF, QTimer, QUrl, qInstallMessageHandler  # noqa: E402
from PyQt6.QtGui import QFont, QGuiApplication  # noqa: E402
from PyQt6.QtQml import QQmlComponent, QQmlEngine  # noqa: E402
from PyQt6.QtQuick import QQuickView  # noqa: E402

import demo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONTENTS = ROOT / "package/contents"
UI = QUrl.fromLocalFile(str(CONTENTS / "ui")).toString()
LOGIC = QUrl.fromLocalFile(str(CONTENTS / "ui/logic.js")).toString()
RUNTIME_ERRORS = ("TypeError", "ReferenceError", "Unable to assign", "Binding loop", "Cannot read property")
BAD_TEXTS = ("null", "undefined", "NaN")
# default size of the widget (main.qml) and the minimum width
WIDTH, HEIGHT, NARROW = 620, 430, 240
runtime_errors = []


def qt_message(mode, context, message):
    bad = any(e in message for e in RUNTIME_ERRORS)
    if bad:
        runtime_errors.append(message)
    print(f"  {'RUNTIME ERROR' if bad else 'qt'}: {message}", file=sys.stderr)


def compile_all():
    good = True
    for path in sorted(CONTENTS.rglob("*.qml")):
        engine = QQmlEngine()
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(path)),
                                  QQmlComponent.CompilationMode.PreferSynchronous)
        print(f"compiling {path.relative_to(ROOT)}: {component.status().name}")
        for error in component.errors():
            print("  ", error.toString())
        good = good and component.status() == QQmlComponent.Status.Ready
    return good


def dashboard_qml(data, lang, width, height, detail):
    """The frame of fullRepresentation in main.qml around the Dashboard. height 0: as tall as its content."""
    warnings_age = 2 * 3600 * 1000
    return f"""
import QtQuick
import "{UI}"
import "{LOGIC}" as Logic
Rectangle {{
    id: frame
    width: {width}
    height: {height} > 0 ? {height} : Math.ceil(board.wantedHeight) + 24
    color: "#20262b"
    radius: 18
    border.color: "#526068"
    border.width: 1
    Dashboard {{
        id: board
        objectName: "dashboard"
        x: 12
        y: 12
        width: parent.width - 24
        height: parent.height - 24
        sample: ({json.dumps(data)})
        config: Logic.makeConfig({{}})
        history: ({json.dumps(demo.history())})
        lang: "{lang}"
        now: {demo.NOW * 1000}
        updatedAt: {demo.NOW * 1000 - 3000}
        detailKey: "{detail}"
        seen: {{
            const found = {{}};
            Logic.warnings(sample, config, lang, now).forEach(w => found[w.key] = now - {warnings_age});
            return found;
        }}
    }}
}}
"""


def compact_qml(data, lang, size, vertical):
    return f"""
import QtQuick
import "{UI}"
import "{LOGIC}" as Logic
Rectangle {{
    width: {size} > 0 && {str(vertical).lower()} ? {size} : view.length + 16
    height: {str(vertical).lower()} ? view.length + 16 : {size}
    color: "#2a3036"
    CompactView {{
        id: view
        x: {str(vertical).lower()} ? 0 : 8
        y: {str(vertical).lower()} ? 8 : 0
        width: {str(vertical).lower()} ? parent.width : length
        height: {str(vertical).lower()} ? length : parent.height
        vertical: {str(vertical).lower()}
        labelColor: "#fcfcfc"
        items: Logic.compactItems({json.dumps(data)}, Logic.makeConfig({{}}), "{lang}")
    }}
}}
"""


def visible(item):
    for child in item.childItems():
        if child.isVisible():
            yield child
            yield from visible(child)


def check(root, detail):
    """Problems of the items on screen."""
    problems = []
    for item in visible(root):
        name = item.objectName()
        text = item.property("text")
        if name == "card" or (detail and name == "dashboard"):
            for inner in visible(item):
                if inner.width() <= 0 or inner.height() <= 0:
                    continue
                corner = inner.mapToItem(item, QPointF(inner.width(), inner.height()))
                label = inner.property("text") or inner.property("label") or inner.objectName()
                if name == "card" and (corner.x() > item.width() - 8 or corner.y() > item.height() - 2):
                    problems.append(f"{label!r} past its card ({corner.x():.0f},{corner.y():.0f} in"
                                    f" {item.width():.0f}x{item.height():.0f})")
        if not isinstance(text, str) or not text:
            continue
        if any(bad in text for bad in BAD_TEXTS):
            problems.append(f"shows {text!r}")
        corner = item.mapToItem(root, QPointF(item.width(), item.height()))
        if corner.x() > root.width() - 1:
            problems.append(f"{text!r} past the right edge")
        if item.property("truncated") is True:
            problems.append(f"{text!r} is truncated")
        elif item.property("truncated") is False and item.property("contentWidth") > item.width() + 1:
            problems.append(f"{text!r} is wider than its place")
    return problems


def layout(root):
    """The dashboard: the cards share the height, all alike, down to the footer; the strip opens a detail."""
    board = next(i for i in visible(root) if i.objectName() == "dashboard")
    items = {i.objectName(): i for i in visible(board)}
    cards = [i for i in visible(board) if i.objectName() == "card"]
    bottom = max(c.mapToItem(board, QPointF(0, c.height())).y() for c in cards)
    end = items["footer"].y() if "footer" in items else board.height() + 8
    problems = []
    if end - bottom > 9:
        problems.append(f"{end - bottom:.0f} px empty under the cards")
    heights = sorted({round(c.height()) for c in cards})
    if heights[-1] - heights[0] > 1:
        problems.append(f"cards of different heights {heights}")
    if "strip" in items:
        text = items["stripText"]
        if text.property("lineCount") > 1:
            problems.append(f"the warning strip wraps: {text.property('text')!r}")
        QMetaObject.invokeMethod(items["strip"], "open")
        if not board.property("detailKey"):
            problems.append("a click on the warning strip opens no detail")
        board.setProperty("detailKey", "")
    return problems


def draw(app, source, qml_path, png_path, detail="", inspect=True, strict=True, fits=False):
    """Draws one screen; returns its problems. strict: a truncated text is a problem (not at the narrowest size)."""
    qml_path.write_text(source, encoding="utf-8")
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(qml_path)))
    if view.errors():
        return [e.toString() for e in view.errors()]
    view.show()
    found = []

    def measure():
        try:
            root = view.rootObject()
            view.resize(int(root.width()), int(root.height()))
            if inspect:
                found.extend(p for p in check(root, detail) if strict or "truncated" not in p)
            if fits:
                board = next(i for i in visible(root) if i.objectName() == "dashboard")
                if board.property("wantedHeight") > board.height() + 0.5:
                    found.append(f"needs {board.property('wantedHeight'):.0f} px, has {board.height():.0f}: scrolls")
            view.grabWindow().save(str(png_path))
            if fits:
                found.extend(layout(root))
        finally:
            app.quit()

    QTimer.singleShot(600, measure)
    app.exec()
    view.close()
    return found


def screens(lang, is_demo):
    """(name, QML, draw options)"""
    data, bad, laptop = demo.normal(), demo.problems(), demo.laptop()
    yield "screenshot", dashboard_qml(data, lang, WIDTH, HEIGHT, ""), {"fits": True}
    yield "problems", dashboard_qml(bad, lang, WIDTH, HEIGHT, ""), {"fits": True}
    yield "detail", dashboard_qml(data, lang, WIDTH, HEIGHT, "cpu"), {"detail": "cpu"}
    yield "panel", compact_qml(data, lang, 44, False), {}
    if is_demo:
        return
    yield "laptop", dashboard_qml(laptop, lang, WIDTH, 0, ""), {}
    for key in ("memory", "gpu", "disks", "raid:0", "system"):
        yield f"detail-{key.split(':')[0]}", dashboard_qml(bad, lang, WIDTH, 0, key), {"detail": key}
    yield "detail-battery", dashboard_qml(laptop, lang, WIDTH, 0, "battery"), {"detail": "battery"}
    yield "narrow", dashboard_qml(bad, lang, NARROW, 0, ""), {"strict": False}
    yield "panel-32", compact_qml(bad, lang, 32, False), {}
    yield "panel-vertical", compact_qml(bad, lang, 44, True), {}


def main():
    parser = argparse.ArgumentParser(description="Compiles the QML of the widget and draws it off screen.")
    parser.add_argument("--lang", choices=["en", "pt_BR"], default="en")
    parser.add_argument("--demo", action="store_true", help="only the images of the README, in docs/")
    parser.add_argument("--out", help="folder for the images (default: docs/ with --demo, else a temporary folder)")
    args = parser.parse_args()
    work = Path(tempfile.mkdtemp(prefix="check-qml-"))
    out = Path(args.out) if args.out else ROOT / "docs" if args.demo else work
    out.mkdir(parents=True, exist_ok=True)

    qInstallMessageHandler(qt_message)
    app = QGuiApplication(sys.argv[:1])
    app.setFont(QFont("Noto Sans"))
    compiled = compile_all()
    failures = 0
    for name, source, options in screens(args.lang, args.demo):
        problems = draw(app, source, work / f"{name}.qml", out / f"{name}.png", **options)
        print(f"{name}: {'ok' if not problems else 'FAILS'}")
        for problem in problems:
            print(f"  CHECK: {problem}")
        failures += bool(problems)
    print(f"images in {out}")
    print(f"result: {'compiles' if compiled else 'does NOT compile'}, {failures} screen(s) with problems,"
          f" {len(runtime_errors)} runtime error(s)")
    sys.exit(0 if compiled and not failures and not runtime_errors else 1)


if __name__ == "__main__":
    main()
