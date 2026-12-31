# Unexpected Maker NanoS3 — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `nanos3`
- **Subtitle / Variant:** `ESP32-S3 · NS3-U-01 u.FL variant · 36 castellated pads`
- **Hardware Family:** `esp32-s`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `150`
- **SKU:** `SKU-023`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-nanos3`):** URL `https://www.crowdsupply.com/img/fe31/e9f23b83-a651-40f3-be18-a39b389bfe31_md-fixed-xl.jpg` | Filename `e9f23b83-a651-40f3-be18-a39b389bfe31_md-fixed-xl.jpg` | Media `image/jpeg` | Credit `Unexpected Maker / Crowd Supply` | Source Kind `manufacturer` | Image Size `None` | Rotate `180` | Viewport `[800, 203, 1067, 708]` | Caption: Component side up; antenna at bottom.
- **Source Document (`source-nanos3-pinout`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32s3/main/Pinout%20Cards/NanoS3_Pin_Reference.png` | Filename `NanoS3_Pin_Reference.jpg` | Media `image/jpeg` | Kind `manufacturer pin diagram`
- **Source Document (`source-nanos3-schematic`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32s3/main/schematics/schematic-nanos3.pdf` | Filename `schematic-nanos3.pdf` | Media `application/pdf` | Kind `manufacturer design source`
- **Source Document (`source-nanos3-symbol`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32s3/main/kicad/symbols/NanoS3.kicad_sym` | Filename `NanoS3.kicad_sym` | Media `text/plain` | Kind `manufacturer design source`

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 4 (802.11b/g/n) · 2.4 GHz`
- **bluetooth:** `5.0 LE`
- **radio_802154:** `None`
- **usb:** `OTG FS pads`
- **adc:** `18 inputs · 12-bit · 0–2.9 V · Exposed`
- **battery:** `Charger`
- **display:** `None`
- **cpu:** `2x LX7`
- **ram:** `512 KB + 8 MB PSRAM`
- **flash:** `8 MB`
- **extras:** `NS3-U-01 external u.FL antenna variant; RGB LED; 27 GPIO; battery charging on VBAT pad.`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `5.0 LE`
- `radio_802154`: `None`
- `cpu`: `2x LX7`
- `ram`: `512 KB + 8 MB PSRAM`
- `flash`: `8 MB`
- `usb`: `OTG FS pads`
- `adc`: `Exposed`
- `battery`: `Charger`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **usb:** D+/D− pads; also Serial/JTAG; no connector.
- **adc:** GPIO1–18 counted; USB contacts GPIO19/20 excluded.
- **cpu:** Xtensa; 240 MHz; ULP RISC-V.
- **ram:** SRAM; additional 16 KB RTC SRAM.

### Citations

- Unexpected Maker NanoS3 specifications and antenna variants: https://esp32s3.com/nanos3.html
- NanoS3 official schematic: https://github.com/UnexpectedMaker/esp32s3/blob/main/schematics/schematic-nanos3.pdf
- Espressif ESP32-S3 datasheet: https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; antenna/u.FL end at bottom; 8-pad power edge at top.
- **Pin-1 Landmarks (`pin1_contacts`):** `["top:1"]`

### Contacts (`left`)

```json
[
  {
    "pin": "23",
    "gpio": "GPIO35",
    "functions": "SPI MOSI",
    "contact_id": "left:1"
  },
  {
    "pin": "24",
    "gpio": "GPIO37",
    "functions": "SPI MISO",
    "contact_id": "left:2"
  },
  {
    "pin": "25",
    "gpio": "GPIO36",
    "functions": "SPI SCK",
    "contact_id": "left:3"
  },
  {
    "pin": "26",
    "gpio": "GPIO34",
    "functions": "",
    "contact_id": "left:4"
  },
  {
    "pin": "27",
    "gpio": "GPIO9",
    "functions": "I2C SCL / ADC1 CH8 / Touch9",
    "contact_id": "left:5"
  },
  {
    "pin": "28",
    "gpio": "GPIO8",
    "functions": "I2C SDA / ADC1 CH7 / Touch8",
    "contact_id": "left:6"
  },
  {
    "pin": "29",
    "gpio": "GPIO0",
    "functions": "BOOT strap",
    "contact_id": "left:7"
  },
  {
    "pin": "30",
    "gpio": "GPIO33",
    "functions": "",
    "contact_id": "left:8"
  },
  {
    "pin": "31",
    "gpio": "GPIO44",
    "functions": "UART0 RX",
    "contact_id": "left:9"
  },
  {
    "pin": "32",
    "gpio": "GPIO43",
    "functions": "UART0 TX",
    "contact_id": "left:10"
  },
  {
    "pin": "33",
    "gpio": "GPIO1",
    "functions": "ADC1 CH0 / Touch1",
    "contact_id": "left:11"
  },
  {
    "pin": "34",
    "gpio": "GPIO2",
    "functions": "ADC1 CH1 / Touch2",
    "contact_id": "left:12"
  },
  {
    "pin": "35",
    "gpio": "GPIO3",
    "functions": "Strap / ADC1 CH2 / Touch3",
    "contact_id": "left:13"
  },
  {
    "pin": "36",
    "gpio": "GPIO4",
    "functions": "ADC1 CH3 / Touch4",
    "contact_id": "left:14"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "9",
    "gpio": "VBAT",
    "functions": "1S LiPo, 4.2 V maximum",
    "contact_id": "right:1",
    "voltage_max": 4.2
  },
  {
    "pin": "10",
    "gpio": "GPIO21",
    "functions": "",
    "contact_id": "right:2"
  },
  {
    "pin": "11",
    "gpio": "GPIO18",
    "functions": "ADC2 CH7",
    "contact_id": "right:3"
  },
  {
    "pin": "12",
    "gpio": "GPIO17",
    "functions": "ADC2 CH6",
    "contact_id": "right:4"
  },
  {
    "pin": "13",
    "gpio": "GPIO16",
    "functions": "ADC2 CH5",
    "contact_id": "right:5"
  },
  {
    "pin": "14",
    "gpio": "GPIO15",
    "functions": "ADC2 CH4",
    "contact_id": "right:6"
  },
  {
    "pin": "15",
    "gpio": "GPIO14",
    "functions": "ADC2 CH3 / Touch14",
    "contact_id": "right:7"
  },
  {
    "pin": "16",
    "gpio": "GPIO13",
    "functions": "ADC2 CH2 / Touch13",
    "contact_id": "right:8"
  },
  {
    "pin": "17",
    "gpio": "GPIO12",
    "functions": "ADC2 CH1 / Touch12",
    "contact_id": "right:9"
  },
  {
    "pin": "18",
    "gpio": "GPIO11",
    "functions": "ADC2 CH0 / Touch11",
    "contact_id": "right:10"
  },
  {
    "pin": "19",
    "gpio": "GPIO10",
    "functions": "ADC1 CH9 / Touch10",
    "contact_id": "right:11"
  },
  {
    "pin": "20",
    "gpio": "GPIO7",
    "functions": "ADC1 CH6 / Touch7",
    "contact_id": "right:12"
  },
  {
    "pin": "21",
    "gpio": "GPIO6",
    "functions": "ADC1 CH5 / Touch6",
    "contact_id": "right:13"
  },
  {
    "pin": "22",
    "gpio": "GPIO5",
    "functions": "ADC1 CH4 / Touch5",
    "contact_id": "right:14"
  }
]
```

### Contacts (`top`)

```json
[
  {
    "pin": "1",
    "gpio": "STAT",
    "functions": "Charge status",
    "contact_id": "top:1"
  },
  {
    "pin": "2",
    "gpio": "GND",
    "functions": "",
    "contact_id": "top:2"
  },
  {
    "pin": "3",
    "gpio": "RESET",
    "functions": "Reset: pull low",
    "contact_id": "top:3"
  },
  {
    "pin": "4",
    "gpio": "5V",
    "functions": "5 V maximum input",
    "contact_id": "top:4",
    "voltage_nominal": 5,
    "voltage_max": 5
  },
  {
    "pin": "5",
    "gpio": "USB D-",
    "functions": "GPIO19",
    "contact_id": "top:5"
  },
  {
    "pin": "6",
    "gpio": "USB D+",
    "functions": "GPIO20",
    "contact_id": "top:6"
  },
  {
    "pin": "7",
    "gpio": "3V3_EN",
    "functions": "Default enabled",
    "contact_id": "top:7"
  },
  {
    "pin": "8",
    "gpio": "3V3",
    "functions": "3.3 V rail",
    "contact_id": "top:8",
    "voltage_nominal": 3.3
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
      "left:7"
    ],
    "text": "GPIO0 low at reset selects ROM download; high selects flash. Download also requires GPIO46 low or floating.",
    "sources": [
      {
        "title": "Espressif boot-mode selection",
        "url": "https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/boot-mode-selection.html"
      }
    ]
  },
  {
    "id": "jtag-strap",
    "kind": "boot",
    "contacts": [
      "left:13"
    ],
    "text": "GPIO3 is sampled at reset for JTAG selection; eFuse settings determine whether this strap applies."
  },
  {
    "id": "uart-source-conflict",
    "kind": "conflict",
    "contacts": [
      "left:9",
      "left:10"
    ],
    "text": "31 = RX / GPIO44; 32 = TX / GPIO43 in the schematic and KiCad symbol. The pinout card reverses these pads."
  }
]
```
