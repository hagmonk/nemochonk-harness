# Arduino Nano RP2040 Connect — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `nano-rp2040-connect`
- **Subtitle / Variant:** `RP2040 + NINA-W102 Wi-Fi/BLE · ABX00053 · 30-pin header`
- **Hardware Family:** `rp2`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `80`
- **SKU:** `SKU-022`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-nano-rp2040-connect`):** URL `https://store.arduino.cc/cdn/shop/files/ABX00053_03.front_933x700.jpg?v=1727100083` | Filename `ABX00053_03.front_933x700.jpg` | Media `image/jpeg` | Credit `Arduino` | Source Kind `manufacturer` | Image Size `None` | Rotate `90` | Viewport `[27, 161, 904, 568]` | Caption: Component side up; USB connector at top.
- **Source Document (`source-nano-rp2040-pinout`):** URL `https://docs.arduino.cc/resources/pinouts/ABX00053-full-pinout.pdf` | Filename `ABX00053-full-pinout.pdf` | Media `application/pdf` | Kind `manufacturer reference`
- **Source Document (`source-nano-rp2040-schematic`):** URL `https://docs.arduino.cc/resources/schematics/ABX00053-schematics.pdf` | Filename `ABX00053-schematics.pdf` | Media `application/pdf` | Kind `manufacturer reference`
- **Source Document (`source-nano-rp2040-datasheet`):** URL `https://docs.arduino.cc/resources/datasheets/ABX00053-datasheet.pdf` | Filename `ABX00053-datasheet.pdf` | Media `application/pdf` | Kind `manufacturer datasheet`

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 4 (802.11b/g/n) · 2.4 GHz`
- **bluetooth:** `4.2 LE + Classic`
- **radio_802154:** `None`
- **usb:** `OTG FS`
- **adc:** `8 inputs · 12-bit · Varies by input · Exposed`
- **battery:** `Input only`
- **display:** `None`
- **cpu:** `2x Cortex-M0+`
- **ram:** `264 KB + 520 KB coprocessor`
- **flash:** `16 MB + 2 MB coprocessor`
- **extras:** `IMU, microphone, RGB LED and ATECC608A secure element.`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `4.2 LE + Classic`
- `radio_802154`: `None`
- `cpu`: `2x Cortex-M0+`
- `ram`: `264 KB + 520 KB coprocessor`
- `flash`: `16 MB + 2 MB coprocessor`
- `usb`: `OTG FS`
- `adc`: `Exposed`
- `battery`: `Input only`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **bluetooth:** Classic requires custom NINA firmware; ArduinoBLE supports LE only.
- **usb:** Micro-USB.
- **adc:** A0–A3: RP2040, 0–3.3 V. A4–A7: NINA-W102, 0–2.7 V with current firmware. A4/A5 share I2C; analog use can disrupt onboard peripherals.
- **battery:** VIN 4–20 V; no charger.
- **cpu:** 133 MHz.
- **cpu:** NINA-W102 radio has a separate dual LX6 CPU.

### Citations

- Arduino Nano RP2040 Connect datasheet: https://docs.arduino.cc/resources/datasheets/ABX00053-datasheet.pdf
- u-blox NINA-W10 dual-mode Bluetooth 4.2: https://www.u-blox.com/en/product/nina-w10-series-open-cpu
- Arduino Nano RP2040 Connect library support: https://docs.arduino.cc/tutorials/nano-rp2040-connect/rp2040-01-technical-reference/
- Raspberry Pi RP2040 datasheet — ADC: https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf (`source-rp2040-datasheet`)

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; micro-USB connector at top. D13 is upper left.
- **Pin-1 Landmarks (`pin1_contacts`):** `[]`

### Contacts (`left`)

```json
[
  {
    "pin": "D13",
    "gpio": "GP6",
    "functions": "SPI0 SCK / LED",
    "contact_id": "left:1"
  },
  {
    "pin": "3V3",
    "gpio": "3.3 V",
    "functions": "Regulated output",
    "contact_id": "left:2",
    "voltage_nominal": 3.3
  },
  {
    "pin": "AREF",
    "gpio": "NC",
    "functions": "Not connected",
    "contact_id": "left:3"
  },
  {
    "pin": "A0 / D14",
    "gpio": "GP26",
    "functions": "ADC0",
    "contact_id": "left:4"
  },
  {
    "pin": "A1 / D15",
    "gpio": "GP27",
    "functions": "ADC1",
    "contact_id": "left:5"
  },
  {
    "pin": "A2 / D16",
    "gpio": "GP28",
    "functions": "ADC2",
    "contact_id": "left:6"
  },
  {
    "pin": "A3 / D17",
    "gpio": "GP29",
    "functions": "ADC3",
    "contact_id": "left:7"
  },
  {
    "pin": "A4 / D18",
    "gpio": "GP12",
    "functions": "I2C0 SDA / NINA ADC",
    "contact_id": "left:8"
  },
  {
    "pin": "A5 / D19",
    "gpio": "GP13",
    "functions": "I2C0 SCL / NINA ADC",
    "contact_id": "left:9"
  },
  {
    "pin": "A6 / D20",
    "gpio": "NINA IO36",
    "functions": "Analog input via NINA",
    "contact_id": "left:10"
  },
  {
    "pin": "A7 / D21",
    "gpio": "NINA IO35",
    "functions": "Analog input via NINA",
    "contact_id": "left:11"
  },
  {
    "pin": "5V",
    "gpio": "VUSB",
    "functions": "USB 5 V; SJ1 required",
    "contact_id": "left:12",
    "voltage_nominal": 5,
    "voltage_max": 5.25
  },
  {
    "pin": "REC",
    "gpio": "QSPI CSn",
    "functions": "Recovery: ground at reset",
    "contact_id": "left:13"
  },
  {
    "pin": "GND",
    "gpio": "GND",
    "functions": "",
    "contact_id": "left:14"
  },
  {
    "pin": "VIN",
    "gpio": "VIN",
    "functions": "4\u201320 V supply input",
    "contact_id": "left:15",
    "voltage_max": 20
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "D12",
    "gpio": "GP4",
    "functions": "SPI0 MISO",
    "contact_id": "right:1"
  },
  {
    "pin": "D11",
    "gpio": "GP7",
    "functions": "SPI0 MOSI",
    "contact_id": "right:2"
  },
  {
    "pin": "D10",
    "gpio": "GP5",
    "functions": "SPI0 CS",
    "contact_id": "right:3"
  },
  {
    "pin": "D9",
    "gpio": "GP21",
    "functions": "",
    "contact_id": "right:4"
  },
  {
    "pin": "D8",
    "gpio": "GP20",
    "functions": "",
    "contact_id": "right:5"
  },
  {
    "pin": "D7",
    "gpio": "GP19",
    "functions": "",
    "contact_id": "right:6"
  },
  {
    "pin": "D6",
    "gpio": "GP18",
    "functions": "",
    "contact_id": "right:7"
  },
  {
    "pin": "D5",
    "gpio": "GP17",
    "functions": "",
    "contact_id": "right:8"
  },
  {
    "pin": "D4",
    "gpio": "GP16",
    "functions": "",
    "contact_id": "right:9"
  },
  {
    "pin": "D3",
    "gpio": "GP15",
    "functions": "",
    "contact_id": "right:10"
  },
  {
    "pin": "D2",
    "gpio": "GP25",
    "functions": "",
    "contact_id": "right:11"
  },
  {
    "pin": "GND",
    "gpio": "GND",
    "functions": "",
    "contact_id": "right:12"
  },
  {
    "pin": "RESET",
    "gpio": "RUN",
    "functions": "Reset: pull low",
    "contact_id": "right:13"
  },
  {
    "pin": "RX / D0",
    "gpio": "GP1",
    "functions": "UART0 RX",
    "contact_id": "right:14"
  },
  {
    "pin": "TX / D1",
    "gpio": "GP0",
    "functions": "UART0 TX",
    "contact_id": "right:15"
  }
]
```

### Source Discrepancy & Electrical Callouts

```json
[
  {
    "id": "usb-jumper",
    "kind": "control",
    "contacts": [
      "left:12"
    ],
    "text": "USB 5 V reaches this pin only when solder jumper SJ1 is closed."
  },
  {
    "id": "aref-conflict",
    "kind": "conflict",
    "contacts": [
      "left:3"
    ],
    "text": "AREF is unconnected. The pinout PDF PA03 label is a documentation error."
  },
  {
    "id": "recovery",
    "kind": "boot",
    "contacts": [
      "left:13",
      "right:13"
    ],
    "text": "REC grounded during reset enters USB recovery. RUN low resets the RP2040."
  }
]
```
