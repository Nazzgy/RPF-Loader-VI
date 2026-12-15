from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from sample import MARKER, pack, typed_pack
from compare_headers import describe


class LoaderTests(unittest.TestCase):
    def check(self, data, expected):
        with TemporaryDirectory() as folder:
            Path(folder, "test.rpf").write_bytes(data)
            result = subprocess.run([Path(__file__).parent / "build/check.exe", folder],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, expected, result.stdout)
            self.assertIn("loaded" if not expected else "rejected", result.stdout)

    def test_roundtrip(self):
        self.check(pack({MARKER: b"RPF Loader VI\n", 1: b"second"}), 0)

    def test_metadata_lookup_and_collision(self):
        data = {MARKER:b"RPF Loader VI\n", 2:bytes(48)}
        layout = {MARKER:(11,0), 2:(11,48)}
        with self.assertRaises(ValueError):
            typed_pack(data,layout,{MARKER:123,2:123})
        blob = typed_pack(data,layout,{MARKER:123,2:456})
        with TemporaryDirectory() as folder:
            path = Path(folder,"metadata.rpf")
            path.write_bytes(blob)
            for h,expected in (("7b",0),("1c8",1),("bad",1)):
                proc = subprocess.run([Path(__file__).parent/"build/check.exe",folder,h],capture_output=True)
                self.assertEqual(proc.returncode,expected)
        blob[163]=255
        self.check(blob,1)

    def test_bounds_and_types(self):
        data = pack({MARKER: b"RPF Loader VI\n"})
        self.assertEqual(int.from_bytes(data[4:8],"little"),144)
        self.assertTrue(describe(data[:64],len(data))["bounds_ok"])
        data[4:8] = (96).to_bytes(4,"little")
        self.check(data,1)
        data[4:8] = bytes(4)
        self.assertFalse(describe(data[:64],len(data))["bounds_ok"])
        self.check(data,0)  # legacy plugin fixture only
        mixed = typed_pack({MARKER:b"RPF Loader VI\n",1:bytes(48)}, {MARKER:(11,0),1:(3,0x1000000020)})
        self.check(mixed,0)
        self.check(mixed[:-16],1)
        mixed[4:8] = bytes(4)
        self.check(mixed,1)
        with self.assertRaises(ValueError):
            typed_pack({1:bytes(48)}, {1:(3,32)})

    def test_bad_inputs(self):
        data = pack({MARKER: b"RPF Loader VI\n"})
        for value in (data[:-1], data[:60], bytes(200)):
            self.check(value, 1)
        data[112] = 4
        self.check(data, 1)
