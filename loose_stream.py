"""Export private, renamed body resources to a new loose staging folder.

The stored RSC8 layout is experimental. It is not a signed archive or proof
of a streaming registration. No runtime is installed or launched here.
"""
import argparse
from pathlib import Path
import struct
import sys


def wrap(raw, flags):
    if not flags or not 0 < flags < (1<<64):
        raise ValueError("Missing resource flags")
    system, graphics = flags & 0xffffffff, flags >> 32
    virtual = system & 0x7ffffff0
    if not virtual or system >> 31 or virtual + (graphics & ~15) != len(raw):
        raise ValueError("Unsupported page layout")
    version = 0x1f00 | ((system & 15)<<4) | (graphics & 15)
    return struct.pack("<4sIQ",b"RSC8",version,flags)+raw


def unpack(blob):
    if len(blob)<16:
        raise ValueError("Missing resource header")
    magic,version,flags = struct.unpack_from("<4sIQ",blob)
    raw = blob[16:]
    if magic!=b"RSC8" or wrap(raw,flags)[:16]!=blob[:16]:
        raise ValueError("Unexpected stored RSC8 header")
    return raw,flags


def export(tools,root,package,destination):
    sys.path.insert(0,str(tools.resolve(strict=True)))
    from blender_tools_vi import archive
    from stage_pickup import rename_fragment
    root=root.resolve(strict=True)
    lib=archive.library(root)
    destination=destination.resolve()
    if destination.exists() or destination.is_relative_to(root):
        raise ValueError("Use a new private staging directory outside the game")
    entries=archive.directory(root,package)
    names={archive.name64("btvipic"+suffix):suffix for suffix in ("","_mid","_hi")}
    if len(entries)!=3 or {row.key for row in entries}!=set(names):
        raise ValueError("Expected exactly the three btvipic entries")
    location="levels.rpf/"+archive.CARS+"pickup.rpf"
    stock=lib.entries(location)
    if any(row.key in names for row in stock):
        raise ValueError("Stock key collision")
    files={}
    for row in entries:
        name="btvipic"+names[row.key]
        donor="picador"+names[row.key]
        reference=lib.match(stock,donor,"zft")
        if row.kind!="zft" or reference.resource_flags!=row.resource_flags:
            raise ValueError("Incorrect resource type or page flags")
        raw=archive.payload(root,package,0,row)
        original,virtual=lib.read(location,donor,"zft")
        if rename_fragment(raw,virtual,name,donor)!=original:
            raise ValueError("Unexpected geometry differences")
        files[name+".zft"]=wrap(raw,row.resource_flags)
    destination.mkdir(parents=True)
    for filename,blob in files.items():
        path=destination/filename
        with path.open("xb") as f:
            f.write(blob)
        raw,flags=unpack(path.read_bytes())
        if raw!=blob[16:] or flags!=struct.unpack_from("<Q",blob,8)[0]:
            raise ValueError("Readback mismatch")
        print(filename,len(raw),hex(flags))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("tools","game","package","destination"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    export(args.tools,args.game,args.package,args.destination)
