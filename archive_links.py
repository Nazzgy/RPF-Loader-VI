"""Read the original pickup archive's texture references and optional name keys."""
import struct
from compare_headers import describe

NAME = 0x73BCB72DCE74F11F
JOAAT = 0xB7076B6245D35FB5
LINKS = 0x97C27D974803FFEC
FLOATS = 0xD07A10F04686160D


class Directory:
    def __init__(self, lib, location=None, *, staged=None):
        from blender_tools_vi import archive
        if staged is None:
            path, start, size = lib.locate(location)
        else:
            path, start, size = staged, 0, staged.stat().st_size
        with path.open("rb") as stream:
            stream.seek(start)
            header = stream.read(64)
            info = describe(header, size)
            if not info["bounds_ok"] or info["index_end"] > 64 << 20:
                raise ValueError("Invalid archive bounds")
            data = self.data = bytearray(header + stream.read(info["index_end"] - 64))
        desc = archive.reader(lib.root).toc(data)
        sections = info["sections"]
        base = 64 + ((sections+1)//2)*16
        self.tags = {}
        for i in range(sections):
            tag, _, offset = struct.unpack_from("<HHI", data, 64+i*8)
            if base+offset >= desc:
                raise ValueError("Invalid section")
            self.tags[tag] = base+offset
        self.dictionary = ()
        if 4 in self.tags:
            pos = self.tags[4]
            count, width = struct.unpack_from("<II", data, pos)
            if pos+8+count*8 > desc or width not in (1,2):
                raise ValueError("Unsupported section 4")
            self.dictionary = struct.unpack_from(f"<{count}Q", data, pos+8)
        width = data[44]
        columns = info["columns"]
        active = columns-info["trailing"]
        self.fields = {}
        for i in range(active):
            key, n, offset, stride = struct.unpack_from("<QIIH", data, desc+24*i)
            self.fields[key] = (i,n,offset,stride)
        self.index = desc+24*columns
        self.width = width
        self.row_size = active*width
        self.start = (self.index+info["rows"]*self.row_size+7)&~7
        self.rows = {}
        for i in range(info["rows"]):
            pos = self.field(i, NAME, 8)
            if pos is None:
                raise ValueError("Missing name")
            key, = struct.unpack_from("<Q",data,pos)
            self.rows.setdefault(key, []).append(i)

    def field(self, row, field, size):
        if field not in self.fields:
            return None
        col, count, offset, stride = self.fields[field]
        at = self.index+self.row_size*row+self.width*col
        index = int.from_bytes(self.data[at:at+self.width],"little")
        if index == (1 << (8*self.width))-1:
            return None
        pos = self.start+offset+index*stride
        if index >= count or stride != size or pos+size > len(self.data):
            raise ValueError("Invalid column index or stride")
        return pos

    def name_hash(self, key):
        row, = self.rows[key]
        pos = self.field(row, JOAAT, 4)
        return None if pos is None else struct.unpack_from("<I", self.data, pos)[0]

    def texture_keys(self, key):
        row, = self.rows[key]
        pos = self.field(row, LINKS, 8)
        if pos is None:
            return ()
        rel, flags = struct.unpack_from("<II", self.data, pos)
        count = flags & 0x1fffffff
        width = flags >> 29
        if width not in (1,2) or pos+rel+count*width > len(self.data):
            raise ValueError("Invalid texture reference array")
        indices = struct.unpack_from(f"<{count}" + ("B" if width==1 else "H"), self.data, pos+rel)
        if any(index >= len(self.dictionary) for index in indices):
            raise ValueError("Texture reference outside section 4")
        return tuple(self.dictionary[i] for i in indices)


def resolved_keys(lib):
    """Read hash lists only. No texture decoding or NumPy dependency."""
    pool = set()
    for path in lib.root.rglob("*.ttpf"):
        with path.open("rb") as stream:
            if stream.read(4) != b"RDS5":
                continue
            stream.seek(16)
            stream.seek((int.from_bytes(stream.read(8),"little") & 0xffffff)*256)
            magic, _, count, _ = struct.unpack("<4sIII",stream.read(16))
            if magic != b"ETPF" or count > 1000000:
                raise ValueError("Unexpected texture index")
            stream.seek(count*16,1)
            pool.update(x for x, in struct.iter_unpack("<Q",stream.read(count*8)))
    aliases = lib.read("textures.rpf","ttdb/globalduplicates.ztdup","")[0]
    count, = struct.unpack_from("<I",aliases,4)
    if aliases[:4] != b"EDUP" or 8+16*count > len(aliases):
        raise ValueError("Invalid texture aliases")
    return pool | {k for k,v in struct.iter_unpack("<QQ",aliases[8:8+16*count]) if v in pool}
