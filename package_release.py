"""Package only the compiled plugin, synthetic fixture and instructions."""
from pathlib import Path
import hashlib
from zipfile import ZipFile, ZIP_DEFLATED
from sample import MARKER, pack

root = Path(__file__).resolve().parent
output = root / "build/RPF-Loader-VI-0.1.0-alpha.1.zip"
files = {
    "INSTALL.md": (root / "INSTALL.md").read_bytes(),
    "mods/RpfLoaderVI.asi": (root / "build/RpfLoaderVI.asi").read_bytes(),
    "mods/RpfLoaderVI/sample.rpf": bytes(pack({MARKER: b"RPF Loader VI\n"})),
}
with ZipFile(output, "x", ZIP_DEFLATED) as z:
    for name, data in files.items():
        z.writestr(name, data)
with ZipFile(output) as z:
    if z.namelist() != list(files) or any(z.read(k) != v for k, v in files.items()):
        raise RuntimeError("Package verification failed")
print(hashlib.sha256(output.read_bytes()).hexdigest(), output.name)
