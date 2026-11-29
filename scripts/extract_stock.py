#!/usr/bin/env python3
"""Extract kernel + ramdisks from stock boot/vendor_boot images into work/ and prebuilt/.

Usage (run in "recovery on twrp"):
    python3 scripts/extract_stock.py boot_a.img vendor_boot_a.img
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from bootimg import parse  # noqa: E402
from lz4block import decompress_legacy_frame  # noqa: E402


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print("wrote", path, len(data), "bytes")


def main():
    boot = sys.argv[1] if len(sys.argv) > 1 else "boot_a.img"
    vb = sys.argv[2] if len(sys.argv) > 2 else "vendor_boot_a.img"
    work = os.path.join(ROOT, "work")
    prebuilt = os.path.join(ROOT, "device", "ums9230_i15pro", "prebuilt")

    b, bd = parse(boot)
    assert b["type"] == "boot", b
    write(os.path.join(prebuilt, "kernel"), bd[b["kernel_off"]:b["kernel_off"] + b["kernel_size"]])
    rd = bd[b["ramdisk_off"]:b["ramdisk_off"] + b["ramdisk_size"]]
    if rd[:2] == b"\x1f\x8b":
        import gzip
        rd = gzip.decompress(rd)
    write(os.path.join(work, "boot_a_ramdisk.cpio"), rd)

    v, vd = parse(vb)
    assert v["type"] == "vendor_boot", v
    vrd = vd[v["vendor_ramdisk_off"]:v["vendor_ramdisk_off"] + v["vendor_ramdisk_size"]]
    if vrd[:4] == b"\x02\x21\x4c\x18":
        vrd = decompress_legacy_frame(vrd)
    write(os.path.join(work, "vendor_boot_a_vendor_ramdisk.cpio"), vrd)
    write(os.path.join(work, "vendor_boot_a_dtb.bin"),
          vd[v["dtb_off"]:v["dtb_off"] + v["dtb_size"]])
    # prebuilt dtb for mkbootimg（用原厂 vendor_boot 里的 dtb/DTBO）
    write(os.path.join(prebuilt, "dtb.img"),
          vd[v["dtb_off"]:v["dtb_off"] + v["dtb_size"]])


if __name__ == "__main__":
    main()
