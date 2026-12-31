# Digilent Cmod A7-35T FPGA — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `cmod-a7-35t`
- **Subtitle / Variant:** `Artix-7 XC7A35T · 48 DIP pins · 12-pin Pmod`
- **Hardware Family:** `bare-silicon`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `1090`
- **SKU:** `SKU-004`
- **Canonical Product URL:** https://digilent.com/reference/programmable-logic/cmod-a7/reference-manual

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-cmod-a7-35t`):** URL `https://cdn11.bigcommerce.com/s-7gavg/images/stencil/500x659/products/516/4033/Cmod_A7-obl-600__50330.1670977720.png?c=2` | Filename `cmod-photo.png` | Media `image/png` | Credit `Digilent` | Source Kind `manufacturer` | Image Size `[500, 500]` | Rotate `180` | Caption: Oblique component-side view; Pmod socket at upper left.
- **Source Document (`source-cmod-a7-master-xdc`):** URL `https://raw.githubusercontent.com/Digilent/digilent-xdc/master/Cmod-A7-Master.xdc` | Filename `cmod-xdc.txt` | Media `text/plain` | Kind `source`

## Electrical & System Capabilities

- **wifi:** `None`
- **bluetooth:** `None`
- **radio_802154:** `None`
- **usb:** `JTAG + UART bridge`
- **adc:** `2 inputs · 12-bit · 0–3.3 V · Exposed`
- **battery:** `Input only`
- **display:** `None`
- **cpu:** `FPGA`
- **ram:** `512 KB + 225 KB BRAM`
- **flash:** `4 MB config`
- **extras:** `20,800 LUTs; 41,600 flip-flops; Pmod; 44 digital DIP IO; buttons and LEDs`

### Compact Matrix Labels

- `wifi`: `None`
- `bluetooth`: `None`
- `radio_802154`: `None`
- `cpu`: `FPGA`
- `ram`: `512 KB + 225 KB BRAM`
- `flash`: `4 MB config`
- `usb`: `JTAG + UART bridge`
- `adc`: `Exposed`
- `battery`: `Input only`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **usb:** No native general-purpose host/OTG.
- **adc:** Board pins 15/16 feed divided XADC inputs.
- **battery:** No charger.
- **cpu:** Artix-7 XC7A35T; optional user-defined soft processor.
- **ram:** External SRAM; FPGA block RAM.
- **flash:** QSPI configuration/program storage.

### Citations

- Digilent Cmod A7 reference manual: https://digilent.com/reference/_media/reference/programmable-logic/cmod-a7/cmod_a7_rm.pdf
- Digilent Cmod A7-35T product: https://digilent.com/shop/cmod-a7-35t-breadboardable-artix-7-fpga-module/

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; Pmod socket at top; Micro-USB at bottom. Pin 1 is upper left.
- **Pin-1 Landmarks (`pin1_contacts`):** `["left:1"]`

### Contacts (`left`)

