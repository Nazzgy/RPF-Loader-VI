"""Private package experiment. A plugin-local registry never registers an engine model."""
import argparse
from pathlib import Path
import struct
import sys
from sample import pack
from vehicle_catalog import definition, manifest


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
    bodies = {archive.name64(name+s): lib.read(location, donor+s, "zft")[0]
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
    catalog = {archive.name64("btvi_pic_info"): definition(lib,donor,name),
               archive.name64("vehiclecontent"): manifest(lib,"btvi_pic_info")}
    out.mkdir(parents=True)
    for filename, entries in (("btvipic.rpf", bodies), ("btvipic_data.rpf", records),
                              ("btvipic_catalog.rpf", catalog)):
        path = out / filename
        with path.open("xb") as f:
            f.write(pack(entries))
        decoded = {e.key: archive.payload(root, path, 0, e) for e in archive.directory(root, path)}
        if decoded != entries:
            raise ValueError("Package readback failed")
    print(report)


if __name__ == "__main__":
    main()
