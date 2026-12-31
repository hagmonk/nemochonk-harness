# Unexpected Maker TinyC6 u.FL — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `tinyc6-ufl`
- **Subtitle / Variant:** `ESP32-C6 · TC6-U-01 · 23 header contacts`
- **Hardware Family:** `esp32-c`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `1030`
- **SKU:** `SKU-037`
- **Canonical Product URL:** https://www.mouser.com/ProductDetail/Unexpected-Maker/TC6-U-01

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-tinyc6-ufl`):** URL `https://lectronz-images.b-cdn.net/lectronz/active_storage/representations/proxy/eyJfcmFpbHMiOnsiZGF0YSI6MTEwMTUsInB1ciI6ImJsb2JfaWQifX0=--593c18d143cdc54df6543cf1eec6e0807ac0de6a/eyJfcmFpbHMiOnsiZGF0YSI6eyJmb3JtYXQiOiJqcGciLCJyZXNpemVfdG9fbGltaXQiOls5NjAsNjQwXSwic2F2ZXIiOnsic3RyaXAiOnRydWV9fSwicHVyIjoidmFyaWF0aW9uIn19--970c165836a83091725a1a0fd4f37ce9408da1bf/2024-01-14T07-3A43-3A51.159Z-thumbx_tinyc6_ufl.jpg` | Filename `photo-tinyc6-ufl.jpg` | Media `image/jpeg` | Credit `Unexpected Maker / Lectronz` | Source Kind `manufacturer` | Image Size `[640, 640]` | Rotate `0` | Viewport `[211, 116, 426, 534]` | Caption: Component side up; USB-C at top.
- **Source Document (`source-tinyc6-pinout`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32c6/main/TinyC6/TinyC6_P1_Pinout_Card.jpg` | Filename `TinyC6_P1_Pinout_Card.jpg` | Media `image/jpeg` | Kind `source`
- **Source Document (`source-tinyc6-schematic`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32c6/main/TinyC6/TinyC6_Schematic_P1.pdf` | Filename `TinyC6_Schematic_P1.pdf` | Media `application/pdf` | Kind `source`
- **Source Document (`source-tinyc6-symbol`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32c6/main/TinyC6/KiCAD%207/TinyC6.kicad_sym` | Filename `TinyC6.kicad_sym` | Media `text/plain` | Kind `source`
- **Source Document (`source-tinyc6-footprint`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32c6/main/TinyC6/KiCAD%207/TinyC6.kicad_mod` | Filename `TinyC6.kicad_mod` | Media `text/plain` | Kind `source`
- **Source Document (`source-esp32-c6-soc-datasheet`):** URL `https://www.espressif.com/sites/default/files/documentation/esp32-c6_datasheet_en.pdf` | Filename `esp32-c6_datasheet_en.pdf` | Media `application/pdf` | Kind `manufacturer datasheet`

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 6 (802.11b/g/n/ax) · 2.4 GHz`
- **bluetooth:** `5.3 LE`
- **radio_802154:** `802.15.4 · 2.4 GHz`
- **usb:** `Serial/JTAG FS`
- **adc:** `6 inputs · 12-bit · 0–3.3 V · Exposed`
- **battery:** `Charger`
- **display:** `None`
- **cpu:** `1x RISC-V + 1x LP-RISC-V`
- **ram:** `512 KB`
- **flash:** `8 MB`
- **extras:** `u.FL antenna; 17 GPIOs; battery voltage sensing`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 6 · 2.4 GHz`
- `bluetooth`: `5.3 LE`
- `radio_802154`: `Yes`
- `cpu`: `1x RISC-V + 1x LP-RISC-V`
- `ram`: `512 KB`
- `flash`: `8 MB`
- `usb`: `Serial/JTAG FS`
- `adc`: `Exposed`
- `battery`: `Charger`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **usb:** No general USB OTG.
- **adc:** GPIO0–3, GPIO5 and GPIO6 are exposed; GPIO4 is reserved for VBAT sensing.
- **battery:** Single-cell LiPo; JST PH solder footprint and VBAT.
- **cpu:** HP core: up to 160 MHz; LP core: 20 MHz.
- **ram:** SRAM; no PSRAM.
- **flash:** SPI.

### Citations

- Unexpected Maker manufacturer comparison table, TinyC6 column: https://www.mouser.com/catalog/specsheets/Unexpected_Maker_datasheet_tinys3d.pdf
- TinyC6 schematic: https://github.com/UnexpectedMaker/esp32c6/blob/main/TinyC6/TinyC6_Schematic_P1.pdf
- Unexpected Maker battery power: https://help.unexpectedmaker.com/docs/power/battery-power/
- Espressif ESP32-C6 datasheet: https://www.espressif.com/sites/default/files/documentation/esp32-c6_datasheet_en.pdf

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; USB-C at top; pin 1 (VBAT) at upper right.
- **Pin-1 Landmarks (`pin1_contacts`):** `["right:1"]`

### Contacts (`left`)

```json
[
  {
    "pin": "23",
    "gpio": "GPIO21",
    "functions": "D21 / SPI MOSI",
    "contact_id": "left:1"
  },
  {
    "pin": "22",
    "gpio": "GPIO20",
    "functions": "D20 / SPI MISO",
    "contact_id": "left:2"
  },
  {
    "pin": "21",
    "gpio": "GPIO19",
    "functions": "D19 / SPI SCK",
    "contact_id": "left:3"
  },
  {
    "pin": "20",
    "gpio": "GPIO18",
    "functions": "D18",
    "contact_id": "left:4"
  },
  {
    "pin": "19",
    "gpio": "GPIO7",
    "functions": "D7 / I2C SCL",
    "contact_id": "left:5"
  },
  {
    "pin": "18",
    "gpio": "GPIO6",
    "functions": "D6 / I2C SDA / A6 / ADC1 CH6",
    "contact_id": "left:6"
  },
  {
    "pin": "17",
    "gpio": "GPIO5",
    "functions": "D5 / A5 / ADC1 CH5 / Strap",
    "contact_id": "left:7"
  },
  {
    "pin": "16",
    "gpio": "GPIO15",
    "functions": "Strap",
    "contact_id": "left:8"
  },
  {
    "pin": "15",
    "gpio": "RESET",
    "functions": "Reset: active low",
    "contact_id": "left:9"
  },
  {
    "pin": "14",
    "gpio": "GND",
    "functions": "",
    "contact_id": "left:10"
  },
  {
    "pin": "13",
    "gpio": "GPIO16",
    "functions": "D16 / UART0 TX",
    "contact_id": "left:11"
  },
  {
    "pin": "12",
    "gpio": "GPIO17",
    "functions": "D17 / UART0 RX",
    "contact_id": "left:12"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "1",
    "gpio": "VBAT",
    "functions": "1S LiPo, 4.2 V maximum",
    "contact_id": "right:1",
    "voltage_max": 4.2
  },
  {
    "pin": "2",
    "gpio": "GND",
    "functions": "",
    "contact_id": "right:2"
  },
  {
    "pin": "3",
    "gpio": "5V",
    "functions": "5 V input / output",
    "contact_id": "right:3",
    "voltage_nominal": 5,
    "voltage_max": 5
  },
  {
    "pin": "4",
    "gpio": "3V3",
    "functions": "3.3 V input / output",
    "contact_id": "right:4",
    "voltage_nominal": 3.3,
    "voltage_max": 3.3
  },
  {
    "pin": "5",
    "gpio": "GPIO3",
    "functions": "D3 / A3 / ADC1 CH3",
    "contact_id": "right:5"
  },
  {
    "pin": "6",
    "gpio": "GPIO2",
    "functions": "D2 / A2 / ADC1 CH2",
    "contact_id": "right:6"
  },
  {
    "pin": "7",
    "gpio": "GPIO1",
    "functions": "D1 / A1 / ADC1 CH1",
    "contact_id": "right:7"
  },
  {
    "pin": "8",
    "gpio": "GPIO0",
    "functions": "D0 / A0 / ADC1 CH0",
    "contact_id": "right:8"
  },
  {
    "pin": "9",
    "gpio": "GPIO11",
    "functions": "D11",
    "contact_id": "right:9"
  },
  {
    "pin": "10",
    "gpio": "GPIO8",
    "functions": "D8 / Strap",
    "contact_id": "right:10"
  },
  {
    "pin": "11",
    "gpio": "GPIO9",
    "functions": "D9 / BOOT strap",
    "contact_id": "right:11"
  }
]
```

### Source Discrepancy & Electrical Callouts

```json
[
  {
    "id": "rom-boot",
    "kind": "boot",
    "contacts": [
      "left:9",
      "right:10",
      "right:11"
    ],
    "text": "BOOT grounds GPIO9. At reset release, GPIO9 low with GPIO8 high selects ROM download; GPIO9 high selects flash boot. GPIO8 and GPIO9 both low is invalid.",
    "sources": [
      {
        "title": "ESP32-C6 boot configuration",
        "url": "https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c6/schematic-checklist.html"
      },
      {
        "title": "TinyC6 BOOT switch",
        "url": "https://raw.githubusercontent.com/UnexpectedMaker/esp32c6/main/TinyC6/TinyC6_Schematic_P1.pdf"
      }
    ]
  },
  {
    "id": "other-straps",
    "kind": "boot",
    "contacts": [
      "left:7",
      "left:8"
    ],
    "text": "GPIO5 and GPIO15 are also strapping pins; the pinout card only identifies GPIO8/9.",
    "sources": [
      {
        "title": "ESP32-C6 GPIO functions and strapping pins",
        "url": "https://docs.espressif.com/projects/esp-idf/en/stable/esp32c6/api-reference/peripherals/gpio.html"
      }
    ]
  },
  {
    "id": "gpio15-card-alias",
    "kind": "conflict",
    "contacts": [
      "left:8"
    ],
    "text": "The card labels GPIO15 as D6. The schematic, KiCad symbol and board silkscreen identify this contact as GPIO15; D6 is not used here.",
    "sources": [
      {
        "title": "TinyC6 card alias",
        "url": "https://raw.githubusercontent.com/UnexpectedMaker/esp32c6/main/TinyC6/TinyC6_P1_Pinout_Card.jpg"
      },
      {
        "title": "TinyC6 schematic",
        "url": "https://raw.githubusercontent.com/UnexpectedMaker/esp32c6/main/TinyC6/TinyC6_Schematic_P1.pdf"
      }
    ]
  }
]
```
