# M5Stack Dial V1.1 — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `m5stack_dial_v11`
- **Subtitle / Variant:** `K130-V11 · ESP32-S3FN8 / Stamp-S3A · external expansion ports`
- **Hardware Family:** `esp32-s`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `210`
- **SKU:** `SKU-019`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-m5stack_dial_v11`):** URL `https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1126/K130_v11_02.webp` | Filename `K130_v11_02.webp` | Media `image/webp` | Credit `M5Stack` | Source Kind `manufacturer` | Image Size `None` | Rotate `0` | Viewport `[140, 150, 660, 657]` | Caption: Enclosure display face; Grove sockets are on the rear. Match the keyed cable colors in the connector tables.
- **Source Document (`source:m5stack_dial_v11:m5dial-schematic.pdf`):** URL `https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/499/Sch_M5Dial.pdf` | Filename `m5dial-schematic.pdf` | Media `application/pdf` | Kind `source`

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 4 (802.11b/g/n) · 2.4 GHz`
- **bluetooth:** `5.0 LE`
- **radio_802154:** `None`
- **usb:** `OTG FS`
- **adc:** `4 inputs · 12-bit · 0–2.9 V · Exposed`
- **battery:** `Charger`
- **display:** `LCD 240x240 touch`
- **cpu:** `2x LX7`
- **ram:** `512 KB`
- **flash:** `8 MB`
- **extras:** `Rotary encoder; 13.56 MHz RFID; RTC; buzzer; Grove ports; 6-36 V DC input; Stamp-S3A controller.`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `5.0 LE`
- `radio_802154`: `None`
- `cpu`: `2x LX7`
- `ram`: `512 KB`
- `flash`: `8 MB`
- `usb`: `OTG FS`
- `adc`: `Exposed`
- `battery`: `Charger`
- `display`: `LCD 240x240 touch`

### Field Qualifications & Hardware Traps

- **usb:** USB-C; also fixed Serial/JTAG.
- **adc:** Grove Port A: GPIO13/15, shared with I2C. Port B: GPIO2/1.
- **cpu:** Xtensa; 240 MHz; ULP RISC-V.
- **ram:** SRAM; additional 16 KB RTC SRAM; no PSRAM.
- **display:** 1.28-inch round TFT.

### Citations

- M5Stack Dial v1.1 K130-V11 specifications: https://docs.m5stack.com/en/core/M5Dial%20V1.1
- Stamp-S3A schematic (ESP32-S3FN8, no external PSRAM): https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1150/Sch_StampS3_v0.3.3.pdf
- Espressif ESP32-S3 datasheet: https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf

## Physical Layout & Contact Map

- **Layout Kind:** `connectors`
- **Orientation:** Connector mating face; identify keyed Grove cables by color. Pins listed 4 to 1 (black, red, yellow, white), not as board edge rows.
- **Pin-1 Landmarks (`pin1_contacts`):** `["PORTA:left:4", "PORTB:left:4"]`

### Contacts (`connectors`)

```json
[
  {
    "name": "\"PORT.A\" \u00b7 I2C (HY2.0-4P)",
    "left": [
      {
        "pin": "4",
        "gpio": "GND",
        "functions": "Black wire",
        "contact_id": "PORTA:left:1"
      },
      {
        "pin": "3",
        "gpio": "5V",
        "functions": "Red wire / supply",
        "contact_id": "PORTA:left:2",
        "voltage_nominal": 5
      },
      {
        "pin": "2",
        "gpio": "GPIO13",
        "functions": "Yellow wire / SDA",
        "contact_id": "PORTA:left:3"
      },
      {
        "pin": "1",
        "gpio": "GPIO15",
        "functions": "White wire / SCL",
        "contact_id": "PORTA:left:4"
      }
    ],
    "right": [],
    "orientation": "Connector mating face; pin order follows the keyed cable colors listed above."
  },
  {
    "name": "\"PORT.B\" \u00b7 GPIO (HY2.0-4P)",
    "left": [
      {
        "pin": "4",
        "gpio": "GND",
        "functions": "Black wire",
        "contact_id": "PORTB:left:1"
      },
      {
        "pin": "3",
        "gpio": "5V",
        "functions": "Red wire / supply",
        "contact_id": "PORTB:left:2",
        "voltage_nominal": 5
      },
      {
        "pin": "2",
        "gpio": "GPIO2",
        "functions": "Yellow wire / output",
        "contact_id": "PORTB:left:3"
      },
      {
        "pin": "1",
        "gpio": "GPIO1",
        "functions": "White wire / input",
        "contact_id": "PORTB:left:4"
      }
    ],
    "right": [],
    "orientation": "Connector mating face; pin order follows the keyed cable colors listed above."
  }
]
```
