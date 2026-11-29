"""Minimal newc cpio list/extract."""
import sys
import os


def iter_entries(data):
    off = 0
    while off + 110 <= len(data):
        magic = data[off:off + 6]
        if magic not in (b"070701", b"070702"):
            break
        namesize = int(data[off + 94:off + 102], 16)
        filesize = int(data[off + 54:off + 62], 16)
        mode = int(data[off + 14:off + 22], 16)
        name = data[off + 110:off + 110 + namesize - 1].decode("utf-8", "replace")
        hdr_end = off + 110 + namesize
        hdr_end = (hdr_end + 3) & ~3
        body = data[hdr_end:hdr_end + filesize]
        yield name, mode, body
        off = hdr_end + ((filesize + 3) & ~3)
        if name == "TRAILER!!!":
            break


def main():
    mode = sys.argv[1]
    src = sys.argv[2]
    data = open(src, "rb").read()
    if mode == "list":
        n = 0
        for name, m, body in iter_entries(data):
            print("%7d %s" % (len(body), name))
            n += 1
        print("total", n)
    else:
        outdir = sys.argv[3]
        only = sys.argv[4] if len(sys.argv) > 4 else None
        for name, m, body in iter_entries(data):
            if name == "TRAILER!!!":
                continue
            if only and only not in name:
                continue
            p = os.path.join(outdir, name.lstrip("/").replace("..", "__"))
            os.makedirs(os.path.dirname(p) or outdir, exist_ok=True)
            if name.endswith("/"):
                os.makedirs(p, exist_ok=True)
                continue
            try:
                open(p, "wb").write(body)
            except Exception as e:
                print("skip", name, e)


if __name__ == "__main__":
    main()
