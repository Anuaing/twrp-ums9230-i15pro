"""Minimal LZ4 legacy-frame decompressor (pure python) for Android ramdisks.

Unisoc ramdisks are: magic 0x184C2102 (LZ4 legacy frame) + repeated
  [u32 block_size][block data] ... [u32 0]?
Each block is a raw LZ4 block (compressed) unless the high bit is set (stored).
"""


def lz4_block_decompress(src, expected=None):
    out = bytearray()
    ip = 0
    n = len(src)
    while ip < n:
        token = src[ip]
        ip += 1
        lit_len = token >> 4
        if lit_len == 15:
            while True:
                b = src[ip]
                ip += 1
                lit_len += b
                if b != 255:
                    break
        out += src[ip:ip + lit_len]
        ip += lit_len
        if ip >= n:
            break
        offset = src[ip] | (src[ip + 1] << 8)
        ip += 2
        if offset == 0 or offset > len(out):
            raise ValueError("bad lz4 offset %d at %d" % (offset, ip))
        match_len = (token & 0xF) + 4
        if (token & 0xF) == 15:
            while True:
                b = src[ip]
                ip += 1
                match_len += b
                if b != 255:
                    break
        start = len(out) - offset
        for i in range(match_len):
            out.append(out[start + i])
    if expected is not None and len(out) != expected:
        pass
    return bytes(out)


def decompress_legacy_frame(data):
    if data[:4] != b"\x02\x21\x4c\x18":
        raise ValueError("not a legacy lz4 frame")
    out = bytearray()
    ip = 4
    n = len(data)
    while ip + 4 <= n:
        size = int.from_bytes(data[ip:ip + 4], "little")
        ip += 4
        if size == 0:
            break
        stored = bool(size & 0x80000000)
        size &= 0x7FFFFFFF
        block = data[ip:ip + size]
        ip += size
        if stored:
            out += block
        else:
            out += lz4_block_decompress(block)
    return bytes(out)


if __name__ == "__main__":
    import sys
    raw = open(sys.argv[1], "rb").read()
    out = decompress_legacy_frame(raw)
    print("decompressed", len(out), "bytes")
    open(sys.argv[2], "wb").write(out)
