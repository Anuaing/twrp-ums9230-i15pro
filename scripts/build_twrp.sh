#!/bin/bash
# One-shot build driver for TWRP (run on Linux, inside "recovery on twrp").
#   ./scripts/build_twrp.sh [TWRP_SOURCE_DIR]
#
# 需要：TWRP 12.1 源码（minimal manifest）+ 本目录的 device tree。
# 原厂 boot_a.img / vendor_boot_a.img 可选：存在时会重新提取 kernel/dtb/ramdisk；
# 不存在时用 device/ums9230_i15pro/prebuilt/ 里已提交的文件（CI 就是这样跑）。
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
TWRP_DIR="${1:-${TWRP_DIR:-$HOME/twrp-12.1}}"
DEVICE=ums9230_i15pro
DEVPATH="$HERE/device/$DEVICE"
JOBS="${JOBS:-$(nproc)}"

echo "==> project : $HERE"
echo "==> TWRP    : $TWRP_DIR"

if [ -f "$HERE/boot_a.img" ] && [ -f "$HERE/vendor_boot_a.img" ]; then
    echo "==> extracting stock kernel/dtb/ramdisk from images"
    python3 "$HERE/scripts/extract_stock.py" "$HERE/boot_a.img" "$HERE/vendor_boot_a.img"
else
    echo "==> no stock images; using prebuilt kernel/dtb/ramdisk"
    [ -f "$DEVPATH/prebuilt/kernel" ] || { echo "missing prebuilt/kernel"; exit 1; }
    [ -f "$DEVPATH/prebuilt/dtb.img" ] || { echo "missing prebuilt/dtb.img"; exit 1; }
    [ -f "$DEVPATH/prebuilt/vendor_ramdisk.lz4" ] || { echo "missing prebuilt/vendor_ramdisk.lz4"; exit 1; }
fi

# 设备树
mkdir -p "$TWRP_DIR/device/unisoc"
rsync -a "$DEVPATH/" "$TWRP_DIR/device/unisoc/$DEVICE/"

# DRM legacy 补丁
bash "$HERE/scripts/apply_drm_patch.sh" "$TWRP_DIR"

# 编译（BOARD_USES_RECOVERY_AS_BOOT := false，产出 recovery.img）
cd "$TWRP_DIR"
set +u
source build/envsetup.sh
lunch "twrp_${DEVICE}-eng"
set -u
make -j"$JOBS" recoveryimage

# 合成 vendor_boot（template 模式，不依赖原厂 vendor_boot 大镜像）
OUTDIR="$TWRP_DIR/out/target/product/$DEVICE"
IMG="$OUTDIR/recovery.img"
if [ ! -f "$IMG" ]; then
    IMG="$OUTDIR/boot.img"
fi
OUT="$HERE/work/vendor_boot_twrp.img"
PACK_ARGS=()
if [ -f "$IMG" ]; then
    echo "==> using $IMG"
    PACK_ARGS+=(--recovery-img "$IMG")
elif [ -d "$OUTDIR/recovery/root" ]; then
    echo "==> no boot.img/recovery.img; packing recovery/root directly"
    python3 "$HERE/tools/cpio_pack.py" "$OUTDIR/recovery/root" "$HERE/work/twrp_root.cpio"
    PACK_ARGS+=(--twrp-ramdisk "$HERE/work/twrp_root.cpio")
else
    echo "!! 既没有 boot.img/recovery.img，也没有 recovery/root，产物目录："
    ls -l "$OUTDIR" 2>/dev/null | head -40
    exit 1
fi

python3 "$HERE/scripts/pack_twrp_vendor_boot.py" \
  "${PACK_ARGS[@]}" \
  --template "$DEVPATH/prebuilt/vendor_boot_template.json" \
  --dtb "$DEVPATH/prebuilt/dtb.img" \
  --stock-ramdisk "$DEVPATH/prebuilt/vendor_ramdisk.lz4" \
  --out "$OUT"

python3 "$HERE/scripts/verify_vendor_boot.py" \
  --template "$DEVPATH/prebuilt/vendor_boot_template.json" \
  --dtb "$DEVPATH/prebuilt/dtb.img" \
  --candidate "$OUT"

# 额外产物：原厂 vendor ramdisk 原样重打包（同样的 header/dtb/压缩/padding）。
# 用来先验证“我们打的 vendor_boot 格式能不能被这台机的 bootloader 接受”，
# 和 TWRP 本身无关；这一步能过，TWRP 版起不来就只可能是 ramdisk 内容问题。
STOCK_REPACK="$HERE/work/vendor_boot_stock_repack.img"
python3 "$HERE/tools/repack_vendor_boot.py" \
  --template "$DEVPATH/prebuilt/vendor_boot_template.json" \
  --dtb "$DEVPATH/prebuilt/dtb.img" \
  --ramdisk "$DEVPATH/prebuilt/vendor_ramdisk.lz4" \
  --out "$STOCK_REPACK"

python3 "$HERE/scripts/verify_vendor_boot.py" \
  --template "$DEVPATH/prebuilt/vendor_boot_template.json" \
  --dtb "$DEVPATH/prebuilt/dtb.img" \
  --candidate "$STOCK_REPACK"

echo
echo "==> done: $OUT"
echo "    fastboot flash vendor_boot_a \"$OUT\""
echo "    fastboot reboot recovery"
