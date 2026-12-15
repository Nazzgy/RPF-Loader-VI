"""Private integration checks. No assets in the test fixtures."""
import os
from pathlib import Path
import struct
import sys
import unittest
import tempfile
from unittest.mock import patch
import xml.etree.ElementTree as ET
import loose_probe

from vehicle_catalog import definition, item_names, manifest


class PhaseTraceTest(unittest.TestCase):
    def test_lookup_variants_leave_original_entries_first(self):
        from phase_trial import lookup_change
        data = b"<Root><fileList><Item><fileType>PTFXASSETINFO_FILE</fileType></Item></fileList></Root>"
        entries = ET.fromstring(lookup_change(data)).findall("fileList/Item")
        self.assertEqual(entries[0].findtext("fileType"),"PTFXASSETINFO_FILE")
        names = {node.findtext("filename") for node in entries[1:]}
        self.assertEqual(len(names),6)
        self.assertTrue(all(name.startswith("$(target)/data/vehicles/btvi_") for name in names))
        self.assertNotIn("RPF_FILE",[node.findtext("fileType") for node in entries])

    def test_require_story_controls_and_distinct_requests(self):
        from phase_trial import observations
        prefix = "title path: passed to the host path=G:/pack/story000/data/"
        with self.assertRaises(ValueError):
            observations(["plugin loaded"])
        lines = [prefix + path + " host=local" for path in
                 ("setup2.xml", "content.xml", "btvi_early.meta", "btvi_level.rpf",
                  "btvi_level.rpf", "btvi_default_catalog.zmt")]
        result = observations(lines + ["opened btvi_early.rpf"])
        self.assertEqual(result["early"], dict(include=1,stock=0,catalog=0))
        self.assertEqual(result["level"]["stock"],2)
        self.assertEqual(result["default"]["catalog"],1)


