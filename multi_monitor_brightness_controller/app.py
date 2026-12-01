#!/usr/bin/python3
# -*- coding: utf-8 -*-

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

import sys
import os
import subprocess
import threading
from os import path, remove, makedirs
from qtpy import QtGui, QtWidgets
from qtpy.QtCore import QSize, Qt
from qtpy.QtGui import QIcon
from multi_monitor_brightness_controller import APP_ID, APP_NAME
from multi_monitor_brightness_controller.util.QtSingleApplication import QtSingleApplication
from multi_monitor_brightness_controller.ui.mainwindow import Ui_MainWindow
from multi_monitor_brightness_controller.ui.license import Ui_Form as License_Ui_Form
from multi_monitor_brightness_controller.ui.about import Ui_Form as About_Ui_Form
from multi_monitor_brightness_controller.ui.help import Ui_Form as Help_Ui_Form
from multi_monitor_brightness_controller.util import executor as Executor
from multi_monitor_brightness_controller.util import check_displays as CDisplay
from multi_monitor_brightness_controller.util import ddc as DDC
from multi_monitor_brightness_controller.util import write_config as WriteConfig
from multi_monitor_brightness_controller.util import read_config as ReadConfig
from multi_monitor_brightness_controller.util import resource_provider as rp

# slider position (0-99) -> xrandr factor; 99 means 100%
SLIDER_MAX = 99

TEMPERATURES = {
    'Default': (255, 255, 255),
    '1900K Candle': (255, 147, 41),
    '2600K 40W Tungsten': (255, 197, 143),
    '2850K 100W Tungsten': (255, 214, 170),
    '3200K Halogen': (255, 241, 224),
    '5200K Carbon Arc': (255, 250, 244),
    '5400K High Noon': (255, 255, 251),
    '6000K Direct Sun': (255, 255, 255),
    '7000K Overcast Sky': (201, 226, 255),
    '20000K Clear Blue Sky': (64, 156, 255),
}
# shown when the R/G/B sliders were moved by hand
CUSTOM = 'Custom'


def slider_to_factor(value):
    """maps slider position 0..99 to 0.01..1.00"""
    return round((value + 1) / 100, 2)


def default_config_path():
    config_home = os.environ.get("XDG_CONFIG_HOME") or \
        path.join(path.expanduser("~"), ".config")
    return path.join(config_home, APP_ID, "settings")


