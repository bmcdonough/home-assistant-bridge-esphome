# Issue #235: OTA rollback diagnostics

Goal: tell whether the brownout rollback comes from ESPHome or from this component.

## Read the OTA partitions

Needs `esptool` v5 and the XIAO ESP32-C3 on USB, disconnected from the appliance.
Do not run another OTA first: it would probably overwrite the only 2026.9.1 image.

    ./dump_flash.sh /dev/ttyACM0
    ./analyze_flash.py flash-<timestamp>.bin --repo ../..

The dump holds Wi-Fi and MQTT credentials. Keep it private.

The bridge git SHA does not appear to be embedded in the firmware, so the analyser
infers a commit range from the discovery tables. So far it has only been run on a
synthetic image.

## From the ESPHome add-on log (2026-12-26, times as logged)

| Time  | Event |
|-------|-------|
| 13:40 | Compiled 2026.12.2 |
| 13:43 | Uploaded, later rolled back to 2026.9.1 |
| 13:56 | Upload failed |
| 14:02 | Upload succeeded |

- The 13:55 and 14:01 compiles took about 1 second, so the successful upload was
  almost certainly the same binary that rolled back.
- Expected slots, not yet verified: `app0` 2026.12.2, `app1` 2026.9.1.
- Rollbacks also appear with 2026.11.2 (12-08, 12-12). Earlier failed images have
  most likely been overwritten.
