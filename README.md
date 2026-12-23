# sysdeck

A KDE Plasma 6 widget that shows the state of your computer as cards: processor, memory, graphics card, disks, RAID,
system and battery, with temperatures and alerts. Click a card to see its details. The cards refresh every 3 seconds,
and the slower readings (RAID, services, updates) every minute or more.

![sysdeck](docs/screenshot.png)

When something is wrong, a strip at the top says what, and the card changes color:

![sysdeck with warnings](docs/problems.png)

A click on a card opens its details:

![Details of the processor](docs/detail.png)

In a panel, sysdeck shows only the processor, the memory and the graphics card; a click opens the cards:

![sysdeck in a panel](docs/panel.png)

The data in the images is made up.

## Requirements

- KDE Plasma 6 and `kpackagetool6`.
- Python 3.11 or newer, as `python3` in the `PATH`. No extra Python packages.
- systemd, for the failed services.
- These KDE packages (Fedora names); without any of them the widget does not load: `libplasma`, `plasma5support`,
  `kf6-knotifications`, `kf6-kirigami` and `kf6-kcmutils`.
- Optional, each for its own card:
  - `nvidia-smi` for the graphics card (only NVIDIA is supported);
  - UDisks2 and `busctl` for the health of the disks of an array;
  - `dnf` 5 for the updates and the pending restart. Without it, the system card shows only the failed services.
- `python3-pyqt6`, only for the tests of the widget code and the screen test.

A card of a part your computer does not have is left out. No reading needs root.

Tested on Fedora 45, Plasma 6.8.4, KDE Frameworks 6.33, Qt 6.12, Python 3.15 and the NVIDIA driver 620.85. The battery
card was tested only with made-up data.

## Install, update, remove

As your user (no `sudo`):

```bash
git clone https://github.com/joaorca/sysdeck && cd sysdeck
kpackagetool6 --type Plasma/Applet --install ./package/
```

Then right-click the desktop, open **Add or Manage Widgets**, search for **sysdeck** and drag it to the desktop or
to a panel.

To update after a change in `package/`:

```bash
kpackagetool6 --type Plasma/Applet --upgrade ./package/
```

If the old version keeps showing, restart the Plasma shell (`systemctl --user restart plasma-plasmashell.service`).

To remove, take the widget off the desktop or panel and run:

```bash
kpackagetool6 --type Plasma/Applet --remove io.github.joaorca.sysdeck
```

## Reading the cards

- **Processor:** usage, temperature with its last hour; click for usage per core, top programs and waiting time (PSI).
- **Memory:** RAM and swap; click for history, top programs and waiting time.
- **Graphics card** (NVIDIA, through `nvidia-smi`): usage, memory, temperature; click for history and watts.
- **Disks:** space of the chosen mount points and NVMe temperature; click for read and write speed.
- **RAID** (Linux md): disks in the array, red when it is stopped or a disk is out; per disk temperature, hours and
  reallocated and pending sectors, from what UDisks2 already has (the disks are never woken up). A temperature older
  than one hour is not shown.
- **System:** pending updates and restart (from the `dnf` cache, Fedora), failed systemd units.
- **Battery:** charge, state and wear.
- **Footer:** internet speed, VPN (`tun*`, `wg*`, `tailscale0`), battery of the mouse (another wireless device appears
  with its own name) and age of the last backup.

## In a panel

- On a horizontal or vertical panel, sysdeck shows **CPU** and **GPU** with usage and temperature, and **RAM** with
  usage, in the same colors as the cards.
- Click to open the cards in a popup; click again, or outside it, to close it.
- Each copy of the widget has its own settings, but the notifications are shared: two copies do not notify twice.

## Settings

Right-click the widget and open its settings:

- **Language:** system default (the Plasma language), English or Português (Brasil).
- **Limits:** yellow and red for each kind of reading (table below).
- **Mount points:** `/` and `/storage` by default; only the mounted ones appear.
- **Failed services to ignore:** patterns separated by commas, `app-*` by default (programs opened from the desktop).
- **Visible cards.**
- **Last backup:** a file whose modification date is the date of your last backup. Empty hides it; it turns yellow
  after 35 days.

Default limits (yellow / red):

| Sensor | Limit |
|---|---|
| Processor | 75 / 88 °C |
| Graphics card | 80 / 87 °C |
| NVMe | 70 / 80 °C |
| Hard disk | 50 / 58 °C |
| RAM and disk space | 70 / 85 % |

They suit common desktop parts (a 2.5" hard disk is usually rated up to 60 °C); check the data sheet of yours.

## Notifications

One for each occurrence: a temperature at the red limit for 60 seconds in a row (the occurrence ends 5 °C under the
limit), an array stopped or with a disk out, a disk almost full and grown reallocated sectors. An occurrence ends only
when a good reading shows that it is over. What was already sent is kept on disk (Qt offline storage of Plasma) and
shared by the copies of the widget.

## Where the data comes from

`package/contents/code/sysdeck_data.py` prints one line of JSON and ends. The widget runs it in two rhythms: `fast`
every 3 seconds (processor, memory, graphics card, disks, network, battery) and `slow` every 60 seconds (RAID, failed
units, backup; updates and restart are kept for 30 minutes).

It reads `/proc`, `/sys` and a few commands. It never reads the command line of a process, only program names. It keeps
counters (one file for each copy of the widget) in `$XDG_RUNTIME_DIR/sysdeck/` and the reallocated sectors and members
of each array (with disk serial numbers) in `~/.local/state/sysdeck/`. The warnings already sent are kept in
the Qt offline storage of Plasma (`~/.local/share/plasmashell/QML/OfflineStorage/`). Nothing leaves the computer.

A reading that gets stuck (a dead network mount, for example) is not joined by another one. After 15 seconds without a
new fast reading (200 for the slow one) the widget says so and shows "No data".

The history of temperatures lives only in memory: it starts again with Plasma.

To see what the widget reads:

```bash
python3 package/contents/code/sysdeck_data.py fast
python3 package/contents/code/sysdeck_data.py slow
```

## Tests

From the root of this repository:

```bash
python3 -m unittest discover -s tests -v
python3 tests/check-qml.py
```

The first tests the data script against made-up `/proc` and `/sys` folders and fake commands, the widget JavaScript in
the Qt engine, the translations and the version. The second compiles the QML and draws the screens off screen; it
fails on a text that is cut or a runtime error. With `--demo` it draws the images of this README.

## Versioning

[Semantic Versioning](https://semver.org/). The version is in `package/metadata.json`, and each version has an entry
in [CHANGELOG.md](CHANGELOG.md).

## See also

[ccdeck](https://github.com/joaorca/ccdeck): a widget in the same style with the usage of your Claude Code accounts.

## License

[MIT](LICENSE).
