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
    struct.pack_into("<4sII", data, 0, b"9FPR", end, end)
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


def typed_pack(entries, layout, hashes=None):
    """Plugin transport with file and resource descriptors. Never mount as RPF_FILE."""
    count = len(entries)
    if not 1 <= count <= 255 or entries.keys() != layout.keys():
        raise ValueError("Invalid resource set")
    resources = sum(bool(flags) for _, flags in layout.values())
    files = count-resources
    keyed = hashes is not None
    if keyed and (hashes.keys()!=entries.keys() or len(set(hashes.values()))!=count
                  or any(kind!=11 for kind,_ in layout.values())):
        raise ValueError("Expected distinct ZMT name hashes")
    columns = 4 if keyed else 3
    rows = 64+24*columns
    start = (rows+columns*count+7)&~7
    file_base = count*8
    resource_base = file_base+files*24
    hash_base = resource_base+20*resources
    end = (start+hash_base+(4*count if keyed else 0)+15)&~15
    data = bytearray(end)
    struct.pack_into("<4sII",data,0,b"9FPR",end,end)
    struct.pack_into("<HHI4xB",data,32,columns,0,count,1)
    struct.pack_into("<QIIH",data,64,0x73BCB72DCE74F11F,count,0,8)
    struct.pack_into("<QIIH",data,88,0x33F70DFAF2C50989,files,file_base,24)
    struct.pack_into("<QIIH",data,112,0xBA180AFB232D1B4B,resources,resource_base,20)
    if keyed:
        struct.pack_into("<QIIH",data,136,0xB7076B6245D35FB5,count,hash_base,4)
    fi = ri = 0
    for i,(key,payload) in enumerate(sorted(entries.items())):
        kind,flags = layout[key]
        row = rows+i*columns
        if keyed:
            data[row+3] = i
            struct.pack_into("<I",data,start+hash_base+i*4,hashes[key])
        if not payload or kind not in (3,11):
            raise ValueError("Unsupported payload")
        struct.pack_into("<Q",data,start+i*8,key)
        if flags:
            length = (flags & 0x7ffffff0) + ((flags>>32)&0xfffffff0)
            if length != len(payload) or not flags & 0x7ffffff0:
                raise ValueError("Resource page sizes disagree")
            struct.pack_into("<BBB",data,row,i,255,ri)
            struct.pack_into("<QIIB",data,start+resource_base+ri*20,
                             flags,1+length//16,len(data)//16,kind)
            ri += 1
            data.extend(bytes(16))
        else:
            if kind != 11:
                raise ValueError("Missing fragment page layout")
            struct.pack_into("<BBB",data,row,i,fi,255)
            struct.pack_into("<QQQ",data,start+file_base+fi*24,
                             (kind<<40)|(len(data)//16),(len(payload)+15)//16,len(payload))
            fi += 1
        data.extend(payload)
        data.extend(bytes(-len(data)%16))
    return data


if __name__ == "__main__":
    with Path(sys.argv[1]).open("xb") as out:
        out.write(pack({MARKER: b"RPF Loader VI\n"}))
