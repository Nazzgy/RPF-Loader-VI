"""Build a private Picador definition and merged-list candidate, never edit game files."""
import struct


def item_names(db):
    root, = db.rows(0xD25FFB01)
    names = set()
    for ptr in db.array(root[0]+root[1][0xB411FA7E], 8):
        ref = db.val(ptr, "Q")
        block = ref & 0xfffff
        if not 1 <= block <= len(db.regions):
            raise ValueError("Missing item region")
        kind, length, start = db.regions[block-1]
        offset = (ref >> 20) & ((1 << 36)-1)
        stride, fields = db.types[kind]
        if not stride or offset % stride or offset+stride > length:
            raise ValueError("Invalid vehicle item")
        if fields.get(0xE6E17F14) == 8:
            names.add(db.val(start+offset+8))
    return names


def definition(lib, donor, name):
    from blender_tools_vi import archive, profiles, stock_clone, vehicle, metadata
    if (donor, name) != ("picador", "btvipic"):
        raise ValueError("Only the measured donor layout is supported")
    raw, virtual = lib.read(profiles.ARCHIVE, donor+"/vehicleinfo", "zmt")
    db = metadata.PSO(raw, virtual)
    shared = item_names(vehicle.load(lib, "common_vehicle"))
    used = item_names(vehicle.load(lib, "lights_and_vehicleinfo")) | shared
    local = item_names(db) - shared
    if len(local) != 413 or not local <= used:
        raise ValueError("Unexpected local item set")
    mapping = {key: profiles.joaat(f"{name}/{key:08x}") for key in local}
    for dep in stock_clone.dependencies(lib, donor, name):
        mapping[profiles.joaat(dep["source"])] = profiles.joaat(dep["planned"])
    mapping[profiles.joaat(donor)] = profiles.joaat(name)
    if len(set(mapping.values())) != len(mapping) or set(mapping.values()) & (used | {0} | mapping.keys()):
        raise ValueError("Vehicle name collision")
    out = bytearray(raw)
    old, new = archive.name64(donor), archive.name64(name)
    sites = set()
    for kind, length, base in db.regions:
        if kind == 0x4A:
            sites.update(range(base, base+length, 4))
        elif kind == 0x10:
            if raw[base:base+length] != (donor.encode()+b"\0")*2:
                raise ValueError("Unexpected name region")
            out[base:base+length] = (name.encode()+b"\0")*2
    # PSO type descriptors store an array of 16-byte member definitions.
    for i in range(db.val(72, "H")):
        desc = (db.val(40) & 0xfffffff) + 32*i
        kind = db.val(desc)
        fields = db.val(desc+16) & 0xfffffff
        for j in range(db.val(desc+30, "H")):
            key, offset, typ = struct.unpack_from("<III", raw, fields+16*j)
            if key == 0x100:
                continue
            for pos, _ in db.rows(kind):
                if typ & 255 == 0x4A:
                    sites.add(pos+offset)
                if typ & 255 == 0x4F and db.val(pos+offset, "Q") == old:
                    struct.pack_into("<Q", out, pos+offset, new)
    for pos in sites:
        value = db.val(pos)
        if value in mapping:
            struct.pack_into("<I", out, pos, mapping[value])
    clone = metadata.PSO(bytes(out), virtual)
    if item_names(clone) != {mapping.get(key,key) for key in item_names(db)}:
        raise ValueError("Incomplete item rename")
    if out.count(struct.pack("<Q",new)) != 17 or out.count(struct.pack("<I",profiles.joaat(name))) != 39:
        raise ValueError("Unexpected model identity counts")
    for pos, fields in clone.rows(0x51019114):
        if clone.val(pos+fields[0xFB1F80FF]) != profiles.joaat(name):
            raise ValueError("Configuration still references donor")
    return bytes(out)


def manifest(lib, entry):
    from blender_tools_vi import profiles, stock_clone
    from tools.mount_trial import rebuild
    original = stock_clone.Registry(lib.read(profiles.ARCHIVE, "vehiclecontent", "zmt")[0])
    before = original.merged_files()
    if before != ["common_vehicle", "lights_and_vehicleinfo"] or not 1 <= len(entry) <= 15:
        raise ValueError("Unexpected merged list or entry")
    blocks = {i: bytearray(original.data[p:p+n]) for i, (_,p,n) in original.blocks.items()}
    root = blocks[original.root]
    count, capacity, ptr = struct.unpack_from("<IIQ",root,128)
    region = ptr & 0xfffff
    if count != capacity or original.resolve(ptr,16*count)+16*count != sum(original.blocks[region][1:]):
        raise ValueError("Merged list is not at region end")
    blocks[region].extend(entry.encode("ascii").ljust(15,b"\0")+bytes([128+len(entry)]))
    struct.pack_into("<II", root,128,count+1,count+1)
    result = rebuild(original,blocks)
    if result.merged_files() != before+[entry]:
        raise ValueError("Manifest readback failed")
    return result.data
