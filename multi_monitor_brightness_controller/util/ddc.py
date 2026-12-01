#!/usr/bin/env python3
# -*- coding:utf-8 -*-

# This file is part of Multi-Monitor Brightness Controller, a fork of
# Brightness Controller by Amit Seal Ami and contributors.
#
# Multi-Monitor Brightness Controller is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Multi-Monitor Brightness Controller is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Multi-Monitor Brightness Controller.  If not, see <http://www.gnu.org/licenses/>.

"""
Helpers for hardware (DDC/CI) brightness control through ddcutil.

Monitors are addressed by their I2C bus, which unlike ddcutil's display
number does not depend on which other monitors happen to be detected.
"""

import re
import subprocess

_VCP_VALUE = re.compile(r"current value\s*=\s*(\d+),\s*max value\s*=\s*(\d+)")


def _run(args, timeout=15):
    return subprocess.run(args, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=timeout,
                          check=False).stdout.decode("utf-8", "replace")


def availability():
    """
    returns (usable, message). message explains why ddcutil can not be
    used, or is None when it can.
    """
    try:
        version = _run(["ddcutil", "--version"])
    except (OSError, subprocess.SubprocessError):
        return False, "Install ddcutil for hardware brightness"
    if "ddcutil" not in version:
        return False, "Install ddcutil for hardware brightness"
    try:
        if "sudo modprobe" in _run(["ddcutil", "environment"], timeout=30):
            return False, "add i2c-dev to etc/modules-load.d"
    except (OSError, subprocess.SubprocessError):
        pass
    return True, None


def parse_detect(output):
    """
    Parses `ddcutil detect` output into a list of dicts:
    {valid, bus, connector, mfg, model, serial}
    `valid` is False for "Invalid display" entries (e.g. laptop panels).
    """
    monitors = []
    current = None
    for line in output.splitlines():
        if line and not line[0].isspace():
            header = line.strip()
            if header.startswith("Display ") or header.startswith(
                    "Invalid display"):
                current = {"valid": header.startswith("Display "),
                           "bus": None, "connector": "", "mfg": "",
                           "model": "", "serial": ""}
                monitors.append(current)
            else:
                current = None
            continue
        if current is None or ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        if key == "I2C bus":
            bus = re.search(r"i2c-(\d+)", value)
            if bus:
                current["bus"] = int(bus.group(1))
        elif key == "DRM connector":
            current["connector"] = value
        elif key == "Mfg id":
            current["mfg"] = value.split()[0] if value else ""
        elif key == "Model":
            current["model"] = value
        elif key == "Serial number":
            current["serial"] = value
    return monitors


def _same_monitor(output, monitor):
    if not output.get("model") or output["model"] != monitor["model"]:
        return False
    if output.get("mfg") and monitor["mfg"] and \
            output["mfg"] != monitor["mfg"]:
        return False
    if output.get("serial") and monitor["serial"] and \
            output["serial"] != monitor["serial"]:
        return False
    return True


def match_outputs(outputs, monitors):
    """
    Maps xrandr outputs to usable ddcutil monitors.
    outputs - list of dicts from check_displays.extract_display_info
    monitors - list of dicts from parse_detect
    returns {output name: monitor dict}

    Matching uses the EDID identity (manufacturer, model, serial) both tools
    report, since xrandr output names and DRM connector names differ on some
    drivers. The connector name is only used when xrandr has no EDID.
    """
    mapping = {}
    unused = [m for m in monitors if m["valid"] and m["bus"] is not None]
    for output in outputs:
        found = next((m for m in unused if _same_monitor(output, m)), None)
        if found is None and not output.get("model"):
            found = next((m for m in unused if m["connector"].split("-", 1)[-1]
                          == output["name"]), None)
        if found is not None:
            unused.remove(found)
            mapping[output["name"]] = found
    return mapping


def detect():
    """runs `ddcutil detect` and parses it"""
    return parse_detect(_run(["ddcutil", "detect"], timeout=60))


def parse_brightness(output):
    """returns (current, maximum) from `ddcutil getvcp 10` output"""
    match = _VCP_VALUE.search(output)
    if not match:
        raise ValueError("unexpected ddcutil output: " + output.strip())
    current, maximum = int(match.group(1)), int(match.group(2))
    if maximum <= 0:
        raise ValueError("monitor reported a maximum brightness of 0")
    return current, maximum


def get_brightness(bus):
    """returns (current, maximum) brightness of the monitor on the I2C bus"""
    return parse_brightness(_run(["ddcutil", "--bus", str(bus),
                                  "getvcp", "10"]))


def set_brightness(bus, value):
    _run(["ddcutil", "--bus", str(bus), "setvcp", "10", str(int(value))])
