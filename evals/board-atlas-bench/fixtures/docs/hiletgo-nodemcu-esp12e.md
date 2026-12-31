# HiLetgo NodeMCU ESP-12E — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `hiletgo-nodemcu-esp12e`
- **Subtitle / Variant:** `Pinout pending`
- **Hardware Family:** `esp-xtensa-legacy`
- **Recommended Atlas Status:** `catalog_only`
- **Sort Order Hint:** `1070`
- **SKU:** `SKU-013`
- **Canonical Product URL:** https://www.hiletgo.com/ProductDetail/1906570.html

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-hiletgo-nodemcu-esp12e`):** URL `https://gcdn.meidianbang.cn/comdata/51404/product/20180606144500359D1F0A64262E1C_b.jpg` | Filename `hiletgo-photo.jpg` | Media `image/jpeg` | Credit `HiLetgo` | Source Kind `vendor` | Image Size `[1035, 1000]` | Rotate `0` | Caption: Component-side view; Micro-USB at upper right.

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
- **flash:** `4 MB`
- **extras:** `ESP-12E module; CP2102 bridge`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `None`
- `radio_802154`: `None`
- `cpu`: `1x L106`
- `ram`: `Unvalidated`
- `flash`: `4 MB`
- `usb`: `UART bridge`
- `adc`: `Exposed`
- `battery`: `Input only`
- `display`: `None`

### Field Qualifications & Hardware Traps

- **usb:** CP2102; no native host/OTG.
- **adc:** ESP8266 TOUT range: 0–1.0 V. Fitted A0 divider population determines the board range.
- **battery:** No battery connector or charger.
- **cpu:** 32-bit Xtensa; up to 160 MHz.
- **ram:** Documented connected-station SDK: less than 50 KB user heap/data; physical memory is larger.
- **flash:** SPI.

### Citations

- HiLetgo NodeMCU CP2102 ESP-12E manufacturer product: https://hiletgo.com/ProductDetail/1906570.html
- Espressif ESP8266EX datasheet: https://www.espressif.com/sites/default/files/documentation/0a-esp8266ex_datasheet_en.pdf (`source-esp8266ex-datasheet`)
- HiLetgo ESP-12E NodeMCU: https://www.hiletgo.com/ProductDetail/1906570.html
