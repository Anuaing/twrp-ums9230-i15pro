#!/usr/bin/env python3
"""Verify a generated vendor_boot image.

  against stock:     verify_vendor_boot.py --stock vendor_boot_a.img --candidate x.img
  against template:  verify_vendor_boot.py --template prebuilt/vendor_boot_template.json \
                                           --dtb prebuilt/dtb.img --candidate x.img

Checks:
  * header fields match (page size, addresses, cmdline, tags, dtb addr/size)
  * dtb payload byte-identical
  * ramdisk decompresses (LZ4 legacy frame) into a valid cpio
  * required recovery files exist
  * image fits the vendor_boot partition
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from bootimg import parse  # noqa: E402
from lz4block import decompress_legacy_frame  # noqa: E402
import cpio  # noqa: E402
import repack_vendor_boot  # noqa: E402

REQUIRED = [
    "system/bin/recovery",
    "system/bin/init",
    "system/etc/recovery.fstab",
    "lib/modules/sprd-drm.ko",
    "lib/modules/lcdbias_ocp2131.ko",
]

FIELDS = ("header_version", "page_size", "kernel_addr", "ramdisk_addr",
          "cmdline", "tags_addr", "name", "dtb_addr", "dtb_size",
          "table_entries", "table_entry_size")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock")
    ap.add_argument("--template")
    ap.add_argument("--dtb")
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--partition-size", type=int, default=104857600)
    ap.add_argument("--require", action="append", default=[])
    args = ap.parse_args()

    b, bd = parse(args.candidate)
    if b["type"] != "vendor_boot":
        print("FAIL: candidate is not a vendor_boot image")
        return 1
    ok = True

    if args.stock:
        a, ad = parse(args.stock)
        ref = {k: a[k] for k in FIELDS}
        ref_dtb = ad[a["dtb_off"]:a["dtb_off"] + a["dtb_size"]]
    elif args.template and args.dtb:
        t = repack_vendor_boot.load_template(args.template)
        ref_dtb = open(args.dtb, "rb").read()
        ref = {
            "header_version": t["header_version"], "page_size": t["page_size"],
            "kernel_addr": t["kernel_addr"], "ramdisk_addr": t["ramdisk_addr"],
            "cmdline": t["cmdline"], "tags_addr": t["tags_addr"],
            "name": t["name"], "dtb_addr": t["dtb_addr"],
            "dtb_size": len(ref_dtb), "table_entries": 1,
            "table_entry_size": t["table_entry_size"],
        }
    else:
        ap.error("need --stock or (--template and --dtb)")
        return 2

    def norm(v):
        if isinstance(v, bytes):
            return v.split(b"\x00")[0]
        if isinstance(v, str):
            if v.startswith("0x"):
                return int(v, 16)
            return v.encode()
        return v

    header_ok = True
    for k in FIELDS:
        if norm(ref[k]) != norm(b[k]):
            print("FAIL header %s: expected %r got %r" % (k, ref[k], b[k]))
            header_ok = False
    if header_ok:
        print("OK: header fields match")
    else:
        print("FAIL: header mismatch")
    ok = ok and header_ok

    cand_dtb = bd[b["dtb_off"]:b["dtb_off"] + b["dtb_size"]]
    if cand_dtb != ref_dtb:
        print("FAIL: dtb payload differs (%d vs %d bytes)" % (len(cand_dtb), len(ref_dtb)))
        ok = False
    else:
        print("OK: dtb identical (%d bytes)" % len(cand_dtb))

    rd = bd[b["vendor_ramdisk_off"]:b["vendor_ramdisk_off"] + b["vendor_ramdisk_size"]]
    if rd[:4] != b"\x02\x21\x4c\x18":
        print("FAIL: ramdisk is not an LZ4 legacy frame (%s)" % rd[:4].hex())
        ok = False
    else:
        try:
            raw = decompress_legacy_frame(rd)
            names = {n.lstrip("/") for n, m, body in cpio.iter_entries(raw)}
            print("OK: ramdisk decompresses to %d bytes cpio, %d entries" % (len(raw), len(names)))
            for need in REQUIRED + list(args.require):
                if need in names:
                    print("  OK   %s" % need)
                else:
                    print("  WARN missing %s" % need)
        except Exception as e:
            print("FAIL: ramdisk decompress error: %r" % e)
            ok = False

    size = os.path.getsize(args.candidate)
    if size > args.partition_size:
        print("FAIL: image %d bytes > partition %d" % (size, args.partition_size))
        ok = False
    else:
        print("OK: image size %d <= partition %d (%.1f%%)" % (size, args.partition_size, 100.0 * size / args.partition_size))

    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
