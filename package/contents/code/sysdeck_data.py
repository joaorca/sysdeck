#!/usr/bin/env python3
# title:       sysdeck_data
# description: Reads the state of this computer and prints it as one line of JSON for the sysdeck widget
# author:      João R C Almeida
# created:     2026-12-23
# type:        read (only writes its own counters and state files)
# usage:       python3 sysdeck_data.py fast|slow [--mount M]... [--ignore PATTERN]... [--backup FILE] [--force]
#
# Standard library only, no root. Every block of the output is independent: null when the part does not exist,
# {"error": "..."} when the read failed. No command line of a process is ever read or printed: only program names.
import argparse
import fcntl
import fnmatch
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

TOP_PROGRAMS = 5
DNF_CACHE_SECONDS = 30 * 60
DNF_ERROR_SECONDS = 5 * 60
# how long a growth of reallocated sectors stays in the output
GROWN_SECONDS = 7 * 24 * 3600
FRIENDLY = {
    "firefox": "Firefox", "plasmashell": "Plasma", "kwin_wayland": "KWin", "code": "VS Code", "chrome": "Chrome",
    "chromium-browser": "Chromium", "discord": "Discord", "konsole": "Konsole", "dolphin": "Dolphin",
    "thunderbird": "Thunderbird",
}
UDISKS = "org.freedesktop.UDisks2"
# md levels that survive a missing disk: only they have "degraded" in sysfs
REDUNDANT = ("raid1", "raid4", "raid5", "raid6", "raid10")
# battery devices that are mice, by their model name: many do not say "mouse"
MOUSE_NAMES = r"mouse|trackball|mx anywhere|mx master|mx vertical|mx ergo|mx revolution|\bg(305|502|603|703|903)\b"


def read(path):
    return Path(path).read_text(encoding="utf-8", errors="replace").strip()


def read_int(path):
    return int(read(path))


def optional(function, *args):
    """The result of function, or None when the value cannot be read."""
    try:
        return function(*args)
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.SubprocessError):
        return None


def guarded(function, *args):
    """One block of the output: a failure stays inside it."""
    try:
        return function(*args)
    except Exception as error:  # noqa: BLE001 - one broken part never takes the others down
        return {"error": f"{type(error).__name__}: {error}"[:200]}


def load_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream)
        os.replace(name, path)
    except BaseException:
        # a full disk must not leave one temporary file at each reading
        Path(name).unlink(missing_ok=True)
        raise


def lock(path, wait=True):
    """An exclusive lock on a file, held until the returned stream closes; None when busy and not waiting."""
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    stream = open(path, "a", encoding="utf-8")
    try:
        fcntl.flock(stream, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    except BlockingIOError:
        stream.close()
        return None
    return stream


def run(command, timeout, ok=(0,)):
    """(exit code, stdout) of a command in the C locale; raises when it is missing, slow or fails."""
    env = dict(os.environ, LC_ALL="C.UTF-8", LANGUAGE="C")
    done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=timeout, env=env,
                          stdin=subprocess.DEVNULL, check=False)
    if done.returncode not in ok:
        lines = [line for line in (done.stderr or done.stdout).splitlines() if line.strip()]
        raise RuntimeError(f"{command[0]} exited with {done.returncode}" + (f": {lines[-1]}" if lines else ""))
    return done.returncode, done.stdout


# ---------------------------------------------------------------- processor, memory and programs

def cpu_times(proc):
    """{"cpu": [total, idle], "cpu0": [...], ...} from /proc/stat."""
    times = {}
    for line in read(proc / "stat").splitlines():
        parts = line.split()
        if parts and parts[0].startswith("cpu"):
            values = [int(v) for v in parts[1:9]]
            times[parts[0]] = [sum(values), values[3] + values[4]]
    if "cpu" not in times:
        raise ValueError("no cpu line in /proc/stat")
    return times


