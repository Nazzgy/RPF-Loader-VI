"""Package only the compiled plugin, synthetic fixture and instructions."""
from pathlib import Path
import hashlib
from zipfile import ZipFile, ZIP_DEFLATED
from sample import MARKER, pack

VERSION = "0.1.0-alpha.2"
root = Path(__file__).resolve().parent
output = root / "build" / f"RPF-Loader-VI-{VERSION}.zip"
release = f"https://github.com/Nazzgy/RPF-Loader-VI/releases/tag/v{VERSION}"
instructions = (root / "INSTALL.md").read_bytes()
guide = instructions.decode("utf-8")
if (guide.splitlines()[0] != f"# RPF Loader VI {VERSION}"
        or guide.count(output.name) != 2 or guide.count(release) != 2
        or release not in (root / "README.md").read_text(encoding="utf-8")):
    raise ValueError(f"Check the download links in README.md and both languages in INSTALL.md for v{VERSION}")

files = {
    "INSTALL.md": instructions,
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
