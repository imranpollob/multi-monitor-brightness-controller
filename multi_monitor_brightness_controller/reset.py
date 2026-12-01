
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
# along with Multi-Monitor Brightness Controller.  If not, see
# <http://www.gnu.org/licenses/>.

"""Resets brightness and gamma of every connected display to normal."""

import subprocess

from multi_monitor_brightness_controller.util import check_displays


def main():
    for name in check_displays.detect_display_devices():
        subprocess.run(["xrandr", "--output", name, "--brightness", "1",
                        "--gamma", "1:1:1"], check=False)


if __name__ == "__main__":
    main()