def busy_pct(now, before):
    if not before:
        return None
    total, idle = now[0] - before[0], now[1] - before[1]
    if total <= 0:
        return None
    return round(max(0.0, min(100.0, 100.0 * (total - idle) / total)), 1)


def program_name(directory, comm):
    """Name of the program of a process: the executable name, never its command line."""
    target = optional(os.readlink, directory / "exe")
    name = os.path.basename(target.removesuffix(" (deleted)")) if target else ""
    # an executable called like a version ("2.1.3") says nothing
    if not name or re.fullmatch(r"[\d.\-]+", name):
        name = comm.split("/")[0]
    return FRIENDLY.get(name.lower(), name)


def processes(proc):
    """[(pid, "pid:start", cpu ticks, comm)] of every process."""
    found = []
    own = str(os.getpid())
    for entry in os.scandir(proc):
        if not entry.name.isdigit() or entry.name == own:
            continue
        try:
            with open(f"{entry.path}/stat", encoding="utf-8", errors="replace") as stream:
                text = stream.read()
            comm = text[text.index("(") + 1:text.rindex(")")]
            fields = text[text.rindex(")") + 2:].split()
            found.append((entry.name, f"{entry.name}:{fields[19]}", int(fields[11]) + int(fields[12]), comm))
        except (OSError, ValueError, IndexError):
            continue
    return found


def top(sums):
    return sorted(sums.items(), key=lambda pair: -pair[1])[:TOP_PROGRAMS]


def cpu_programs(proc, procs, before, total_delta):
    sums = {}
    for pid, key, ticks, comm in procs:
        # a process born after the previous reading has used all its ticks since then
        delta = ticks - before.get(key, 0)
        if delta <= 0:
            continue
        name = program_name(proc / pid, comm)
        sums[name] = sums.get(name, 0) + delta
    return [{"name": name, "pct": round(100.0 * ticks / total_delta, 1)} for name, ticks in top(sums)]


def memory_programs(proc):
    sums = {}
    for entry in os.scandir(proc):
        if not entry.name.isdigit() or entry.name == str(os.getpid()):
            continue
        try:
            with open(f"{entry.path}/status", encoding="utf-8", errors="replace") as stream:
                text = stream.read()
            found = re.search(r"^RssAnon:\s+(\d+) kB", text, re.MULTILINE)
            if not found:
                continue
            comm = re.search(r"^Name:\s+(.*)$", text, re.MULTILINE).group(1)
        except (OSError, AttributeError):
            continue
        name = program_name(proc / entry.name, comm)
        sums[name] = sums.get(name, 0) + int(found.group(1)) * 1024
    return [{"name": name, "bytes": size} for name, size in top(sums)]


def pressure(proc, kind):
    """Percentage of the last 10 seconds in which some task waited for the resource (PSI)."""
    found = re.search(r"^some avg10=([\d.]+)", read(proc / "pressure" / kind), re.MULTILINE)
    return float(found.group(1))


def hwmon_dirs(sys_root, names):
    for name in names:
        for directory in sorted((sys_root / "class/hwmon").glob("hwmon*")):
            if optional(read, directory / "name") == name:
                yield directory


def hwmon_temp(sys_root, names, labels):
    """Temperature in degrees of the first sensor found by chip name (never by hwmon number)."""
    for directory in hwmon_dirs(sys_root, names):
        chosen = directory / "temp1_input"
        for label in sorted(directory.glob("temp*_label")):
            if optional(read, label) in labels:
                chosen = directory / label.name.replace("_label", "_input")
                break
        value = optional(read_int, chosen)
        if value is not None:
            return round(value / 1000.0, 1)
    return None


