"""Private RSC8 export controls. Runtime acceptance requires a separate game check."""
import unittest
import struct
import os
from pathlib import Path
import tempfile
import sys
from loose_stream import wrap, unpack, export


class LooseStreamTest(unittest.TestCase):
    def test_roundtrip(self):
        raw=bytes(range(48))
        flags=(0x12<<32)|0x26
        blob=wrap(raw,flags)
        self.assertEqual(struct.unpack_from("<4sIII",blob),(b"RSC8",0x1f62,0x26,0x12))
        self.assertEqual(unpack(blob),(raw,flags))
        for bad in (blob[:15],blob[:-1],blob+b"x",b"9FPR"+blob[4:],blob[:4]+bytes(4)+blob[8:]):
            with self.assertRaises(ValueError):
                unpack(bad)

    def test_bad_sizes(self):
        for size in (0,16,47,49):
            with self.assertRaises(ValueError):
                wrap(bytes(size),(0x12<<32)|0x26)

    @unittest.skipUnless(all(os.getenv(k) for k in ("BTVI_TOOLS","BTVI_TEST_GAME","BTVI_BODY_PACK")),
                         "Local donor archive and staged plugin pack required")
    def test_all_staged_lods(self):
        tools,game,package=(Path(os.environ[k]) for k in ("BTVI_TOOLS","BTVI_TEST_GAME","BTVI_BODY_PACK"))
        sys.path.insert(0,str(tools))
        from blender_tools_vi import archive
        from stage_pickup import rename_fragment
        lib=archive.library(game)
        loc="levels.rpf/"+archive.CARS+"pickup.rpf"
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"candidate"
            export(tools,game,package,dest)
            self.assertEqual(len(list(dest.iterdir())),3)
            for suffix in ("","_mid","_hi"):
                name="btvipic"+suffix
                donor="picador"+suffix
                raw,flags=unpack((dest/(name+".zft")).read_bytes())
                original,virtual=lib.read(loc,donor,"zft")
                self.assertEqual(flags,lib.match(lib.entries(loc),donor,"zft").resource_flags)
                self.assertEqual(rename_fragment(raw,virtual,name,donor),original)
            with self.assertRaises(ValueError):
                export(tools,game,package,dest)
            with self.assertRaises(ValueError):
                export(tools,game,package,game/"btvi-test")
