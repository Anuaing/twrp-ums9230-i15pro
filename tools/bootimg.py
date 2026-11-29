"""Android boot / vendor_boot (v3/v4) + DTBO parser, with extraction and simple inspection.
Usage:
  python bootimg.py info  <img...>
  python bootimg.py extract <outdir> <img...>
"""
import gzip
import io
import os
import struct
import sys

BOOT_MAGIC = b"ANDROID!"
VENDOR_BOOT_MAGIC = b"VNDRBOOT"
DTBO_MAGIC = 0xD7B7AB1E


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def cstr(b, o, n):
    return b[o:o + n].split(b"\x00")[0].decode("utf-8", "replace")


def align(n, page):
    return (n + page - 1) // page * page


def parse(path):
    d = open(path, "rb").read()
    info = {"file": os.path.basename(path), "size": len(d), "magic": d[:8]}
    if d[:8] == VENDOR_BOOT_MAGIC:
        info["type"] = "vendor_boot"
        hver = u32(d, 8)
        info["header_version"] = hver
        info["page_size"] = u32(d, 12)
        info["kernel_addr"] = hex(u32(d, 16))
        info["ramdisk_addr"] = hex(u32(d, 20))
        vrs = u32(d, 24)
        info["vendor_ramdisk_size"] = vrs
        info["cmdline"] = cstr(d, 28, 2048)
        info["tags_addr"] = hex(u32(d, 2076))
        info["name"] = cstr(d, 2080, 16)
        info["header_size"] = u32(d, 2096)
        info["dtb_size"] = u32(d, 2100)
        info["dtb_addr"] = hex(u64(d, 2104))
        if hver >= 4:
            info["table_size"] = u32(d, 2112)
            info["table_entries"] = u32(d, 2116)
            info["table_entry_size"] = u32(d, 2120)
            info["bootconfig_size"] = u32(d, 2124)
        p = info["page_size"]
        hdr = align(info["header_size"], p)
        info["vendor_ramdisk_off"] = hdr
        info["dtb_off"] = hdr + align(vrs, p)
        info["table_off"] = info["dtb_off"] + align(info["dtb_size"], p)
        if hver >= 4:
            info["bootconfig_off"] = info["table_off"] + align(info["table_size"], p)
    elif d[:8] == BOOT_MAGIC:
        info["type"] = "boot"
        info["header_version"] = u32(d, 40)
        info["kernel_size"] = u32(d, 8)
        info["ramdisk_size"] = u32(d, 12)
        info["os_version"] = u32(d, 16)
        info["header_size"] = u32(d, 20)
        info["cmdline"] = cstr(d, 44, 1536)
        p = 4096 if info["header_version"] >= 3 else u32(d, 36)
        info["page_size"] = p
        info["kernel_off"] = align(info["header_size"], p)
        info["ramdisk_off"] = info["kernel_off"] + align(info["kernel_size"], p)
        info["signature_off"] = info["ramdisk_off"] + align(info["ramdisk_size"], p)
    elif struct.unpack_from("<I", d, 0)[0] == DTBO_MAGIC:
        info["type"] = "dtbo"
        info["total_size"] = u32(d, 4)
        info["header_size"] = u32(d, 8)
        info["entry_size"] = u32(d, 12)
        info["entry_count"] = u32(d, 16)
        entries_off = u32(d, 20)
        info["page_size"] = u32(d, 24)
        info["version"] = u32(d, 28)
        ents = []
        for i in range(info["entry_count"]):
            o = entries_off + i * info["entry_size"]
            ents.append({"size": u32(d, o), "offset": u32(d, o + 4),
                         "id": u32(d, o + 8), "rev": u32(d, o + 12)})
        info["entries"] = ents
    else:
        info["type"] = "unknown"
    return info, d


def decompress(data):
    if data[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(data)
        except Exception:
            pass
    return data


def list_cpio(data):
    out = []
    off = 0
    while off + 110 <= len(data):
        magic = data[off:off + 6]
        if magic not in (b"070701", b"070702"):
            break
        namesize = int(data[off + 94:off + 102], 16)
        filesize = int(data[off + 54:off + 62], 16)
        name = data[off + 110:off + 110 + namesize - 1].decode("utf-8", "replace")
        out.append(name)
        off = off + 110 + namesize
        off = (off + 3) & ~3
        off += (filesize + 3) & ~3
        if name == "TRAILER!!!":
            break
    return out


def fdt_info(data):
    if data[:4] != b"\xd0\x0d\xfe\xed":
        return None
    totalsize = struct.unpack_from(">I", data, 4)[0]
    off_struct = struct.unpack_from(">I", data, 8)[0]
    off_strings = struct.unpack_from(">I", data, 12)[0]
    size_strings = struct.unpack_from(">I", data, 32)[0]
    # crude: collect printable strings from strings block
    strings = data[off_strings:off_strings + size_strings].split(b"\x00")
    compats = [s.decode("utf-8", "replace") for s in strings if s.startswith(b"sprd") or s.startswith(b"ums") or s.startswith(b"qcom") or s.startswith(b"mediatek")]
    return {"totalsize": totalsize, "strings": compats[:40]}


def main():
    mode = sys.argv[1]
    if mode == "info":
        for p in sys.argv[2:]:
            info, _ = parse(p)
            print("=" * 100)
            for k, v in info.items():
                print("  %-24s %s" % (k, v))
    elif mode == "extract":
        outdir = sys.argv[2]
        os.makedirs(outdir, exist_ok=True)
        for p in sys.argv[3:]:
            info, d = parse(p)
            base = os.path.splitext(os.path.basename(p))[0]
            if info["type"] == "boot":
                for name, off, size in (("kernel", info.get("kernel_off"), info.get("kernel_size")),
                                        ("ramdisk", info.get("ramdisk_off"), info.get("ramdisk_size"))):
                    if off and size:
                        fp = os.path.join(outdir, f"{base}_{name}.bin")
                        open(fp, "wb").write(d[off:off + size])
                        print("extracted", fp, size, d[off:off + 4].hex())
            elif info["type"] == "vendor_boot":
                for name, off, size in (("vendor_ramdisk", info.get("vendor_ramdisk_off"), info.get("vendor_ramdisk_size")),
                                        ("dtb", info.get("dtb_off"), info.get("dtb_size"))):
                    if off and size:
                        fp = os.path.join(outdir, f"{base}_{name}.bin")
                        open(fp, "wb").write(d[off:off + size])
                        print("extracted", fp, size, d[off:off + 4].hex())
                        raw = decompress(d[off:off + size])
                        if raw[:6] in (b"070701", b"070702"):
                            names = list_cpio(raw)
                            print("  cpio entries:", len(names))
                            for n in names[:40]:
                                print("     ", n)
                        elif raw[:4] == b"\xd0\x0d\xfe\xed":
                            print("  fdt:", fdt_info(raw))
            elif info["type"] == "dtbo":
                for i, e in enumerate(info["entries"]):
                    blob = d[e["offset"]:e["offset"] + e["size"]]
                    fp = os.path.join(outdir, f"{base}_entry{i}.dtb")
                    open(fp, "wb").write(blob)
                    fi = fdt_info(blob)
                    print("dtbo entry", i, "size", e["size"], "id", e["id"], "rev", e["rev"],
                          "fdt", (fi["strings"][:5] if fi else None))


if __name__ == "__main__":
    main()
