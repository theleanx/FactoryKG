"""Fetch exact public CSV mirror, then verify SHA-256. No raw data redistribution."""
import urllib.request,hashlib
from factorykg import DATA,SHA256
URL="https://raw.githubusercontent.com/AutomatedProcessImprovement/pm4py-wrapper/main/tests/assets/input/Production.csv"
if __name__=="__main__":
    b=urllib.request.urlopen(URL,timeout=60).read()
    if hashlib.sha256(b).hexdigest()!=SHA256: raise SystemExit("Mirror changed; do not substitute silently. Locate Git blob 6da259165e5e06b3d05c72087b4b88ee325bea37.")
    DATA.parent.mkdir(exist_ok=True);DATA.write_bytes(b);print("Verified",DATA,SHA256)
