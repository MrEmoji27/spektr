# `spektr_audio/platform/power.py`

Written for this project (see [the index](../../README.md)). Added 2026-09-29.

What the governor needs to know about the machine, and nothing else.

* `power()`: battery state. Windows: `GetSystemPowerStatus` (AC line 0 is battery, 1 is
  mains, 255 unknown; flag 128 is no battery, so a desktop is never "on battery"; the
  saver byte is 1 when battery saver is on). Linux: `/sys/class/power_supply` (a mains
  supply online means plugged in; a discharging battery with no mains means battery).
  Anywhere else, or on any error, the answer is `Power()`: unknown, treated as plugged in.
* `MachineLoad.sample()`: how busy the whole machine was since the last call, from two
  `(idle, total)` counter readings (`GetSystemTimes` on Windows, the first line of
  `/proc/stat` on Linux). The first call has nothing to compare with and returns None.
* `cores()`: logical processors, at least one.

The parsers (`parse_windows`, `parse_linux`, `busy_share`) are separate functions so the
tests do not depend on the machine they run on. macOS has no reader: the governor there
looks only at spektr's own load and the late-frame test.
