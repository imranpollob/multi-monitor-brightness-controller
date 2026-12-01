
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

from qtpy import QtCore, QtWidgets

from multi_monitor_brightness_controller import (APP_NAME, HOMEPAGE,
                                                  UPSTREAM, __version__)

ABOUT_HTML = """
<h2 align="center">{name} {version}</h2>
<p align="center">Control the brightness and color of every connected
monitor on Linux.</p>
<p align="center"><a href="{homepage}">{homepage}</a></p>
<hr>
<p><b>Based on Brightness Controller</b> by Amit Seal Ami
(<a href="{upstream}">{upstream}</a>), with significant contributions by
Archisman Panigrahi, Jahan Addison, Zlatan Vasović and Soggy-Pancake.</p>
<p>Licensed under the GNU General Public License, version 3 or later.</p>
"""


class Ui_Form(object):
    def setupUi(self, Form):
        Form.setWindowTitle("About")
        Form.resize(460, 300)
        layout = QtWidgets.QVBoxLayout(Form)
        self.text = QtWidgets.QLabel(Form)
        self.text.setWordWrap(True)
        self.text.setTextFormat(QtCore.Qt.RichText)
        self.text.setOpenExternalLinks(True)
        self.text.setText(ABOUT_HTML.format(
            name=APP_NAME, version=__version__, homepage=HOMEPAGE,
            upstream=UPSTREAM))
        layout.addWidget(self.text)
