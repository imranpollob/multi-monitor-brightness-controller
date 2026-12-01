# Multi-Monitor Brightness Controller

Control the brightness and color of **every connected monitor** on Linux —
two, three, four or more — from one window.

![Three monitors, each with its own brightness, color temperature and color sliders](docs/screenshot.png)

Most brightness tools on Linux handle only the laptop screen, or one external
monitor at a time. This one gives each monitor its own panel:

- **Per-monitor brightness** and **red / green / blue** balance
- **Per-monitor color temperature** — make monitors of different brands look
  the same — or apply one preset (candle, tungsten, daylight…) to all at once
- Panels ordered **left to right** as your monitors are arranged
- **Hardware brightness over DDC/CI** with `ddcutil`, for monitors that support it
- **Save / load settings**, and restore them automatically at startup
- A `multi-monitor-brightness-reset` command to undo everything instantly

## Install

### Ubuntu 24.04 / Linux Mint 22 (PPA)

```sh
sudo add-apt-repository ppa:pollmix/multi-monitor-brightness-controller
sudo apt update
sudo apt install multi-monitor-brightness-controller
```

Then start **Multi-Monitor Brightness Controller** from the applications menu.

### From source (any distribution)

Install `xrandr` (Debian/Ubuntu: `x11-xserver-utils`) and, optionally,
`ddcutil`, then:

```sh
git clone https://github.com/imranpollob/multi-monitor-brightness-controller.git
cd multi-monitor-brightness-controller
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/multi-monitor-brightness-controller
```

## Usage

- **Brightness** — drag a monitor's Brightness slider.
- **Color temperature for one monitor** — pick a preset in that monitor's panel.
- **Color temperature for all monitors** — pick a preset in the
  **Color Temperature (all monitors)** box on the right. It shows *Mixed*
  when your monitors use different presets.
- **Fine-tuning** — move a monitor's R, G or B slider; its preset then shows
  *Custom*.
- **Keep your settings** — **File → Save current as default** restores them
  every time the app starts.
- **Screen too dark to read?** Run `multi-monitor-brightness-reset` in a
  terminal to put every monitor back to normal.

## How it works

| What | How | Notes |
|---|---|---|
| Brightness and color | `xrandr --brightness --gamma` | Software dimming of the picture. Works on any monitor, **X11 sessions only**. |
| Direct Control (DDC) | `ddcutil setvcp 10` | Changes the monitor's real backlight. Needs `ddcutil`, the `i2c-dev` kernel module and a monitor with DDC/CI enabled. Laptop panels usually don't support it. |

Monitors are matched between `xrandr` and `ddcutil` by their EDID (manufacturer,
model and serial number), so the right slider controls the right monitor even
when the two tools name the outputs differently.

> **Status:** the xrandr path is tested on a real three-monitor setup. The DDC
> path is covered by tests with recorded `ddcutil` output but has not yet been
> tested on real DDC hardware — reports are welcome.

### Wayland

Wayland does not let applications change the gamma or brightness of outputs
the way X11 does, so software brightness does not work in a Wayland session.
Log in with an "X11" / "Xorg" session instead.

## Settings

Settings are stored in `~/.config/multi-monitor-brightness-controller/settings`,
one section per monitor:

```ini
[display DP-0]
brightness = 99
red = 99
green = 99
blue = 99
temperature = Default

[display HDMI-0]
brightness = 80
red = 99
green = 94
blue = 87
temperature = 3200K Halogen
```

Settings files from version 1.0 and from the original Brightness Controller
can be loaded with **File → Load settings**.

## Development

```sh
python3 -m venv .venv
.venv/bin/pip install -e . pytest
QT_QPA_PLATFORM=offscreen .venv/bin/pytest
.venv/bin/python -m multi_monitor_brightness_controller
```

Debian packaging lives in `debian/`. To build a local `.deb`:

```sh
sudo apt install devscripts debhelper dh-python pybuild-plugin-pyproject \
    python3-all python3-setuptools python3-pytest python3-qtpy python3-pyqt5
debuild -us -uc
```

## Credits and license

This project is a fork of [Brightness Controller](https://github.com/LordAmit/Brightness)
by Amit Seal Ami, with contributions from Archisman Panigrahi, Jahan Addison,
Zlatan Vasović, Soggy-Pancake and others. It was forked at commit `dab46e3`
and reworked in December 2026 to support any number of monitors.

Licensed under the [GNU General Public License v3.0 or later](LICENSE).
