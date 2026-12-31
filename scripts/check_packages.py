"""Validate downloadable files over the exact routes shipped to clients."""
from fastapi.testclient import TestClient
from app.main import app
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile


with TestClient(app) as client:
    files = client.get("/download/SHA256SUMS.txt")
    files.raise_for_status()
    for row in files.text.splitlines():
        digest,name = row.split()
        response = client.get("/download/"+name)
        response.raise_for_status()
        assert sha256(response.content).hexdigest()==digest
        assert name in response.headers["content-disposition"]
        if name.endswith(".exe"):
            assert response.content.startswith(b"MZ")
        elif name.endswith(".apk"):
            with ZipFile(BytesIO(response.content)) as apk:
                assert apk.testzip() is None
                assert {"classes.dex","AndroidManifest.xml"} <= set(apk.namelist())
        elif name.endswith(".zip"):
            with ZipFile(BytesIO(response.content)) as archive:
                assert archive.testzip() is None
        print("Verified HTTP download",name,len(response.content),"bytes")
    assert client.get("/download/private.db").status_code==404
