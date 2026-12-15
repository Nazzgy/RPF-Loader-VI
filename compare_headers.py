"""Compare RPF header structure without handing plugin packages to the game."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import sys


def describe(raw, size):
    if len(raw) != 64 or raw[:4] != b"9FPR":
        raise ValueError("Missing RPF header")
    toc, index = struct.unpack_from("<II", raw, 4)
    sections, block, columns, trailing, rows = struct.unpack_from("<HIHHI", raw, 26)
    width = raw[44]
    desc = (64 + ((sections+1)//2)*16 + block + 15) & ~15
    lower = (desc + 24*columns + rows*(columns-trailing)*width + 7) & ~7
    return dict(bytes=size, toc_end=toc, index_end=index, sections=sections,
                descriptor_start=desc, columns=columns, trailing=trailing, rows=rows,
                selector=raw[46], bounds_ok=bool(0 < columns <= 128 and trailing < columns
                and width in (1,2,4) and lower <= index <= toc <= size))


def inventory(lib):
    stats = Counter()
    physical = 0
    for path in lib.root.rglob("*.rpf"):
        physical += 1
        pending = [(0,path.stat().st_size)]
        with path.open("rb") as stream:
            while pending:
                base, size = pending.pop()
                stream.seek(base)
                h = describe(stream.read(64),size)
                stats["total"] += 1
                stats["bounds_ok"] += h["bounds_ok"]
                stats["sections"] += h["sections"] > 0
                stats["trailing"] += h["trailing"] > 0
                stats["selector_9"] += h["selector"] == 9
                # Inspect one level of nested headers without decoding their contents.
                if base == 0:
                    for e in lib.index(path,base,size):
                        if e.kind == "rpf":
                            if e.chunks or e.cipher or e.offset <= 0 or e.offset+e.size > size:
                                raise ValueError("Unsupported nested layout")
                            pending.append((e.offset,e.size))
    return dict(physical=physical, **stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools",type=Path)
    parser.add_argument("game",type=Path)
    parser.add_argument("packages",type=Path,nargs="+")
    args = parser.parse_args()
    sys.path.insert(0,str(args.tools.resolve(strict=True)))
    from blender_tools_vi import archive
    lib = archive.library(args.game)
    report = {"inventory":inventory(lib)}
    for loc in ("pack/story000/story000.rpf/data/effects/ptfx/drawables.rpf",
                "levels.rpf/levels/americas/vehicles/vehicles_cars_pickup.rpf",
                "packs.rpf/packs/base/data/vehicles/vehicle_metadata.rpf"):
        path,start,size = lib.locate(loc)
        with path.open("rb") as stream:
            stream.seek(start)
            report[loc] = describe(stream.read(64),size)
    for path in args.packages:
        with path.open("rb") as stream:
            report[str(path)] = describe(stream.read(64),path.stat().st_size)
    print(json.dumps(report,indent=2))
