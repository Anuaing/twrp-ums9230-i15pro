"""Build a newc cpio archive from a directory (for TWRP/stock recovery ramdisks)."""
import os
import stat
import sys


def write_entry(out, name, mode, uid, gid, nlink, mtime, data, ino, rdev=0):
    namez = name.encode() + b"\x00"
    hdr = b"070701"
    hdr += b"%08x" % ino
    hdr += b"%08x" % mode
    hdr += b"%08x" % uid
    hdr += b"%08x" % gid
    hdr += b"%08x" % nlink
    hdr += b"%08x" % mtime
    hdr += b"%08x" % len(data)
    hdr += b"%08x" % 0          # devmajor
    hdr += b"%08x" % 0          # devminor
    hdr += b"%08x" % (rdev >> 8)
    hdr += b"%08x" % (rdev & 0xFF)
    hdr += b"%08x" % len(namez)
    hdr += b"%08x" % 0          # check
    out.write(hdr)
    out.write(namez)
    pad = (-(110 + len(namez))) % 4
    out.write(b"\x00" * pad)
    out.write(data)
    pad = (-len(data)) % 4
    out.write(b"\x00" * pad)


def pack_dir(src, dst):
    src = os.path.abspath(src)
    entries = []
    for base, dirs, files in os.walk(src):
        rel = os.path.relpath(base, src)
        if rel == ".":
            rel = ""
        if rel:
            entries.append((rel.replace(os.sep, "/"), base, True))
        for f in files:
            p = os.path.join(base, f)
            entries.append((os.path.join(rel, f).replace(os.sep, "/"), p, False))
    entries.sort(key=lambda x: x[0])

    ino = 1
    mtime = 1700000000
    with open(dst, "wb") as out:
        # root dir entry
        write_entry(out, ".", stat.S_IFDIR | 0o755, 0, 0, 2, mtime, b"", ino)
        ino += 1
        for name, path, is_dir in entries:
            st = os.lstat(path)
            if is_dir or stat.S_ISDIR(st.st_mode):
                data = b""
                mode = stat.S_IFDIR | (st.st_mode & 0o7777)
            elif stat.S_ISLNK(st.st_mode):
                data = os.readlink(path).encode()
                mode = stat.S_IFLNK | 0o777
            else:
                data = open(path, "rb").read()
                mode = stat.S_IFREG | (st.st_mode & 0o7777)
            write_entry(out, name, mode, st.st_uid, st.st_gid, 1, int(st.st_mtime),
                        data, ino, getattr(st, "st_rdev", 0))
            ino += 1
        write_entry(out, "TRAILER!!!", 0, 0, 0, 1, mtime, b"", 0)
    return dst


if __name__ == "__main__":
    pack_dir(sys.argv[1], sys.argv[2])
    print("packed", sys.argv[2], os.path.getsize(sys.argv[2]))
