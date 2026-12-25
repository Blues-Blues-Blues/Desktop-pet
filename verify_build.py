"""Reject incomplete distributions and wrong CPU slices."""
from pathlib import Path
import subprocess,sys,struct

def check(root,arch):
    mac=arch=="arm64"
    base=root/"Contents/Resources" if mac else root/"_internal"
    for name in Path("assets.txt").read_text().splitlines():
        if not (base/"assets"/name).is_file(): raise SystemExit("Missing asset "+name)
    if mac:
        if not list(root.rglob("libqcocoa.dylib")): raise SystemExit("Missing Cocoa plugin")
        for path in root.rglob("*"):
            if path.is_file() and not path.is_symlink():
                with path.open("rb") as f: magic=f.read(4)
                if magic in (bytes.fromhex(x) for x in ("cffaedfe","cafebabe","cafebabf","cefaedfe")):
                    subprocess.run(["lipo",str(path),"-verify_arch",arch],check=True)
    else:
        for path in root.rglob("*"):
            if path.suffix.lower() in (".exe",".pyd",".dll"):
                with path.open("rb") as f:
                    f.seek(60)
                    f.seek(struct.unpack("<I",f.read(4))[0])
                    if f.read(6)!=b"PE\0\0\x64\x86": raise SystemExit(f"Wrong CPU {path}")

if __name__=="__main__":
    check(Path(sys.argv[1]),sys.argv[2])
