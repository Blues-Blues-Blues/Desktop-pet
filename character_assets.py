"""Validate the preferred portrait separately from optional animation sheets."""
from functools import lru_cache
from pathlib import Path
from PySide6.QtGui import QImage, QImageReader

ROOT = Path(__file__).resolve().parent / "assets"
BASE = {"comet":"portraits/illustrated.png", "huling":"huling/idle.png"}

@lru_cache(maxsize=24)
def _valid(path, timestamp, size):
    image=QImage(str(path))
    return image.width()>=1254 and image.height()>=1254 and not image.createAlphaMask().isNull()

def valid(path):
    try:
        st=path.stat()
        return _valid(path,st.st_mtime_ns,st.st_size)
    except OSError:
        return False

def available(character):
    return character in BASE and valid(ROOT / BASE[character])

def select(preferred):
    for key in (preferred,*BASE):
        if available(key):
            return key
    raise FileNotFoundError("两套基础图均不可用，请检查 " + "、".join(BASE.values()))

@lru_cache(maxsize=4)
def motion_data(folder):
    # The reference sheets have opaque backgrounds. Sample their timing/layout,
    # then paint the matching transparent pose rather than copying the matte.
    reader=QImageReader(str(folder/"walk.gif"))
    count=max(1,reader.imageCount()) if reader.canRead() else 0
    sheet=QImage(str(folder/"actions.png"))
    return count, (sheet.width()//6,sheet.height()//4)

@lru_cache(maxsize=4)
def usable_poses(folder):
    image=QImage(str(folder/"poses.png"))
    return image.width()>=1254 and image.height()>=1254

@lru_cache(maxsize=1)
def accessories():
    return valid(ROOT/"portraits/accessories.png")

def sample(character,pose,t):
    folder=(ROOT/BASE[character]).parent
    count,cell=motion_data(folder)
    if pose!="idle" and (not usable_poses(folder) or (character=="comet" and pose in ("pass","wave") and not accessories())):
        return "idle",t
    if pose=="pass" and count:
        from motion_art import WALK_MS
        t=int((t%WALK_MS)*count/WALK_MS)*WALK_MS/count
    return pose,t

if __name__=="__main__":
    for key,path in BASE.items():
        folder=(ROOT/path).parent
        count,cell=motion_data(folder)
        if not available(key) or not usable_poses(folder) or not count or cell!=(180,190):
            raise SystemExit(f"素材不完整 {folder}")
    if not valid(ROOT/"portraits/accessories.png"):
        raise SystemExit("缺少公共配饰")



def check_frames():
    from pet_art import get_frame
    from pet_core import PetState,HitRegion
    from work_controller import WorkController
    work=WorkController()
    work.sources(True,True,0)
    work.open=1
    for key in BASE:
        folder=(ROOT/BASE[key]).parent
        if not available(key) or not usable_poses(folder) or not accessories():
            return 2
        count,cell=motion_data(folder)
        if not count or cell!=(180,190):
            return 3
        for state,opts in [(PetState.WALKING,{}),(PetState.REACTING,dict(reaction_region=HitRegion.HEAD)),
                           (PetState.IDLE,dict(break_action="stretch",progress=.5)),(PetState.SITTING,dict(work=work))]:
            frame=get_frame(state,180,character=key,outfit="christmas",**opts)
            if frame.image.isNull() or not frame.image.pixelColor(90,110).alpha():
                return 4
    return 0
