# ESP8684-MINI-1-H4 — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `esp8684-mini`
- **Subtitle / Variant:** `Espressif · Castellated SMD module · ESP32-C2 family`
- **Hardware Family:** `esp32-c`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `170`
- **SKU:** `SKU-009`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-esp8684-mini`):** URL `https://mm.digikey.com/Volume0/opasdata/d220001/medias/images/6146/ESP8684-MINI-1-H4.jpg` | Filename `ESP8684-MINI-1-H4.jpg` | Media `image/jpeg` | Credit `DigiKey / Espressif Systems` | Source Kind `manufacturer` | Image Size `None` | Rotate `0` | Viewport `[118, 250, 758, 654]` | Caption: Oblique component side: antenna upper left corresponds to diagram top; shield below.
- **Source Document (`source-esp8684-mini-datasheet`):** URL `https://www.espressif.com/sites/default/files/documentation/esp8684-mini-1_mini-1u_datasheet_en.pdf` | Filename `esp8684-mini-1_mini-1u_datasheet_en.pdf` | Media `application/pdf` | Kind `manufacturer reference`

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 4 (802.11b/g/n) · 2.4 GHz`
- **bluetooth:** `5.0 LE`
- **radio_802154:** `None`
- **usb:** `None`
- **adc:** `5 inputs · 12-bit · 0–2.8 V · Exposed`
- **battery:** `None`
- **display:** `None`
- **cpu:** `1x RISC-V`
- **ram:** `272 KB`
- **flash:** `4 MB`
- **extras:** `H4 module with PCB antenna; UART programming; 3.0-3.6 V supply; no regulator or battery charger.`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `5.0 LE`
- `radio_802154`: `None`
- `cpu`: `1x RISC-V`
- `ram`: `272 KB`
- `flash`: `4 MB`
- `usb`: `None`
- `adc`: `Exposed`
- `battery`: `None`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **adc:** ADC1 channels 0–4 reach module pads 12, 13, 5, 6, 18 respectively (GPIO0–4). Range is the calibrated effective measurement range at attenuation 3.
- **cpu:** 120 MHz.
- **ram:** SRAM; 16 KB reserved for cache; no PSRAM.

### Citations

- Espressif ESP8684-MINI-1/-1U module datasheet, H4 ordering: https://www.espressif.com/sites/default/files/documentation/esp8684-mini-1_mini-1u_datasheet_en.pdf
- Espressif ESP8684 datasheet: https://www.espressif.com/sites/default/files/documentation/esp8684_datasheet_en.pdf

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; PCB antenna at top. Numbers are manufacturer module pads.
- **Pin-1 Landmarks (`pin1_contacts`):** `["left:1"]`

### Contacts (`left`)

```json
[
  {
    "pin": "1",
    "gpio": "GND",
    "functions": "",
    "contact_id": "left:1"
  },
  {
    "pin": "2",
    "gpio": "GND",
    "functions": "",
    "contact_id": "left:2"
  },
  {
    "pin": "3",
    "gpio": "3V3",
    "functions": "3.0-3.6 V input",
    "contact_id": "left:3",
    "voltage_nominal": 3.3,
    "voltage_max": 3.6
  },
  {
    "pin": "4",
    "gpio": "NC",
    "functions": "",
    "contact_id": "left:4"
  },
  {
    "pin": "5",
    "gpio": "GPIO2",
    "functions": "ADC1_CH2 / FSPIQ",
    "contact_id": "left:5"
  },
  {
    "pin": "6",
    "gpio": "GPIO3",
    "functions": "ADC1_CH3",
    "contact_id": "left:6"
  },
  {
    "pin": "7",
    "gpio": "NC",
    "functions": "",
    "contact_id": "left:7"
  },
  {
    "pin": "8",
    "gpio": "EN",
    "functions": "Enable; active high",
    "contact_id": "left:8"
  },
  {
    "pin": "9",
    "gpio": "NC",
    "functions": "",
    "contact_id": "left:9"
  },
  {
    "pin": "10",
    "gpio": "NC",
    "functions": "",
    "contact_id": "left:10"
  },
  {
    "pin": "11",
    "gpio": "GND",
    "functions": "",
    "contact_id": "left:11"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "35",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:1"
  },
  {
    "pin": "34",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:2"
  },
  {
    "pin": "33",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:3"
  },
  {
    "pin": "32",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:4"
  },
  {
    "pin": "31",
    "gpio": "GPIO20",
    "functions": "UART0 TX",
    "contact_id": "right:5"
  },
  {
    "pin": "30",
    "gpio": "GPIO19",
    "functions": "UART0 RX",
    "contact_id": "right:6"
  },
  {
    "pin": "29",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:7"
  },
  {
    "pin": "28",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:8"
  },
  {
    "pin": "27",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:9"
  },
  {
    "pin": "26",
    "gpio": "GPIO18",
    "functions": "",
    "contact_id": "right:10"
  },
  {
    "pin": "25",
    "gpio": "NC",
    "functions": "",
    "contact_id": "right:11"
  }
]
```

### Contacts (`bottom`)

```json
[
  {
    "pin": "12",
    "gpio": "GPIO0",
    "functions": "ADC1_CH0",
    "contact_id": "bottom:1"
  },
  {
    "pin": "13",
    "gpio": "GPIO1",
    "functions": "ADC1_CH1",
    "contact_id": "bottom:2"
  },
  {
    "pin": "14",
    "gpio": "GND",
    "functions": "",
    "contact_id": "bottom:3"
  },
  {
    "pin": "15",
    "gpio": "NC",
    "functions": "",
    "contact_id": "bottom:4"
  },
  {
    "pin": "16",
    "gpio": "GPIO10",
    "functions": "FSPICS0",
    "contact_id": "bottom:5"
  },
  {
    "pin": "17",
    "gpio": "NC",
    "functions": "",
    "contact_id": "bottom:6"
  },
  {
    "pin": "18",
    "gpio": "GPIO4",
    "functions": "ADC1_CH4 / MTMS",
    "contact_id": "bottom:7"
  },
  {
    "pin": "19",
    "gpio": "GPIO5",
    "functions": "FSPIWP / MTDI",
    "contact_id": "bottom:8"
  },
  {
    "pin": "20",
    "gpio": "GPIO6",
    "functions": "FSPICLK / MTCK",
    "contact_id": "bottom:9"
  },
  {
    "pin": "21",
    "gpio": "GPIO7",
    "functions": "FSPID / MTDO",
    "contact_id": "bottom:10"
  },
  {
    "pin": "22",
    "gpio": "GPIO8",
    "functions": "Strapping",
    "contact_id": "bottom:11"
  },
  {
    "pin": "23",
    "gpio": "GPIO9",
    "functions": "BOOT strap",
    "contact_id": "bottom:12"
  },
  {
    "pin": "24",
    "gpio": "NC",
    "functions": "",
    "contact_id": "bottom:13"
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
      "bottom:11",
      "bottom:12"
    ],
    "text": "UART download: GPIO9 low and GPIO8 high at reset. EN must be driven high for operation."
  }
]
```