```json
[
  {
    "pin": "1",
    "gpio": "M3",
    "functions": "PIO1 / FPGA digital I/O",
    "contact_id": "left:1"
  },
  {
    "pin": "2",
    "gpio": "L3",
    "functions": "PIO2 / FPGA digital I/O",
    "contact_id": "left:2"
  },
  {
    "pin": "3",
    "gpio": "A16",
    "functions": "PIO3 / FPGA digital I/O",
    "contact_id": "left:3"
  },
  {
    "pin": "4",
    "gpio": "K3",
    "functions": "PIO4 / FPGA digital I/O",
    "contact_id": "left:4"
  },
  {
    "pin": "5",
    "gpio": "C15",
    "functions": "PIO5 / FPGA digital I/O",
    "contact_id": "left:5"
  },
  {
    "pin": "6",
    "gpio": "H1",
    "functions": "PIO6 / FPGA digital I/O",
    "contact_id": "left:6"
  },
  {
    "pin": "7",
    "gpio": "A15",
    "functions": "PIO7 / FPGA digital I/O",
    "contact_id": "left:7"
  },
  {
    "pin": "8",
    "gpio": "B15",
    "functions": "PIO8 / FPGA digital I/O",
    "contact_id": "left:8"
  },
  {
    "pin": "9",
    "gpio": "A14",
    "functions": "PIO9 / FPGA digital I/O",
    "contact_id": "left:9"
  },
  {
    "pin": "10",
    "gpio": "J3",
    "functions": "PIO10 / FPGA digital I/O",
    "contact_id": "left:10"
  },
  {
    "pin": "11",
    "gpio": "J1",
    "functions": "PIO11 / FPGA digital I/O",
    "contact_id": "left:11"
  },
  {
    "pin": "12",
    "gpio": "K2",
    "functions": "PIO12 / FPGA digital I/O",
    "contact_id": "left:12"
  },
  {
    "pin": "13",
    "gpio": "L1",
    "functions": "PIO13 / FPGA digital I/O",
    "contact_id": "left:13"
  },
  {
    "pin": "14",
    "gpio": "L2",
    "functions": "PIO14 / FPGA digital I/O",
    "contact_id": "left:14"
  },
  {
    "pin": "15",
    "gpio": "AIN15",
    "functions": "ADC AD4 / 0\u20133.3 V input",
    "voltage_max": 3.3,
    "contact_id": "left:15"
  },
  {
    "pin": "16",
    "gpio": "AIN16",
    "functions": "ADC AD12 / 0\u20133.3 V input",
    "voltage_max": 3.3,
    "contact_id": "left:16"
  },
  {
    "pin": "17",
    "gpio": "M1",
    "functions": "PIO17 / FPGA digital I/O",
    "contact_id": "left:17"
  },
  {
    "pin": "18",
    "gpio": "N3",
    "functions": "PIO18 / FPGA digital I/O",
    "contact_id": "left:18"
  },
  {
    "pin": "19",
    "gpio": "P3",
    "functions": "PIO19 / FPGA digital I/O",
    "contact_id": "left:19"
  },
  {
    "pin": "20",
    "gpio": "M2",
    "functions": "PIO20 / FPGA digital I/O",
    "contact_id": "left:20"
  },
  {
    "pin": "21",
    "gpio": "N1",
    "functions": "PIO21 / FPGA digital I/O",
    "contact_id": "left:21"
  },
  {
    "pin": "22",
    "gpio": "N2",
    "functions": "PIO22 / FPGA digital I/O",
    "contact_id": "left:22"
  },
  {
    "pin": "23",
    "gpio": "P1",
    "functions": "PIO23 / FPGA digital I/O",
    "contact_id": "left:23"
  },
  {
    "pin": "24",
    "gpio": "VU",
    "functions": "External power input or USB-derived supply",
    "voltage_nominal": 5,
    "voltage_max": 5.5,
    "contact_id": "left:24"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "48",
    "gpio": "V8",
    "functions": "PIO48 / FPGA digital I/O",
    "contact_id": "right:1"
  },
  {
    "pin": "47",
    "gpio": "U8",
    "functions": "PIO47 / FPGA digital I/O",
    "contact_id": "right:2"
  },
  {
    "pin": "46",
    "gpio": "W7",
    "functions": "PIO46 / FPGA digital I/O",
    "contact_id": "right:3"
  },
  {
    "pin": "45",
    "gpio": "U7",
    "functions": "PIO45 / FPGA digital I/O",
    "contact_id": "right:4"
  },
  {
    "pin": "44",
    "gpio": "U3",
    "functions": "PIO44 / FPGA digital I/O",
    "contact_id": "right:5"
  },
  {
    "pin": "43",
    "gpio": "W6",
    "functions": "PIO43 / FPGA digital I/O",
    "contact_id": "right:6"
  },
  {
    "pin": "42",
    "gpio": "U2",
    "functions": "PIO42 / FPGA digital I/O",
    "contact_id": "right:7"
  },
  {
    "pin": "41",
    "gpio": "U5",
    "functions": "PIO41 / FPGA digital I/O",
    "contact_id": "right:8"
  },
  {
    "pin": "40",
    "gpio": "W4",
    "functions": "PIO40 / FPGA digital I/O",
    "contact_id": "right:9"
  },
  {
    "pin": "39",
    "gpio": "V5",
    "functions": "PIO39 / FPGA digital I/O",
    "contact_id": "right:10"
  },
  {
    "pin": "38",
    "gpio": "U4",
    "functions": "PIO38 / FPGA digital I/O",
    "contact_id": "right:11"
  },
  {
    "pin": "37",
    "gpio": "V4",
    "functions": "PIO37 / FPGA digital I/O",
    "contact_id": "right:12"
  },
  {
    "pin": "36",
    "gpio": "W5",
    "functions": "PIO36 / FPGA digital I/O",
    "contact_id": "right:13"
  },
  {
    "pin": "35",
    "gpio": "V3",
    "functions": "PIO35 / FPGA digital I/O",
    "contact_id": "right:14"
  },
  {
    "pin": "34",
    "gpio": "W3",
    "functions": "PIO34 / FPGA digital I/O",
    "contact_id": "right:15"
  },
  {
    "pin": "33",
    "gpio": "V2",
    "functions": "PIO33 / FPGA digital I/O",
    "contact_id": "right:16"
  },
  {
    "pin": "32",
    "gpio": "W2",
    "functions": "PIO32 / FPGA digital I/O",
    "contact_id": "right:17"
  },
  {
    "pin": "31",
    "gpio": "U1",
    "functions": "PIO31 / FPGA digital I/O",
    "contact_id": "right:18"
  },
  {
    "pin": "30",
    "gpio": "T2",
    "functions": "PIO30 / FPGA digital I/O",
    "contact_id": "right:19"
  },
  {
    "pin": "29",
    "gpio": "T1",
    "functions": "PIO29 / FPGA digital I/O",
    "contact_id": "right:20"
  },
  {
    "pin": "28",
    "gpio": "R2",
    "functions": "PIO28 / FPGA digital I/O",
    "contact_id": "right:21"
  },
  {
    "pin": "27",
    "gpio": "T3",
    "functions": "PIO27 / FPGA digital I/O",
    "contact_id": "right:22"
  },
  {
    "pin": "26",
    "gpio": "R3",
    "functions": "PIO26 / FPGA digital I/O",
    "contact_id": "right:23"
  },
  {
    "pin": "25",
    "gpio": "GND",
    "functions": "",
    "contact_id": "right:24"
  }
]
```

### Source Discrepancy & Electrical Callouts

```json
[
  {
    "id": "vu-usb-conflict",
    "kind": "conflict",
    "contacts": [
      "left:24"
    ],
    "text": "Disconnect any external VU power source before connecting USB; USB drives VU near 5 V.",
    "sources": [
      {
        "title": "Digilent Cmod A7 reference manual",
        "url": "https://digilent.com/reference/_media/reference/programmable-logic/cmod-a7/cmod_a7_rm.pdf"
      }
    ]
  }
]
```
