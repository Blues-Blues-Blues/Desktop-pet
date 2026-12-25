import os
from pathlib import Path
data=[("assets/"+name,"assets/"+str(Path(name).parent)) for name in Path("assets.txt").read_text().splitlines()]
a=Analysis(["main.py"],datas=data,excludes=["platform_adapters.windows","windows_adapter","input_monitor"])
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name="LittleComet",console=False,target_arch="arm64")
coll=COLLECT(exe,a.binaries,a.datas,name="LittleComet")
app=BUNDLE(coll,name="LittleComet.app",icon=os.environ["COMET_ICON"],
           version=os.environ["COMET_VERSION"],bundle_identifier="io.github.blues-blues-blues.LittleComet",
           info_plist={"LSUIElement":True,"NSHighResolutionCapable":True,
                       "CFBundleShortVersionString":os.environ["COMET_VERSION"],
                       "LSMinimumSystemVersion":"15.0"})
