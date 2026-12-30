"""Fetch pinned browser dependencies at install time, never on page load."""
from pathlib import Path
import urllib.request
import json
import hashlib
import base64
from io import BytesIO
from tarfile import open as archive

assets = {
    "chart.js": ("4.4.9", "dist/chart.umd.js"),
    "lucide": ("0.468.0", "dist/umd/lucide.min.js"),
    "bootstrap": ("5.3.3", "dist/css/bootstrap-utilities.min.css"),
}
target = Path("app/static/vendor")
target.mkdir(parents=True, exist_ok=True)
for package, (version, path) in assets.items():
    meta = json.load(urllib.request.urlopen(
        f"https://registry.npmjs.org/{package}/{version}", timeout=30))
    body = urllib.request.urlopen(meta["dist"]["tarball"], timeout=60).read()
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(body).digest()).decode()
    if integrity != meta["dist"]["integrity"]:
        raise RuntimeError("Dependency integrity mismatch")
    with archive(fileobj=BytesIO(body), mode="r:gz") as tar:
        (target / Path(path).name).write_bytes(tar.extractfile("package/"+path).read())
        for member in tar.getnames():
            if member.lower() in ("package/license", "package/license.md", "package/license.txt"):
                (target / (package+".LICENSE")).write_bytes(tar.extractfile(member).read())
