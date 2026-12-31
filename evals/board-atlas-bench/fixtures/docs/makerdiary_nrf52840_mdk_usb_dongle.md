# Makerdiary nRF52840 MDK USB Dongle — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `makerdiary_nrf52840_mdk_usb_dongle`
- **Subtitle / Variant:** `nRF52840 · 3.3 V GPIO`
- **Hardware Family:** `nrf52`
- **Recommended Atlas Status:** `mapped`
- **Sort Order Hint:** `180`
- **SKU:** `SKU-020`

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-makerdiary_nrf52840_mdk_usb_dongle`):** URL `https://raw.githubusercontent.com/makerdiary/nrf52840-mdk-usb-dongle/master/docs/assets/images/dongle_pcba_case.jpg` | Filename `dongle_pcba_case.jpg` | Media `image/jpeg` | Credit `Makerdiary` | Source Kind `manufacturer` | Image Size `None` | Rotate `180` | Viewport `[431, 113, 1363, 879]` | Caption: Component side up; USB contacts at top. Enclosure left, bare PCB right.
- **Source Document (`source:makerdiary_nrf52840_mdk_usb_dongle:makerdiary-nrf52840-mdk-pinout.png`):** URL `https://wiki.makerdiary.com/nrf52840-mdk-usb-dongle/assets/images/gpio_pinout.png` | Filename `makerdiary-nrf52840-mdk-pinout.jpg` | Media `image/jpeg` | Kind `source`

## Electrical & System Capabilities

- **wifi:** `None`
- **bluetooth:** `5.4 LE`
- **radio_802154:** `802.15.4 · 2.4 GHz`
- **usb:** `Device FS`
- **adc:** `4 inputs · 12-bit · range Unvalidated · Exposed`
- **battery:** `Input only`
- **display:** `None`
- **cpu:** `1x Cortex-M4F`
- **ram:** `256 KB`
- **flash:** `1 MB`
- **extras:** `VIN 3.3–5.5 V; no charger. 4 exposed ADC inputs; NFC antenna pads; RGB LED; SWD. Factory firmware varies; manufacturer ships BLE connectivity firmware on newer units.`

### Compact Matrix Labels

- `wifi`: `None`
- `bluetooth`: `5.4 LE`
- `radio_802154`: `Yes`
- `cpu`: `1x Cortex-M4F`
- `ram`: `256 KB`
- `flash`: `1 MB`
- `usb`: `Device FS`
- `adc`: `Exposed`
- `battery`: `Input only`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **bluetooth:** Installed protocol firmware Unvalidated.
- **usb:** USB-A.
- **adc:** AIN0–AIN3: P0.02–P0.05.
- **cpu:** 64 MHz.

### Citations

- Makerdiary dongle hardware and factory firmware: https://wiki.makerdiary.com/nrf52840-mdk-usb-dongle/introduction/
- Makerdiary power and exposed ADC inputs: https://wiki.makerdiary.com/nrf52840-mdk-usb-dongle/hardware/
- Nordic nRF52840 capabilities (BLE 5.4; firmware-dependent): https://www.nordicsemi.com/products/nrf52840
- Nordic nRF52840 — 12-bit ADC specifications: https://www.nordicsemi.com/Products/nRF52840/Compatible-downloads

## Physical Layout & Contact Map

- **Layout Kind:** `dual`
- **Orientation:** Component side up; USB-A contacts at top. Physical pins top to bottom.
- **Pin-1 Landmarks (`pin1_contacts`):** `["left:1"]`

### Contacts (`left`)

```json
[
  {
    "pin": "1",
    "gpio": "VIN",
    "functions": "3.3-5.5 V input",
    "contact_id": "left:1",
    "voltage_max": 5.5
  },
  {
    "pin": "2",
    "gpio": "5V",
    "functions": "USB VBUS",
    "contact_id": "left:2",
    "voltage_nominal": 5
  },
  {
    "pin": "3",
    "gpio": "GND",
    "functions": "",
    "contact_id": "left:3"
  },
  {
    "pin": "4",
    "gpio": "P0.04",
    "functions": "AIN2",
    "contact_id": "left:4"
  },
  {
    "pin": "5",
    "gpio": "P0.05",
    "functions": "AIN3",
    "contact_id": "left:5"
  },
  {
    "pin": "6",
    "gpio": "P0.06",
    "functions": "",
    "contact_id": "left:6"
  },
  {
    "pin": "7",
    "gpio": "P0.07",
    "functions": "",
    "contact_id": "left:7"
  },
  {
    "pin": "8",
    "gpio": "P0.08",
    "functions": "",
    "contact_id": "left:8"
  },
  {
    "pin": "9",
    "gpio": "P0.09",
    "functions": "NFC1",
    "contact_id": "left:9"
  },
  {
    "pin": "10",
    "gpio": "P0.10",
    "functions": "NFC2",
    "contact_id": "left:10"
  }
]
```

### Contacts (`right`)

```json
[
  {
    "pin": "20",
    "gpio": "3V3",
    "functions": "Regulated output",
    "contact_id": "right:1",
    "voltage_nominal": 3.3
  },
  {
    "pin": "19",
    "gpio": "GND",
    "functions": "",
    "contact_id": "right:2"
  },
  {
    "pin": "18",
    "gpio": "P0.18",
    "functions": "RESET / user button",
    "contact_id": "right:3"
  },
  {
    "pin": "17",
    "gpio": "SWDCLK",
    "functions": "",
    "contact_id": "right:4"
  },
  {
    "pin": "16",
    "gpio": "SWDIO",
    "functions": "",
    "contact_id": "right:5"
  },
  {
    "pin": "15",
    "gpio": "P0.19",
    "functions": "",
    "contact_id": "right:6"
  },
  {
    "pin": "14",
    "gpio": "P0.20",
    "functions": "",
    "contact_id": "right:7"
  },
  {
    "pin": "13",
    "gpio": "P0.21",
    "functions": "",
    "contact_id": "right:8"
  },
  {
    "pin": "12",
    "gpio": "P0.02",
    "functions": "AIN0",
    "contact_id": "right:9"
  },
  {
    "pin": "11",
    "gpio": "P0.03",
    "functions": "AIN1",
    "contact_id": "right:10"
  }
]
```
