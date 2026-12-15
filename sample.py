"""Write a synthetic, plain two-column RPF9 subset for the loader test."""
import struct
import sys
from pathlib import Path

MARKER = 0x94AB24C8A76D7E6E  # btvi/probe.txt


def pack(entries):
    count = len(entries)
    if not 1 <= count <= 255:
        raise ValueError("Expected 1..255 entries")
    start = (112 + count * 2 + 7) & ~7
    end = (start + count * 24 + 15) & ~15
    data = bytearray(end)
    struct.pack_into("<4s4xI", data, 0, b"9FPR", end)
    struct.pack_into("<HHI4xB", data, 32, 2, 0, count, 1)
    struct.pack_into("<QIIH", data, 64, 0x73BCB72DCE74F11F, count, 0, 8)
    struct.pack_into("<QIIH", data, 88, 0x4EAA16DD829995BC, count, count * 8, 16)
    for i, (key, payload) in enumerate(sorted(entries.items())):
        if not payload:
            raise ValueError("Empty payload")
        struct.pack_into("<BB", data, 112 + i * 2, i, i)
        struct.pack_into("<Q", data, start + 8*i, key)
        struct.pack_into("<IIQ", data, start + 8*count + 16*i,
                         (len(payload)+15)//16, len(data)//16, len(payload) | (255 << 48))
        data.extend(payload)
        data.extend(bytes(-len(data) % 16))
    return data


if __name__ == "__main__":
    with Path(sys.argv[1]).open("xb") as out:
        out.write(pack({MARKER: b"RPF Loader VI\n"}))
