from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor,QPen
from keyboard_layout import KEYS,slot_center

def box(p,x,y,w,h,color,border,r=2):
    p.setPen(QPen(QColor(border),1.3))
    p.setBrush(QColor(color))
    p.drawRoundedRect(QRectF(x,y,w,h),r,r)

def devices(p,w):
    p.save()
    p.translate(0,178)
    p.scale(1,max(.01,w.open))
    p.translate(0,-178)
    if w.keyboard:
        x,width=(11,108) if w.mouse else (16,148)
        box(p,x,130,width,48,'#4b6477','#352e38',6)
        if w.coarse:
            for code in (33,37):
                box(p,x+4+(width/2-2)*(code==37),135,width/2-6,37,
                    '#ffd16e' if code in w.lit or 57 in w.lit else '#d6e9e5','#294858',5)
        else:
            for code in KEYS:
                cx,cy=slot_center(code,w.mouse)
                a=(7 if w.mouse else 10)*(6 if code==57 else 1)
                lit=code in w.lit
                box(p,cx-a/2,cy-3+2*lit,a,6,'#ffb354' if lit else ('#79cabc' if code in (28,57,42,54) else '#e1f1ea'),
                    '#ffef99' if lit else '#2e465b')
    if w.mouse:
        cx=145 if w.keyboard else 120
        box(p,cx-25,137,50,41,'#4c7081','#243947',7)
        x,y=cx+w.position[0],157+w.position[1]
        box(p,x-11,y-13,22,26,'#f4e4cb','#453641',9)
        for i in (0,1):
            active=i in w.buttons or w.contact[i]>w.last
            box(p,x-9+10*i,y-10+2*active,8,10,'#f9b765' if active else '#b9e3df','#576d72')
        box(p,x-1,y-8-3*w.wheel,2,6,'#ffc053','#6d4952')
    p.restore()

def paws(p,w,paw,curve,ink,milk,striped=False):
    for i,hand in enumerate(w.paws):
        x,y=hand.xy if w.keyboard else (60+62*i,161)
        if w.relaxed:
            y+=8
        gripping=w.owner=='mouse' and i and not (w.yawn or w.doze)
        if gripping:
            x,y=(145 if w.keyboard else 120)+w.position[0],169+w.position[1]+2*w.relaxed
            y+=3*bool(w.buttons or max(w.contact)>w.last)
        if not i:
            x+=(86-x)*w.lick
            y+=(113-y)*w.lick
        tuck=max(w.yawn,w.doze)
        x+=(73+34*i-x)*tuck
        y+=(146-y)*tuck
        for color,width in ((ink,19),(milk,17)):
            if gripping:
                arm = curve(p,None,(116,127),(111,148,x-24,y-6,x,y-6),stroke=color,width=width)
            else:
                arm = curve(p,None,(64+46*i,123),(x,y-14),stroke=color,width=width)
        if striped:
            for t in (.22,.56):
                point=arm.pointAtPercent(t)
                p.save()
                p.translate(point)
                p.rotate(-arm.angleAtPercent(t))
                curve(p,None,(0,-8),(3,0,0,8),stroke="#634334",width=2.6)
                p.restore()
        p.save()
        p.translate(x,y)
        if gripping:
            p.scale(.65,.52)
        else:
            p.scale(.78,.78)
        paw(p,0,0)
        p.restore()
        if gripping:
            for b in (0,1):
                active=b in w.buttons or w.contact[b]>w.last
                box(p,x-8+10*b,y-12+2*active,6,7,'#ffb96b' if active else milk,ink,3)
            if w.wheel:
                box(p,x-1,151+w.position[1]-4*w.wheel,2,6,'#ffc053','#6d4952')
        elif hand.phase=='hold' and w.keyboard:
            p.setPen(QPen(QColor('#ffad25'),2))
            p.drawLine(int(x-5),int(y+2),int(x+5),int(y+2))

