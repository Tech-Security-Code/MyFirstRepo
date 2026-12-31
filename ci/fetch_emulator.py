"""Fetch only Android platform and build tools from Google's SDK manifest."""
import hashlib
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree
from zipfile import ZipFile
from shutil import copyfileobj

base = "https://dl.google.com/android/repository/"
for package, folder, repo, prefix in [
        ("emulator","emulator","repository2-3.xml",""),
        ("platform-tools","platform-tools","repository2-3.xml",""),
        ("system-images;android-30;default;x86_64","system-images/android-30/default/x86_64",
         "sys-img/android/sys-img2-3.xml","sys-img/android/")]:
    doc = ElementTree.fromstring(urlopen(base+repo,timeout=60).read())
    spec = next(p for p in doc.iter() if p.tag.endswith("remotePackage") and p.get("path")==package
                and p.find("channelRef").get("ref")=="channel-0")
    archive = next(a for a in spec.findall(".//archive") if a.findtext("host-os") in (None,"linux"))
    name = archive.findtext("complete/url")
    checksum = archive.find("complete/checksum")
    target = Path("/sdk")/folder
    if (target/".verified").exists():
        continue
    with urlopen(base+prefix+name,timeout=120) as src, open("/tmp/pkg.zip","wb") as out:
        copyfileobj(src,out)
    with open("/tmp/pkg.zip","rb") as f:
        if hashlib.file_digest(f,checksum.get("type","sha1")).hexdigest()!=checksum.text.strip():
            raise ValueError("Android SDK checksum mismatch")
    import subprocess
    target.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(["unzip","-oq","/tmp/pkg.zip","-d",str(target.parent)], check=True)
    assert target.is_dir()
    (target/".verified").touch()
    Path("/tmp/pkg.zip").unlink()
    print("Android emulator dependency verified",package)
