#!/usr/bin/env python3
"""Merge the TWRP recovery ramdisk with the pieces the stock Unisoc recovery ramdisk
needs (kernel modules, first-stage fstab, ueventd rules) and repack a vendor_boot image.

Works purely on cpio entry tables (no filesystem extraction), so it runs on Windows too.

Two ways to supply the vendor_boot header:
  * --stock-vendor-boot vendor_boot_a.img     (local, full verification against stock)
  * --template/to/*.json --dtb prebuilt/dtb.img (CI, no 100MB stock image needed)

Stock ramdisk input may be either a decompressed .cpio or the raw LZ4 legacy file
(as extracted from vendor_boot).

Examples:
  python3 scripts/pack_twrp_vendor_boot.py \
      --recovery-img out/target/product/ums9230_i15pro/recovery.img \
      --stock-vendor-boot vendor_boot_a.img \
      --stock-ramdisk work/vendor_boot_a_vendor_ramdisk.cpio \
      --out work/vendor_boot_twrp.img

  python3 scripts/pack_twrp_vendor_boot.py \
      --recovery-img recovery.img \
      --template device/ums9230_i15pro/prebuilt/vendor_boot_template.json \
      --dtb device/ums9230_i15pro/prebuilt/dtb.img \
      --stock-ramdisk device/ums9230_i15pro/prebuilt/vendor_ramdisk.lz4 \
      --out work/vendor_boot_twrp.img
"""
import argparse
import gzip
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from bootimg import parse  # noqa: E402
from lz4block import decompress_legacy_frame  # noqa: E402
import cpio  # noqa: E402
import repack_vendor_boot  # noqa: E402
from cpio_pack import write_entry  # noqa: E402

KEEP_PREFIX = (
    "lib/modules/",
    "first_stage_ramdisk/",
    "system/etc/recovery.fstab",
    "system/etc/recovery.tmpfsdata.fstab",
    "init.recovery.common.rc",
)
KEEP_SUFFIX = ("ueventd.ums9230_1h10.rc", "modules.load.recovery")


def keep(name):
    return name.startswith(KEEP_PREFIX) or any(name.endswith(s) or s in name for s in KEEP_SUFFIX)


def read_any_ramdisk(path):
    """Accept .cpio, gzip, or LZ4 legacy frame; return cpio bytes."""
    data = open(path, "rb").read()
    if data[:4] == b"\x02\x21\x4c\x18":
        return decompress_legacy_frame(data)
    if data[:2] == b"\x1f\x8b":
        return gzip.decompress(data)
    return data


def read_cpio(data):
    ents = {}
    order = []
    for name, mode, body in cpio.iter_entries(data):
        if name == "TRAILER!!!":
            continue
        key = name.lstrip("/")
        if not key:
            continue
        if key not in ents:
            order.append(key)
        ents[key] = (mode, body)
    return ents, order


def ensure_parents(ents, order):
    for name in list(order):
        parts = name.split("/")
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            if parent and parent not in ents:
                ents[parent] = (0o040755, b"")
                order.insert(0, parent)


def write_cpio(ents, order, path):
    def key(n):
        isdir = (ents[n][0] & 0o170000) == 0o040000
        return (not isdir, n)

    ino = 1
    mtime = 1700000000
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as out:
        write_entry(out, ".", 0o040755, 0, 0, 2, mtime, b"", ino)
        ino += 1
        for name in sorted(order, key=key):
            mode, body = ents[name]
            if (mode & 0o170000) == 0o040000:
                write_entry(out, name, 0o040755, 0, 0, 2, mtime, b"", ino)
            elif (mode & 0o170000) == 0o120000:
                write_entry(out, name, 0o120777, 0, 0, 1, mtime, body, ino)
            else:
                write_entry(out, name, 0o100644, 0, 0, 1, mtime, body, ino)
            ino += 1
        write_entry(out, "TRAILER!!!", 0, 0, 0, 1, mtime, b"", 0)
    return path


def extract_ramdisk_from_image(path):
    info, data = parse(path)
    if info["type"] != "boot":
        raise SystemExit("recovery image should be a boot image, got %s" % info["type"])
    rd = data[info["ramdisk_off"]:info["ramdisk_off"] + info["ramdisk_size"]]
    if rd[:2] == b"\x1f\x8b":
        rd = gzip.decompress(rd)
    elif rd[:4] == b"\x02\x21\x4c\x18":
        rd = decompress_legacy_frame(rd)
    elif rd[:6] not in (b"070701", b"070702"):
        raise SystemExit("unknown ramdisk format: %s" % rd[:4].hex())
    return rd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recovery-img", help="boot.img / recovery.img 产物")
    ap.add_argument("--twrp-ramdisk", help="或直接给 TWRP ramdisk（.cpio/.gz/.lz4）")
    ap.add_argument("--stock-vendor-boot")
    ap.add_argument("--template")
    ap.add_argument("--dtb")
    ap.add_argument("--stock-ramdisk", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    if args.recovery_img:
        twrp_cpio = extract_ramdisk_from_image(args.recovery_img)
    elif args.twrp_ramdisk:
        twrp_cpio = read_any_ramdisk(args.twrp_ramdisk)
    else:
        ap.error("need --recovery-img or --twrp-ramdisk")
    twrp_ents, order = read_cpio(twrp_cpio)
    stock_ents, _ = read_cpio(read_any_ramdisk(args.stock_ramdisk))

    copied = 0
    for name, (mode, body) in stock_ents.items():
        if name in twrp_ents or not keep(name):
            continue
        twrp_ents[name] = (mode, body)
        order.append(name)
        copied += 1
    print("kept %d entries from stock ramdisk (modules/fstab/ueventd)" % copied)

    ensure_parents(twrp_ents, order)
    merged = os.path.join(ROOT, "work", "merged_twrp.cpio")
    os.makedirs(os.path.dirname(merged), exist_ok=True)
    write_cpio(twrp_ents, order, merged)
    print("merged cpio:", merged, os.path.getsize(merged), "bytes")

    if args.stock_vendor_boot:
        repack_vendor_boot.build(args.stock_vendor_boot, merged, args.out)
        ok, _, b = repack_vendor_boot.verify(args.stock_vendor_boot, args.out)
        print("vendor_boot verify vs stock:", "OK" if ok else "FAILED")
    elif args.template and args.dtb:
        repack_vendor_boot.build_from_template(args.template, args.dtb, merged, args.out)
    else:
        ap.error("need --stock-vendor-boot or (--template and --dtb)")

    print("output:", args.out, os.path.getsize(args.out), "bytes")


if __name__ == "__main__":
    main()
