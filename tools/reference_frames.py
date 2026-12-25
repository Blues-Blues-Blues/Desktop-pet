"""Extract the opaque reference cells separately for animation comparison."""
from pathlib import Path
from PySide6.QtGui import QImage,QImageReader,QPainter

root=Path(__file__).resolve().parents[1]
sheet=QImage(1080,800,QImage.Format.Format_RGB32)
sheet.fill(0xffefefef)
p=QPainter(sheet)
for row,folder in enumerate(('portraits','huling')):
    base=root/'assets'/folder
    grid=QImage(str(base/'actions.png'))
    for i in range(6):
        p.drawImage(180*i,row*400,grid.copy(i*180,0,180,190))
    reader=QImageReader(str(base/'walk.gif'))
    count=reader.imageCount()
    for i in range(count):
        frame=reader.read()
        if frame.isNull():
            break
        for col in range(6):
            if i==col*count//6:
                cell=frame.copy(0,0,320,209) if col<3 else frame.copy(320,209,320,209)
                p.drawImage(180*col,row*400+225,cell.scaledToWidth(180))
p.end()
sheet.save(str(root/'reference-frames.png'))