def cpu_model(proc):
    found = re.search(r"^model name\s*:\s*(.+)$", read(proc / "cpuinfo"), re.MULTILINE)
    if not found:
        return None
    name = re.sub(r"\(R\)|\(TM\)|\bCPU\b|\bProcessor\b", "", found.group(1))
    name = re.sub(r"\s+(with|w/) .*$|\s+@.*$|^\d+(st|nd|rd|th) Gen |\b\d+-Core\b", "", name)
    return " ".join(name.replace("AMD ", "").replace("Intel ", "").split())


def core_groups(sys_root, threads):
    """Threads of each physical core, [["cpu0", "cpu8"], ...]; one per thread without the topology."""
    groups = {}
    for name in threads:
        topology = sys_root / "devices/system/cpu" / name / "topology"
        core = optional(read, topology / "core_id")
        package = optional(read, topology / "physical_package_id")
        groups.setdefault((package or "0", core) if core is not None else ("thread", name), []).append(name)
    return list(groups.values())


def read_cpu(proc, sys_root, before, after):
    times = cpu_times(proc)
    after["cpu"] = times
    old = before.get("cpu") or {}
    threads = sorted((k for k in times if k != "cpu"), key=lambda k: int(k[3:]))
    groups = core_groups(sys_root, threads)
    cores = []
    for group in groups:
        values = [busy_pct(times[t], old.get(t)) for t in group]
        values = [v for v in values if v is not None]
        cores.append(round(sum(values) / len(values), 1) if values else None)
    procs = processes(proc)
    after["procs"] = {key: ticks for _, key, ticks, _ in procs}
    total_delta = times["cpu"][0] - old["cpu"][0] if old.get("cpu") else 0
    programs = []
    if total_delta > 0 and before.get("procs") is not None:
        programs = cpu_programs(proc, procs, before["procs"], total_delta)
    return {
        "usage": busy_pct(times["cpu"], old.get("cpu")),
        "cores": cores,
        "coreCount": len(groups),
        "threads": len(threads),
        "model": optional(cpu_model, proc),
        "temp": hwmon_temp(sys_root, ("k10temp", "zenpower", "coretemp"), ("Tctl", "Package id 0")),
        "programs": programs,
        "pressure": optional(pressure, proc, "cpu"),
    }


def read_memory(proc):
    info = {key: int(value) * 1024
            for key, value in re.findall(r"^(\w+):\s+(\d+) kB", read(proc / "meminfo"), re.MULTILINE)}
    total = info["MemTotal"]
    used = total - info["MemAvailable"]
    swap_total = info.get("SwapTotal", 0)
    return {
        "total": total,
        "used": used,
        "pct": round(100.0 * used / total, 1),
        "swapTotal": swap_total,
        "swapUsed": swap_total - info.get("SwapFree", 0),
        "programs": memory_programs(proc),
        "pressure": optional(pressure, proc, "memory"),
    }


# ---------------------------------------------------------------- graphics card, disks, network

def number(text):
    try:
        return float(text)
    except ValueError:
        return None


def read_gpu(timeout):
    fields = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"
    try:
        code, output = run(["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader,nounits"], timeout,
                           ok=(0, 6))
    except FileNotFoundError:
        return None
    if "No devices were found" in output:
        return None
    parts = [p.strip() for p in (output.splitlines() or [""])[0].split(",")]
    if code or len(parts) != 6:
        raise ValueError("unexpected nvidia-smi output")
    usage, used, total, temp, watts = (number(p) for p in parts[1:])
    if all(v is None for v in (usage, used, total, temp)):
        raise ValueError("unexpected nvidia-smi output")
    return {
        "name": re.sub(r"^NVIDIA (GeForce )?", "", parts[0]),
        "usage": usage,
        "memUsed": None if used is None else int(used * 1024 * 1024),
        "memTotal": None if total is None else int(total * 1024 * 1024),
        "temp": temp,
        "watts": watts,
    }


def mounts(proc):
    """{mount point: device} from /proc/mounts."""
    found = {}
    for line in read(proc / "mounts").splitlines():
        parts = line.split()
        if len(parts) > 1:
            found[parts[1].replace("\\040", " ")] = parts[0]
    return found


