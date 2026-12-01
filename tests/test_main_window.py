import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("qtpy.QtWidgets")

from multi_monitor_brightness_controller import app as app_module  # noqa: E402,E501
from multi_monitor_brightness_controller.util import executor, ddc  # noqa: E402
from multi_monitor_brightness_controller.util import check_displays  # noqa: E402

NAMES = ["DP-0", "HDMI-0", "DP-2", "DP-4"]
# x positions: xrandr lists DP-0, HDMI-0, DP-2, DP-4 but they are arranged
# DP-0, DP-2, HDMI-0, DP-4 from left to right
POSITIONS = [0, 3000, 1080, 4920]


def xrandr_output(count):
    lines = ["Screen 0: minimum 8 x 8, current 4920 x 1920"]
    for name, x in list(zip(NAMES, POSITIONS))[:count]:
        lines.append("%s connected %s1920x1080+%d+0 (normal) 1mm x 1mm" %
                     (name, "primary " if name == "DP-2" else "", x))
        lines.append("   1920x1080     60.00*+")
    lines.append("DP-5 disconnected (normal left inverted right)")
    return "\n".join(lines) + "\n"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def make_window(app, monkeypatch, tmp_path):
    commands = []
    monkeypatch.setattr(executor, "execute_command",
                        lambda cmd: commands.append(" ".join(cmd.split())))
    monkeypatch.setattr(app_module, "default_config_path",
                        lambda: str(tmp_path / "settings"))
    def no_real_ddc(bus):
        raise RuntimeError("tests must not talk to real monitors")
    monkeypatch.setattr(ddc, "get_brightness", no_real_ddc)
    monkeypatch.setattr(ddc, "set_brightness", lambda bus, value: None)
    monkeypatch.setattr(ddc, "availability",
                        lambda: (False, "Install ddcutil for hardware brightness"))

    def make(count):
        monkeypatch.setattr(check_displays, "query_xrandr",
                            lambda verbose=False: xrandr_output(count))
        window = app_module.MyApplication()
        commands.clear()
        return window, commands
    return make


def write_settings(file_path, names):
    from multi_monitor_brightness_controller.util import write_config
    write_config.write_configuration(
        file_path, [(name, (50, 99, 99, 99), "Default") for name in names])


def targets(commands):
    return [re.search(r"--output (\S+)", c).group(1) for c in commands]


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_one_panel_per_display_each_driving_its_own_output(make_window,
                                                           count):
    window, commands = make_window(count)
    expected = check_displays.sort_left_to_right(
        check_displays.extract_display_info(xrandr_output(count)))
    assert [p.name for p in window.panels] == [d["name"] for d in expected]

    for panel in window.panels:
        commands.clear()
        panel.brightness.setValue(49)
        panel.red.setValue(0)
        assert targets(commands) == [panel.name, panel.name]
        assert commands[-1] == ("xrandr --output %s --brightness 0.5 "
                                "--gamma 0.01:1.0:1.0" % panel.name)


def test_three_displays_ordered_left_to_right(make_window):
    window, _ = make_window(3)
    assert [p.name for p in window.panels] == ["DP-0", "DP-2", "HDMI-0"]
    assert "(primary)" in window.panels[1].title()


def test_slider_extremes(make_window):
    window, commands = make_window(1)
    panel = window.panels[0]
    panel.brightness.setValue(0)
    assert "--brightness 0.01 " in commands[-1]
    panel.brightness.setValue(99)
    assert "--brightness 1.0 " in commands[-1]


def test_save_and_load_round_trip(make_window, tmp_path):
    window, commands = make_window(3)
    window.panels[2].brightness.setValue(30)
    window.panels[0].blue.setValue(40)
    window.save_settings(True)
    assert os.path.exists(window.default_config)

    window, commands = make_window(3)
    window.load_settings(window.default_config)
    by_name = {p.name: p.settings() for p in window.panels}
    assert by_name["HDMI-0"] == (30, 99, 99, 99)
    assert by_name["DP-0"] == (99, 99, 99, 40)
    assert by_name["DP-2"] == (99, 99, 99, 99)


def test_load_ignores_unplugged_displays(make_window, tmp_path):
    window, _ = make_window(4)
    window.panels[3].brightness.setValue(10)  # DP-4
    window.save_settings(True)
    window, commands = make_window(2)
    window.load_settings(window.default_config)
    assert "DP-4" not in targets(commands)


