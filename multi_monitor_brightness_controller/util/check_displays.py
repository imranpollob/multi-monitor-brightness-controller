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

import subprocess
import shlex
import re


def query_xrandr(verbose=False):
    query = "xrandr --verbose" if verbose else "xrandr --query"
    xrandr_output = subprocess.Popen(shlex.split(query), stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT)
    stdout, stderr = xrandr_output.communicate()
    return str(stdout, "utf-8")


def extract_displays(output):
    pattern = re.compile(r'\b({0})\b'.format("connected"), flags=re.IGNORECASE)
    lines = output.splitlines()
    connected = [line for line in lines if pattern.search(line)]
    connected_displays = list(
        map(lambda display: display.split()[0], connected))
    return connected_displays


_HEADER = re.compile(
    r'^(?P<name>\S+)\s+connected(?P<primary>\s+primary)?'
    r'(?:\s+(?P<w>\d+)x(?P<h>\d+)\+(?P<x>-?\d+)\+(?P<y>-?\d+))?')


def _edid_text(block):
    return bytes(b for b in block[5:18] if 32 <= b < 127).decode().strip()


def parse_edid(hex_string):
    """
    Extracts (manufacturer id, model name, serial) from a raw EDID hex dump.
    Missing values are returned as empty strings.
    """
    try:
        data = bytes.fromhex(hex_string)
    except ValueError:
        return "", "", ""
    if len(data) < 128:
        return "", "", ""
    word = (data[8] << 8) | data[9]
    mfg = "".join(chr(((word >> shift) & 0x1f) + 64) for shift in (10, 5, 0))
    model = serial = ""
    for offset in (54, 72, 90, 108):
        block = data[offset:offset + 18]
        if block[0:3] == b"\x00\x00\x00":
            if block[3] == 0xFC:
                model = _edid_text(block)
            elif block[3] == 0xFF:
                serial = _edid_text(block)
    return mfg, model, serial


def extract_display_info(output):
    """
    Parses `xrandr --query` (or `xrandr --verbose`) output.
    Returns a list of dicts, one per connected output, in xrandr order:
    {name, primary, x, y, mfg, model, serial}
    Position, EDID fields are None/empty when xrandr does not report them.
    """
    displays = []
    current = None
    edid_lines = None
    for line in output.splitlines():
        match = _HEADER.match(line)
        if match or (line and not line[0].isspace()):
            current = None
            edid_lines = None
            if match:
                current = {
                    "name": match.group("name"),
                    "primary": bool(match.group("primary")),
                    "x": int(match.group("x")) if match.group("x") else None,
                    "y": int(match.group("y")) if match.group("y") else None,
                    "mfg": "", "model": "", "serial": "",
                }
                displays.append(current)
            continue
        if current is None:
            continue
        stripped = line.strip()
        if edid_lines is not None:
            if re.fullmatch(r"[0-9a-fA-F]+", stripped):
                edid_lines.append(stripped)
                continue
            current["mfg"], current["model"], current["serial"] = \
                parse_edid("".join(edid_lines))
            edid_lines = None
        if stripped.startswith("EDID:"):
            edid_lines = []
    if current is not None and edid_lines:
        current["mfg"], current["model"], current["serial"] = \
            parse_edid("".join(edid_lines))
    return displays


def sort_left_to_right(displays):
    """Orders displays by their position on screen (unpositioned last)."""
    return sorted(displays, key=lambda d: (d["x"] is None, d["x"] or 0,
                                           d["y"] or 0))


def detect_display_devices():
    """
    Detects available displays.
    returns connected_displays
    This contains the available device names compatible with xrandr
    """
    return extract_displays(query_xrandr())


def detect_display_info():
    """
    Detects connected displays with position and EDID identity,
    ordered left to right as they are arranged on screen.
    """
    return sort_left_to_right(extract_display_info(query_xrandr(verbose=True)))


if __name__ == '__main__':
    print(detect_display_info())
