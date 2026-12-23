"""Tests of package/contents/code/sysdeck_data.py against fake /proc and /sys folders and fake commands.

Every test runs the script as the widget does, in its own process, with the fake commands (nvidia-smi, busctl,
systemctl, dnf) as the only programs in PATH.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "package/contents/code/sysdeck_data.py"
UDISKS = "org.freedesktop.UDisks2"
DISKS = ("sda", "sdb", "sdc", "sdd")
GPU_LINE = "NVIDIA GeForce RTX 4060, 6, 900, 8192, 48.25, 14.10"


class Machine:
    """A fake computer in a temporary folder."""

    def __init__(self, root):
        self.root = Path(root)
        self.proc, self.sys, self.bin = self.root / "proc", self.root / "sys", self.root / "bin"
        self.bin.mkdir()
        self.uptime = 1000.0
        self.base()

    def write(self, path, text):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def command(self, name, body):
        path = self.write(f"bin/{name}", f"#!{sys.executable}\nimport sys, time\n{body}\n")
        path.chmod(0o755)

    def counters(self, busy=0, firefox=0, disk=0, net=0, uptime=None):
        """The counters that grow between two readings."""
        self.write("proc/uptime", f"{uptime or self.uptime} 500.0\n")
        lines = [f"cpu {100 + busy} 0 0 {900 + 300 - busy} 0 0 0 0 0 0"] if busy else ["cpu 100 0 0 900 0 0 0 0 0 0"]
        for i in range(4):
            share = busy // 4
            lines.append(f"cpu{i} {25 + share} 0 0 {225 + 75 - share} 0 0 0 0 0 0" if busy
                         else f"cpu{i} 25 0 0 225 0 0 0 0 0 0")
        self.write("proc/stat", "\n".join(lines) + "\nbtime 1\n")
        self.process(11, "firefox", 100 + firefox, 2_000_000)
        self.process(12, "Web Content", 50 + firefox, 1_000_000)
        self.write("proc/diskstats", f"8 0 sda 1 0 {disk} 0 1 0 {2 * disk} 0 0 0 0\n"
                                     f"9 0 md0 1 0 {disk} 0 1 0 {disk} 0 0 0 0\n")
        self.write("proc/net/dev", "Inter-|\n face |\n"
                   f"  eth0: {1000 + net} 0 0 0 0 0 0 0 {500 + net} 0 0\n  tun0: 9 0 0 0 0 0 0 0 9 0 0\n")

    def process(self, pid, comm, ticks, rss_kb, exe="/usr/lib64/firefox/firefox"):
        fields = ["S"] + ["0"] * 10 + [str(ticks), "0"] + ["0"] * 6 + ["12345", "0"]
        self.write(f"proc/{pid}/stat", f"{pid} ({comm}) {' '.join(fields)}\n")
        self.write(f"proc/{pid}/status", f"Name:\t{comm}\nVmRSS:\t{rss_kb} kB\nRssAnon:\t{rss_kb} kB\n")
        self.write(f"proc/{pid}/cmdline", "firefox\0--password=SECRET\0")
        link = self.proc / str(pid) / "exe"
        if not link.is_symlink():
            link.symlink_to(exe)

    def hwmon(self, number, name, label, millidegrees):
        self.write(f"sys/class/hwmon/hwmon{number}/name", name)
        self.write(f"sys/class/hwmon/hwmon{number}/temp1_label", label)
        self.write(f"sys/class/hwmon/hwmon{number}/temp1_input", str(millidegrees))

    def base(self):
        self.write("proc/meminfo", "MemTotal: 32000000 kB\nMemFree: 1 kB\nMemAvailable: 24000000 kB\n"
                                   "SwapTotal: 8000000 kB\nSwapFree: 6000000 kB\n")
        self.write("proc/cpuinfo", "model name\t: AMD Ryzen 5 7600 6-Core Processor\n")
        self.write("proc/pressure/cpu", "some avg10=1.50 avg60=0.00 avg300=0.00 total=1\n")
        self.write("proc/pressure/memory", "some avg10=0.00 avg60=0.00 avg300=0.00 total=0\n")
        self.write("proc/mounts", f"/dev/nvme0n1p1 {self.root} btrfs rw 0 0\n/dev/md0 {self.root}/bin ext4 rw 0 0\n")
        self.write("proc/mdstat", "Personalities :\nunused devices: <none>\n")
        self.hwmon(0, "nvme", "Composite", 42850)
        self.hwmon(3, "k10temp", "Tctl", 55500)
        self.write("sys/class/net/eth0/operstate", "up")
        self.write("sys/class/net/eth0/device/x", "")
        self.write("sys/class/net/tun0/flags", "0x1091")
        self.write("sys/block/sda/device/x", "")
        for i in range(4):
            self.write(f"sys/devices/system/cpu/cpu{i}/topology/core_id", str(i // 2))
        self.write("os-release", 'NAME="Fedora Linux"\nVERSION_ID=45\n')
        self.counters()
        self.command("nvidia-smi", f"print({GPU_LINE!r})")
        self.command("systemctl", "print('app-x@1.service loaded failed failed X') if '--user' in sys.argv else "
                                  "print('backup.service loaded failed failed Backup')")
        self.dnf()

    def dnf(self, updates=2, reboot=False):
        lines = "".join(f"pkg{i}.x86_64 1.{i}-1.fc45 updates\n" for i in range(updates))
        restart = ("print('Core libraries or services have been updated since boot-up:\\n  * kernel\\n\\n"
                   "Reboot is required to fully utilize these updates.'); sys.exit(1)") if reboot \
            else "print('Reboot should not be necessary.')"
        self.command("dnf", f"""