def statvfs(mount, timeout):
    """os.statvfs that gives up: a hung network or FUSE mount must not stop every reading."""
    result = []

    def call():
        try:
            result.append(os.statvfs(mount))
        except OSError as error:
            result.append(error)

    thread = threading.Thread(target=call, daemon=True)
    thread.start()
    thread.join(timeout)
    if not result:
        raise TimeoutError(f"statvfs of {mount} took more than {timeout} s")
    if isinstance(result[0], OSError):
        raise result[0]
    return result[0]


def space(mount, timeout):
    stat = statvfs(mount, timeout)
    used = (stat.f_blocks - stat.f_bfree) * stat.f_frsize
    free = stat.f_bavail * stat.f_frsize
    # as df: the blocks reserved for root count neither as used nor as free, and the percentage rounds up
    return {"mount": mount, "total": stat.f_blocks * stat.f_frsize, "used": used, "free": free,
            "pct": math.ceil(100.0 * used / (used + free)) if used + free else 0}


def disk_bytes(proc, sys_root):
    """[read, written] bytes of the physical disks (md, dm and zram would count the same data twice)."""
    totals = [0, 0]
    for line in read(proc / "diskstats").splitlines():
        parts = line.split()
        if len(parts) > 9 and (sys_root / "block" / parts[2] / "device").exists():
            totals[0] += int(parts[5]) * 512
            totals[1] += int(parts[9]) * 512
    return totals


def rates(now, before, seconds):
    """Bytes per second of two counters, or None without a previous reading."""
    if not before or not seconds or seconds <= 0:
        return [None, None]
    return [round(max(0, n - b) / seconds) for n, b in zip(now, before)]


def read_disks(proc, sys_root, wanted, before, after, seconds, timeout):
    mounted = mounts(proc)
    listed = []
    for mount in wanted:
        if mount in mounted:
            entry = guarded(space, mount, timeout)
            entry["mount"] = mount
            listed.append(entry)
    counters = optional(disk_bytes, proc, sys_root)
    if counters is not None:
        after["disk"] = counters
    speed = rates(counters, before.get("disk"), seconds) if counters is not None else [None, None]
    return {
        "mounts": listed,
        "hasNvme": any(True for _ in hwmon_dirs(sys_root, ("nvme",))),
        "nvmeTemp": hwmon_temp(sys_root, ("nvme",), ("Composite",)),
        "read": speed[0],
        "write": speed[1],
    }


def read_net(proc, sys_root, before, after, seconds):
    physical = {p.name for p in (sys_root / "class/net").iterdir() if (p / "device").exists()}
    totals = [0, 0]
    for line in read(proc / "net/dev").splitlines():
        name, separator, rest = line.partition(":")
        if separator and name.strip() in physical:
            values = rest.split()
            totals[0] += int(values[0])
            totals[1] += int(values[8])
    after["net"] = totals
    down, up = rates(totals, before.get("net"), seconds)
    online = any(optional(read, sys_root / "class/net" / name / "operstate") == "up" for name in physical)
    return {"online": online, "down": down, "up": up}


def read_vpn(sys_root):
    for path in sorted((sys_root / "class/net").iterdir()):
        if re.fullmatch(r"(tun|wg)\d*|wg-.*|tailscale0", path.name):
            flags = optional(read, path / "flags")
            # IFF_UP; the operstate of a tunnel stays "unknown"
            if flags and int(flags, 16) & 1:
                return {"up": True, "name": path.name}
    return {"up": False}


def supplies(sys_root):
    directory = sys_root / "class/power_supply"
    return sorted(directory.iterdir()) if directory.is_dir() else []


