"""Cross-check documentation against fixtures and optional local archive controls."""
import os
from pathlib import Path
import sys
import unittest

from compare_headers import describe, inventory
from sample import MARKER, pack, typed_pack

DOC = (Path(__file__).parent / "docs/RPF9.md").read_text(encoding="utf-8")
FIELDS = ("bytes", "toc_end", "index_end", "sections", "columns", "trailing", "rows")


class FormatTests(unittest.TestCase):
    def check_row(self, label, header, size, valid=True):
        info = describe(header, size)
        self.assertEqual(info["bounds_ok"], valid)
        line = " | ".join([label] + [str(info[key]) for key in FIELDS])
        self.assertIn("| " + line + " |", DOC)

    def test_marker_rows(self):
        marker = pack({MARKER: b"RPF Loader VI\n"})
        self.check_row("Corrected marker", marker[:64], len(marker))
        marker[4:8] = bytes(4)
        self.check_row("Legacy marker", marker[:64], len(marker), False)
        with self.assertRaises(ValueError):
            describe(marker[:63], len(marker))

    @unittest.skipUnless(os.getenv("BTVI_TEST_GAME") and os.getenv("BTVI_TOOLS"), "Set local game and tools roots")
    def test_measured_controls(self):
        sys.path.insert(0, os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive, profiles
        lib = archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        pickup = "levels.rpf/" + archive.CARS + "pickup.rpf"
        for label, loc in [
            ("Stock drawable", "pack/story000/story000.rpf/data/effects/ptfx/drawables.rpf"),
            ("Stock pickup", pickup), ("Stock vehicle metadata", profiles.ARCHIVE)
        ]:
            path, start, size = lib.locate(loc)
            with path.open("rb") as stream:
                stream.seek(start)
                self.check_row(label, stream.read(64), size)
        stats = inventory(lib)
        self.assertEqual(stats["physical"], 22)
        for key in ("total", "bounds_ok", "sections", "trailing", "selector_9"):
            self.assertEqual(stats[key], 4373, key)
        entries, layout = {}, {}
        for suffix in ("", "_hi", "_mid"):
            entry = lib.match(lib.entries(pickup), "picador"+suffix, "zft")
            key = archive.name64("btvipic"+suffix)
            entries[key] = bytes(entry.size)
            layout[key] = (archive.TYPES.index(entry.kind), entry.resource_flags)
        sample = typed_pack(entries, layout)
        self.check_row("Typed pickup bodies", sample[:64], len(sample))
        for row in archive.records(sample, 64, len(sample)):
            self.assertEqual((archive.TYPES.index(row.kind),row.resource_flags), layout[row.key])
            self.assertEqual(row.size, len(entries[row.key]))
