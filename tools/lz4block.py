"""Minimal LZ4 legacy-frame codec (pure python) for Android ramdisks.

Unisoc ramdisks are: magic 0x184C2102 (LZ4 legacy frame) + repeated
  [u32 block_size][block data] ... [u32 0]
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


def _put_ext_len(out, value):
    """Emit the 'extra length' bytes for a length that is >= 15."""
    rem = value - 15
    while rem >= 255:
        out.append(255)
        rem -= 255
    out.append(rem)


def lz4_block_compress(src):
    """Greedy LZ4 block compressor (valid LZ4 block format)."""
    n = len(src)
    out = bytearray()
    table = {}
    anchor = 0
    ip = 0
    mflimit = n - 12
    matchlimit = n - 5

    while ip <= mflimit:
        key = src[ip:ip + 4]
        ref = table.get(key)
        table[key] = ip
        if ref is not None and 0 < ip - ref <= 65535 and src[ref:ref + 4] == key:
            mlen = 4
            maxlen = matchlimit - ip
            while mlen < maxlen and src[ref + mlen] == src[ip + mlen]:
                mlen += 1
            lit_len = ip - anchor
            match_code = mlen - 4
            token = (min(lit_len, 15) << 4) | min(match_code, 15)
            out.append(token)
            if lit_len >= 15:
                _put_ext_len(out, lit_len)
            out += src[anchor:ip]
            offset = ip - ref
            out.append(offset & 0xFF)
            out.append((offset >> 8) & 0xFF)
            if match_code >= 15:
                _put_ext_len(out, match_code)
            ip += mlen
            anchor = ip
        else:
            ip += 1

    lit_len = n - anchor
    token = min(lit_len, 15) << 4
    out.append(token)
    if lit_len >= 15:
        _put_ext_len(out, lit_len)
    out += src[anchor:]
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


def compress_legacy_frame(data, block=4 << 20):
    """Wrap data in an LZ4 legacy frame, compressing each block (stored if bigger)."""
    out = bytearray(b"\x02\x21\x4c\x18")
    for i in range(0, len(data), block):
        chunk = data[i:i + block]
        comp = lz4_block_compress(chunk)
        if len(comp) < len(chunk):
            out += len(comp).to_bytes(4, "little")
            out += comp
        else:
            out += (len(chunk) | 0x80000000).to_bytes(4, "little")
            out += chunk
    out += b"\x00\x00\x00\x00"
    return bytes(out)


if __name__ == "__main__":
    import sys
    raw = open(sys.argv[1], "rb").read()
    out = decompress_legacy_frame(raw)
    print("decompressed", len(out), "bytes")
    open(sys.argv[2], "wb").write(out)
