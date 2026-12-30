"""Fetch only Android platform and build tools from Google's SDK manifest."""
import hashlib
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree
from zipfile import ZipFile
from shutil import copyfileobj

base = "https://dl.google.com/android/repository/"
doc = ElementTree.fromstring(urlopen(base+"repository2-3.xml",timeout=60).read())
for package,folder in [("platforms;android-35","platforms/android-35"),
                       ("build-tools;35.0.0","build-tools/35.0.0")]:
    spec = next(p for p in doc.iter() if p.tag.endswith("remotePackage") and p.get("path")==package)
    archive = next(a for a in spec.findall(".//archive") if a.findtext("host-os") in (None,"linux"))
    name = archive.findtext("complete/url")
    checksum = archive.find("complete/checksum")
    target = Path("/sdk")/folder
    with urlopen(base+name,timeout=120) as src, open("/tmp/pkg.zip","wb") as out:
        copyfileobj(src,out)
    with open("/tmp/pkg.zip","rb") as f:
        if hashlib.file_digest(f,checksum.get("type","sha1")).hexdigest()!=checksum.text.strip():
            raise ValueError("Android SDK checksum mismatch")
    with ZipFile("/tmp/pkg.zip") as zipfile:
        for entry in zipfile.infolist():
            relative = Path(*Path(entry.filename).parts[1:])
            if entry.is_dir() or not relative.parts or ".." in relative.parts:
                continue
            dest = target/relative
            dest.parent.mkdir(parents=True,exist_ok=True)
            with zipfile.open(entry) as source, dest.open("wb") as out:
                copyfileobj(source,out)
            if len(relative.parts)==1:
                dest.chmod(0o755)
    print("SDK ready",package)
