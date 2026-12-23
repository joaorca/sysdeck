"""Fictitious data of a desktop computer, in the format of sysdeck_data.py, for the tests and the images."""
import copy

NOW = 1795867200  # 2026-11-28 12:00:00 UTC, the clock of the images
GIB = 1024 ** 3


def disk(device, temp, **changes):
    entry = {"device": device, "serial": f"DEMO-{device.upper()}", "temp": temp, "hours": 12000, "failing": False,
             "updated": NOW - 300, "reallocated": 0, "pending": 0, "grownFrom": None, "grewNow": False, "out": False,
             "spare": False}
    entry.update(changes)
    return entry


NORMAL = {
    "uptime": 23880,
    "cpu": {"usage": 7, "cores": [9, 3, 2, 14, 1, 6], "coreCount": 6, "threads": 12, "model": "Ryzen 5 7600",
            "temp": 55, "pressure": 0,
            "programs": [{"name": "Firefox", "pct": 2.4}, {"name": "Plasma", "pct": 0.8},
                         {"name": "Konsole", "pct": 0.5}, {"name": "Dolphin", "pct": 0.3},
                         {"name": "VS Code", "pct": 0.2}]},
    "memory": {"total": int(31.2 * GIB), "used": int(6.1 * GIB), "pct": 19.6, "swapTotal": 8 * GIB, "swapUsed": 0,
               "pressure": 0,
               "programs": [{"name": "Firefox", "bytes": int(1.8 * GIB)}, {"name": "VS Code", "bytes": int(0.9 * GIB)},
                            {"name": "Plasma", "bytes": int(0.4 * GIB)}]},
    "gpu": {"name": "RTX 4060", "usage": 6, "memUsed": int(0.9 * GIB), "memTotal": 8 * GIB, "temp": 48, "watts": 14},
    "disks": {"mounts": [{"mount": "/", "total": 200 * GIB, "used": 74 * GIB, "free": 126 * GIB, "pct": 37},
                         {"mount": "/storage", "total": 3700 * GIB, "used": 2250 * GIB, "free": 1450 * GIB,
                          "pct": 61}],
              "hasNvme": True, "nvmeTemp": 43, "read": 1.4 * 1024 ** 2, "write": 0.3 * 1024 ** 2},
    "raid": {"arrays": [{"name": "md0", "level": "raid5", "state": "clean", "mount": "/storage", "expected": 4,
                         "active": 4, "action": "idle", "progress": None, "disksError": None,
                         "disks": [disk("sda", 38), disk("sdb", 40, reallocated=24), disk("sdc", 39),
                                   disk("sdd", 37)]}]},
    "system": {"os": "Fedora 45", "failed": {"units": []}, "updates": {"count": 12, "readAt": NOW - 3 * 3600},
               "reboot": {"needed": False, "packages": []}},
    "net": {"online": True, "down": 2.1 * 1024 ** 2, "up": 0.3 * 1024 ** 2},
    "vpn": {"up": True, "name": "wg0"},
    "mouse": {"pct": 60},
    "battery": None,
    "backup": {"time": NOW - 8 * 86400},
}


def normal():
    return copy.deepcopy(NORMAL)


def problems():
    """A hot processor, an array with a disk out, a full disk, a failed service and a restart pending."""
    data = normal()
    data["cpu"].update(temp=91, usage=96)
    data["memory"].update(pct=88, used=int(27.5 * GIB))
    data["disks"]["mounts"][0].update(used=184 * GIB, free=16 * GIB, pct=92)
    array = data["raid"]["arrays"][0]
    array.update(active=3, action="recover", progress=42.0)
    array["disks"][1].update(reallocated=40, grownFrom=24)
    array["disks"][3].update(out=True, temp=None, hours=None, reallocated=None, pending=None)
    data["system"]["failed"] = {"units": [{"name": "example-sync.service", "user": True}]}
    data["system"]["reboot"] = {"needed": True, "packages": ["kernel"]}
    data["backup"] = {"time": NOW - 60 * 86400}
    return data


def laptop():
    """No graphics card and no array, with a battery; one failed read."""
    data = normal()
    data.update(gpu=None, raid=None, mouse=None, backup=None,
                battery={"pct": 64, "status": "Discharging", "wear": 8.5, "cycles": 210})
    data["disks"]["mounts"] = data["disks"]["mounts"][:1]
    data["system"] = {"error": "RuntimeError: demo"}
    return data


def history():
    """One hour of temperatures and RAM, [[milliseconds, value]]."""
    shape = [47, 48, 47, 49, 50, 49, 52, 58, 67, 72, 74, 73, 70, 64, 59, 55, 53, 52, 51, 52, 50, 49, 50, 56, 61, 60,
             57, 55, 54, 53, 55, 56, 55, 54, 55]
    step = 3600_000 / len(shape)
    times = [NOW * 1000 - 3600_000 + int((i + 1) * step) for i in range(len(shape))]
    return {"cpu": [[t, v] for t, v in zip(times, shape)],
            "gpu": [[t, v - 7] for t, v in zip(times, shape)],
            "memory": [[t, v / 3] for t, v in zip(times, shape)]}
