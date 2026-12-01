from pathlib import Path

from multi_monitor_brightness_controller.util import check_displays as cd

FIXTURES = Path(__file__).parent


def test_extract_display_one():
    content = None
    with open(FIXTURES / "xrandr_query.txt",
              "r") as file:
        content = ''.join(file.readlines())

    output = cd.extract_displays(content)
    assert output == ["eDP-1"]


def test_extract_display_two():
    content = None
    with open(FIXTURES / "xrandr_query_two.txt",
              "r") as file:
        content = ''.join(file.readlines())

    output = cd.extract_displays(content)
    assert output == ["eDP-1", "HDMI-1"]


def _read(name):
    with open(FIXTURES / name, "r") as file:
        return file.read()


def make_edid(mfg="DEL", model="DELL U2415", serial="ABC123"):
    """builds a minimal 128 byte EDID with name and serial descriptors"""
    data = bytearray(128)
    data[0:8] = bytes.fromhex("00ffffffffffff00")
    word = 0
    for letter in mfg:
        word = (word << 5) | (ord(letter) - 64)
    data[8], data[9] = word >> 8, word & 0xff
    for offset, tag, text in ((72, 0xFC, model), (90, 0xFF, serial)):
        block = bytes([0, 0, 0, tag, 0]) + \
            (text + "\n").encode().ljust(13, b" ")[:13]
        data[offset:offset + 18] = block
    return data.hex()


def test_extract_display_three():
    output = cd.extract_displays(_read("xrandr_query_three.txt"))
    assert output == ["DP-0", "HDMI-0", "DP-2"]


def test_extract_display_info_three_sorted_left_to_right():
    info = cd.extract_display_info(_read("xrandr_query_three.txt"))
    assert [d["name"] for d in info] == ["DP-0", "HDMI-0", "DP-2"]
    assert [d["primary"] for d in info] == [False, False, True]
    ordered = cd.sort_left_to_right(info)
    assert [d["name"] for d in ordered] == ["DP-0", "DP-2", "HDMI-0"]


def test_extract_display_info_matches_extract_displays():
    for name in ("xrandr_query.txt", "xrandr_query_two.txt",
                 "xrandr_query_three.txt"):
        content = _read(name)
        assert [d["name"] for d in cd.extract_display_info(content)] == \
            cd.extract_displays(content)


def test_connected_without_mode_has_no_position():
    info = cd.extract_display_info(
        "VGA-1 connected (normal left inverted right x axis y axis)\n")
    assert info[0]["x"] is None
    assert cd.sort_left_to_right(
        info + cd.extract_display_info("HDMI-1 connected 800x600+10+0\n")
    )[0]["name"] == "HDMI-1"


def test_parse_edid():
    assert cd.parse_edid(make_edid()) == ("DEL", "DELL U2415", "ABC123")
    assert cd.parse_edid("zz") == ("", "", "")
    assert cd.parse_edid("00") == ("", "", "")


def test_extract_display_info_reads_verbose_edid():
    edid = make_edid("VSC", "VG2436 SERIES", "S5D1")
    edid_lines = "".join("\t\t" + edid[i:i + 32] + "\n"
                         for i in range(0, len(edid), 32))
    verbose = ("Screen 0: minimum 8 x 8\n"
               "HDMI-0 connected 1920x1080+3000+351 (0x1bd) normal\n"
               "\tIdentifier: 0x1bc\n"
               "\tEDID: \n" + edid_lines +
               "\tBorderDimensions: 4 \n"
               "  1920x1080 (0x1bd) 148.500MHz +HSync +VSync *current\n"
               "DP-1 disconnected (normal left inverted right)\n")
    info = cd.extract_display_info(verbose)
    assert len(info) == 1
    assert (info[0]["mfg"], info[0]["model"], info[0]["serial"]) == \
        ("VSC", "VG2436 SERIES", "S5D1")
