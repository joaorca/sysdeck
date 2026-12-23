# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses [semantic versioning](https://semver.org/).

## [0.1.0] - 2026-12-23

### Added

- Cards for the processor, memory, graphics card (NVIDIA), disks, RAID (md), system and battery; a card of a part the
  computer does not have is left out, and a failed read shows "No data" only on its card.
- Detail of each card: hour of temperature or RAM history, usage per core, top programs, pressure stall information,
  disk speeds, each disk of the array, failed services, updates and restart.
- Warning strip in words, shown only when something is wrong: as many problems as fit, the worst first; a click opens
  the card of the first one. The border of a card has the color of its worst state.
- Plasma notifications: temperature at the red limit for 60 seconds, array stopped or with a disk out, disk almost full
  and grown reallocated sectors. One for each occurrence, also after Plasma restarts and with two copies of the widget.
- A stuck or failing reading is shown as such: after some time without new data the values become "No data".
- Disk temperatures older than one hour are not shown and do not warn.
- Footer with internet, VPN, battery of the mouse (or of another wireless device, by its name) and age of the last
  backup.
- Compact form in a panel: CPU and temperature, RAM, graphics card and temperature.
- Settings: language (English, Brazilian Portuguese), limits, mount points, ignored services, visible cards and backup
  file.
