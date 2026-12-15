"""Private integration test for an optional VISE source build."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from stage_runtime import stage, PIN


class RuntimeTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("BTVI_STREAM_DIR") and os.getenv("BTVI_METADATA_DIR"),"Set the two private resource folders")
    def test_six_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"trial"
            stage(dest,Path(os.environ["BTVI_STREAM_DIR"]),metadata=Path(os.environ["BTVI_METADATA_DIR"]))
            addon=dest/"mods/stream/btvipic/addon"
            self.assertEqual(len(list(addon.glob("*.zft"))),3)
            self.assertEqual({p.name for p in addon.glob("*.zmt")},
                             {"btvipic_handlinginfo.zmt","btvipic_vehicleinfostr.zmt","btvipic_hullinfo.zmt"})
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            marker=root/"unchanged"
            marker.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                stage(root,root)
            self.assertEqual(list(root.iterdir()),[marker])
            self.assertEqual(marker.read_bytes(),b"keep")

    @unittest.skipUnless(os.getenv("BTVI_STREAM_DIR"),"Set the private loose body folder")
    def test_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"trial"
            stage(dest,Path(os.environ["BTVI_STREAM_DIR"]))
            info=json.loads((dest/"btvi-runtime.json").read_text(encoding="utf-8"))
            self.assertEqual(info["revision"],PIN)
            for leaf,digest in info["sha256"].items():
                self.assertEqual(hashlib.sha256((dest/leaf).read_bytes()).hexdigest(),digest)
            self.assertEqual({p.name for p in (dest/"mods/stream/btvipic/addon").iterdir()},
                             {"btvipic.zft","btvipic_mid.zft","btvipic_hi.zft"})
            self.assertEqual({p.name for p in (dest/"plugins").iterdir()},
                             {"vise-vfs.asi","RpfLoaderVI.asi"})
            self.assertFalse(list(dest.rglob("*.rpf")))
            self.assertTrue((dest/"licenses/VISE-LICENSE.txt").is_file())
            self.assertTrue((dest/"licenses/ImGui-LICENSE.txt").is_file())