def test_legacy_two_display_file(make_window, tmp_path):
    legacy = tmp_path / "legacy"
    legacy.write_text(
        "[primary]\nhas_secondary = True\nbrightness = 50\nred = 60\n"
        "green = 70\nblue = 80\nsource = Default\ntemperature = Default\n"
        "[secondary]\nbrightness = 20\nred = 99\ngreen = 99\nblue = 99\n"
        "source = DP-2\ntemperature = Default\n")
    window, _ = make_window(3)
    window.load_settings(str(legacy))
    by_name = {p.name: p.settings() for p in window.panels}
    # unnamed primary falls back to the first display in xrandr order
    assert by_name["DP-0"] == (50, 60, 70, 80)
    assert by_name["DP-2"] == (20, 99, 99, 99)
    assert by_name["HDMI-0"] == (99, 99, 99, 99)


def wait_for_ddc_threads():
    import threading
    for thread in threading.enumerate():
        if thread.daemon and thread.is_alive():
            thread.join(timeout=2)


def test_direct_control_only_affects_ddc_displays(make_window, monkeypatch):
    window, commands = make_window(3)
    writes = []
    monkeypatch.setattr(ddc, "set_brightness",
                        lambda bus, value: writes.append((bus, value)))
    monkeypatch.setattr(ddc, "get_brightness", lambda bus: (40, 80))
    ddc_panel = window.panels[1]
    ddc_panel.set_ddc(bus=7, current=40, maximum=80)
    window.panels[0].brightness.setValue(30)

    window.ui.directControlBox.setEnabled(True)
    window.ui.directControlBox.setChecked(True)
    assert ddc_panel.direct and not window.panels[0].direct
    assert ddc_panel.brightness.value() == 50
    # xrandr brightness of the DDC display is reset, others are untouched
    assert commands[-1].startswith("xrandr --output DP-2 --brightness 1.0 ")

    commands.clear()
    ddc_panel.brightness.setValue(100)
    wait_for_ddc_threads()
    assert writes == [(7, 80)] and commands == []

    # switching DDC off puts the backlight back where it was (40)
    window.ui.directControlBox.setChecked(False)
    wait_for_ddc_threads()
    assert writes == [(7, 80), (7, 40)]
    assert ddc_panel.ddc_value == 40
    assert ddc_panel.brightness.value() == 99
    assert window.panels[0].brightness.value() == 30


def test_ddc_rereads_monitor_when_switched_on(make_window, monkeypatch):
    window, _ = make_window(2)
    writes = []
    monkeypatch.setattr(ddc, "set_brightness",
                        lambda bus, value: writes.append((bus, value)))
    panel = window.panels[0]
    panel.set_ddc(bus=3, current=20, maximum=100)
    # changed with the monitor's buttons after the app started
    monkeypatch.setattr(ddc, "get_brightness", lambda bus: (65, 100))
    panel.set_direct(True)
    assert panel.brightness.value() == 65
    # switching off without moving the slider sends nothing to the monitor
    panel.set_direct(False)
    wait_for_ddc_threads()
    assert writes == []


def test_failing_output_does_not_stop_the_others(make_window, monkeypatch):
    import subprocess
    window, _ = make_window(3)
    reached = []

    def execute(cmd):
        if "--output HDMI-0" in cmd:
            raise subprocess.CalledProcessError(1, cmd)
        reached.append(" ".join(cmd.split()))
    monkeypatch.setattr(executor, "execute_command", execute)
    write_settings(window.default_config, ["DP-0", "HDMI-0", "DP-2"])
    window.load_settings(window.default_config)
    assert sorted(targets(reached)) == ["DP-0", "DP-2"]


def test_connected_but_disabled_output_is_not_driven(make_window,
                                                      monkeypatch):
    monkeypatch.setattr(
        check_displays, "query_xrandr", lambda verbose=False:
        xrandr_output(2) + "eDP-1 connected (normal left inverted right)\n")
    window = app_module.MyApplication()
    commands = []
    monkeypatch.setattr(executor, "execute_command", commands.append)
    off = next(p for p in window.panels if p.name == "eDP-1")
    assert not off.isEnabled()
    write_settings(window.default_config, ["DP-0", "HDMI-0", "eDP-1"])
    window.load_settings(window.default_config)
    assert "eDP-1" not in " ".join(commands)
    assert len(commands) == 2


def test_settings_live_in_own_config_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert app_module.default_config_path() == str(
        tmp_path / "multi-monitor-brightness-controller" / "settings")


