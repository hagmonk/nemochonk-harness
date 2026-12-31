# AITRIP D1 Mini V4.0.0 — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `aitrip-d1-mini-v4`
- **Subtitle / Variant:** `Pinout pending`
- **Hardware Family:** `esp-xtensa-legacy`
- **Recommended Atlas Status:** `catalog_only`
- **Sort Order Hint:** `1080`
- **SKU:** `SKU-001`
- **Canonical Product URL:** https://www.amazon.com/dp/B0BKSKV54X

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-aitrip-d1-mini-v4`):** URL `https://m.media-amazon.com/images/I/71imDy7bwxL._AC_SL1500_.jpg` | Filename `d1-photo.jpg` | Media `image/jpeg` | Credit `AITRIP` | Source Kind `vendor` | Image Size `[1422, 1417]` | Rotate `90` | Viewport `[0, 0, 890, 645]` | Caption: V4.0.0 component side; USB-C at top.

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 4 (802.11b/g/n) · 2.4 GHz`
- **bluetooth:** `None`
- **radio_802154:** `None`
- **usb:** `UART bridge`
- **adc:** `1 input · 10-bit · range Unvalidated · Exposed`
- **battery:** `Input only`
- **display:** `None`
- **cpu:** `1x L106`
- **ram:** `Unvalidated`
- **flash:** `Unvalidated`
- **extras:** `Unvalidated`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `None`
- `radio_802154`: `None`
- `cpu`: `1x L106`
- `ram`: `Unvalidated`
- `flash`: `Unvalidated`
- `usb`: `UART bridge`
- `adc`: `Exposed`
- `battery`: `Input only`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **usb:** USB-C; bridge chip and board revision Unvalidated; no native host/OTG.
- **adc:** ESP8266 TOUT range: 0–1.0 V. Clone A0 divider population is Unvalidated.
- **battery:** No battery facility established.
- **cpu:** 32-bit Xtensa; up to 160 MHz.
- **ram:** Documented connected-station SDK: less than 50 KB user heap/data, not physical SRAM capacity.

### Citations

- Espressif ESP8266EX datasheet: https://www.espressif.com/sites/default/files/documentation/0a-esp8266ex_datasheet_en.pdf (`source-esp8266ex-datasheet`)
- Original LOLIN D1 mini V4 reference; clone conformance unvalidated: https://www.wemos.cc/en/latest/d1/d1_mini.html
- AITRIP D1 Mini V4.0.0: https://www.amazon.com/dp/B0BKSKV54X
