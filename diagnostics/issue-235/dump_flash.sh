#!/usr/bin/env bash
# Read-only dump of the whole flash. Usage: ./dump_flash.sh /dev/ttyACM0
# The chip stays in the bootloader afterwards (no-reset), so the app never runs.
set -euo pipefail
port=${1:?usage: $0 <serial port>}
out=flash-$(date +%Y%m%d-%H%M%S).bin
umask 077
esptool --chip esp32c3 --port "$port" --before default-reset --after no-reset read-flash 0 ALL "$out"
sha256sum "$out" | tee "$out.sha256"
chmod 400 "$out"
