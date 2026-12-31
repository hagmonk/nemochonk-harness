# Unexpected Maker OMGS3 — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `omgs3`
- **Subtitle / Variant:** `ESP32-S3-PICO · OMGS3-01 · 25 underside pads`
- **Hardware Family:** `esp32-s`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `160`
- **SKU:** `SKU-024`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-omgs3`):** URL `https://lectronz-images.b-cdn.net/lectronz/active_storage/representations/proxy/eyJfcmFpbHMiOnsiZGF0YSI6MTU5NTUsInB1ciI6ImJsb2JfaWQifX0=--f3bc7643b06bbad5f040278e6c1570214c3283f7/eyJfcmFpbHMiOnsiZGF0YSI6eyJmb3JtYXQiOiJqcGciLCJyZXNpemVfdG9fbGltaXQiOls5NjAsNjQwXSwic2F2ZXIiOnsic3RyaXAiOnRydWV9fSwicHVyIjoidmFyaWF0aW9uIn19--970c165836a83091725a1a0fd4f37ce9408da1bf/thumbx_omgs3.jpg` | Filename `thumbx_omgs3.jpg` | Media `image/jpeg` | Credit `Unexpected Maker / Lectronz` | Source Kind `manufacturer` | Image Size `None` | Rotate `180` | Viewport `[161, 157, 321, 504]` | Caption: Component side up; antenna at bottom.
- **Source Document (`source-omgs3-pinout`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32s3/main/Pinout%20Cards/OMGS3_Pin_Reference.png` | Filename `OMGS3_Pin_Reference.jpg` | Media `image/jpeg` | Kind `manufacturer pin diagram`
- **Source Document (`source-omgs3-schematic`):** URL `https://raw.githubusercontent.com/UnexpectedMaker/esp32s3/main/schematics/schematic-omgs3.pdf` | Filename `schematic-omgs3.pdf` | Media `application/pdf` | Kind `manufacturer design source`

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 4 (802.11b/g/n) · 2.4 GHz`
- **bluetooth:** `5.0 LE`
- **radio_802154:** `None`
- **usb:** `OTG FS pads`
- **adc:** `14 inputs · 12-bit · 0–2.9 V · Exposed`
- **battery:** `Charger`
- **display:** `None`
- **cpu:** `2x LX7`
- **ram:** `512 KB + 2 MB PSRAM`
- **flash:** `8 MB`
- **extras:** `Onboard antenna; RGB LED; I2C battery gauge; 17 GPIO; underside solder pads.`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `5.0 LE`
- `radio_802154`: `None`
- `cpu`: `2x LX7`
- `ram`: `512 KB + 2 MB PSRAM`
- `flash`: `8 MB`
- `usb`: `OTG FS pads`
- `adc`: `Exposed`
- `battery`: `Charger`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **usb:** D+/D− pads; also Serial/JTAG; no connector.
- **adc:** GPIO1–14 counted; USB contacts GPIO19/20 excluded.
- **cpu:** Xtensa; 240 MHz; ULP RISC-V.
- **ram:** SRAM; additional 16 KB RTC SRAM.

### Citations

- Unexpected Maker OMGS3 specifications: https://esp32s3.com/omgs3.html
- Espressif ESP32-S3 datasheet: https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; antenna at bottom. Underside pads are shown projected through the PCB; a direct underside view is mirrored.
- **Pin-1 Landmarks (`pin1_contacts`):** `["left:9"]`

### Contacts (`left`)

```json
[
  {
    "pin": "9",
    "gpio": "3V3_EN",
    "functions": "Default enabled",
    "contact_id": "left:1"
  },
  {
    "pin": "8",
    "gpio": "GPIO6",
    "functions": "SPI MOSI / ADC1 CH5 / Touch6",
    "contact_id": "left:2"
  },
  {
    "pin": "7",
    "gpio": "GPIO5",
    "functions": "SPI MISO / ADC1 CH4 / Touch5",
    "contact_id": "left:3"
  },
  {
    "pin": "6",
    "gpio": "GPIO4",
    "functions": "SPI SCK / ADC1 CH3 / Touch4",
    "contact_id": "left:4"
  },
  {
    "pin": "5",
    "gpio": "GPIO3",
    "functions": "Strap / ADC1 CH2 / Touch3",
    "contact_id": "left:5"
  },
  {
    "pin": "4",
    "gpio": "GPIO2",
    "functions": "ADC1 CH1 / Touch2",
    "contact_id": "left:6"
  },
  {
    "pin": "3",
    "gpio": "GPIO1",
    "functions": "ADC1 CH0 / Touch1",
    "contact_id": "left:7"
  },
  {
    "pin": "2",
    "gpio": "GPIO44",
    "functions": "UART0 RX",
    "contact_id": "left:8"
  },
  {
    "pin": "1",
    "gpio": "GPIO43",
    "functions": "UART0 TX",
    "contact_id": "left:9"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "17",
    "gpio": "VBAT",
    "functions": "1S LiPo, 4.2 V maximum",
    "contact_id": "right:1",
    "voltage_max": 4.2
  },
  {
    "pin": "18",
    "gpio": "GPIO14",
    "functions": "ADC2 CH3 / Touch14",
    "contact_id": "right:2"
  },
  {
    "pin": "19",
    "gpio": "GPIO13",
    "functions": "ADC2 CH2 / Touch13",
    "contact_id": "right:3"
  },
  {
    "pin": "20",
    "gpio": "GPIO12",
    "functions": "ADC2 CH1 / Touch12",
    "contact_id": "right:4"
  },
  {
    "pin": "21",
    "gpio": "GPIO11",
    "functions": "ADC2 CH0 / Touch11",
    "contact_id": "right:5"
  },
  {
    "pin": "22",
    "gpio": "GPIO10",
    "functions": "ADC1 CH9 / Touch10",
    "contact_id": "right:6"
  },
  {
    "pin": "23",
    "gpio": "GPIO9",
    "functions": "I2C SCL / ADC1 CH8 / Touch9",
    "contact_id": "right:7"
  },
  {
    "pin": "24",
    "gpio": "GPIO8",
    "functions": "I2C SDA / ADC1 CH7 / Touch8",
    "contact_id": "right:8"
  },
  {
    "pin": "25",
    "gpio": "GPIO7",
    "functions": "ADC1 CH6 / Touch7",
    "contact_id": "right:9"
  }
]
```

### Contacts (`top`)

```json
[
  {
    "pin": "10",
    "gpio": "GND",
    "functions": "",
    "contact_id": "top:1"
  },
  {
    "pin": "11",
    "gpio": "RESET",
    "functions": "Reset: pull low",
    "contact_id": "top:2"
  },
  {
    "pin": "12",
    "gpio": "5V",
    "functions": "5 V maximum input",
    "contact_id": "top:3",
    "voltage_nominal": 5,
    "voltage_max": 5
  },
  {
    "pin": "13",
    "gpio": "GPIO0",
    "functions": "BOOT strap",
    "contact_id": "top:4"
  },
  {
    "pin": "14",
    "gpio": "USB D-",
    "functions": "GPIO19",
    "contact_id": "top:5"
  },
  {
    "pin": "15",
    "gpio": "USB D+",
    "functions": "GPIO20",
    "contact_id": "top:6"
  },
  {
    "pin": "16",
    "gpio": "3V3",
    "functions": "3.3 V rail",
    "contact_id": "top:7",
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
      "top:4"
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
      "left:5"
    ],
    "text": "GPIO3 is sampled at reset for JTAG selection; eFuse settings determine whether this strap applies."
  }
]
```
