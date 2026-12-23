"""Fetch pinned public mirrors and verify exact hashes. Raw data not redistributed."""
import urllib.request,hashlib
from factorykg import DATA,SHA256
MIRRORS=[
 (DATA,"https://raw.githubusercontent.com/AutomatedProcessImprovement/pm4py-wrapper/6026d207f2f5a80fa1106cf03f4b1710b226e78f/tests/assets/input/Production.csv",SHA256),
 (DATA.parent/"Production_Event_Log.csv","https://raw.githubusercontent.com/amosshunfann97/PMChat/8c62cc91a71605a539dd5124a7c34d7f84e469f1/pmchatbot/Production_Event_Log.csv","c9582d2c249596eb3f86c9ef2afbc92024a7d0e1f01d17712e699508211dc8b3"),
 (DATA.parent/"4tu_data.zip","https://data.4tu.nl/file/67d71073-7ece-4455-9840-9d48ee480160/68a909ed-ea0c-4e30-841a-4bce336e8e8c","b3a43f457393bc9dd0c616db189d01aa55e823f202cc8ce0cd537572840644cf")]
if __name__=="__main__":
    for path,url,digest in MIRRORS:
        b=urllib.request.urlopen(url,timeout=60).read()
        if hashlib.sha256(b).hexdigest()!=digest:raise SystemExit(f"Mirror changed: {url}; do not substitute silently")
        path.parent.mkdir(exist_ok=True);path.write_bytes(b);print("Verified",path,digest)
