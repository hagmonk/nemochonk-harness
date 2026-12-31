# Waveshare RP2040-LCD-1.28 — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `waveshare_rp2040_lcd_1_28`
- **Subtitle / Variant:** `RP2040 · round LCD + QMI8658 IMU · two 2x10 sockets, 1.27 mm pitch`
- **Hardware Family:** `rp2`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `90`
- **SKU:** `SKU-040`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-waveshare_rp2040_lcd_1_28`):** URL `https://www.waveshare.com/media/catalog/product/r/p/rp2040-lcd-1.28-1_1.jpg` | Filename `rp2040-lcd-1.28-1_1.jpg` | Media `image/jpeg` | Credit `Waveshare` | Source Kind `manufacturer` | Image Size `None` | Rotate `180` | Viewport `[326, 136, 1299, 1086]` | Caption: Display face, oblique; USB-C at top matches diagram top. Header diagram shows the opposite, component side.
- **Source Document (`source:waveshare_rp2040_lcd_1_28:waveshare-rp2040-lcd-pinout.png`):** URL `https://www.waveshare.com/w/upload/3/37/RP2040-LCD-1.28_Spec01.png` | Filename `waveshare-rp2040-lcd-pinout.jpg` | Media `image/jpeg` | Kind `source`
- **Source Document (`source:waveshare_rp2040_lcd_1_28:waveshare-rp2040-lcd-schematic.pdf`):** URL `https://files.waveshare.com/upload/6/60/RP2040-LCD-1.28-sch.pdf` | Filename `waveshare-rp2040-lcd-schematic.pdf` | Media `application/pdf` | Kind `source`

## Electrical & System Capabilities

- **wifi:** `None`
- **bluetooth:** `None`
- **radio_802154:** `None`
- **usb:** `OTG FS`
- **adc:** `4 inputs · 12-bit · 0–3.3 V · Exposed`
- **battery:** `Charger`
- **display:** `LCD 240x240`
- **cpu:** `2x Cortex-M0+`
- **ram:** `264 KB`
- **flash:** `2 MB`
- **extras:** `QMI8658 6-axis IMU; 8 PIO state machines.`

### Compact Matrix Labels

- `wifi`: `None`
- `bluetooth`: `None`
- `radio_802154`: `None`
- `cpu`: `2x Cortex-M0+`
- `ram`: `264 KB`
- `flash`: `2 MB`
- `usb`: `OTG FS`
- `adc`: `Exposed`
- `battery`: `Charger`
- `display`: `LCD 240x240`

### Field Qualifications & Hardware Traps

- **adc:** GPIO26–29; GPIO29 shares the battery divider. Fitted VREF: nominally 3.3 V.
- **battery:** ETA6096 charger; 1S Li-ion socket.
- **cpu:** Up to 133 MHz.
- **display:** 1.28-inch round IPS panel; no touch.

### Citations

- Waveshare RP2040-LCD-1.28 specifications: https://www.waveshare.com/product/rp2040-lcd-1.28.htm
- Waveshare RP2040-LCD-1.28 schematic: https://files.waveshare.com/upload/6/60/RP2040-LCD-1.28-sch.pdf
- Raspberry Pi RP2040 datasheet — ADC: https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf (`source-rp2040-datasheet`)

## Physical Layout & Contact Map

- **Layout Kind:** `connectors`
- **Orientation:** Component side up; rear of display, USB-C at top. H1 left, H2 right; contacts read top to bottom in socket mating-face view.
- **Pin-1 Landmarks (`pin1_contacts`):** `["H1:left:1", "H2:right:10"]`

### Contacts (`connectors`)

