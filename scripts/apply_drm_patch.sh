#!/bin/bash
# Apply the SPRD legacy-KMS DRM patch to a TWRP source tree.
#   usage: ./apply_drm_patch.sh <TWRP_SOURCE_ROOT>
set -e
ROOT="${1:?usage: apply_drm_patch.sh <TWRP_SOURCE_ROOT>}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PATCH="$HERE/patches/graphics_drm.cpp.sprd_legacy_kms_fixed"
DST="$ROOT/bootable/recovery/minuitwrp/graphics_drm.cpp"

[ -f "$PATCH" ] || { echo "patch not found: $PATCH"; exit 1; }
[ -f "$DST" ] || { echo "target not found: $DST (is $ROOT a TWRP tree?)"; exit 1; }

cp -n "$DST" "$DST.orig" 2>/dev/null || true
cp -f "$PATCH" "$DST"
echo "patched: $DST"
echo "backup : $DST.orig"

# Quick sanity: atomic must be gone, legacy must be present
if grep -q "drmModeAtomicCommit" "$DST"; then
    echo "WARNING: drmModeAtomicCommit still present"
fi
grep -q "drmModeSetCrtc" "$DST" && echo "OK: legacy drmModeSetCrtc present"
grep -q "drmModePageFlip" "$DST" && echo "OK: legacy drmModePageFlip present"