class DisplayPanel(QtWidgets.QGroupBox):
    """
    Brightness and RGB sliders for a single display.
    Uses xrandr (software) by default, ddcutil when hardware brightness (DDC) is on
    and the display could be matched to a DDC capable monitor.
    """

    def __init__(self, info, parent=None):
        QtWidgets.QGroupBox.__init__(self, parent)
        self.name = info["name"]
        self.info = info
        self.ddc_bus = None
        self.ddc_max = None
        self.ddc_value = None
        # hardware brightness when DDC was switched on, restored when it is
        # switched off again
        self.ddc_restore_value = None
        self.direct = False
        self.soft_brightness = SLIDER_MAX
        self.temperature = 'Default'
        self._ddc_lock = threading.Lock()

        self.brightness = self._slider()
        self.red = self._slider()
        self.green = self._slider()
        self.blue = self._slider()
        # applying brightness is slow over DDC, only apply on release
        self.brightness.setTracking(False)

        layout = QtWidgets.QGridLayout(self)
        self.model_label = QtWidgets.QLabel()
        self.model_label.setAlignment(Qt.AlignHCenter)
        layout.addWidget(self.model_label, 0, 0, 1, 4)
        for column, (slider, text) in enumerate(
                ((self.brightness, "Brightness"), (self.red, "R"),
                 (self.green, "G"), (self.blue, "B"))):
            layout.addWidget(slider, 1, column, Qt.AlignHCenter)
            label = QtWidgets.QLabel(text)
            label.setAlignment(Qt.AlignHCenter)
            layout.addWidget(label, 2, column)

        self.temperature_combo = QtWidgets.QComboBox(self)
        self.temperature_combo.addItems(list(TEMPERATURES) + [CUSTOM])
        self.temperature_combo.setToolTip(
            "Color temperature of this monitor")
        temperature_label = QtWidgets.QLabel("Temperature")
        temperature_label.setBuddy(self.temperature_combo)
        layout.setRowMinimumHeight(3, 8)
        layout.addWidget(temperature_label, 4, 0, 1, 4)
        layout.addWidget(self.temperature_combo, 5, 0, 1, 4)

        self.brightness.valueChanged[int].connect(self._brightness_changed)
        for slider in (self.red, self.green, self.blue):
            slider.valueChanged[int].connect(self._color_changed)
        self.temperature_combo.activated[str].connect(self.set_temperature)
        self._update_title()
        if info.get("x") is None:
            # connected but switched off: xrandr can not adjust it
            self.setEnabled(False)
            self.setToolTip(self.toolTip() + " (display is turned off)")

    def _slider(self):
        slider = QtWidgets.QSlider(Qt.Vertical, self)
        slider.setRange(0, SLIDER_MAX)
        slider.setValue(SLIDER_MAX)
        slider.setMinimumHeight(160)
        return slider

    def _update_title(self):
        title = self.name
        if self.info.get("primary"):
            title += " (primary)"
        self.setTitle(title)
        self.model_label.setText(self.info.get("model") or "")
        self.model_label.setVisible(bool(self.info.get("model")))
        self.setToolTip(" - ".join(filter(None, (title,
                                                 self.info.get("model")))))

    @property
    def has_ddc(self):
        return self.ddc_bus is not None

    def set_ddc(self, bus, current, maximum):
        self.ddc_bus, self.ddc_value, self.ddc_max = bus, current, maximum

    def _brightness_changed(self, value):
        if self.direct:
            self.ddc_value = int(round(value / 100 * self.ddc_max))
            threading.Thread(target=self._write_ddc,
                             args=(self.ddc_value,), daemon=True).start()
        else:
            self.soft_brightness = value
            self.apply()

    def _write_ddc(self, value):
        with self._ddc_lock:
            try:
                DDC.set_brightness(self.ddc_bus, value)
            except Exception as e:
                print("ddcutil error on {}: {}".format(self.name, e))

    def apply(self, *_):
        """pushes the current values to the display through xrandr"""
        brightness = 1.0 if self.direct else \
            slider_to_factor(self.soft_brightness)
        if not self.isEnabled():
            return
        try:
            Executor.execute_command(
                "xrandr --output %s --brightness %s --gamma %s:%s:%s" % (
                    self.name, brightness,
                    slider_to_factor(self.red.value()),
                    slider_to_factor(self.green.value()),
                    slider_to_factor(self.blue.value())))
        except (subprocess.CalledProcessError, OSError) as e:
            print("xrandr failed for {}: {}".format(self.name, e))

    def set_direct(self, enabled):
        """switches the brightness slider between xrandr and DDC control"""
        enabled = enabled and self.has_ddc
        if enabled == self.direct:
            return
        self.direct = enabled
        self.brightness.blockSignals(True)
        if enabled:
            try:
                # the monitor's own buttons may have changed it since startup;
                # the lock waits for a write still in progress on this bus
                with self._ddc_lock:
                    self.ddc_value = DDC.get_brightness(self.ddc_bus)[0]
            except Exception as e:
                print("ddcutil getvcp failed on {}: {}".format(self.name, e))
            self.ddc_restore_value = self.ddc_value
            self.brightness.setRange(0, 100)
            self.brightness.setValue(
                int(round(self.ddc_value / self.ddc_max * 100)))
        else:
            if self.ddc_restore_value is not None and \
                    self.ddc_restore_value != self.ddc_value:
                self.ddc_value = self.ddc_restore_value
                threading.Thread(target=self._write_ddc,
                                 args=(self.ddc_value,), daemon=True).start()
            self.ddc_restore_value = None
            self.brightness.setRange(0, SLIDER_MAX)
            self.brightness.setValue(self.soft_brightness)
        self.brightness.blockSignals(False)
        self.apply()

    def set_rgb(self, rgb):
        """rgb - (red, green, blue) in the range 0 to 255"""
        self._set_quietly((self.red, self.green, self.blue),
                          [int(c * 100 / 255) for c in rgb])
        self.apply()

    def set_temperature(self, name):
        """applies a color temperature preset to this monitor"""
        rgb = TEMPERATURES.get(name)
        if rgb is None:
            # "Custom" only describes hand-set sliders, nothing to apply
            self._show_temperature(self.temperature)
            return
        self.set_rgb(rgb)
        self._show_temperature(name)

    def _color_changed(self, *_):
        self.apply()
        self._show_temperature(CUSTOM)

    def _show_temperature(self, name):
        if name not in TEMPERATURES:
            name = CUSTOM
        self.temperature = name
        self.temperature_combo.setCurrentText(name)

    def settings(self):
        """returns (brightness, red, green, blue) in the range 0 to 99"""
        return (self.soft_brightness, self.red.value(), self.green.value(),
                self.blue.value())

    def load(self, values, temperature=None):
        """
        values - (brightness, red, green, blue) in the range 0 to 99
        temperature - name of the preset these colors came from, if any
        """
        values = [max(0, min(SLIDER_MAX, int(v))) for v in values]
        self.soft_brightness = values[0]
        sliders = [self.red, self.green, self.blue]
        if not self.direct:
            sliders.insert(0, self.brightness)
        else:
            values = values[1:]
        self._set_quietly(sliders, values)
        self.apply()
        self._show_temperature(temperature or CUSTOM)

    @staticmethod
    def _set_quietly(sliders, values):
        for slider, value in zip(sliders, values):
            slider.blockSignals(True)
            slider.setValue(value)
            slider.blockSignals(False)


