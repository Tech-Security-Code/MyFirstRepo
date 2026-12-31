"""Optional smoke checks against an already deployed release of this service."""
from urllib.request import urlopen
from urllib.error import URLError
from hashlib import sha256
from json import loads

site = "https://nexora-ai-prashant.onrender.com"


def read(path):
    with urlopen(site+path,timeout=30) as response:
        assert response.status==200
        return response.read(5000000)


if __name__=="__main__":
    assert loads(read("/health/ready"))["ready"]
    assert b"NEXORA" in read("/auth")
    checks=read("/download/SHA256SUMS.txt").decode()
    for name in ("Nexora-Setup.exe","Nexora.apk"):
        data=read("/download/"+name)
        assert sha256(data).hexdigest()+"  "+name in checks
        print("Public HTTPS verified",name,len(data))
