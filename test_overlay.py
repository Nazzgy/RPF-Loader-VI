"""Private data only. The game archive must remain byte-identical."""
import os
import struct
from pathlib import Path
import sys
import unittest
import tempfile


@unittest.skipUnless(os.getenv("BTVI_TEST_GAME") and os.getenv("BTVI_TOOLS"), "Set game and tools")
class OverlayTest(unittest.TestCase):
    def test_loose_metadata(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive, vehicle,metadata,profiles
        from model_overlay import expand,stream_files,MODEL
        from loose_stream import unpack
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original=vehicle.load(lib,"lights_and_vehicleinfo")
        raw=expand(original,recipes=True,own_chassis=True,loose=True,name_only=True)
        db=metadata.PSO(raw,len(raw))
        files=stream_files(lib)
        self.assertEqual(len(files),3)
        pos,fields=list(db.rows(MODEL))[-1]
        self.assertEqual(db.values(pos+fields[0x42a27f04]),[profiles.joaat(s) for s in files])
        for value in files.values():
            data,flags=unpack(value)
            self.assertEqual(data.count(struct.pack("<Q",archive.name64("btvipic"))),1)
            self.assertEqual(data.count(struct.pack("<Q",archive.name64("picador"))),0)
            self.assertEqual(flags&0x7ffffff0,len(data))
    def test_independent_chassis(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive, vehicle,metadata
        from model_overlay import expand,assembly_links,validate_handling,handling_names
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original=vehicle.load(lib,"lights_and_vehicleinfo")
        raw=expand(original,recipes=True,own_chassis=True)
        self.assertEqual(len(raw),len(original.data))
        current=metadata.PSO(raw,len(raw))
        validate_handling(current,handling_names(lib))
        stock=assembly_links(original,"picador")
        self.assertEqual(stock,assembly_links(current,"picador"))
        clone=assembly_links(current,"btvipic",body="btvipic")
        self.assertEqual(clone["chassis_links"],21)
        self.assertEqual(assembly_links(current,"btvipic")["chassis_links"],0)
        for a,b in zip(stock["parts"],clone["parts"],strict=True):
            self.assertNotEqual(a[0],b[0])
            self.assertEqual(a[1:],b[1:])
        for (p,_),(q,_) in zip(original.rows(0xfc1c7000),current.rows(0xfc1c7000)):
            self.assertEqual(original.values(p+160),current.values(q+160))
        with self.assertRaises(ValueError):
            expand(original,own_chassis=True)

    def test_fragment_name_roundtrip(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive
        from stage_pickup import rename_fragment
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        loc="levels.rpf/"+archive.CARS+"pickup.rpf"
        for suffix in ("","_mid","_hi"):
            old,new="picador"+suffix,"btvipic"+suffix
            data,n=lib.read(loc,old,"zft")
            copy=rename_fragment(data,n,old,new)
            self.assertEqual(copy[n:],data[n:])
            self.assertEqual(len(copy),len(data))
            self.assertEqual(copy[:n].count(new.encode()+b".#ft\0"),1)
            self.assertEqual(rename_fragment(copy,n,new,old),data)
            with self.assertRaises(ValueError):
                rename_fragment(data,n,old,"too_long_for_a_slot")
            with self.assertRaises(ValueError):
                rename_fragment(data,128,old,new)

    def test_handler_references(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive,vehicle,metadata,profiles
        from model_overlay import expand,models,handling_names,validate_handling
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original=vehicle.load(lib,"lights_and_vehicleinfo")
        known=handling_names(lib)
        validate_handling(original,known)
        self.assertIn(profiles.joaat("picador"),known)
        for name in ("picador_hi","btvipic"):
            self.assertNotIn(profiles.joaat(name),known)
        for control in (False,True):
            image=expand(original,recipes=True,control=control)
            clone=metadata.PSO(image,len(image))
            validate_handling(clone,known)
            self.assertEqual(models(clone)["btvipic"],profiles.joaat("picador"))
            if control:
                self.assertEqual(models(clone)["picador_hi"],profiles.joaat("picador"))
        with self.assertRaises(ValueError):
            validate_handling(original,known-{profiles.joaat("picador")})

    def test_fragment_recipe_graph(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive,vehicle,metadata
        from model_overlay import expand,assembly_links
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original=vehicle.load(lib,"lights_and_vehicleinfo")
        for recipes in (False,True):
            image=expand(original,recipes=recipes,control=True)
            overlay=metadata.PSO(image,len(image))
            donor=assembly_links(overlay,"picador")
            candidate=assembly_links(overlay,"picador_hi")
            self.assertEqual(donor,assembly_links(original,"picador"))
            self.assertEqual(donor["chassis_links"],21)
            self.assertEqual(candidate["configs"],21 if recipes else 0)
            if recipes:
                self.assertEqual(candidate,donor)

    def test_independent_lods(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive,stock_clone
        from model_overlay import class_image
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        loc="levels.rpf/"+archive.CARS+"pickup.rpf"
        original=stock_clone.Registry(lib.read(loc,"vehicles_cars_pickup","zmt")[0])
        payload=class_image(original,independent=True)
        candidate=stock_clone.Registry(payload)
        self.assertEqual(len(payload),len(original.data))
        order,count=original.body("picador")
        for stem in ("picador","btvipic"):
            self.assertEqual(candidate.body(stem),(order,count+2))
        with self.assertRaises(ValueError):
            class_image(original,control=True,independent=True)

    def test_fragment_control(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive,vehicle,profiles,metadata,stock_clone
        from model_overlay import expand,models,catalog_image,class_image
        from vehicle_catalog import catalog_names
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original=vehicle.load(lib,"lights_and_vehicleinfo")
        blob=expand(original,control=True)
        names=models(metadata.PSO(blob,len(blob)))
        self.assertEqual(set(names)-set(models(original)),{"btvipic","picador_hi"})
        swapped = expand(original,control=True,control_first=True)
        other = models(metadata.PSO(swapped,len(swapped)))
        self.assertEqual(names,other)
        self.assertEqual(list(names)[-2:],["btvipic","picador_hi"])
        self.assertEqual(list(other)[-2:],["picador_hi","btvipic"])
        db=stock_clone.Registry(lib.read(profiles.ARCHIVE,"vehiclecontent","zmt")[0])
        catalog=stock_clone.Registry(catalog_image(db,control=True))
        self.assertEqual(set(catalog_names(catalog)[0]),set(names))
        loc="levels.rpf/"+archive.CARS+"pickup.rpf"
        cl=stock_clone.Registry(lib.read(loc,"vehicles_cars_pickup","zmt")[0])
        new=stock_clone.Registry(class_image(cl,control=True))
        self.assertEqual(new.body("picador")[1],cl.body("picador")[1]+4)
        # A readable fragment is not a self-contained LOD set for a new model.
        with self.assertRaisesRegex(ValueError,"Unknown body references"):
            new.body("picador_hi")
        for stem,index in (("picador",2),("picador_hi",0)):
            key=archive.name64(stem)
            row=new.find(stock_clone.ARCHETYPE,key)
            lod=new.resolve(new.u(row+24,"Q"),24)
            keys=new.resolve(new.u(lod+16,"Q"),24)
            self.assertEqual([i for i in range(3) if new.u(keys+8*i,"Q")==key],[index])
        for kind in (stock_clone.VEHICLE,stock_clone.ARCHETYPE):
            for name in ("picador_hi","btvipic"):
                new.find(kind,archive.name64(name))
            with self.assertRaises(ValueError):
                new.find(kind,archive.name64("picador_mid"))
    def test_decoded_parts_use_stored_offsets(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive,profiles
        from model_overlay import write_parts
        lib=archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        for loc,stem in ((profiles.ARCHIVE,"lights_and_vehicleinfo"),
                         ("levels.rpf/"+archive.CARS+"pickup.rpf","vehicles_cars_pickup")):
            path,base,_=lib.locate(loc)
            entry=lib.match(lib.entries(loc),stem,"zmt")
            data,_=lib.read(loc,stem,"zmt")
            with tempfile.TemporaryDirectory() as tmp:
                out=Path(tmp)
                write_parts(lib,out,loc,stem,data)
                chunks=sorted(out.glob("*.bin"),key=lambda p:int(p.stem.split("@")[1],16))
                self.assertEqual(len(chunks),len(entry.chunks))
                self.assertEqual(chunks[0].name,f"{path.name}@{base+entry.offset+(16 if entry.virtual else 0):x}.bin")
                self.assertEqual([p.stat().st_size for p in chunks],[n for _,n,_ in entry.chunks])
                self.assertEqual(b"".join(p.read_bytes() for p in chunks),data)

    def test_fixed_size_catalog_and_class(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive,profiles,stock_clone
        from model_overlay import catalog_image, class_image
        from vehicle_catalog import catalog_names
        from tools.vehicle_reference import priority_list
        lib = archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        for loc,stem,make in [(profiles.ARCHIVE,"vehiclecontent",catalog_image),
                            ("levels.rpf/"+archive.CARS+"pickup.rpf","vehicles_cars_pickup",class_image)]:
            data = lib.read(loc,stem,"zmt")[0]
            old = stock_clone.Registry(data)
            image = make(old)
            self.assertEqual(len(data),len(image))
            new = stock_clone.Registry(image)
            if stem=="vehiclecontent":
                for a,b in zip(catalog_names(old),catalog_names(new)):
                    self.assertEqual([x for x in b if x!="btvipic"],a)
                self.assertEqual(new.merged_files(),old.merged_files())
                self.assertEqual(priority_list(image).count(profiles.joaat("btvipic")),1)
            else:
                self.assertEqual(new.body("picador")[1],old.body("picador")[1]+2)
                for kind in (stock_clone.VEHICLE,stock_clone.ARCHETYPE):
                    source=new.find(kind,archive.name64("picador"))
                    target=new.find(kind,archive.name64("btvipic"))
                    self.assertNotEqual(source,target)
                    self.assertEqual(image[source+16:source+new.strides[kind]],image[target+16:target+new.strides[kind]])

    def test_expanded_model_list(self):
        sys.path.insert(0,os.environ["BTVI_TOOLS"])
        from blender_tools_vi import archive, vehicle, profiles, metadata
        from model_overlay import expand, models
        lib = archive.library(Path(os.environ["BTVI_TEST_GAME"]))
        original = vehicle.load(lib,"lights_and_vehicleinfo")
        before = models(original)
        self.assertIn("picador", before)
        self.assertNotIn("btvipic", before)
        blob = expand(original)
        self.assertEqual(len(blob),len(original.data))
        result = metadata.PSO(blob,len(blob))
        entries = models(result)
        self.assertEqual(set(entries)-set(before),{"btvipic"})
        self.assertEqual(len(entries),len(before)+1)
        self.assertTrue(all(entries[k]==v for k,v in before.items()))
        self.assertEqual(entries["btvipic"],profiles.joaat("picador"))
        with self.assertRaises(ValueError):
            expand(result)
        self.assertEqual(original.data,lib.read(profiles.ARCHIVE,"lights_and_vehicleinfo","zmt")[0])
        richer = expand(original,recipes=True)
        self.assertEqual(len(richer),len(original.data))
        copied=metadata.PSO(richer,len(richer))
        self.assertEqual(models(copied),entries)
        from model_overlay import assembly_links
        self.assertEqual(assembly_links(copied,"btvipic"),assembly_links(original,"picador"))
        adjacent=expand(original,recipes=True,adjacent=True)
        grouped=metadata.PSO(adjacent,len(adjacent))
        ordered=list(models(grouped))
        self.assertEqual(ordered.index("btvipic"),ordered.index("picador")+1)
        self.assertEqual([n for n in ordered if n!="btvipic"],list(before))
        self.assertEqual(models(grouped),entries)
        name_only=metadata.PSO(expand(original,adjacent=True,name_only=True),len(original.data))
        self.assertEqual(models(name_only),dict(before,btvipic=before["picador"]))
        swapped=metadata.PSO(expand(original,recipes=True,adjacent=True,swap_slots=True),len(original.data))
        self.assertEqual(list(models(swapped).items()),list(models(grouped).items()))
        positions=lambda db:[db.val(p+176) for p,_ in db.rows(0xe59aa857)]
        slot=positions(original).index(before["picador"])
        self.assertEqual(positions(swapped)[slot],profiles.joaat("btvipic"))
        self.assertEqual(positions(swapped)[-1],before["picador"])
