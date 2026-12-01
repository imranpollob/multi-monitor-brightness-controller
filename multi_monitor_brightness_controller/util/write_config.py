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

from multi_monitor_brightness_controller.util.read_config import DISPLAY_PREFIX


def write_configuration(file_path, temperature, displays):
    """
    writes the configuration file as set in brightness controller
    temperature - name of the selected color temperature
    displays - list of (display_name, (brightness, red, green, blue))
    """
    config = configparser.RawConfigParser()
    config["general"] = {"temperature": str(temperature)}
    for name, (brightness, red, green, blue) in displays:
        config[DISPLAY_PREFIX + name] = {
            "brightness": str(brightness),
            "red": str(red),
            "green": str(green),
            "blue": str(blue),
        }
    with open(file_path, "w") as configfile:
        config.write(configfile)
