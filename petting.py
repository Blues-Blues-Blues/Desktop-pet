"""Gesture time is in monotonic milliseconds. Never accumulate window displacement."""
from dataclasses import dataclass
from math import exp,hypot,sin,pi

HEAD={'crown','ear_l','ear_r','cheek_l','cheek_r','chin'}

def clamp(v):
    return min(1,max(0,v))

def side(zone):
    return -1 if zone.endswith('_l') else 1 if zone.endswith('_r') else 0

@dataclass
class Pose:
    lean:float=0
    tilt:float=0
    closed:float=0
    chin:float=0
    ears:float=0
    ear_side:int=0
    tail:float=0
    sink:float=0
    heart:float=0
    paw:float=0
    left:float=0
    right:float=0
    tuck:float=0

    def fade(self,k):
        return Pose(**{name:(0 if name=='heart' else value if name=='ear_side' else value*k)
                       for name,value in vars(self).items()})

class PettingSession:
    def __init__(self,point,zone,t,scale=1):
        self.start=self.last=t
        self.prev=point
        self.zone=zone
        self.scale=scale
        self.active_ms=self.distance=self.lean=self.target=self.chin=self.ear=0
        self.until=t
        self.outside=None
        self.heart_played=False
        self.heart_at=None

    def sample(self,point,zone,now_ms,focus=False):
        t=max(self.last,now_ms)
        dt=t-self.last
        self.active_ms+=max(0,min(t,self.until)-self.last)
        if self.active_ms>=4000 and not self.heart_played:
            self.heart_played=True
            if not focus:
                self.heart_at=t
        blend=1-exp(-dt/105)
        self.lean+=(self.target-self.lean)*blend
        self.chin+=(float(self.zone=='chin')-self.chin)*blend
        self.ear+=(float(self.zone.startswith('ear'))*side(self.zone)-self.ear)*blend
        self.last=t
        if self.outside is not None and t-self.outside>=180:
            return False
        if zone not in HEAD:
            if self.outside is None:
                self.outside=t
            self.until=t
            self.distance=0
            self.prev=None
            return True
        self.outside=None
        self.zone=zone
        if self.prev is not None:
            dx=(point.x-self.prev.x)/self.scale
            d=hypot(dx,(point.y-self.prev.y)/self.scale)
            if d>40:
                self.distance=0
            else:
                self.distance+=d
                if self.distance>=4:
                    self.distance%=4
                    self.until=t+180
                    self.target=side(zone) or (1 if dx>0 else -1 if dx<0 else 0)
        self.prev=point
        return True

    def pose(self,t,ledge=False,focus=False):
        a=self.active_ms
        k=.48+.52*clamp((a-2000)/600)
        h=0 if self.heart_at is None or focus else clamp((t-self.heart_at)/1050)
        return Pose(5*self.lean*k,8*self.lean*k,.5+.5*clamp((t-self.start)/500),
                    self.chin,max(abs(self.ear),sin(pi*clamp((t-self.start)/250))),
                    -1 if self.ear<0 else 1,clamp((a-500)/650)*sin(t/250),
                    0 if ledge else clamp((a-6000)/500)*(12+1.5*sin(t/420)),h)

def tap_pose(zone,elapsed):
    k=sin(pi*clamp(elapsed/(450 if zone.startswith("paw") else 400)))
    sign=side(zone)
    if zone.startswith("paw"):
        return Pose(paw=k*sign)
    if zone.startswith("ear"):
        return Pose(ears=k,ear_side=sign,closed=k)
    if zone.startswith("cheek"):
        return Pose(tilt=sign*8*k,lean=4*k*sign,closed=k)
    if zone=="chin":
        return Pose(chin=k,closed=k)

