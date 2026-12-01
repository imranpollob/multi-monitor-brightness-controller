#!/usr/bin/env python3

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

import configparser

DISPLAY_PREFIX = "display "


def read_configuration(file_path):
    """
    reads configuration from given file path
    returns (temperature, entries)
    entries is a list of (display_name, (brightness, red, green, blue)).
    Files written by older versions store a "primary" and an optional
    "secondary" display; their entries come first, in that order.
    display_name is None when the file does not name the display.
    """
    config = configparser.RawConfigParser()
    config.read(file_path)

    if config.has_section("primary"):
        return _read_legacy(config)

    temperature = config.get("general", "temperature", fallback="Default")
    entries = []
    for section in config.sections():
        if section.startswith(DISPLAY_PREFIX):
            entries.append((section[len(DISPLAY_PREFIX):],
                            _read_values(config, section)))
    return temperature, entries


def _read_values(config, section):
    return tuple(config.getint(section, key)
                 for key in ("brightness", "red", "green", "blue"))


def _read_legacy(config):
    temperature = config.get("primary", "temperature", fallback="Default")
    sections = ["primary"]
    if config.getboolean("primary", "has_secondary", fallback=False) and \
            config.has_section("secondary"):
        sections.append("secondary")
    entries = []
    for section in sections:
        source = config.get(section, "source", fallback=None)
        if source in (None, "", "None", "Default"):
            source = None
        entries.append((source, _read_values(config, section)))
    return temperature, entries
