from multi_monitor_brightness_controller.util import ddc

DETECT = """Invalid display
   I2C bus:  /dev/i2c-3
   DRM connector:           card0-eDP-1
   EDID synopsis:
      Mfg id:               BOE - BOE
      Model:
      Serial number:
   DDC communication failed

Display 1
   I2C bus:  /dev/i2c-4
   DRM connector:           card1-DP-1
   EDID synopsis:
      Mfg id:               DEL - Dell Inc.
      Model:                DELL U2415
      Product code:         41132  (0xa0ac)
      Serial number:        SERIAL-A
   VCP version:         2.1

Display 2
   I2C bus:  /dev/i2c-6
   DRM connector:           card1-HDMI-A-1
   EDID synopsis:
      Mfg id:               VSC - ViewSonic Corporation
      Model:                VG2436 SERIES
      Serial number:        SERIAL-B
   VCP version:         2.2
"""


def output(name, mfg="", model="", serial=""):
    return {"name": name, "primary": False, "x": 0, "y": 0, "mfg": mfg,
            "model": model, "serial": serial}


def test_parse_detect():
    monitors = ddc.parse_detect(DETECT)
    assert [m["valid"] for m in monitors] == [False, True, True]
    assert [m["bus"] for m in monitors] == [3, 4, 6]
    assert monitors[1]["mfg"] == "DEL"
    assert monitors[1]["model"] == "DELL U2415"
    assert monitors[2]["serial"] == "SERIAL-B"
    assert monitors[0]["model"] == ""


def test_match_by_edid_ignores_connector_names():
    # nvidia style xrandr names do not match the DRM connector names
    outputs = [output("eDP-1", "BOE"),
               output("HDMI-0", "VSC", "VG2436 SERIES", "SERIAL-B"),
               output("DP-0", "DEL", "DELL U2415", "SERIAL-A"),
               output("DP-1", "DEL", "DELL U2212HM", "OTHER")]
    mapping = ddc.match_outputs(outputs, ddc.parse_detect(DETECT))
    assert {name: m["bus"] for name, m in mapping.items()} == \
        {"HDMI-0": 6, "DP-0": 4}


def test_match_falls_back_to_connector_without_edid():
    mapping = ddc.match_outputs([output("DP-1"), output("eDP-1")],
                                ddc.parse_detect(DETECT))
    assert {name: m["bus"] for name, m in mapping.items()} == {"DP-1": 4}


def test_identical_monitors_are_matched_once_each():
    detect = DETECT.replace("SERIAL-A", "").replace(
        "VSC - ViewSonic Corporation", "DEL - Dell Inc.").replace(
        "VG2436 SERIES", "DELL U2415").replace("SERIAL-B", "")
    outputs = [output("DP-0", "DEL", "DELL U2415"),
               output("DP-2", "DEL", "DELL U2415")]
    mapping = ddc.match_outputs(outputs, ddc.parse_detect(detect))
    assert sorted(m["bus"] for m in mapping.values()) == [4, 6]


def test_parse_brightness():
    assert ddc.parse_brightness(
        "VCP code 0x10 (Brightness                    ): "
        "current value =    50, max value =   100\n") == (50, 100)
    for bad in ("Display not found", "current value = 5, max value = 0"):
        try:
            ddc.parse_brightness(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