def read_mouse(sys_root):
    """The battery of a wireless device; a mouse first. "mouse" is False for another device (keyboard, headset)."""
    devices = [p for p in supplies(sys_root) if optional(read, p / "scope") == "Device"
               or p.name.startswith("hidpp_battery")]
    named = [(p, optional(read, p / "model_name") or "") for p in devices]
    mice = [pair for pair in named if re.search(MOUSE_NAMES, pair[1], re.IGNORECASE)]
    chosen = mice or [pair for pair in named if (pair[0] / "capacity").exists()]
    if not chosen:
        return None
    path, name = chosen[0]
    return {"pct": read_int(path / "capacity"), "mouse": bool(mice), "name": name}


def read_battery(sys_root):
    found = [p for p in supplies(sys_root) if p.name.startswith("BAT") and optional(read, p / "scope") != "Device"]
    if not found:
        return None
    battery = found[0]
    wear = None
    for prefix in ("energy", "charge"):
        full = optional(read_int, battery / f"{prefix}_full")
        design = optional(read_int, battery / f"{prefix}_full_design")
        if full and design:
            wear = round(max(0.0, 100.0 * (1 - full / design)), 1)
            break
    return {
        "pct": read_int(battery / "capacity"),
        "status": optional(read, battery / "status"),
        "wear": wear,
        "cycles": optional(read_int, battery / "cycle_count"),
    }


def fast(options):
    proc, sys_root = options.proc, options.sys
    # one file for each copy of the widget: two copies would otherwise measure each other's interval
    counters = options.runtime_dir / f"counters{options.suffix}.json"
    before = load_json(counters)
    uptime = optional(lambda: float(read(proc / "uptime").split()[0]))
    seconds = None
    if uptime is not None and isinstance(before.get("uptime"), (int, float)):
        seconds = uptime - before["uptime"]
    # a previous reading from before a reboot says nothing
    if seconds is None or seconds <= 0:
        before = {}
    after = {"uptime": uptime}
    result = {
        "mode": "fast",
        "uptime": uptime,
        "cpu": guarded(read_cpu, proc, sys_root, before, after),
        "memory": guarded(read_memory, proc),
        "gpu": guarded(read_gpu, options.timeout),
        "disks": guarded(read_disks, proc, sys_root, options.mount, before, after, seconds,
                         options.timeout),
        "net": guarded(read_net, proc, sys_root, before, after, seconds),
        "vpn": guarded(read_vpn, sys_root),
        "mouse": guarded(read_mouse, sys_root),
        "battery": guarded(read_battery, sys_root),
    }
    optional(save_json, counters, after)
    return result


# ---------------------------------------------------------------- RAID

def data_of(entry, key):
    value = entry.get(key)
    return None if value is None else value.get("data")


