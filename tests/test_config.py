from multi_monitor_brightness_controller.util import read_config, write_config


def test_round_trip(tmp_path):
    file_path = str(tmp_path / "settings")
    displays = [("DP-0", (10, 20, 30, 40)), ("HDMI-0", (99, 99, 99, 99)),
                ("DP-2", (0, 1, 2, 3))]
    write_config.write_configuration(file_path, "3200K Halogen", displays)
    assert read_config.read_configuration(file_path) == \
        ("3200K Halogen", displays)


def test_legacy_single_display(tmp_path):
    file_path = tmp_path / "settings"
    file_path.write_text("[primary]\nhas_secondary = False\nbrightness = 50\n"
                         "red = 60\ngreen = 70\nblue = 80\nsource = eDP-1\n"
                         "temperature = Default\n")
    assert read_config.read_configuration(str(file_path)) == \
        ("Default", [("eDP-1", (50, 60, 70, 80))])


def test_legacy_two_displays(tmp_path):
    file_path = tmp_path / "settings"
    file_path.write_text(
        "[primary]\nhas_secondary = True\nbrightness = 50\nred = 60\n"
        "green = 70\nblue = 80\nsource = LVDS-1\ntemperature = 1900K Candle\n"
        "[secondary]\nbrightness = 99\nred = 38\ngreen = 99\nblue = 99\n"
        "source = Default\ntemperature = 1900K Candle\n")
    assert read_config.read_configuration(str(file_path)) == \
        ("1900K Candle", [("LVDS-1", (50, 60, 70, 80)),
                          (None, (99, 38, 99, 99))])
