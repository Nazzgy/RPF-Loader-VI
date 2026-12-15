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
                # handlingId and handling reference data/vehiclehandling, not the new model.
                if typ & 255 == 0x4A and key not in (0xEC41BD9C,0xFB1F80FF):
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
    if out.count(struct.pack("<Q",new)) != 17 or out.count(struct.pack("<I",profiles.joaat(name))) != 2:
        raise ValueError("Unexpected model identity counts")
    for pos, fields in clone.rows(0x51019114):
        if clone.val(pos+fields[0xFB1F80FF]) != profiles.joaat(donor):
            raise ValueError("Missing stock handling reference")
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


def catalog_names(db):
    from tools.pack_audit import string_at
    result = []
    for block,offset in ((db.root,64),(2,32)):
        pos = db.blocks[block][1]+offset
        n,cap,ref = struct.unpack_from("<IIQ",db.data,pos)
        if not 0 < n == cap <= 4096:
            raise ValueError("Unexpected vehicle name array")
        base = db.resolve(ref,n*16)
        result.append([string_at(db,base+16*i) for i in range(n)])
    if result[0] != [s.lower() for s in result[1]] or result[0] != sorted(set(result[0])):
        raise ValueError("Catalog order mismatch")
    return result


def expanded_catalog(lib):
    from bisect import bisect_left
    from blender_tools_vi import profiles, stock_clone
    from tools.mount_trial import rebuild
    from tools.vehicle_reference import priority_list
    db = stock_clone.Registry(manifest(lib,"btvi_pic_info"))
    if db.root != 5 or [k for k,_,_ in db.blocks.values()] != [
            0xbd74776b,0x8d0b1c3c,0x44,0x10,0x3021e8c0,0x4a]:
        raise ValueError("Unsupported vehiclecontent schema")
    names,light_names = catalog_names(db)
    stock_clone.validate_name("btvipic",names)
    priorities = list(priority_list(db.data))
    if set(priorities) != {profiles.joaat(n) for n in names}:
        raise ValueError("Priority table does not match vehicle names")
    blocks = {i:bytearray(db.data[p:p+n]) for i,(_,p,n) in db.blocks.items()}
    if db.u(db.blocks[1][1]) != profiles.joaat("priority_1") or len(blocks[6])!=4*len(priorities):
        raise ValueError("Unexpected priority block")
    priorities.insert(priorities.index(profiles.joaat("picador"))+1,profiles.joaat("btvipic"))
    blocks[6] = bytearray(struct.pack(f"<{len(priorities)}I",*priorities))
    struct.pack_into("<II",blocks[1],8,len(priorities),len(priorities))

    # These five arrays are consecutive slices of one region. Rebase all of them.
    strings = bytearray()
    cursor = 0
    for owner,field in ((5,48),(5,64),(2,32),(5,112),(5,128)):
        n,cap,ref = struct.unpack_from("<IIQ",blocks[owner],field)
        if n!=cap or ref != (3 | cursor<<20):
            raise ValueError("Noncontiguous vehiclecontent string table")
        rows = blocks[3][cursor:cursor+n*16]
        cursor += n*16
        if (owner,field) in ((5,64),(2,32),(5,128)):
            text = "btvipic/lights" if field==128 else "btvipic"
            at = (n-1 if field==128 else bisect_left(names,text))*16
            rows[at:at] = text.encode("ascii").ljust(15,b"\0")+bytes([128+len(text)])
            n += 1
        struct.pack_into("<IIQ",blocks[owner],field,n,n,3 | len(strings)<<20)
        strings.extend(rows)
    if cursor != len(blocks[3]):
        raise ValueError("Unaccounted strings in vehiclecontent")
    blocks[3] = strings
    result = rebuild(db,blocks)
    if catalog_names(result) != [sorted(old+["btvipic"],key=str.lower) for old in (names,light_names)]:
        raise ValueError("Unexpected vehicle name changes")
    if list(priority_list(result.data))!=priorities or result.merged_files()!=[
            "common_vehicle","lights_and_vehicleinfo","btvipic/lights","btvi_pic_info"]:
        raise ValueError("Invalid vehiclecontent readback")
    return result.data


def candidate_files(lib):
    """Local catalog experiment. The engine does not consume this registry automatically."""
    from blender_tools_vi import metadata, vehicle, profiles
    data = bytearray(definition(lib,"picador","btvipic"))
    info = metadata.PSO(data,len(data))
    source = vehicle.load(lib,"picador/lights")
    lights = bytearray(source.data)
    reserved = item_names(vehicle.load(lib,"lights_and_vehicleinfo")) | item_names(info)
    (pos,fields), = info.rows(0xDA592D57)
    for kind,field in ((0xA0D901C0,0xA7EF3D20),(0x5377F75A,0xCD638AC6)):
        (row,columns), = source.rows(kind)
        offset = row+columns[0xE6E17F14]
        old = source.val(offset)
        new = profiles.joaat(f"btvipic/lights/{old:08x}")
        if not new or new in reserved or info.val(pos+fields[field])!=old:
            raise ValueError("Unexpected light reference")
        reserved.add(new)
        struct.pack_into("<I",lights,offset,new)
        struct.pack_into("<I",data,pos+fields[field],new)
    return {"vehiclecontent":expanded_catalog(lib),"btvi_pic_info":bytes(data),
            "btvipic/vehicleinfo":bytes(data),"btvipic/lights":bytes(lights)}
