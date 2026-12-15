from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from sample import MARKER, pack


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

    def test_bad_inputs(self):
        data = pack({MARKER: b"RPF Loader VI\n"})
        for value in (data[:-1], data[:60], bytes(200)):
            self.check(value, 1)
        data[112] = 4
        self.check(data, 1)