open({str(self.root / 'dnf.log')!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')
if 'needs-restarting' in sys.argv:
    {restart}
else:
    sys.stdout.write({lines!r}); sys.exit({100 if updates else 0})
""")

    def raid(self, out=(), sectors=0, action="idle"):
        """A RAID 5 of 4 disks; out: members that left the array."""
        members = [d for d in DISKS if d not in out]
        md = "sys/block/md0/md"
        self.write(f"{md}/level", "raid5")
        self.write(f"{md}/raid_disks", "4")
        self.write(f"{md}/degraded", str(len(out)))
        self.write(f"{md}/array_state", "clean")
        self.write(f"{md}/sync_action", action)
        self.write(f"{md}/sync_completed", "420 / 1000" if action != "idle" else "none")
        for d in DISKS:
            state = self.root / md / f"dev-{d}" / "state"
            if d in members:
                self.write(f"{md}/dev-{d}/state", "in_sync")
                self.write(f"sys/block/{d}/device/x", "")
            elif state.exists():
                state.unlink()
                state.parent.rmdir()
        self.udisks(sectors)

    def udisks(self, sectors):
        objects = {}
        for i, d in enumerate(DISKS):
            drive = f"/org/freedesktop/UDisks2/drives/{d}"
            objects[f"/org/freedesktop/UDisks2/block_devices/{d}"] = {
                f"{UDISKS}.Block": {"Drive": {"data": drive}}}
            objects[drive] = {f"{UDISKS}.Drive": {"Serial": {"data": f"FAKE{i}"}}, f"{UDISKS}.Drive.Ata": {
                "SmartUpdated": {"data": 1700000000}, "SmartTemperature": {"data": 311.15},
                "SmartPowerOnSeconds": {"data": 7200}, "SmartFailing": {"data": False}}}
        self.write("objects.json", json.dumps({"data": [objects]}))
        self.command("busctl", f"""
import json
if 'GetManagedObjects' in sys.argv:
    print(open({str(self.root / 'objects.json')!r}).read())
else:
    value = {sectors} if any(a.endswith('/sdb') for a in sys.argv) else 0
    rows = [[5, 'reallocated-sector-count', 0, 100, 100, 36, value, 3, {{}}],
            [197, 'current-pending-sector', 0, 100, 100, 0, 0, 3, {{}}]]
    print(json.dumps({{'data': [rows]}}))
""")

    def run(self, mode, *extra):
        command = [sys.executable, str(SCRIPT), mode, "--proc", str(self.proc), "--sys", str(self.sys),
                   "--os-release", str(self.root / "os-release"), "--runtime-dir", str(self.root / "run"),
                   "--state-dir", str(self.root / "state"), "--dnf-cache", str(self.root / "cache")]
        if mode == "fast":
            command += ["--mount", str(self.root), "--mount", "/not-mounted"]
        done = subprocess.run(command + list(extra), capture_output=True, text=True, timeout=60,
                              env={"PATH": str(self.bin), "HOME": str(self.root), "PYTHONDONTWRITEBYTECODE": "1"})
        assert done.returncode == 0, done.stderr
        assert len(done.stdout.splitlines()) == 1, done.stdout
        assert "SECRET" not in done.stdout, "a command line leaked into the output"
        return json.loads(done.stdout)


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.machine = Machine(folder.name)


class FastTest(Base):
    def test_first_reading_has_no_rates(self):
        out = self.machine.run("fast")
        self.assertIsNone(out["cpu"]["usage"])
        self.assertEqual(out["cpu"]["programs"], [])
        self.assertEqual(out["cpu"]["cores"], [None, None])
        self.assertIsNone(out["disks"]["read"])
        self.assertIsNone(out["net"]["down"])

    def test_second_reading(self):
        self.machine.run("fast")
        self.machine.counters(busy=120, firefox=60, disk=4000, net=4000, uptime=1002.0)
        out = self.machine.run("fast")
        cpu = out["cpu"]
        self.assertEqual(cpu["usage"], 40.0)
        self.assertEqual(cpu["cores"], [40.0, 40.0])
        self.assertEqual((cpu["coreCount"], cpu["threads"]), (2, 4))
        self.assertEqual(cpu["temp"], 55.5)
        self.assertEqual(cpu["model"], "Ryzen 5 7600")
        self.assertEqual(cpu["pressure"], 1.5)
        # both processes of the same program together: 120 of 300 ticks
        self.assertEqual(cpu["programs"], [{"name": "Firefox", "pct": 40.0}])
        self.assertEqual(out["memory"]["programs"], [{"name": "Firefox", "bytes": 3_000_000 * 1024}])
        self.assertEqual(out["memory"]["pct"], 25.0)
        self.assertEqual(out["memory"]["swapUsed"], 2_000_000 * 1024)
        # md0 counts the same data as its disks
        self.assertEqual((out["disks"]["read"], out["disks"]["write"]), (1_024_000, 2_048_000))
        self.assertEqual((out["net"]["down"], out["net"]["up"]), (2000, 2000))
        self.assertEqual(out["disks"]["nvmeTemp"], 42.9)
        self.assertEqual([m["mount"] for m in out["disks"]["mounts"]], [str(self.machine.root)])
        self.assertEqual(out["vpn"], {"up": True, "name": "tun0"})

    def test_reboot_discards_previous_counters(self):
        self.machine.run("fast")
        self.machine.counters(busy=120, uptime=10.0)
        self.assertIsNone(self.machine.run("fast")["cpu"]["usage"])

    def test_coretemp(self):
        self.machine.hwmon(3, "coretemp", "Package id 0", 61000)
        self.assertEqual(self.machine.run("fast")["cpu"]["temp"], 61.0)

    def test_gpu(self):
        gpu = self.machine.run("fast")["gpu"]
        self.assertEqual((gpu["name"], gpu["usage"], gpu["temp"], gpu["watts"]), ("RTX 4060", 6, 48.25, 14.1))
        self.assertEqual(gpu["memTotal"], 8 * 1024 ** 3)

    def test_without_gpu(self):
        (self.machine.bin / "nvidia-smi").unlink()
        self.assertIsNone(self.machine.run("fast")["gpu"])

    def test_gpu_garbage_and_failure_stay_in_their_block(self):
        for body in ("print('garbage')", "print('a, b, c, d, e, f')", "sys.exit(9)", "pass"):
            self.machine.command("nvidia-smi", body)
            out = self.machine.run("fast")
            self.assertIn("error", out["gpu"], body)
            self.assertEqual(out["memory"]["pct"], 25.0)

    def test_slow_command_times_out(self):
        self.machine.command("nvidia-smi", "time.sleep(20)")
        started = time.monotonic()
        out = self.machine.run("fast", "--timeout", "0.5")
        self.assertLess(time.monotonic() - started, 10)
        self.assertIn("TimeoutExpired", out["gpu"]["error"])

    def test_broken_file_stays_in_its_block(self):
        self.machine.write("proc/meminfo", "nothing")
        out = self.machine.run("fast")
        self.assertIn("error", out["memory"])
        self.assertEqual(out["cpu"]["temp"], 55.5)

    def test_battery_and_mouse(self):
        out = self.machine.run("fast")
        self.assertIsNone(out["battery"])
        self.assertIsNone(out["mouse"])
        base = "sys/class/power_supply"
        for name, text in {"BAT0/capacity": "64", "BAT0/status": "Discharging", "BAT0/energy_full": "45",
                           "BAT0/energy_full_design": "50", "hidpp_battery_0/capacity": "60",
                           "hidpp_battery_0/scope": "Device",
                           "hidpp_battery_0/model_name": "Wireless Mouse"}.items():
            self.machine.write(f"{base}/{name}", text)
        out = self.machine.run("fast")
        self.assertEqual(out["battery"], {"pct": 64, "status": "Discharging", "wear": 10.0, "cycles": None})
        self.assertEqual(out["mouse"], {"pct": 60, "mouse": True, "name": "Wireless Mouse"})


class SlowTest(Base):
    def test_without_raid(self):
        out = self.machine.run("slow")
        self.assertIsNone(out["raid"])
        self.assertIsNone(out["backup"])

    def test_healthy_array(self):
        self.machine.raid()
        array = self.machine.run("slow")["raid"]["arrays"][0]
        self.assertEqual((array["level"], array["active"], array["expected"], array["progress"]), ("raid5", 4, 4, None))
        self.assertEqual(array["mount"], str(self.machine.root / "bin"))
        disk = array["disks"][0]
        self.assertEqual((disk["device"], disk["serial"], disk["temp"], disk["hours"]), ("sda", "FAKE0", 38, 2))
        self.assertEqual((disk["reallocated"], disk["pending"], disk["out"]), (0, 0, False))

    def test_array_with_three_of_four_disks(self):
        self.machine.raid()
        self.machine.run("slow")
        self.machine.raid(out=("sdd",), action="recover")
        array = self.machine.run("slow")["raid"]["arrays"][0]
        self.assertEqual((array["active"], array["expected"], array["progress"]), (3, 4, 42.0))
        lost = [d for d in array["disks"] if d["out"]]
        self.assertEqual([(d["device"], d["serial"]) for d in lost], [("sdd", "FAKE3")])

    def test_reallocated_sectors_that_grow(self):
        def sdb():
            return self.machine.run("slow")["raid"]["arrays"][0]["disks"][1]

        self.machine.raid(sectors=168)
        first = sdb()
        self.assertEqual((first["reallocated"], first["grewNow"], first["grownFrom"]), (168, False, None))
        self.machine.raid(sectors=176)
        grown = sdb()
        self.assertEqual((grown["grewNow"], grown["grownFrom"]), (True, 168))
        later = sdb()
        self.assertEqual((later["grewNow"], later["grownFrom"]), (False, 168))

    def test_udisks_failure_keeps_the_array(self):
        self.machine.raid()
        self.machine.command("busctl", "print('not json')")
        array = self.machine.run("slow")["raid"]["arrays"][0]
        self.assertEqual(array["active"], 4)
        self.assertIsNotNone(array["disksError"])
        self.assertIsNone(array["disks"][0]["temp"])

    def test_array_that_cannot_be_read(self):
        self.machine.write("proc/mdstat", "md0 : active raid5 sda[0]\n")
        self.assertIn("error", self.machine.run("slow")["raid"])

    def test_system(self):
        system = self.machine.run("slow")["system"]
        self.assertEqual(system["os"], "Fedora 45")
        # app-* is ignored by default
        self.assertEqual(system["failed"], {"units": [{"name": "backup.service", "user": False}]})
        self.assertEqual(system["updates"]["count"], 2)
        self.assertEqual(system["reboot"], {"needed": False, "packages": []})

    def test_ignore_patterns(self):
        units = self.machine.run("slow", "--ignore", "backup*")["system"]["failed"]["units"]
        self.assertEqual(units, [{"name": "app-x@1.service", "user": True}])

    def test_reboot_needed_and_cache(self):
        self.machine.dnf(updates=0, reboot=True)
        system = self.machine.run("slow")["system"]
        self.assertEqual(system["reboot"], {"needed": True, "packages": ["kernel"]})
        self.assertEqual(system["updates"]["count"], 0)
        calls = (self.machine.root / "dnf.log").read_text().splitlines()
        self.assertTrue(all(c.startswith("-C ") for c in calls), calls)
        self.machine.run("slow")
        self.assertEqual(len((self.machine.root / "dnf.log").read_text().splitlines()), len(calls))
        self.machine.run("slow", "--force")
        self.assertEqual(len((self.machine.root / "dnf.log").read_text().splitlines()), 2 * len(calls))

    def test_dnf_age_is_the_newest_repository_data(self):
        for name, when in (("a", 1000), ("b", 2000)):
            path = self.machine.write(f"cache/{name}/repodata/repomd.xml", "")
            os.utime(path, (when, when))
        self.assertEqual(self.machine.run("slow")["system"]["updates"]["readAt"], 2000)

    def test_dnf_failure_and_absence(self):
        self.machine.command("dnf", "sys.exit(1)")
        system = self.machine.run("slow")["system"]
        self.assertIn("error", system["updates"])
        self.assertIn("error", system["reboot"])
        (self.machine.bin / "dnf").unlink()
        system = self.machine.run("slow", "--force")["system"]
        self.assertIsNone(system["updates"])
        self.assertIsNone(system["reboot"])

    def test_backup(self):
        path = self.machine.write("last-backup", "")
        os.utime(path, (5000, 5000))
        self.assertEqual(self.machine.run("slow", "--backup", str(path))["backup"], {"time": 5000})
        self.assertIn("error", self.machine.run("slow", "--backup", str(path) + ".missing")["backup"])


if __name__ == "__main__":
    unittest.main()
