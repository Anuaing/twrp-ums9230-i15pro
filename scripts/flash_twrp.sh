#!/bin/bash
# Flash TWRP vendor_boot with backup / rollback hints.
#   ./scripts/flash_twrp.sh <vendor_boot_twrp.img> [a|b]
set -euo pipefail

IMG="${1:?usage: flash_twrp.sh <vendor_boot_twrp.img> [a|b]}"
SLOT="${2:-}"

command -v fastboot >/dev/null || { echo "fastboot not found"; exit 1; }
fastboot devices | grep -q . || { echo "no fastboot device"; exit 1; }

CUR=$(fastboot getvar current-slot 2>&1 | sed -n 's/^current-slot: *//p' | head -1)
echo "current slot: ${CUR:-unknown}"

if [ -z "$SLOT" ]; then
    if [ "$CUR" = "a" ]; then SLOT=b; else SLOT=a; fi
    echo "no slot given -> using INACTIVE slot: $SLOT (safe first test)"
fi

echo
echo "!! Before flashing, make sure you have the stock vendor_boot for slot $SLOT."
echo "   (you already have vendor_boot_a.img; for slot b dump it from Android:)"
echo "   adb shell su -c \"dd if=/dev/block/by-name/vendor_boot_${SLOT} of=/sdcard/vendor_boot_${SLOT}.img\""
echo
read -r -p "Continue flashing $IMG to vendor_boot_${SLOT}? [y/N] " ok
[ "$ok" = "y" ] || { echo "aborted"; exit 1; }

fastboot flash "vendor_boot_${SLOT}" "$IMG"
echo
echo "Flashed vendor_boot_${SLOT}."
echo "To boot it without switching slots:"
echo "  fastboot reboot recovery      # only if bootloader uses the active slot"
echo "  fastboot --set-active=${SLOT} && fastboot reboot recovery"
echo
echo "Rollback:"
echo "  fastboot --set-active=${CUR:-a} && fastboot reboot"
echo "  # or reflash stock: fastboot flash vendor_boot_${SLOT} vendor_boot_${SLOT}.img"