def test_reset_restores_every_display(monkeypatch):
    from multi_monitor_brightness_controller import reset
    calls = []
    monkeypatch.setattr(check_displays, "query_xrandr",
                        lambda verbose=False: xrandr_output(3))
    monkeypatch.setattr(reset.subprocess, "run",
                        lambda args, check: calls.append(args))
    reset.main()
    assert [c[2] for c in calls] == ["DP-0", "HDMI-0", "DP-2"]
    assert all(c[3:] == ["--brightness", "1", "--gamma", "1:1:1"]
               for c in calls)


def test_temperature_for_one_monitor_only(make_window):
    window, commands = make_window(3)
    left, middle, right = window.panels
    middle.temperature_combo.setCurrentText("1900K Candle")
    middle.temperature_combo.activated[str].emit("1900K Candle")
    assert targets(commands) == ["DP-2"]
    assert (middle.red.value(), middle.green.value(),
            middle.blue.value()) == (99, 57, 16)
    assert (left.blue.value(), right.blue.value()) == (99, 99)
    assert [p.temperature for p in window.panels] == \
        ["Default", "1900K Candle", "Default"]


def test_moving_a_color_slider_marks_custom(make_window):
    window, _ = make_window(2)
    for panel in window.panels:
        panel.set_temperature("5200K Carbon Arc")
    window.panels[0].green.setValue(40)
    assert window.panels[0].temperature == "Custom"
    assert window.panels[0].temperature_combo.currentText() == "Custom"
    assert window.panels[1].temperature == "5200K Carbon Arc"
    # picking "Custom" in a panel keeps the hand-set colors
    window.panels[0].set_temperature("Custom")
    assert window.panels[0].green.value() == 40


def test_per_monitor_temperature_survives_save_and_load(make_window):
    window, _ = make_window(3)
    window.panels[0].set_temperature("1900K Candle")
    window.panels[2].set_temperature("7000K Overcast Sky")
    window.save_settings(True)

    window, _ = make_window(3)
    window.load_settings(window.default_config)
    assert [p.temperature for p in window.panels] == \
        ["1900K Candle", "Default", "7000K Overcast Sky"]
    assert window.panels[2].temperature_combo.currentText() == \
        "7000K Overcast Sky"


def test_temperature_dropdown_sits_under_the_sliders(make_window):
    window, _ = make_window(3)
    QtWidgets.QApplication.processEvents()
    for panel in window.panels:
        layout = panel.layout()
        combo_row = layout.getItemPosition(
            layout.indexOf(panel.temperature_combo))[0]
        slider_row = layout.getItemPosition(
            layout.indexOf(panel.brightness))[0]
        assert combo_row > slider_row
        labels = [w.text() for w in panel.findChildren(QtWidgets.QLabel)]
        assert "Temperature" in labels
    # only the per-monitor dropdowns remain, no "all monitors" box
    combos = window.centralWidget().findChildren(QtWidgets.QComboBox)
    assert sorted(id(c) for c in combos) == \
        sorted(id(p.temperature_combo) for p in window.panels)


def test_hardware_brightness_is_on_by_default(app, monkeypatch, tmp_path):
    monkeypatch.setattr(executor, "execute_command", lambda cmd: None)
    monkeypatch.setattr(app_module, "default_config_path",
                        lambda: str(tmp_path / "settings"))
    monkeypatch.setattr(check_displays, "query_xrandr",
                        lambda verbose=False: xrandr_output(3))
    monkeypatch.setattr(ddc, "availability", lambda: (True, None))
    monkeypatch.setattr(ddc, "detect", lambda: ddc.parse_detect(
        "Display 1\n   I2C bus:  /dev/i2c-5\n"
        "   DRM connector:           card1-DP-2\n"))
    monkeypatch.setattr(ddc, "get_brightness", lambda bus: (40, 100))
    monkeypatch.setattr(ddc, "set_brightness", lambda bus, value: None)
    window = app_module.MyApplication()
    assert window.ui.directControlBox.isChecked()
    by_name = {p.name: p for p in window.panels}
    assert by_name["DP-2"].direct and by_name["DP-2"].brightness.value() == 40
    # monitors without DDC keep using software brightness
    assert not by_name["DP-0"].direct and not by_name["HDMI-0"].direct


def test_hardware_brightness_off_when_unavailable(make_window):
    window, _ = make_window(3)
    assert not window.ui.directControlBox.isChecked()
    assert not window.ui.directControlBox.isEnabled()
