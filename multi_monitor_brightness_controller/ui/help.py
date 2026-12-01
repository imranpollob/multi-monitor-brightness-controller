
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

from qtpy import QtWidgets

HELP_HTML = """
<p>Every connected monitor gets its own panel, ordered left to right as the
monitors are arranged on your desktop. Each panel has a <b>Brightness</b>
slider, <b>R</b>, <b>G</b>, <b>B</b> sliders for the color balance, and a
<b>Temperature</b> preset.</p>

<h3>Temperature</h3>
<p>Applies a color temperature preset to that monitor only, for example to
make monitors of different brands look the same. Moving an R, G or B slider
by hand shows <i>Custom</i>.</p>

<h3>Hardware brightness (DDC)</h3>
<p>Changes the monitor's own backlight through DDC/CI, like pressing the
buttons on the monitor, instead of dimming the picture in software. Requires
<code>ddcutil</code> and a monitor that supports DDC/CI; laptop screens
usually do not. It is switched on automatically when a monitor supports it;
monitors that cannot be controlled this way keep using software brightness.
Switching it off puts each backlight back where it was.</p>

<h3>Save / Load Settings</h3>
<p>Saves the brightness and color of every monitor to a file, and loads it
back. Settings are matched to monitors by their output name.</p>

<h3>Save Current as Default</h3>
<p>Restores these settings every time the application starts.</p>

<p>Software brightness uses <code>xrandr</code> and only works in an X11
session, not under Wayland.</p>
"""


class Ui_Form(object):
    def setupUi(self, Form):
        Form.setWindowTitle("Help")
        Form.resize(480, 420)
        layout = QtWidgets.QVBoxLayout(Form)
        self.text = QtWidgets.QTextBrowser(Form)
        self.text.setHtml(HELP_HTML)
        layout.addWidget(self.text)