```json
[
  {
    "name": "H1 (left socket)",
    "left": [
      {
        "pin": "1",
        "gpio": "GP8",
        "functions": "LCD DC",
        "contact_id": "H1:left:1"
      },
      {
        "pin": "3",
        "gpio": "GP9",
        "functions": "LCD CS",
        "contact_id": "H1:left:2"
      },
      {
        "pin": "5",
        "gpio": "GP10",
        "functions": "SPI1 SCK / LCD CLK",
        "contact_id": "H1:left:3"
      },
      {
        "pin": "7",
        "gpio": "GP11",
        "functions": "SPI1 TX / LCD DIN",
        "contact_id": "H1:left:4"
      },
      {
        "pin": "9",
        "gpio": "GP12",
        "functions": "LCD RESET",
        "contact_id": "H1:left:5"
      },
      {
        "pin": "11",
        "gpio": "GP13",
        "functions": "",
        "contact_id": "H1:left:6"
      },
      {
        "pin": "13",
        "gpio": "GP14",
        "functions": "",
        "contact_id": "H1:left:7"
      },
      {
        "pin": "15",
        "gpio": "GP15",
        "functions": "",
        "contact_id": "H1:left:8"
      },
      {
        "pin": "17",
        "gpio": "SWCLK",
        "functions": "",
        "contact_id": "H1:left:9"
      },
      {
        "pin": "19",
        "gpio": "SWDIO",
        "functions": "",
        "contact_id": "H1:left:10"
      }
    ],
    "right": [
      {
        "pin": "2",
        "gpio": "GP0",
        "functions": "",
        "contact_id": "H1:right:1"
      },
      {
        "pin": "4",
        "gpio": "GP1",
        "functions": "",
        "contact_id": "H1:right:2"
      },
      {
        "pin": "6",
        "gpio": "GP2",
        "functions": "",
        "contact_id": "H1:right:3"
      },
      {
        "pin": "8",
        "gpio": "GP3",
        "functions": "",
        "contact_id": "H1:right:4"
      },
      {
        "pin": "10",
        "gpio": "GP4",
        "functions": "",
        "contact_id": "H1:right:5"
      },
      {
        "pin": "12",
        "gpio": "GP5",
        "functions": "",
        "contact_id": "H1:right:6"
      },
      {
        "pin": "14",
        "gpio": "GP6",
        "functions": "I2C1 SDA / IMU SDA",
        "contact_id": "H1:right:7"
      },
      {
        "pin": "16",
        "gpio": "GP7",
        "functions": "I2C1 SCL / IMU SCL",
        "contact_id": "H1:right:8"
      },
      {
        "pin": "18",
        "gpio": "VSYS",
        "functions": "Supply rail",
        "contact_id": "H1:right:9"
      },
      {
        "pin": "20",
        "gpio": "GND",
        "functions": "",
        "contact_id": "H1:right:10"
      }
    ],
    "orientation": "Connector mating face; USB-C at top; contacts read top to bottom."
  },
  {
    "name": "H2 (right socket)",
    "left": [
      {
        "pin": "20",
        "gpio": "GND",
        "functions": "",
        "contact_id": "H2:left:1"
      },
      {
        "pin": "18",
        "gpio": "VSYS",
        "functions": "Supply rail",
        "contact_id": "H2:left:2"
      },
      {
        "pin": "16",
        "gpio": "GP23",
        "functions": "IMU INT1",
        "contact_id": "H2:left:3"
      },
      {
        "pin": "14",
        "gpio": "GP22",
        "functions": "",
        "contact_id": "H2:left:4"
      },
      {
        "pin": "12",
        "gpio": "GP21",
        "functions": "",
        "contact_id": "H2:left:5"
      },
      {
        "pin": "10",
        "gpio": "GP20",
        "functions": "",
        "contact_id": "H2:left:6"
      },
      {
        "pin": "8",
        "gpio": "GP19",
        "functions": "",
        "contact_id": "H2:left:7"
      },
      {
        "pin": "6",
        "gpio": "GP18",
        "functions": "",
        "contact_id": "H2:left:8"
      },
      {
        "pin": "4",
        "gpio": "GP17",
        "functions": "",
        "contact_id": "H2:left:9"
      },
      {
        "pin": "2",
        "gpio": "GP16",
        "functions": "",
        "contact_id": "H2:left:10"
      }
    ],
    "right": [
      {
        "pin": "19",
        "gpio": "GND",
        "functions": "",
        "contact_id": "H2:right:1"
      },
      {
        "pin": "17",
        "gpio": "ADC_AVDD",
        "functions": "ADC analog supply",
        "contact_id": "H2:right:2"
      },
      {
        "pin": "15",
        "gpio": "BOOT",
        "functions": "QSPI flash CS / BOOTSEL",
        "contact_id": "H2:right:3"
      },
      {
        "pin": "13",
        "gpio": "RUN",
        "functions": "Reset, active low",
        "contact_id": "H2:right:4"
      },
      {
        "pin": "11",
        "gpio": "GP29",
        "functions": "ADC3 / VBAT divided by 2",
        "contact_id": "H2:right:5"
      },
      {
        "pin": "9",
        "gpio": "GP28",
        "functions": "ADC2",
        "contact_id": "H2:right:6"
      },
      {
        "pin": "7",
        "gpio": "GP27",
        "functions": "ADC1",
        "contact_id": "H2:right:7"
      },
      {
        "pin": "5",
        "gpio": "GP26",
        "functions": "ADC0",
        "contact_id": "H2:right:8"
      },
      {
        "pin": "3",
        "gpio": "GP25",
        "functions": "LCD backlight",
        "contact_id": "H2:right:9"
      },
      {
        "pin": "1",
        "gpio": "GP24",
        "functions": "IMU INT2",
        "contact_id": "H2:right:10"
      }
    ],
    "orientation": "Connector mating face; USB-C at top; contacts read top to bottom."
  }
]
```
