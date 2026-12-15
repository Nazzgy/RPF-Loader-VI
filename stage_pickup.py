"""Private package experiment. A plugin-local registry never registers an engine model."""
import argparse
from pathlib import Path
import struct
import sys
from sample import pack, typed_pack
from archive_links import Directory, resolved_keys
from vehicle_catalog import candidate_files


def rename_fragment(data,virtual,old,new):
    """Only update the two observed same-width, referenced ZFT string slots."""
    if not 176 <= virtual <= len(data) or len(old)!=len(new) or not old or not new.isascii():
        raise ValueError("Unsupported fragment layout or name length")
    if not all(s.replace("_","").isalnum() and s.isascii() for s in (old,new)):
        raise ValueError("Invalid fragment name")
    region=data[:virtual]
    copy=bytearray(data)
    for ending,count in ((b"\0",2),(b".#ft\0",1)):
        value=old.encode()+ending
        pos=region.find(value)
        if pos<0 or region.count(value)!=1:
            raise ValueError("Missing or ambiguous ZFT string")
        pointer=struct.pack("<Q",0x50000000+pos)
        if region.count(pointer)!=count or (ending==b"\0" and region[168:176]!=pointer):
            raise ValueError("Unexpected ZFT name references")
        copy[pos:pos+len(old)]=new.encode()
    return bytes(copy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools", type=Path, help="Local Blender Tools VI checkout")
    parser.add_argument("game", type=Path)
    parser.add_argument("output", type=Path, help="New folder outside the game")
    args = parser.parse_args()
    root = args.game.resolve()
    out = args.output.resolve()
    if out.is_relative_to(root) or out.exists():
        parser.error("Choose a new private staging directory outside the game")
    sys.path.insert(0, str(args.tools.resolve()))
    from blender_tools_vi import archive, profiles, stock_clone
    lib = archive.library(root)
    donor, name = "picador", "btvipic"
    stock_clone.validate_name(name, lib.vehicles())
    location = "levels.rpf/" + archive.CARS + "pickup.rpf"
    registry = "vehicles_cars_pickup"
    db = stock_clone.Registry(lib.read(location, registry, "zmt")[0])
    image, report = db.with_vehicle(donor, name)
    bodies = {archive.name64(name+s): rename_fragment(*lib.read(location, donor+s, "zft"),donor+s,name+s)
              for s in stock_clone.SUFFIXES}
    if set(bodies).intersection(e.key for e in lib.entries(location)):
        raise ValueError("Body already present")
    records = {archive.name64(registry): image}
    for dep in stock_clone.dependencies(lib, donor, name):
        old = lib.read(profiles.ARCHIVE, dep["source"], "zmt")[0]
        source = struct.pack("<Q", archive.name64(donor))
        if old.count(source) != 1:
            raise ValueError("Expected one model reference")
        records[archive.name64(dep["planned"])] = old.replace(source, struct.pack("<Q", archive.name64(name)))
    catalog = {archive.name64(key):data for key,data in candidate_files(lib).items()}
    layout = {}
    hashes = {}
    directories = {source:Directory(lib,source) for source in (location,profiles.ARCHIVE)}
    def inherit(source, original, renamed, kind):
        record = lib.match(lib.entries(source), original, kind)
        layout[archive.name64(renamed)] = (archive.TYPES.index(kind), record.resource_flags or 0)
        if kind == "zmt":
            if directories[source].name_hash(record.key) != profiles.joaat(original):
                raise ValueError(f"Unexpected source name key for {original}")
            hashes[archive.name64(renamed)] = profiles.joaat(renamed)
    links = {}
    pool = resolved_keys(lib)
    for suffix in stock_clone.SUFFIXES:
        inherit(location, donor+suffix, name+suffix, "zft")
        refs = directories[location].texture_keys(archive.name64(donor+suffix))
        body = bodies[archive.name64(name+suffix)]
        if not refs or any(k not in pool or struct.pack("<Q",k) not in body for k in refs):
            raise ValueError(f"Unresolved texture links for {suffix or 'base'}")
        links[archive.name64(name+suffix+"/texture_refs")] = struct.pack(f"<{len(refs)}Q",*refs)
    inherit(location, registry, registry, "zmt")
    for dep in stock_clone.dependencies(lib, donor, name):
        inherit(profiles.ARCHIVE, dep["source"], dep["planned"], "zmt")
    inherit(profiles.ARCHIVE, donor+"/vehicleinfo", "btvi_pic_info", "zmt")
    inherit(profiles.ARCHIVE, donor+"/vehicleinfo", name+"/vehicleinfo", "zmt")
    inherit(profiles.ARCHIVE, donor+"/lights", name+"/lights", "zmt")
    inherit(profiles.ARCHIVE, "vehiclecontent", "vehiclecontent", "zmt")
    if len(layout) != len(bodies)+len(records)+len(catalog):
        raise ValueError("Duplicate key in staged packs")
    out.mkdir(parents=True)
    # Private plugin lookups, separate from the engine's section 4 format.
    with (out/"btvipic_links.rpf").open("xb") as f:
        f.write(pack(links))
    for filename, entries in (("btvipic.rpf", bodies), ("btvipic_data.rpf", records),
                              ("btvipic_catalog.rpf", catalog)):
        path = out / filename
        with path.open("xb") as f:
            f.write(typed_pack(entries, {k:layout[k] for k in entries},
                               None if entries is bodies else {k:hashes[k] for k in entries}))
        rows = archive.directory(root,path)
        for row in rows:
            if (archive.TYPES.index(row.kind),row.resource_flags or 0) != layout[row.key]:
                raise ValueError("Readback changed a resource descriptor")
        decoded = {e.key: archive.payload(root, path, 0, e) for e in rows}
        if decoded != entries:
            raise ValueError("Package readback failed")
        directory = Directory(lib,staged=path)
        for key in entries:
            if directory.name_hash(key) != hashes.get(key):
                raise ValueError("Secondary key readback failed")
    path = out/"btvipic_links.rpf"
    if {r.key:archive.payload(root,path,0,r) for r in archive.directory(root,path)} != links:
        raise ValueError("Texture reference readback failed")
    print("Texture keys by entry:", [len(value)//8 for value in links.values()])
    print(report)


if __name__ == "__main__":
    main()