def udisks_drives(devices, timeout):
    """{"sda": {serial, temp, hours, failing, updated, reallocated, pending}} from what UDisks already has: nothing
    here asks a disk to refresh or wakes it up."""
    _, output = run(["busctl", "--system", "--json=short", "call", UDISKS, "/org/freedesktop/UDisks2",
                     "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"], timeout)
    objects = json.loads(output)["data"][0]
    found = {}
    for device in devices:
        block = objects.get(f"/org/freedesktop/UDisks2/block_devices/{device}", {})
        path = data_of(block.get(f"{UDISKS}.Block", {}), "Drive")
        drive = objects.get(path, {})
        entry = {"serial": data_of(drive.get(f"{UDISKS}.Drive", {}), "Serial")}
        ata = drive.get(f"{UDISKS}.Drive.Ata")
        if ata and data_of(ata, "SmartUpdated"):
            kelvin = data_of(ata, "SmartTemperature")
            seconds = data_of(ata, "SmartPowerOnSeconds")
            entry.update(temp=round(kelvin - 273.15) if kelvin else None,
                         hours=int(seconds // 3600) if seconds else None,
                         failing=bool(data_of(ata, "SmartFailing")),
                         updated=data_of(ata, "SmartUpdated"))
            entry.update(optional(smart_attributes, path, timeout) or {})
        found[device] = entry
    return found


def smart_attributes(path, timeout):
    _, output = run(["busctl", "--system", "--json=short", "call", UDISKS, path, f"{UDISKS}.Drive.Ata",
                     "SmartGetAttributes", "a{sv}", "0"], timeout)
    names = {5: "reallocated", 197: "pending"}
    # (id, name, flags, value, worst, threshold, raw value, unit, expansion)
    return {names[row[0]]: row[6] for row in json.loads(output)["data"][0] if row[0] in names}


def parent_disk(sys_root, name):
    """The disk of a member of an array: "sda" for the partition "sda1", "sda" for "sda"."""
    if (sys_root / "block" / name).exists():
        return name
    return re.sub(r"(?<=\d)p\d+$|(?<=[a-z])\d+$", "", name)


def read_array(proc, sys_root, directory, mounted, options, state):
    md = directory / "md"
    name = directory.name
    level = optional(read, md / "level") or None
    array_state = optional(read, md / "array_state")
    # "5 (4)" during a reshape: the new number of disks, then the old one
    expected = optional(lambda: int(read(md / "raid_disks").split()[0]))
    stopped = array_state in ("inactive", "broken")
    redundant = level in REDUNDANT
    members = sorted(p.name[4:] for p in md.glob("dev-*"))
    flags = {m: (optional(read, md / f"dev-{m}" / "state") or "").split(",") for m in members}
    active = None
    if not stopped and array_state is not None and expected is not None:
        if redundant:
            # unreadable is unknown, never zero
            missing = optional(read_int, md / "degraded")
            active = None if missing is None else expected - missing
        elif level in ("raid0", "linear"):
            active = sum("faulty" not in flags[m] for m in members)
    action = optional(read, md / "sync_action")
    progress = None
    if action and action not in ("idle", "frozen"):
        done = (optional(read, md / "sync_completed") or "").split("/")
        if len(done) == 2 and number(done[1]):
            progress = round(100.0 * number(done[0]) / number(done[1]), 1)
    disks = [parent_disk(sys_root, m) for m in members]
    drives_error = None
    try:
        drives = udisks_drives(disks, options.timeout)
    except Exception as error:  # noqa: BLE001 - the array state is still worth showing
        drives, drives_error = {}, f"{type(error).__name__}: {error}"[:200]
    listed = []
    known = state.setdefault("members", {}).get(name, [])
    sectors = state.setdefault("sectors", {})
    for member, device in zip(members, disks):
        entry = {"device": device, "serial": None, "temp": None, "hours": None, "failing": False, "updated": None,
                 "reallocated": None, "pending": None, "grownFrom": None, "grewNow": False}
        entry.update(drives.get(device, {}))
        entry["out"] = "faulty" in flags[member]
        entry["spare"] = "spare" in flags[member]
        serial, value = entry["serial"], entry["reallocated"]
        if serial and value is not None:
            track = sectors.get(serial)
            if track and value > track["value"]:
                track = {"value": value, "from": track["value"], "at": options.now}
                entry["grewNow"] = True
            elif not track or value < track["value"]:
                track = {"value": value}
            if track.get("at") and options.now - track["at"] < GROWN_SECONDS:
                entry["grownFrom"] = track["from"]
            sectors[serial] = track
        listed.append(entry)
    # who left is told only by serial numbers: the letters change, so without all of them nothing is deduced
    serials = [d["serial"] for d in listed]
    if all(serials) and active is not None:
        if active < expected:
            for old in known:
                if old.get("serial") and old["serial"] not in serials:
                    listed.append({"device": old["device"], "serial": old["serial"], "temp": None, "hours": None,
                                   "failing": False, "updated": None, "reallocated": None, "pending": None,
                                   "grownFrom": None, "grewNow": False, "out": True, "spare": False})
        elif listed:
            state["members"][name] = [{"device": d["device"], "serial": d["serial"]} for d in listed]
    mount = next((m for m, device in mounted.items() if device == f"/dev/{name}"), None)
    return {
        "name": name,
        "level": level,
        "state": array_state,
        "stopped": stopped,
        "redundant": redundant,
        "mount": mount,
        "expected": expected,
        "active": active,
        "action": action,
        "progress": progress,
        "disks": sorted(listed, key=lambda d: d["device"]),
        "disksError": drives_error,
    }


def read_raid(options):
    proc, sys_root = options.proc, options.sys
    directories = sorted(p for p in (sys_root / "block").glob("md*") if (p / "md").is_dir())
    mdstat = optional(read, proc / "mdstat") or ""
    if not directories:
        # an array listed by the kernel but not readable is a failure, not an absent part
        if re.search(r"^md\w+ : (active|inactive)", mdstat, re.MULTILINE):
            raise OSError("array in /proc/mdstat but not in /sys/block")
        return None
    # "clear" is an array taken apart; a container only groups the disks of a firmware RAID and is always "inactive"
    directories = [d for d in directories if optional(read, d / "md" / "array_state") != "clear"
                   and optional(read, d / "md" / "level") != "container"]
    if not directories:
        return None
    path = options.state_dir / "raid.json"
    mounted = optional(mounts, proc) or {}
    # two copies of the widget share this file: one reads and writes it at a time
    held = optional(lock, options.state_dir / "raid.lock")
    try:
        state = load_json(path)
        arrays = [guarded(read_array, proc, sys_root, d, mounted, options, state) for d in directories]
        optional(save_json, path, state)
    finally:
        if held:
            held.close()
    return {"arrays": arrays, "readAt": options.now}


# ---------------------------------------------------------------- system and backup

def read_failed(options):
    failed = []
    for user in (False, True):
        command = ["systemctl"] + (["--user"] if user else []) + ["--failed", "--plain", "--no-legend"]
        _, output = run(command, options.timeout)
        for line in output.splitlines():
            parts = line.split()
            if not parts:
                continue
            name = parts[1] if parts[0] == "●" else parts[0]
            if not any(fnmatch.fnmatchcase(name, pattern) for pattern in options.ignore):
                failed.append({"name": name, "user": user})
    return {"units": failed}


def dnf_read_at(caches):
    """When the repository data that "dnf -C" reads was downloaded: the newest one of the first cache that has any."""
    for cache in caches:
        times = [p.stat().st_mtime for p in cache.glob("*/repodata/repomd.xml")]
        if times:
            return int(max(times))
    return None


def read_updates(options):
    code, output = run(["dnf", "-C", "-q", "check-upgrade"], options.dnf_timeout, ok=(0, 100))
    count = 0
    for line in output.splitlines():
        if line.startswith("Obsoleting"):
            break
        if re.fullmatch(r"\S+\.\w+\s+\S*\d\S*\s+\S+\s*", line):
            count += 1
    if code == 100 and not count:
        raise ValueError("dnf reports updates but none could be read")
    return {"count": count, "readAt": dnf_read_at(options.dnf_cache)}


def read_reboot(options):
    # it only looks at the installed packages: without the repositories it also works when the cache lacks metadata
    code, output = run(["dnf", "-C", "--disablerepo=*", "needs-restarting"], options.dnf_timeout, ok=(0, 1))
    packages = re.findall(r"^\s*\*\s+(\S+)", output, re.MULTILINE)
    # exit 1 is also how dnf reports an error: only its own sentence says that a restart is needed
    if code == 1 and not re.search(r"Reboot is required", output):
        raise ValueError("unexpected dnf needs-restarting output")
    return {"needed": code == 1, "packages": packages}


def read_dnf(options):
    """Updates and restart, both slow: kept for 30 minutes. None without dnf."""
    path = options.runtime_dir / "dnf.json"
    cached = load_json(path)
    if not options.force and "updates" in cached:
        failed = "error" in (cached["updates"] or {}) or "error" in (cached["reboot"] or {})
        if 0 <= options.now - cached["at"] < (DNF_ERROR_SECONDS if failed else DNF_CACHE_SECONDS):
            return cached["updates"], cached["reboot"]

    def present(function):
        try:
            return function(options)
        except FileNotFoundError:
            return None
        except Exception as error:  # noqa: BLE001
            return {"error": f"{type(error).__name__}: {error}"[:200]}

    updates, reboot = present(read_updates), present(read_reboot)
    optional(save_json, path, {"at": options.now, "updates": updates, "reboot": reboot})
    return updates, reboot


def os_name(path):
    values = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', read(path), re.MULTILINE))
    name = values["NAME"].replace(" Linux", "")
    return f"{name} {values.get('VERSION_ID', '')}".strip()


def read_system(options):
    updates, reboot = read_dnf(options)
    return {
        "os": optional(os_name, options.os_release),
        "failed": guarded(read_failed, options),
        "updates": updates,
        "reboot": reboot,
    }


def read_backup(options):
    if not options.backup:
        return None
    path = Path(os.path.expanduser(options.backup))
    return {"time": int(path.stat().st_mtime)}


def slow(options):
    return {
        "mode": "slow",
        "raid": guarded(read_raid, options),
        "system": guarded(read_system, options),
        "backup": guarded(read_backup, options),
    }


def parse(argv):
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    runtime = Path(runtime) / "sysdeck" if runtime else Path(tempfile.gettempdir()) / f"sysdeck-{os.getuid()}"
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "sysdeck"
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "libdnf5"
    parser = argparse.ArgumentParser(description="State of this computer as one line of JSON.")
    parser.add_argument("mode", choices=["fast", "slow"])
    parser.add_argument("--mount", action="append", help="mount point to show (repeat); default / and /storage")
    parser.add_argument("--ignore", action="append", help="pattern of failed units to ignore (repeat); default app-*")
    parser.add_argument("--backup", default="", help="file whose modification date is the last backup")
    parser.add_argument("--instance", default="", help="id of this copy of the widget, for its own counter files")
    parser.add_argument("--force", action="store_true", help="read dnf again instead of using the 30-minute cache")
    parser.add_argument("--proc", type=Path, default=Path("/proc"))
    parser.add_argument("--sys", type=Path, default=Path("/sys"))
    parser.add_argument("--os-release", type=Path, default=Path("/etc/os-release"))
    parser.add_argument("--runtime-dir", type=Path, default=runtime)
    parser.add_argument("--state-dir", type=Path, default=state)
    parser.add_argument("--dnf-cache", type=Path, action="append")
    parser.add_argument("--timeout", type=float, default=5.0, help="seconds for each command")
    parser.add_argument("--dnf-timeout", type=float, default=30.0, help="seconds for each dnf command")
    options = parser.parse_args(argv)
    options.mount = ["/", "/storage"] if options.mount is None else options.mount
    options.ignore = ["app-*"] if options.ignore is None else options.ignore
    options.dnf_cache = options.dnf_cache or [cache, Path("/var/cache/libdnf5")]
    options.now = time.time()
    # it goes into file names
    options.suffix = f"-{options.instance}" if re.fullmatch(r"[A-Za-z0-9_-]{1,32}", options.instance) else ""
    return options


def main(argv=None):
    options = parse(sys.argv[1:] if argv is None else argv)
    # a reading still stuck (a dead mount) is not joined by another one: they would pile up
    held = True
    try:
        held = lock(options.runtime_dir / f"{options.mode}{options.suffix}.lock", wait=False)
    except OSError:
        pass
    if held is None:
        result = {"mode": options.mode, "error": {"code": "busy"}}
    else:
        result = fast(options) if options.mode == "fast" else slow(options)
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
