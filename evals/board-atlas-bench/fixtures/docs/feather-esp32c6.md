# Adafruit ESP32-C6 Feather — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `feather-esp32c6`
- **Subtitle / Variant:** `PID 5933 · 4 MB flash · no PSRAM · 28 header pins`
- **Hardware Family:** `esp32-c`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `120`
- **SKU:** `SKU-010`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-feather-esp32c6`):** URL `https://cdn-shop.adafruit.com/970x728/5933-11.jpg` | Filename `5933-11.jpg` | Media `image/jpeg` | Credit `Adafruit Industries` | Source Kind `manufacturer` | Image Size `None` | Rotate `90` | Caption: Component side up; USB connector at top.
- **Source Document (`source-feather-esp32c6-circuitpython-pins`):** URL `https://raw.githubusercontent.com/adafruit/circuitpython/main/ports/espressif/boards/adafruit_feather_esp32c6_4mbflash_nopsram/pins.c` | Filename `pins.c` | Media `text/plain` | Kind `manufacturer firmware pin definitions`
- **Source Document (`source-feather-esp32c6-pdf`):** URL `https://raw.githubusercontent.com/adafruit/Adafruit-ESP32-C6-Feather-PCB/main/Adafruit%20Feather%20ESP32-C6%20PrettyPins%202.pdf` | Filename `Adafruit Feather ESP32-C6 PrettyPins 2.pdf` | Media `application/pdf` | Kind `manufacturer design source`
- **Source Document (`source-feather-esp32c6-sch`):** URL `https://raw.githubusercontent.com/adafruit/Adafruit-ESP32-C6-Feather-PCB/main/Adafruit%20Feather%20ESP32-C6.sch` | Filename `Adafruit Feather ESP32-C6.sch` | Media `application/xml` | Kind `manufacturer design source`

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 6 (802.11b/g/n/ax) · 2.4 GHz`
- **bluetooth:** `5.3 LE`
- **radio_802154:** `802.15.4 · 2.4 GHz`
- **usb:** `Serial/JTAG FS`
- **adc:** `7 inputs · 12-bit · 0–3.3 V · Exposed`
- **battery:** `Charger`
- **display:** `None`
- **cpu:** `1x RISC-V + 1x LP-RISC-V`
- **ram:** `512 KB`
- **flash:** `4 MB`
- **extras:** `STEMMA QT; NeoPixel; MAX17048 battery gauge; JST-PH single-cell LiPo connector.`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 6 · 2.4 GHz`
- `bluetooth`: `5.3 LE`
- `radio_802154`: `Yes`
- `cpu`: `1x RISC-V + 1x LP-RISC-V`
- `ram`: `512 KB`
- `flash`: `4 MB`
- `usb`: `Serial/JTAG FS`
- `adc`: `Exposed`
- `battery`: `Charger`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **adc:** GPIO0–6; A2/IO6 and A3/IO5 duplicate contacts.
- **cpu:** HP core: 160 MHz; LP core: 20 MHz.
- **ram:** HP SRAM; additional 16 KB LP SRAM; no PSRAM.

### Citations

- Adafruit ESP32-C6 Feather overview, PID 5933: https://learn.adafruit.com/adafruit-esp32-c6-feather/overview
- Adafruit ESP32-C6 Feather pinouts: https://learn.adafruit.com/adafruit-esp32-c6-feather/pinouts
- Espressif ESP32-C6 datasheet: https://www.espressif.com/sites/default/files/documentation/esp32-c6_datasheet_en.pdf

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; USB-C at top; antenna at bottom. Right header starts four pin pitches below left header.
- **Pin-1 Landmarks (`pin1_contacts`):** `[]`

### Contacts (`left`)