class MyApplication(QtWidgets.QMainWindow):

    def __init__(self, parent=None):
        """Initializes"""
        QtWidgets.QMainWindow.__init__(self, parent)

        self.tray_menu = None
        self.tray_icon = None
        self.license_widget = None
        self.about_widget = None
        self.help_widget = None
        self.APP = None
        self.default_config = default_config_path()

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle(APP_NAME)
        self.ui_icon = QIcon()
        self.ui_icon.addFile(rp.icon_path(), QSize(), QIcon.Normal, QIcon.Off)
        self.setWindowIcon(self.ui_icon)

        # xrandr order is what older versions called primary/secondary
        detected = CDisplay.extract_display_info(
            CDisplay.query_xrandr(verbose=True))
        self.xrandr_order = [info["name"] for info in detected]
        self.display_info = CDisplay.sort_left_to_right(detected)
        self.panels = [DisplayPanel(info) for info in self.display_info]
        self.no_of_connected_dev = len(self.panels)
        self._build_layout()

        self.setup_default_directory()
        self.setup_ddc()
        self.connect_handlers()
        self.setup_widgets()

        # hardware brightness is the better way to dim, so use it whenever
        # at least one monitor supports it
        if self.ui.directControlBox.isEnabled():
            self.ui.directControlBox.setChecked(True)

        if path.exists(self.default_config):
            self.load_settings(self.default_config)

        self.canCloseToTray = False

        if QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
            self.canCloseToTray = True
            self.setup_tray(parent)

    def _build_layout(self):
        """
        Replaces the fixed two display layout of the designer form with one
        panel per connected display, ordered as they are arranged on screen.
        """
        ui = self.ui
        central = QtWidgets.QWidget()
        main_layout = QtWidgets.QVBoxLayout(central)

        row = QtWidgets.QWidget()
        row_layout = QtWidgets.QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        for panel in self.panels:
            row_layout.addWidget(panel)
        if not self.panels:
            row_layout.addWidget(QtWidgets.QLabel("No displays detected"))

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(row)
        visible = max(1, min(len(self.panels), 4))
        panel_width = max([p.sizeHint().width() for p in self.panels] +
                          [220])
        scroll.setMinimumWidth(visible * panel_width +
                               (visible - 1) * row_layout.spacing())
        scroll.setMinimumHeight(row.sizeHint().height() +
                                scroll.horizontalScrollBar().sizeHint()
                                .height())
        main_layout.addWidget(scroll, 1)

        # reuse the Direct Control (DDC) controls of the designer form; they
        # must be moved before the old central widget (and its children) is
        # deleted
        bottom = QtWidgets.QHBoxLayout()
        bottom.addWidget(ui.directControlBox)
        bottom.addWidget(ui.ddcutilsNotInstalled, 1)
        ui.directControlBox.setText("Hardware brightness (DDC)")
        ui.directControlBox.setToolTip(
            "Change the monitor's real backlight instead of dimming the "
            "picture in software. Needs ddcutil and a DDC/CI monitor.")
        main_layout.addLayout(bottom)

        self.setMinimumSize(0, 0)
        self.setMaximumSize(QtWidgets.QWIDGETSIZE_MAX,
                            QtWidgets.QWIDGETSIZE_MAX)
        self.setCentralWidget(central)
        self.adjustSize()

    def setup_ddc(self):
        """matches displays to ddcutil monitors for hardware brightness"""
        usable, message = DDC.availability()
        if not usable:
            self.ui.ddcutilsNotInstalled.setText(message)
            return
        try:
            mapping = DDC.match_outputs(self.display_info, DDC.detect())
        except Exception as e:
            print("ddcutil detect failed: " + str(e))
            mapping = {}
        for panel in self.panels:
            monitor = mapping.get(panel.name)
            if monitor is None:
                continue
            try:
                current, maximum = DDC.get_brightness(monitor["bus"])
            except Exception as e:
                print("ddcutil getvcp failed on {}: {}".format(panel.name, e))
                continue
            panel.set_ddc(monitor["bus"], current, maximum)

        supported = [p.name for p in self.panels if p.has_ddc]
        if supported:
            self.ui.directControlBox.setEnabled(True)
            self.ui.ddcutilsNotInstalled.setVisible(
                len(supported) != len(self.panels))
            self.ui.ddcutilsNotInstalled.setText(
                "Available for: " + ", ".join(supported))
        else:
            self.ui.ddcutilsNotInstalled.setText(
                "No DDC capable displays found")

    def setup_default_directory(self):
        """ Create default settings directory if it doesnt exist """
        directory = path.dirname(self.default_config)
        if not path.exists(directory):
            try:
                makedirs(directory)
            except OSError as e:
                self._show_error(str(e))

    def closeEvent(self, event):
        """ Override CloseEvent for system tray """
        if not self.isVisible():
            reply = QtWidgets.QMessageBox.question(self, 'Message',
                                                   "Are you sure to quit?",
                                                   QtWidgets.QMessageBox.Yes |
                                                   QtWidgets.QMessageBox.No,
                                                   QtWidgets.QMessageBox.No)
            if reply == QtWidgets.QMessageBox.Yes:
                event.accept()
                sys.exit(self.APP.exec_())
            else:
                event.ignore()
            return
        else:
            # fixes an odd event bug, the app never shows but prevents closing
            self.show()
            self.hide()
            event.ignore()

    def trayClose(self):
        reply = QtWidgets.QMessageBox.question(self, 'Message',
                                               "Are you sure to quit?",
                                               QtWidgets.QMessageBox.Yes |
                                               QtWidgets.QMessageBox.No,
                                               QtWidgets.QMessageBox.No)
        if reply == QtWidgets.QMessageBox.Yes:
            sys.exit(self.APP.exec_())

    def setup_tray(self, parent):
        # Setup system tray
        self.tray_menu = QtWidgets.QMenu(parent)

        show_action = QtWidgets.QAction("Show", self,
                                        statusTip="Show",
                                        triggered=self.show)
        quit_action = QtWidgets.QAction("Quit", self,
                                        statusTip="Quit",
                                        triggered=self.trayClose)
        self.tray_menu.addAction(show_action)
        self.tray_menu.addAction(quit_action)

        icon = QtGui.QIcon()
        icon.addPixmap(QtGui.QPixmap(rp.icon_path()), QtGui.QIcon.Normal,
                       QtGui.QIcon.Off)

        self.tray_icon = QtWidgets.QSystemTrayIcon(icon, self)
        self.tray_icon.activated.connect(self._icon_activated)
        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.show()

    def _icon_activated(self, reason):
        if reason in (QtWidgets.QSystemTrayIcon.Trigger,
                      QtWidgets.QSystemTrayIcon.DoubleClick):
            self.show()

    def setup_widgets(self):
        """connects the form widgets with functions"""
        self.license_widget = LicenseForm()
        self.license_widget.set_main_window(self)
        self.license_widget.hide()

        self.about_widget = AboutForm()
        self.about_widget.set_main_window(self)
        self.about_widget.hide()

        self.help_widget = HelpForm()
        self.help_widget.set_main_window(self)
        self.help_widget.hide()

    def connect_handlers(self):
        """Connects the handlers of GUI widgets"""
        self.ui.directControlBox.stateChanged.connect(self.directControlUpdate)

        if path.exists(self.default_config):
            self.ui.actionClearDefault.setVisible(True)
        self.ui.actionClearDefault.triggered.connect(
            self.delete_default_settings)
        self.ui.actionDefault.triggered.connect(
            lambda: self.save_settings(True))

        self.ui.actionAbout.triggered.connect(self.show_about)
        self.ui.actionExit.triggered.connect(self.close)
        self.ui.actionHelp.triggered.connect(self.show_help)
        self.ui.actionLicense.triggered.connect(self.show_license)
        self.ui.actionSave.triggered.connect(lambda: self.save_settings())
        self.ui.actionLoad.triggered.connect(lambda: self.load_settings())

    def directControlUpdate(self, *_):
        enabled = self.ui.directControlBox.isChecked()
        for panel in self.panels:
            panel.set_direct(enabled)

    def show_about(self):
        """ Shows the About widget"""
        self.about_widget.show()

    def show_license(self):
        """ Shows the License widget"""
        self.license_widget.show()

    def show_help(self):
        """ Shows the Help Widget"""
        self.help_widget.show()

    def save_settings(self, default=False):
        """ save current settings of every display"""
        file_path = self.default_config if default else \
            QtWidgets.QFileDialog.getSaveFileName()[0]
        if not file_path:
            return
        try:
            WriteConfig.write_configuration(
                file_path,
                [(panel.name, panel.settings(), panel.temperature)
                 for panel in self.panels])
            if default:
                self.ui.actionClearDefault.setVisible(True)
        except OSError:
            self._show_error(
                "Does not have permission to write file at " + file_path)

    def _show_error(self, message):
        """ Shows an Error Message"""
        QtWidgets.QMessageBox.critical(self, 'Error', message)

    def delete_default_settings(self):
        """
        delete default settings
        """
        if path.exists(self.default_config):
            try:
                remove(self.default_config)
                self.ui.actionClearDefault.setVisible(False)
            except OSError as e:
                self._show_error(str(e))
        else:
            return False

    def load_settings(self, location=None):
        """
        Load saved display settings. Displays are matched by name; settings
        of displays that are not connected are ignored. Files saved by older
        versions that do not name a display apply to the displays in the
        order xrandr lists them.
        """
        file_path = location or QtWidgets.QFileDialog.getOpenFileName()[0]
        if not file_path or not path.exists(file_path):
            return
        try:
            entries = ReadConfig.read_configuration(file_path)
        except Exception as e:
            self._show_error("Could not read settings: " + str(e))
            return

        by_name = {panel.name: panel for panel in self.panels}
        xrandr_order = [by_name[name] for name in self.xrandr_order]
        used = set()
        for position, (name, values, temperature) in enumerate(entries):
            panel = by_name.get(name)
            if panel is None and name is None and \
                    position < len(xrandr_order):
                panel = xrandr_order[position]
            if panel is None or panel.name in used:
                continue
            used.add(panel.name)
            panel.load(values, temperature)


