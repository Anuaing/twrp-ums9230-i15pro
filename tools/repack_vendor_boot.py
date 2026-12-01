"""Pack a vendor_boot (header v4) image.

Two modes:
  * from the stock image (supplies header fields, dtb payload, ramdisk table):
        repack_vendor_boot.py --stock vendor_boot_a.img --ramdisk x.cpio --out y.img
  * from a JSON template + dtb file (no stock image needed, e.g. in CI):
        repack_vendor_boot.py --template vendor_boot_template.json --dtb dtb.img \
                              --ramdisk x.cpio --out y.img

The ramdisk is wrapped in an LZ4 legacy frame with *stored* blocks (valid LZ4).
"""
import argparse
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lz4block import compress_legacy_frame, decompress_legacy_frame  # noqa: E402

VNDR_MAGIC = b"VNDRBOOT"


def align(n, p):
    return (n + p - 1) // p * p


def lz4_store(data, block=4 << 20):
    out = bytearray(b"\x02\x21\x4c\x18")
    for i in range(0, len(data), block):
        chunk = data[i:i + block]
        out += struct.pack("<I", len(chunk) | 0x80000000)
        out += chunk
    out += struct.pack("<I", 0)
    return bytes(out)


def parse_stock(path):
    d = open(path, "rb").read()
    assert d[:8] == VNDR_MAGIC, "not a vendor_boot image"
    info = {}
    info["header_version"] = struct.unpack_from("<I", d, 8)[0]
    info["page_size"] = struct.unpack_from("<I", d, 12)[0]
    info["kernel_addr"] = struct.unpack_from("<I", d, 16)[0]
    info["ramdisk_addr"] = struct.unpack_from("<I", d, 20)[0]
    info["vendor_ramdisk_size"] = struct.unpack_from("<I", d, 24)[0]
    info["cmdline"] = d[28:28 + 2048].split(b"\x00")[0]
    info["tags_addr"] = struct.unpack_from("<I", d, 2076)[0]
    info["name"] = d[2080:2096]
    info["header_size"] = struct.unpack_from("<I", d, 2096)[0]
    info["dtb_size"] = struct.unpack_from("<I", d, 2100)[0]
    info["dtb_addr"] = struct.unpack_from("<Q", d, 2104)[0]
    info["table_size"] = struct.unpack_from("<I", d, 2112)[0]
    info["table_entries"] = struct.unpack_from("<I", d, 2116)[0]
    info["table_entry_size"] = struct.unpack_from("<I", d, 2120)[0]
    info["bootconfig_size"] = struct.unpack_from("<I", d, 2124)[0]
    p = info["page_size"]
    hdr = align(info["header_size"], p)
    info["ramdisk_off"] = hdr
    info["dtb_off"] = hdr + align(info["vendor_ramdisk_size"], p)
    info["table_off"] = info["dtb_off"] + align(info["dtb_size"], p)
    info["bootconfig_off"] = info["table_off"] + align(info["table_size"], p)
    info["dtb"] = d[info["dtb_off"]:info["dtb_off"] + info["dtb_size"]]
    info["table"] = bytearray(d[info["table_off"]:info["table_off"] + info["table_size"]])
    info["bootconfig"] = d[info["bootconfig_off"]:info["bootconfig_off"] + info["bootconfig_size"]]
    info["partition_size"] = len(d)
    return info, d


def load_template(path):
    t = json.load(open(path))
    info = {
        "header_version": t["header_version"],
        "page_size": t["page_size"],
        "kernel_addr": t["kernel_addr"],
        "ramdisk_addr": t["ramdisk_addr"],
        "tags_addr": t["tags_addr"],
        "name": t.get("name", "").encode()[:15],
        "header_size": t.get("header_size", 2128),
        "dtb_addr": t["dtb_addr"],
        "cmdline": t["cmdline"].encode()[:2047],
        "table_entry_size": t.get("table_entry_size", 108),
        "table_entry_type": t.get("table_entry_type", 1),
        "table_entry_name": t.get("table_entry_name", "").encode()[:31],
        "table_entry_board_id": t.get("table_entry_board_id", [0] * 16),
        "partition_size": t.get("partition_size", 104857600),
        "vendor_ramdisk_size": 0,
        "table_size": 0,
        "table_entries": 1,
        "dtb_size": 0,
    }
    # build a one-entry table lazily in _build
    return info


def _table_for(info, rd_size):
    es = info["table_entry_size"]
    t = bytearray(es)
    struct.pack_into("<I", t, 0, rd_size)
    struct.pack_into("<I", t, 4, 0)
    struct.pack_into("<I", t, 8, info["table_entry_type"])
    t[12:12 + len(info["table_entry_name"])] = info["table_entry_name"]
    board = info.get("table_entry_board_id") or [0] * 16
    struct.pack_into("<16I", t, 44, *[int(x) for x in board[:16]])
    return bytes(t)


