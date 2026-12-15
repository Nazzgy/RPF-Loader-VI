"""Run with the game closed. Reversible lookup probe using unchanged VFX metadata."""
import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools",type=Path)
    parser.add_argument("game",type=Path)
    parser.add_argument("action", choices=["stage","clean"])
    parser.add_argument("--catalog", action="store_true")
    parser.add_argument("--phases", action="store_true")
    parser.add_argument("--lookups", action="store_true")
    parser.add_argument("--stock-control", action="store_true")
    args = parser.parse_args()
    root = args.game.resolve(strict=True)
    sys.path.insert(0,str(args.tools.resolve(strict=True)))
    from blender_tools_vi import archive
    lib = archive.library(root)
    loc = "pack/story000/story000.rpf"
    base = root/"pack/story000/data"
    if base.resolve(strict=True) != base:
        raise ValueError("Unexpected data path")
    src = "changesets/ccs_story000_vfx.meta"
    dst = "btvi_probe.meta"
    content = lib.read(loc,"content.xml","")[0]
    change = lib.read(loc,src,"")[0]
    if content.count(src.encode()) != 1:
        raise ValueError("Missing or ambiguous source")
    updated = content.replace(src.encode(),dst.encode())
    if not any(n.text == "$(root)/"+dst for n in ET.fromstring(updated).iter("loadPath")):
        raise ValueError("Missing test include")
    files = []
    if args.lookups:
        if args.catalog or args.stock_control or args.phases:
            parser.error("Use --lookups alone")
        from phase_trial import lookup_change
        change = lookup_change(change)
    if args.catalog:
        from vehicle_catalog import manifest, definition
        # Plain plugin test packs are not engine RPFs. Never list them as RPF_FILE.
        files = [(base/"btvi_catalog.zmt",manifest(lib,"btvi_pic_info")),
                 (base/"btvi_pic_info.zmt",definition(lib,"picador","btvipic"))]
        tree = ET.fromstring(change)
        for path,kind in [("btvi_catalog","VEHICLE_METADATA_FILE")]:
            item = ET.SubElement(tree.find("fileList"),"Item")
            ET.SubElement(item,"filename").text = "$(target)/"+path
            ET.SubElement(item,"fileType").text = kind
            ET.SubElement(item,"flags").text = "Persistent"
            ET.SubElement(item,"contents").text = "CONTENTS_DEFAULT"
        change = ET.tostring(tree, encoding="utf-8",xml_declaration=True)
    if args.stock_control:
        original = "data/effects/ptfx/drawables"
        token = (original+".rpf").encode()
        if change.count(token) != 1:
            raise ValueError("Missing or repeated control archive")
        entry = lib.match(lib.entries(loc),original,"rpf")
        if entry.size > 1048576 or entry.chunks or entry.cipher:
            raise ValueError("Unexpected control archive layout")
        with (root/loc).open("rb") as stream:
            stream.seek(entry.offset)
            control = stream.read(entry.size)
        if len(control)!=entry.size or control[:4]!=b"9FPR":
            raise ValueError("Invalid archive")
        files.append((base/"btvi_control.rpf",control))
        change = change.replace(token, b"btvi_control.rpf")
    files.extend([(base/dst,change),(base/"content.xml",updated)])
    if args.phases:
        if args.catalog or args.stock_control:
            parser.error("Use --phases alone")
        from phase_trial import phase_files
        from vehicle_catalog import definition, manifest
        files = [(base/"btvi_pic_info.zmt",definition(lib,"picador","btvipic"))]
        files.extend(phase_files(lib, loc, base, ET.fromstring(updated), change,
                                 manifest(lib, "btvi_pic_info")))
    if args.action == "clean":
        for path,data in reversed(files):
            if path.exists():
                if path.resolve()!=path or path.read_bytes()!=data:
                    raise ValueError("Refusing to delete changed file")
                path.unlink()
        return
    if any(path.exists() for path,_ in files):
        raise FileExistsError("Probe paths occupied")
    created = []
    try:
        for path,data in files:
            with path.open("xb") as f:
                created.append(path)
                f.write(data)
    except BaseException:
        for path in reversed(created):
            path.unlink()
        raise


if __name__ == "__main__":
    main()