```json
[
  {
    "pin": "RST",
    "gpio": "CHIP_EN",
    "functions": "Reset: pull LOW",
    "contact_id": "left:1"
  },
  {
    "pin": "3V",
    "gpio": "3V3",
    "functions": "Regulated output",
    "contact_id": "left:2",
    "voltage_nominal": 3.3
  },
  {
    "pin": "3V",
    "gpio": "3V3",
    "functions": "Regulated output",
    "contact_id": "left:3",
    "voltage_nominal": 3.3
  },
  {
    "pin": "GND",
    "gpio": "GND",
    "functions": "Ground",
    "contact_id": "left:4"
  },
  {
    "pin": "A0",
    "gpio": "GPIO1",
    "functions": "ADC1_CH1",
    "contact_id": "left:5"
  },
  {
    "pin": "A1",
    "gpio": "GPIO4",
    "functions": "ADC1_CH4 / MTMS",
    "contact_id": "left:6"
  },
  {
    "pin": "A2",
    "gpio": "GPIO6",
    "functions": "ADC1_CH6 / shared IO6",
    "contact_id": "left:7"
  },
  {
    "pin": "A3",
    "gpio": "GPIO5",
    "functions": "ADC1_CH5 / shared IO5",
    "contact_id": "left:8"
  },
  {
    "pin": "A4",
    "gpio": "GPIO3",
    "functions": "ADC1_CH3",
    "contact_id": "left:9"
  },
  {
    "pin": "A5",
    "gpio": "GPIO2",
    "functions": "ADC1_CH2",
    "contact_id": "left:10"
  },
  {
    "pin": "SCK",
    "gpio": "GPIO21",
    "functions": "SPI SCK",
    "contact_id": "left:11"
  },
  {
    "pin": "MO",
    "gpio": "GPIO22",
    "functions": "SPI MOSI",
    "contact_id": "left:12"
  },
  {
    "pin": "MI",
    "gpio": "GPIO23",
    "functions": "SPI MISO",
    "contact_id": "left:13"
  },
  {
    "pin": "RX",
    "gpio": "GPIO17",
    "functions": "UART RX",
    "contact_id": "left:14"
  },
  {
    "pin": "TX",
    "gpio": "GPIO16",
    "functions": "UART TX",
    "contact_id": "left:15"
  },
  {
    "pin": "IO9",
    "gpio": "GPIO9",
    "functions": "BOOT / NeoPixel",
    "contact_id": "left:16"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "BAT",
    "gpio": "VBAT",
    "functions": "LiPo battery +",
    "contact_id": "right:1"
  },
  {
    "pin": "EN",
    "gpio": "REG_EN",
    "functions": "Regulator enable",
    "contact_id": "right:2"
  },
  {
    "pin": "USB",
    "gpio": "VBUS",
    "functions": "USB 5 V",
    "contact_id": "right:3",
    "voltage_nominal": 5
  },
  {
    "pin": "IO15",
    "gpio": "GPIO15",
    "functions": "LED / strapping",
    "contact_id": "right:4"
  },
  {
    "pin": "14",
    "gpio": "GPIO14",
    "functions": "Digital I/O / CP D12",
    "contact_id": "right:5"
  },
  {
    "pin": "IO0",
    "gpio": "GPIO0",
    "functions": "ADC1_CH0",
    "contact_id": "right:6"
  },
  {
    "pin": "IO8",
    "gpio": "GPIO8",
    "functions": "Digital / strapping",
    "contact_id": "right:7"
  },
  {
    "pin": "IO7",
    "gpio": "GPIO7",
    "functions": "LP I2C SCL / MTDO",
    "contact_id": "right:8"
  },
  {
    "pin": "IO6",
    "gpio": "GPIO6",
    "functions": "ADC1_CH6 / same as A2",
    "contact_id": "right:9"
  },
  {
    "pin": "IO5",
    "gpio": "GPIO5",
    "functions": "ADC1_CH5 / same as A3",
    "contact_id": "right:10"
  },
  {
    "pin": "SCL",
    "gpio": "GPIO18",
    "functions": "I2C SCL",
    "contact_id": "right:11"
  },
  {
    "pin": "SDA",
    "gpio": "GPIO19",
    "functions": "I2C SDA",
    "contact_id": "right:12"
  }
]
```

### Source Discrepancy & Electrical Callouts

```json
[
  {
    "id": "boot",
    "kind": "boot",
    "contacts": [
      "left:16",
      "right:7"
    ],
    "text": "ROM download: GPIO9 low and GPIO8 high at reset. GPIO9 high selects flash boot.",
    "sources": [
      {
        "title": "Espressif boot-mode selection",
        "url": "https://docs.espressif.com/projects/esptool/en/latest/esp32c6/advanced-topics/boot-mode-selection.html"
      }
    ]
  },
  {
    "id": "configuration-straps",
    "kind": "boot",
    "contacts": [
      "left:6",
      "left:8",
      "right:4",
      "right:10"
    ],
    "text": "GPIO4/5 select SDIO edge timing. GPIO15 selects the JTAG source when enabled by eFuse."
  },
  {
    "id": "io14-artwork",
    "kind": "conflict",
    "contacts": [
      "right:5"
    ],
    "text": "Header IO14 is GPIO14 (CircuitPython D12). Older artwork labels this contact IO12."
  }
]
```