def _build(info, dtb, ramdisk_cpio, out_path):
    p = info["page_size"]
    raw = open(ramdisk_cpio, "rb").read() if isinstance(ramdisk_cpio, str) else ramdisk_cpio
    # accept cpio, gzip, or LZ4 legacy frame as ramdisk input
    if raw[:4] == b"\x02\x21\x4c\x18":
        raw = decompress_legacy_frame(raw)
    elif raw[:2] == b"\x1f\x8b":
        import gzip
        raw = gzip.decompress(raw)
    rd = compress_legacy_frame(raw)
    table = _table_for(info, len(rd))

    hdr = bytearray(align(info["header_size"], p))
    hdr[0:8] = VNDR_MAGIC
    struct.pack_into("<I", hdr, 8, info["header_version"])
    struct.pack_into("<I", hdr, 12, p)
    struct.pack_into("<I", hdr, 16, info["kernel_addr"])
    struct.pack_into("<I", hdr, 20, info["ramdisk_addr"])
    struct.pack_into("<I", hdr, 24, len(rd))
    cl = info["cmdline"][:2047]
    hdr[28:28 + len(cl)] = cl
    struct.pack_into("<I", hdr, 2076, info["tags_addr"])
    hdr[2080:2080 + len(info["name"])] = info["name"]
    struct.pack_into("<I", hdr, 2096, info["header_size"])
    struct.pack_into("<I", hdr, 2100, len(dtb))
    struct.pack_into("<Q", hdr, 2104, info["dtb_addr"])
    struct.pack_into("<I", hdr, 2112, len(table))
    struct.pack_into("<I", hdr, 2116, 1)
    struct.pack_into("<I", hdr, 2120, info["table_entry_size"])
    struct.pack_into("<I", hdr, 2124, 0)

    with open(out_path, "wb") as f:
        f.write(hdr)
        f.write(rd)
        f.write(b"\x00" * (align(len(rd), p) - len(rd)))
        f.write(dtb)
        f.write(b"\x00" * (align(len(dtb), p) - len(dtb)))
        f.write(table)
        f.write(b"\x00" * (align(len(table), p) - len(table)))
        target = info.get("partition_size") or 0
        cur = f.tell()
        if target and cur < target:
            f.write(b"\x00" * (target - cur))
    return len(rd), len(dtb)


def build(stock_path, ramdisk_cpio, out_path):
    """Build from the stock vendor_boot image."""
    info, _ = parse_stock(stock_path)
    return _build(info, info["dtb"], ramdisk_cpio, out_path)


def build_from_template(template_path, dtb_path, ramdisk_cpio, out_path):
    """Build from a JSON header template + dtb file (no stock image needed)."""
    info = load_template(template_path)
    dtb = open(dtb_path, "rb").read()
    info["dtb_size"] = len(dtb)
    return _build(info, dtb, ramdisk_cpio, out_path)


def verify(stock_path, out_path):
    a, _ = parse_stock(stock_path)
    b, d = parse_stock(out_path)
    ok = True
    for k in ("header_version", "page_size", "kernel_addr", "ramdisk_addr", "cmdline",
              "tags_addr", "name", "header_size", "dtb_addr", "table_entries", "table_entry_size"):
        if a[k] != b[k]:
            print("MISMATCH", k, a[k], b[k])
            ok = False
    if a["dtb"] != b["dtb"]:
        print("MISMATCH dtb")
        ok = False
    if b["vendor_ramdisk_size"] != struct.unpack_from("<I", b["table"], 0)[0]:
        print("MISMATCH table size vs header")
        ok = False
    return ok, a, b


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock")
    ap.add_argument("--template")
    ap.add_argument("--dtb")
    ap.add_argument("--ramdisk", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.stock:
        rlen, dlen = build(args.stock, args.ramdisk, args.out)
        print("built %s: ramdisk(lz4)=%d dtb=%d" % (args.out, rlen, dlen))
        ok, a, b = verify(args.stock, args.out)
        print("verify:", "OK" if ok else "FAILED")
        raw = decompress_legacy_frame(open(args.out, "rb").read()[b["ramdisk_off"]:b["ramdisk_off"] + b["vendor_ramdisk_size"]])
        src = open(args.ramdisk, "rb").read()
        print("ramdisk roundtrip:", "OK" if raw == src else "FAILED")
    elif args.template and args.dtb:
        rlen, dlen = build_from_template(args.template, args.dtb, args.ramdisk, args.out)
        print("built %s (template): ramdisk(lz4)=%d dtb=%d" % (args.out, rlen, dlen))
    else:
        ap.error("need --stock or (--template and --dtb)")