@unittest.skipUnless(os.getenv("BTVI_TEST_GAME") and os.getenv("BTVI_TOOLS"), "Set local game and tools roots")
class CatalogTest(unittest.TestCase):
    def test_complete_candidate(self):
        sys.path.insert(0, os.environ["BTVI_TOOLS"])
        from blender_tools_vi import profiles, stock_clone, archive, metadata
        from vehicle_catalog import candidate_files, catalog_names, item_names
        from tools.vehicle_reference import priority_list
        lib = archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original = lib.read(profiles.ARCHIVE,"vehiclecontent","zmt")[0]
        files = candidate_files(lib)
        candidate = files["vehiclecontent"]
        keys = {e.key for e in lib.entries(profiles.ARCHIVE) if e.kind=="zmt" and e.virtual}
        keys.update(archive.name64(name) for name in files if name!="vehiclecontent")
        self.assertEqual(archive.metadata_names(candidate,keys),set(lib.vehicles())|{"btvipic"})
        from tools.vehicle_reference import recipe_links
        from blender_tools_vi import vehicle
        common = vehicle.load(lib,"common_vehicle")
        shared = {common.val(pos+8) for pos,_ in common.rows(0x0CAEF606)}
        donor = recipe_links(lib,"picador",shared)
        with patch.object(lib,"read",return_value=(files["btvipic/vehicleinfo"],len(files["btvipic/vehicleinfo"]))):
            copy = recipe_links(lib,"btvipic",shared)
        self.assertEqual(len(copy),21)
        for a,b in zip(donor,copy):
            self.assertNotEqual(a.pop("id"),b.pop("id"))
            self.assertEqual(a,b)
        before = catalog_names(stock_clone.Registry(original))
        after = catalog_names(stock_clone.Registry(candidate))
        for old,new in zip(before,after):
            self.assertEqual(len(new),328)
            self.assertEqual([x for x in new if x!="btvipic"],old)
            self.assertEqual(new,sorted(new,key=str.lower))
        key=profiles.joaat("btvipic")
        self.assertEqual(priority_list(candidate).count(key),1)
        self.assertEqual(tuple(k for k in priority_list(candidate) if k!=key),priority_list(original))
        self.assertEqual(stock_clone.Registry(candidate).merged_files()[-2:],["btvipic/lights","btvi_pic_info"])
        self.assertEqual(files["btvipic/vehicleinfo"],files["btvi_pic_info"])
        info=metadata.PSO(files["btvi_pic_info"],len(files["btvi_pic_info"]))
        lights=metadata.PSO(files["btvipic/lights"],len(files["btvipic/lights"]))
        pos,fields=next(info.rows(0xDA592D57))
        self.assertEqual({info.val(pos+fields[k]) for k in (0xA7EF3D20,0xCD638AC6)},item_names(lights))
        self.assertEqual(lib.read(profiles.ARCHIVE,"vehiclecontent","zmt")[0],original)

    def test_phase_trial(self):
        sys.path.insert(0, os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive
        from phase_trial import PHASES
        lib = archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        with tempfile.TemporaryDirectory() as tmp, patch.object(archive,"library",return_value=lib):
            folder=Path(tmp)/"pack/story000/data"
            folder.mkdir(parents=True)
            args=["probe",sys.path[0],tmp,"stage","--phases"]
            with patch.object(sys,"argv",args):
                loose_probe.main()
                tree=ET.parse(folder/"setup2.xml")
                for label,phase in PHASES.items():
                    name="btvi_"+label
                    group,=[g for g in tree.findall("contentChangeSetGroups/Item")
                            if g.findtext("NameHash")==phase]
                    self.assertIn(name,[i.text for i in group.findall("ContentChangeSets/Item")])
                    self.assertEqual(ET.parse(folder/(name+".meta")).findtext("id"),name)
                    self.assertTrue((folder/(name+".rpf")).read_bytes().startswith(b"9FPR"))
                args[3]="clean"
                loose_probe.main()
                self.assertFalse(list(folder.iterdir()))

    def test_loose_probe_never_mounts_plugin_packs(self):
        sys.path.insert(0, os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive
        lib = archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        with tempfile.TemporaryDirectory() as tmp, patch.object(archive, "library", return_value=lib):
            folder = Path(tmp)/"pack/story000/data"
            folder.mkdir(parents=True)
            args = ["probe", sys.path[0], tmp, "stage", "--catalog"]
            with patch.object(sys, "argv", args):
                loose_probe.main()
                with self.assertRaises(FileExistsError):
                    loose_probe.main()
            tree = ET.parse(folder/"btvi_probe.meta")
            added = [i for i in tree.findall("fileList/Item") if "btvi" in i.findtext("filename")]
            self.assertEqual([i.findtext("fileType") for i in added], ["VEHICLE_METADATA_FILE"])
            self.assertFalse(list(folder.glob("*.rpf")))
            args[3] = "clean"
            with patch.object(sys, "argv", args):
                loose_probe.main()
            self.assertFalse(list(folder.iterdir()))

    def test_additional_definition(self):
        sys.path.insert(0, os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive, metadata, profiles, stock_clone, vehicle
        lib = archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original, virtual = lib.read(profiles.ARCHIVE, "picador/vehicleinfo", "zmt")
        source = metadata.PSO(original, virtual)
        candidate = definition(lib, "picador", "btvipic")
        clone = metadata.PSO(candidate, virtual)
        self.assertEqual(len(candidate), len(original))
        self.assertFalse(item_names(source) & item_names(clone))
        self.assertFalse(item_names(vehicle.load(lib, "lights_and_vehicleinfo")) & item_names(clone))
        self.assertEqual(len(item_names(clone)), 413)
        self.assertEqual(len(list(clone.rows(0x51019114))), 21)
        for _, length, start in clone.regions:
            stale = {clone.val(pos) for pos in range(start,start+length-3,4)} & item_names(source)
            self.assertFalse(stale)
        self.assertNotIn(struct.pack("<Q", archive.name64("picador")), candidate)
        self.assertEqual(candidate.count(struct.pack("<I",profiles.joaat("picador"))),37)
        self.assertEqual(len(list(vehicle.recipe_rows(clone,"btvipic"))),21)
        self.assertFalse(list(vehicle.recipe_rows(clone,"picador")))
        from model_overlay import handling_names,validate_handling
        validate_handling(clone,handling_names(lib))
        row, = clone.rows(0xE59AA857)
        paths = {profiles.joaat("btvipic/"+n) for n in ("handlinginfo", "vehicleinfostr", "hullinfo")}
        self.assertEqual(set(clone.values(row[0]+row[1][0x42A27F04])), paths)
        result = stock_clone.Registry(manifest(lib, "btvi_pic_info"))
        self.assertEqual(result.merged_files(), ["common_vehicle", "lights_and_vehicleinfo", "btvi_pic_info"])
        self.assertEqual(lib.read(profiles.ARCHIVE, "picador/vehicleinfo", "zmt")[0], original)
        with self.assertRaises(ValueError):
            manifest(lib, "exceeds_inline_limit")
        with self.assertRaises(ValueError):
            definition(lib, "picador", "unknown")
