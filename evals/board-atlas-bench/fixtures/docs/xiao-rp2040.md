# XIAO RP2040 — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `xiao-rp2040`
- **Subtitle / Variant:** `Seeed Studio · Standard 14-pin board · RP2040`
- **Hardware Family:** `rp2`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `60`
- **SKU:** `SKU-044`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-xiao-rp2040`):** URL `https://files.seeedstudio.com/wiki/XIAO-RP2040/img/xiao-rp2040-pre.jpg` | Filename `xiao-rp2040-pre.jpg` | Media `image/jpeg` | Credit `Seeed Studio` | Source Kind `manufacturer` | Image Size `None` | Rotate `0` | Viewport `[399, 137, 1001, 898]` | Caption: Component side up; USB connector at top.
- **Source Document (`source:xiao-rp2040:xiao-rp2040-schematic-v1.3.pdf`):** URL `https://files.seeedstudio.com/wiki/XIAO-RP2040/res/Seeed-Studio-XIAO-RP2040-v1.3.pdf` | Filename `xiao-rp2040-schematic-v1.3.pdf` | Media `application/pdf` | Kind `source`

## Electrical & System Capabilities

- **wifi:** `None`
- **bluetooth:** `None`
- **radio_802154:** `None`
- **usb:** `OTG FS`
- **adc:** `4 inputs · 12-bit · 0–3.3 V · Exposed`
- **battery:** `Input only`
- **display:** `None`
- **cpu:** `2x Cortex-M0+`
- **ram:** `264 KB`
- **flash:** `2 MB`
- **extras:** `8 PIO state machines.`

### Compact Matrix Labels

- `wifi`: `None`
- `bluetooth`: `None`
- `radio_802154`: `None`
- `cpu`: `2x Cortex-M0+`
- `ram`: `264 KB`
- `flash`: `2 MB`
- `usb`: `OTG FS`
- `adc`: `Exposed`
- `battery`: `Input only`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **usb:** USB-C connector.
- **adc:** GPIO26–29; fitted VREF: nominally 3.3 V.
- **battery:** No Li-ion charger. Battery supply must not coexist with USB.
- **cpu:** Up to 133 MHz.

### Citations

- Seeed XIAO RP2040 specifications and power cautions: https://wiki.seeedstudio.com/XIAO-RP2040/
- Raspberry Pi RP2040 specifications: https://www.raspberrypi.com/products/rp2040/
- Raspberry Pi RP2040 datasheet — ADC: https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf (`source-rp2040-datasheet`)

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; USB-C at top. Rows read from top to bottom.
- **Pin-1 Landmarks (`pin1_contacts`):** `[]`

### Contacts (`left`)

```json
[
  {
    "pin": "D0",
    "gpio": "GPIO26",
    "functions": "A0 / ADC0",
    "contact_id": "left:1"
  },
  {
    "pin": "D1",
    "gpio": "GPIO27",
    "functions": "A1 / ADC1",
    "contact_id": "left:2"
  },
  {
    "pin": "D2",
    "gpio": "GPIO28",
    "functions": "A2 / ADC2",
    "contact_id": "left:3"
  },
  {
    "pin": "D3",
    "gpio": "GPIO29",
    "functions": "A3 / ADC3",
    "contact_id": "left:4"
  },
  {
    "pin": "D4",
    "gpio": "GPIO6",
    "functions": "I2C1 SDA",
    "contact_id": "left:5"
  },
  {
    "pin": "D5",
    "gpio": "GPIO7",
    "functions": "I2C1 SCL",
    "contact_id": "left:6"
  },
  {
    "pin": "D6",
    "gpio": "GPIO0",
    "functions": "UART0 TX",
    "contact_id": "left:7"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "5V",
    "gpio": "VBUS",
    "functions": "USB 5 V",
    "contact_id": "right:1",
    "voltage_nominal": 5
  },
  {
    "pin": "GND",
    "gpio": "GND",
    "functions": "",
    "contact_id": "right:2"
  },
  {
    "pin": "3V3",
    "gpio": "3V3",
    "functions": "3.3 V output",
    "contact_id": "right:3",
    "voltage_nominal": 3.3
  },
  {
    "pin": "D10",
    "gpio": "GPIO3",
    "functions": "SPI0 MOSI",
    "contact_id": "right:4"
  },
  {
    "pin": "D9",
    "gpio": "GPIO4",
    "functions": "SPI0 MISO",
    "contact_id": "right:5"
  },
  {
    "pin": "D8",
    "gpio": "GPIO2",
    "functions": "SPI0 SCK",
    "contact_id": "right:6"
  },
  {
    "pin": "D7",
    "gpio": "GPIO1",
    "functions": "UART0 RX",
    "contact_id": "right:7"
  }
]
```