class LicenseForm(QtWidgets.QWidget):
    """License Form widget initialization"""

    def __init__(self, parent=None):
        QtWidgets.QWidget.__init__(self, parent)
        self.ui = License_Ui_Form()
        self.ui.setupUi(self)
        self.setWindowTitle(APP_NAME)
        # self.connect_handlers()
        self.main_window = None
        self.entry_id = None

    def set_main_window(self, main_win):
        """assigns main_win as main_window"""
        self.main_window = main_win


class AboutForm(QtWidgets.QWidget):
    """About Form widget initialization"""

    def __init__(self, parent=None):
        QtWidgets.QWidget.__init__(self, parent)
        self.ui = About_Ui_Form()
        self.ui.setupUi(self)
        self.setWindowTitle(APP_NAME)
        self.main_window = None
        self.entry_id = None

    def set_main_window(self, main_win):
        """assigns main_win as main_window"""
        self.main_window = main_win


class HelpForm(QtWidgets.QWidget):
    """Help Form widget initialization"""

    def __init__(self, parent=None):
        QtWidgets.QWidget.__init__(self, parent)
        self.ui = Help_Ui_Form()
        self.ui.setupUi(self)
        self.setWindowTitle(APP_NAME)
        self.main_window = None
        self.entry_id = None

    def set_main_window(self, main_win):
        """assigns main_win as main_window"""
        self.main_window = main_win

def main():
    APP = QtSingleApplication(APP_ID, sys.argv)
    APP.setApplicationName(APP_NAME)
    APP.setDesktopFileName(APP_ID)
    if APP.isRunning():
        sys.exit(0)
    WINDOW = MyApplication()
    WINDOW.APP = APP
    APP.setActivationWindow(WINDOW)
    WINDOW.show()
    sys.exit(APP.exec_())

if __name__ == "__main__":
    main()
