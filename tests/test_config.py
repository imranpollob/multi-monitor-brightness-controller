from multi_monitor_brightness_controller.util import read_config, write_config


def test_round_trip(tmp_path):
    file_path = str(tmp_path / "settings")
    displays = [("DP-0", (10, 20, 30, 40), "Custom"),
                ("HDMI-0", (99, 99, 99, 99), "Default"),
                ("DP-2", (0, 1, 2, 3), "3200K Halogen")]
    write_config.write_configuration(file_path, displays)
    assert read_config.read_configuration(file_path) == displays


def test_version_1_0_shared_temperature(tmp_path):
    file_path = tmp_path / "settings"
    file_path.write_text("[general]\ntemperature = 1900K Candle\n"
                         "[display DP-0]\nbrightness = 50\nred = 99\n"
                         "green = 57\nblue = 16\n")
    assert read_config.read_configuration(str(file_path)) == \
        [("DP-0", (50, 99, 57, 16), "1900K Candle")]


def test_legacy_single_display(tmp_path):
    file_path = tmp_path / "settings"
    file_path.write_text("[primary]\nhas_secondary = False\nbrightness = 50\n"
                         "red = 60\ngreen = 70\nblue = 80\nsource = eDP-1\n"
                         "temperature = Default\n")
    assert read_config.read_configuration(str(file_path)) == \
        [("eDP-1", (50, 60, 70, 80), "Default")]


def test_legacy_two_displays(tmp_path):
    file_path = tmp_path / "settings"
    file_path.write_text(
        "[primary]\nhas_secondary = True\nbrightness = 50\nred = 60\n"
        "green = 70\nblue = 80\nsource = LVDS-1\ntemperature = 1900K Candle\n"
        "[secondary]\nbrightness = 99\nred = 38\ngreen = 99\nblue = 99\n"
        "source = Default\ntemperature = 1900K Candle\n")
    assert read_config.read_configuration(str(file_path)) == \
        [("LVDS-1", (50, 60, 70, 80), "1900K Candle"),
         (None, (99, 38, 99, 99), "1900K Candle")]
