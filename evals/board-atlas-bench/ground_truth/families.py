"""Print navigation families; uncertainty is separate from hardware taxonomy."""

FAMILIES = (
    ("linux-sbc", "Linux SBC", "#D3DCE1"),
    ("rp2", "RP2", "#F4E5EB"),
    ("esp-xtensa-legacy", "ESP32 classic + ESP8266", "#DBCCAD"),
    ("esp32-s", "ESP32-S", "#F4DED0"),
    ("esp32-p4", "ESP32-P4 RISC-V", "#D8E4D0"),
    ("esp32-c", "ESP32-C RISC-V", "#B7D7CE"),
    ("nrf52", "nRF52", "#E0EDF8"),
    ("bare-silicon", "Bare silicon and FPGA", "#D1CDC5"),
)
UNVALIDATED = (None, "Unvalidated identity", "#E1E1E1")


def family_info(identity):
    return next((item for item in FAMILIES if item[0] == identity), UNVALIDATED)


def family_index(identity):
    return next((index for index, item in enumerate(FAMILIES) if item[0] == identity), 7)


def board_order(board):
    return family_index(board.get("family")), board["order"], board["id"]
