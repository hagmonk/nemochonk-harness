# ESP32-S3-BOX-3B — Hardware Specification & Pinout Reference

- **Model ID / Slug:** `esp32-s3-box-3b`
- **Subtitle / Variant:** `Pinout pending`
- **Hardware Family:** `esp32-s`
- **Recommended Atlas Status:** `catalog_only`
- **Sort Order Hint:** `1000`
- **SKU:** `SKU-007`
- **Canonical Product URL:** https://www.adafruit.com/product/5883

## Pinned Manufacturer Assets (Download & Verify SHA-256)

- **Photograph Asset (`photo-esp32-s3-box-3b`):** URL `https://cdn-shop.adafruit.com/970x728/5883-02.jpg` | Filename `box-isolated.jpg` | Media `image/jpeg` | Credit `Adafruit Industries` | Source Kind `vendor` | Image Size `[970, 728]` | Rotate `0` | Caption: BOX-3 main unit fitted to its DOCK.

## Electrical & System Capabilities

- **wifi:** `Wi-Fi 4 (802.11b/g/n) · 2.4 GHz`
- **bluetooth:** `5.0 LE`
- **radio_802154:** `None`
- **usb:** `OTG FS`
- **adc:** `6 inputs · 12-bit · 0–2.9 V · Exposed`
- **battery:** `None`
- **display:** `LCD 320x240 touch`
- **cpu:** `2x LX7`
- **ram:** `512 KB + 16 MB PSRAM`
- **flash:** `16 MB`
- **extras:** `Speaker; two microphones; IMU; DOCK has two Pmod headers`

### Compact Matrix Labels

- `wifi`: `Wi-Fi 4 · 2.4 GHz`
- `bluetooth`: `5.0 LE`
- `radio_802154`: `None`
- `cpu`: `2x LX7`
- `ram`: `512 KB + 16 MB PSRAM`
- `flash`: `16 MB`
- `usb`: `OTG FS`
- `adc`: `Exposed`
- `battery`: `None`
- `display`: `LCD 320x240 touch`

### Field Qualifications & Hardware Traps

- **usb:** Main USB-C: device/debug; dock USB-A: host; dock USB-C: power only.
- **adc:** Dock GPIO9–14 are counted. GPIO19/20 are also ADC-capable but share native USB and are excluded from the GPIO-input count.
- **cpu:** Xtensa; up to 240 MHz; ULP coprocessor.
- **ram:** SRAM.
- **flash:** SPI.
- **display:** 2.4-inch.

### Citations

- Espressif BOX-3 hardware overview: https://github.com/espressif/esp-box/blob/master/docs/hardware_overview/esp32_s3_box_3/hardware_overview_for_box_3.md
- Espressif BOX kit contents: https://documentation.espressif.com/esp-box/master/docs/getting_started.md
- Espressif DOCK connector diagram: https://raw.githubusercontent.com/espressif/esp-box/master/docs/_static/box_3_hardware_overview/pinlayout_box_3_dock.png
- Espressif ESP32-S3 datasheet: https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf
- ESP32-S3-BOX-3B kit: https://www.adafruit.com/product/5883
