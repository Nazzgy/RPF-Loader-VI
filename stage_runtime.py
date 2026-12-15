"""Prepare the optional VISE runtime and our current ASI in a fresh directory."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
from loose_stream import unpack

BASE = Path(__file__).resolve().parent
VERSION = "v0.6.0"
PIN = "e3be05ee3bf494edc08623b4a35f9392225013b2"


def stage(dest, bodies, build=BASE/"build", metadata=None):
    src = build/"vise-src"
    out = build/"vise-out"
    dest = dest.resolve()
    if dest.exists():
        raise FileExistsError("Choose a new private staging directory")
    revision=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
    if revision!=PIN or subprocess.check_output(["git","-C",str(src),"status","--porcelain"]):
        raise ValueError("Build from the pinned, unmodified VISE checkout")
    assets = {
        "xinput1_4.dll": out/"adapters/xinput1_4/Release/xinput1_4.dll",
        "vise_core.dll": out/"core/Release/vise_core.dll",
        "ViceHook.dll": out/"compat/Release/ViceHook.dll",
        "plugins/vise-vfs.asi": out/"plugins/vise-vfs/Release/vise-vfs.asi",
        "plugins/RpfLoaderVI.asi": build/"RpfLoaderVI.asi",
        "profiles/1.0.2.1.json": src/"profiles/1.0.2.1.json",
        "profiles/natives.1.0.2.1.json": src/"profiles/natives.1.0.2.1.json",
        "licenses/VISE-LICENSE.txt": src/"LICENSE",
        "licenses/ImGui-LICENSE.txt": out/"_deps/vise_imgui-src/LICENSE.txt",
    }
    for suffix in ("","_mid","_hi"):
        leaf="btvipic"+suffix+".zft"
        blob=(bodies/leaf).read_bytes()
        raw,flags=unpack(blob)
        name=("btvipic"+suffix).encode()
        if raw[:flags&0x7ffffff0].count(name+b".#ft\0")!=1:
            raise ValueError("Wrong fragment identity")
        # VISE v0.6.0 treats an exact addon directory as early registration.
        assets["mods/stream/btvipic/addon/"+leaf]=bodies/leaf
    if metadata is not None:
        from model_overlay import STREAM_DEPS
        import struct
        for suffix in STREAM_DEPS:
            leaf="btvipic_"+suffix+".zmt"
            raw,flags=unpack((metadata/leaf).read_bytes())
            if flags&0x7ffffff0!=len(raw) or raw.count(struct.pack("<Q",0x057143E075F87F7A))!=1:
                raise ValueError("Unexpected companion key or size")
            assets["mods/stream/btvipic/addon/"+leaf]=metadata/leaf
    for source in assets.values():
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Missing or linked input: {source}")
    dest.mkdir(parents=True)
    for name,source in assets.items():
        path=dest/name
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,path)
    (dest/"vise.ini").write_text("[vise]\ntick_hz = 60\ngame_tick = frame\nlog_level = info\n",encoding="ascii")
    (dest/"vise-vfs.ini").write_text("[vfs]\nenabled = true\nmods_dir = mods\nenable_stream_overrides = true\nstream_dir = mods/stream\nlog_first_hits = true\nallow_rpf_overrides = false\n",encoding="ascii")
    digests={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
             for p in dest.rglob("*") if p.is_file()}
    (dest/"btvi-runtime.json").write_text(json.dumps(dict(vise=VERSION,revision=PIN,sha256=digests),indent=2),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bodies",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--metadata",type=Path,help="Use the matching overlay's addon directory")
    args=parser.parse_args()
    stage(args.destination,args.bodies,metadata=args.metadata)
