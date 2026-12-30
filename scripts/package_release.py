"""Bundle the hosted clients and clean source trees. Never archive runtime data."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256

out = Path("releases")
site = "https://nexora-ai-prashant.onrender.com"
source = ["app","scripts","migrations","tests","alembic.ini","requirements.txt",
          "pytest.ini","README.md","docs",".env.example",".gitignore"]


def bundle(name,paths,binary=None):
    with ZipFile(out/name,"w",ZIP_DEFLATED) as z:
        if binary:
            z.write(out/binary,binary)
        z.writestr("Website.url","[InternetShortcut]\r\nURL="+site+"/\r\n")
        for base in map(Path,paths):
            for path in sorted(base.rglob("*")) if base.is_dir() else [base]:
                if "__pycache__" in path.parts or path.is_dir():
                    continue
                if path.name==".env" or path.suffix in (".db",".jks",".key",".pyc"):
                    raise RuntimeError("Unexpected private file")
                z.write(path,path.as_posix())


bundle("Windows.zip",["windows","README.md"],"Nexora-Setup.exe")
bundle("Android.zip",["android","README.md"],"Nexora.apk")
bundle("Website.zip",source+["setup.ps1","Start.cmd"])
bundle("Hosting.zip",source+["ci","android","windows","Dockerfile",".dockerignore",
                             "docker-compose.yml","setup.ps1","Start.cmd",".github/workflows/nexora.yml"])
names = ["Windows.zip","Android.zip","Website.zip","Hosting.zip"]
with ZipFile(out/"Nexora-AI.zip","w") as z:
    for name in names:
        z.write(out/name,name)

with ZipFile(out/"Nexora-AI.zip") as master:
    assert master.namelist()==names and master.testzip() is None
    for name in names:
        with ZipFile(BytesIO(master.read(name))) as child:
            assert child.testzip() is None
            print("Verified nested archive",name,len(child.namelist()))
with (out/"SHA256SUMS.txt").open("w") as checks:
    for name in ["Nexora-Setup.exe","Nexora.apk","Nexora-AI.zip"]+names:
        checks.write(sha256((out/name).read_bytes()).hexdigest()+"  "+name+"\n")
