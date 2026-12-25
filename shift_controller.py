from dataclasses import dataclass,field
from itertools import count
from petting import Pose

_ids=count(1)

def greeting_paw_tip(character,facing=1,outfit="none"):
    return (64 if character=='comet' else 68)*facing,-82

@dataclass
class Cat:
    key:str
    face:int
    x:float=0
    y:float=0
    alpha:float=1
    walk:bool=False
    paw:float=0
    pose:Pose=field(default_factory=Pose)

@dataclass
class Pair:
    main:Cat
    guest:Cat | None=None
    star:bool=False

from math import sin,pi
from work_controller import clamp

def choose_target(current,characters,rng):
    choices=[o for o in characters if o!=current]
    return rng.choice(choices) if choices else None

@dataclass
class ShiftSession:
    source:str
    target:str
    origin:object
    facing:int
    side:int
    started_ms:float
    distance:float
    scale:float
    compact:bool
    outfit:str="none"
    session_id:int=field(default_factory=lambda:next(_ids))
    committed:bool=False
    screen:str=''
    @property
    def greet_distance(self):
        return sum(greeting_paw_tip(key,1,self.outfit)[0] for key in (self.source,self.target))

    @property
    def contact_point(self):
        x,y=greeting_paw_tip(self.source,self.side,self.outfit)
        return self.origin.x+x*self.scale,self.origin.y+y*self.scale


    @classmethod
    def plan(cls,p,source,target,now,outfit="none"):
        a=p.anchor
        s=p.size_percent/100
        spaces=[(a.x-p.work_area.left,-1),(p.work_area.right-a.x,1)]
        # Reserve the larger outer extent, including each character's current accessories.
        from pet_art import get_frame
        from pet_core import PetState
        from PySide6.QtGui import QImage
        extent=0
        for key in (source,target):
            for state,reach in ((PetState.WALKING,0),(PetState.IDLE,1)):
                frame=get_frame(state,0,character=key,outfit=outfit,greeting=reach)
                alpha=frame.image.convertToFormat(QImage.Format.Format_Alpha8)
                stride=alpha.bytesPerLine()
                pixels=bytes(alpha.constBits())
                left=next((x for x in range(alpha.width()) if max(pixels[x::stride])>64),0)
                extent=max(extent,frame.anchor_in_frame.x()-left)
        gap=sum(greeting_paw_tip(key,1,outfit)[0] for key in (source,target))
        valid=[item for item in spaces if item[0]>=(gap+extent+3)*s]
        distance,side=min(valid or spaces)
        return cls(source,target,a,p.facing,side,now,distance/s,s,not valid,outfit,screen=p.active_screen_id)

    def sample(self,now):
        age=max(0,now-self.started_ms)
        if self.compact:
            return ('compact',age/900) if age<900 else ('done',1)
        for stage,duration in [('prepare',400),('enter',1100),('greet',700),('leave',1100),('settle',500)]:
            if age<duration:
                return stage,age/duration
            age-=duration
        return 'done',1

    def path(self,u):
        end=self.distance+84
        if end<=620:
            return self.greet_distance+(end-self.greet_distance)*u*u,1
        if u>.72:
            return end-140*(1-u)/.28,clamp((u-.72)/.13)
        return self.greet_distance+290*(u/.72)**2,clamp((.72-u)/.13)


    def sample_pair(self,now):
        phase,u=self.sample(now)
        d=self.greet_distance
        a,b=Cat(self.source,self.side),Cat(self.target,-self.side,d)
        if phase=='compact':
            c=a if u<.5 else b
            c.face=self.facing
            c.x=0
            c.alpha=abs(1-2*u)
            if u<.5:
                c.paw=sin(2*pi*u)
            else:
                c.pose.sink=4*sin(2*pi*(u-.5))
            return Pair(c)
        if phase=='prepare':
            a.pose.ears=sin(pi*u)
            a.pose.ear_side=self.side
            a.pose.chin=clamp(2*u-1)*.6
            return Pair(a)
        if phase=='enter':
            a.pose.chin=.6*(1-u)
            a.pose.tilt=self.side*3*sin(pi*u)
            a.pose.lean=self.side*4*sin(pi*u)
            b.walk=.2<u<.96
            if u<.2:
                b.x=self.distance+84-95*u/.2
            else:
                v=(u-.2)/.8
                b.x,b.alpha=self.path(1-v)
                b.x-=95*max(0,1-4*v)
            return Pair(a,b)
        if phase=='greet':
            a.paw=clamp(min(u/.4,(1-u)/.4))
            b.paw=clamp(min((u-.1)/.3,(1-u)/.4))
            b.pose.sink=5*sin(pi*clamp((u-.6)/.4))
            return Pair(a,b,.4<=u<=.6)
        if phase=='leave':
            v=clamp((u-.18)/.82)
            dx,a.alpha=self.path(v)
            a.x=dx-d*(1-clamp(v*1.9))
            a.y=-78*sin(pi*clamp((u-.08)/.71))**2
            a.paw=sin(pi*u/.18) if u<.18 else 0
            a.walk=u>.18
            b.x=d*(1-clamp((u-.28)/.68))**2
            b.walk=.28<u<.96
            if u>=.96:
                b.face=self.facing
            return Pair(b,a)
        b.face=self.facing
        b.x=0
        b.pose.closed=sin(pi*u)**4
        return Pair(b)
