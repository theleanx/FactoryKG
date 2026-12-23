"""Fetch pinned public mirrors and verify exact hashes. Raw data not redistributed."""
import urllib.request,hashlib
from factorykg import DATA,SHA256
MIRRORS=[
 (DATA,"https://raw.githubusercontent.com/AutomatedProcessImprovement/pm4py-wrapper/main/tests/assets/input/Production.csv",SHA256),
 (DATA.parent/"Production_Event_Log.csv","https://raw.githubusercontent.com/amosshunfann97/PMChat/main/pmchatbot/Production_Event_Log.csv","c9582d2c249596eb3f86c9ef2afbc92024a7d0e1f01d17712e699508211dc8b3")]
if __name__=="__main__":
    for path,url,digest in MIRRORS:
        b=urllib.request.urlopen(url,timeout=60).read()
        if hashlib.sha256(b).hexdigest()!=digest:raise SystemExit(f"Mirror changed: {url}; do not substitute silently")
        path.parent.mkdir(exist_ok=True);path.write_bytes(b);print("Verified",path,digest)
