"""Bounded animation state. All timestamps in monotonic milliseconds."""
from math import exp, sin, pi
from keyboard_layout import slot_center

def clamp(x):
    return max(0,min(1,x))

def map_cursor(pos,area):
    return (24*(clamp((pos.x-area.left)/max(1,area.right-area.left-1))-.5),
            12*(clamp((pos.y-area.top)/max(1,area.bottom-area.top-1))-.5))

class Paw:
    def __init__(self, side):
        self.side=side
        self.target=self.pending=None
        self.start=0
        self.phase='rest'
        self.xy=self.home=(64 if side=='left' else 116,155)
        self.source=self.home

    def aim(self,key,t):
        self.source=self.xy
        self.start=t
        self.target=key
        self.phase='lift'

    def hit(self,key,t):
        if self.phase!='return' and self.target and t-self.start<130:
            self.pending=key
        else:
            self.aim(key,t)

    def step(self,t,keys,dual):
        self.home=(42 if self.side=='left' else 94,158) if dual else (57 if self.side=='left' else 123,158)
        if not self.target:
            self.xy=self.home
            if keys:
                self.aim(keys[-1],t)
            else:
                return
        age=t-self.start
        if age>=130 and self.phase!='return':
            next_key=self.pending or (keys[-1] if keys else None)
            if self.pending or (next_key and next_key!=self.target):
                self.pending=None
                self.aim(next_key,t-40)
                age=40
            elif not next_key and self.phase!='return':
                self.phase='return'
                self.start=t
                age=0
        x,y=slot_center(self.target,dual)
        if self.phase=='return':
            u=clamp(age/80)
            self.xy=(x+(self.home[0]-x)*u,y+(self.home[1]-y)*u-6*sin(pi*u))
            if u==1:
                self.target=None
                self.phase='rest'
        else:
            self.phase='lift' if age<50 else 'press' if age<90 else 'hold'
            u=clamp(age/90)
            self.xy=(self.source[0]*(1-u)+x*u,self.source[1]*(1-u)+(y+2)*u-12*sin(pi*u))

class WorkController:
    def __init__(self):
        self.keyboard=self.mouse=False
        self.reset_keys()
        self.reset_mouse()
        self.last=self.activity=0
        self.idle_stage='awake'
        self.wake=0
        self.sleep=120
        self.daily=True
        self.ledge=False
        self.coarse=False
        self.nod=self.ear=self.lick=self.yawn=self.doze=self.scan=0
        self.entered=0
        self.open=0
        self.relaxed=False

    def reset_keys(self):
        self.held={}
        self.paws=[Paw('left'),Paw('right')]
        self.lit={}
        self.flash={}
        self.nod_until=0

    def reset_mouse(self):
        self.buttons=set()
        self.contact=[0,0]
        self.repeat=[0,0]
        self.wheel=self.until=0
        self.position=(0,0)
        self.gaze=(0,0)
        self.turn=0
        self.prev=self.hover=None
        self.owner='free'

    def sources(self,k,m,t):
        if k!=self.keyboard:
            self.reset_keys()
        if m!=self.mouse:
            self.reset_mouse()
        if (k,m)!=(self.keyboard,self.mouse):
            if not (self.keyboard or self.mouse):
                self.entered=t
            self.activity=self.last=t
            self.idle_stage='awake'
            self.wake=0
        self.keyboard,self.mouse=k,m

    def note(self,t):
        if self.idle_stage=='sleep':
            self.wake=t+450
        elif self.wake>t:
            self.wake=min(t+120,self.wake)
        self.idle_stage='awake'
        self.hover=None
        self.activity=t

    def on_key(self,token,slot,down,t):
        if not self.keyboard or not slot or (token in self.held)==down:
            return
        self.note(t)
        if not down:
            self.held.pop(token,None)
            return
        side,key=slot
        sides=[]
        for i,p in enumerate(self.paws):
            if side not in ('both',p.side):
                continue
            if i and self.buttons:
                if side=='right':
                    sides.append(i)
                    self.flash[key]=t+85
                continue
            if side=='both' and (p.target or any(i in s for _,s in self.held.values())):
                continue
            p.hit(key,t)
            sides.append(i)
        self.held[token]=(key,sides)
        if not sides:
            self.flash[key]=t+85
        if key==28:
            self.nod_until=t+230

    def button(self,i,down,t):
        if not self.mouse or (i in self.buttons)==down:
            return
        self.note(t)
        if down:
            self.buttons.add(i)
            self.paws[1]=Paw('right')
            for key,sides in self.held.values():
                if 1 in sides:
                    self.flash[key]=t+85
            if self.contact[i]>t:
                self.repeat[i]=self.contact[i]+20
            else:
                self.contact[i]=t+65
        else:
            self.buttons.discard(i)

    def scroll(self,d,t):
        if self.mouse:
            self.note(t)
            self.wheel=1 if d>0 else -1
            self.until=t+120

    def tick(self,t,cursor,area,anchor,scale=1):
        dt=max(0,t-self.last)
        self.last=t
        self.open=clamp((t-self.entered)/160)
        if self.mouse:
            target=map_cursor(cursor,area)
            if self.prev is None:
                self.position=target
            if cursor!=self.prev:
                if self.prev is not None:
                    self.note(t)
                self.prev=cursor
            self.position=tuple(a+(b-a)*(1-exp(-dt/55)) for a,b in zip(self.position,target))
            x,y=(cursor.x-anchor.x)/scale,(cursor.y-anchor.y)/scale
            if self.keyboard and -80<x<28 and -50<y<0 and not self.buttons and not self.held:
                if self.hover is None:
                    self.hover=t
            else:
                self.hover=None
            eyes=(max(-1,min(1,x/130)),max(-1,min(1,(y+98)/130)))
            if self.hover is not None and t-self.hover>=450:
                eyes=(0,-1)
            for i in (0,1):
                if self.repeat[i] and t>=self.repeat[i]:
                    self.contact[i]=t+65
                    self.repeat[i]=0
            if t>=self.until:
                self.wheel=0
        else:
            eyes=(0,.45)
        if self.held or self.buttons:
            self.activity=t
        age=t-self.activity
        self.relaxed=age>=2000
        if self.relaxed and self.hover is None:
            eyes=(0,0)
        self.idle_stage='awake'
        self.scan=self.lick=self.ear=self.yawn=0
        self.doze=clamp((self.wake-t)/450)
        if self.doze:
            self.ear=sin(pi*self.doze)
        if self.daily:
            if self.sleep and age>=self.sleep*1000:
                self.idle_stage='sleep'
                self.doze=clamp((age-self.sleep*1000)/450)
            elif 60000<=age<62600:
                self.idle_stage='yawn'
                self.yawn=sin(pi*(age-60000)/2600)
            elif 30000<=age<31700:
                self.idle_stage='groom'
                self.lick=sin(pi*(age-30000)/1700)
            elif 10000<=age<11500:
                self.idle_stage='look'
                self.ear=sin(pi*(age-10000)/1500)
                eyes=(self.ear,-self.ear)
        self.gaze=tuple(a+(b-a)*(1-exp(-dt/40)) for a,b in zip(self.gaze,eyes))
        self.turn+=(eyes[0]*8-self.turn)*(1-exp(-dt/140))
        self.nod=sin(pi*clamp((self.nod_until-t)/230))
        self.flash={k:v for k,v in self.flash.items() if t<v}
        self.lit=set(self.flash)
        for i,p in enumerate(self.paws):
            keys=[k for k,s in self.held.values() if i in s]
            if i and (self.buttons or max(self.contact)>t):
                self.lit.update(keys)
                continue
            p.step(t,keys,self.mouse)
            if p.phase=='hold':
                self.lit.add(p.target)
            self.lit.update(k for k in keys if k!=p.target)
        self.owner='mouse' if self.mouse and (self.buttons or max(self.contact)>t or not self.paws[1].target) else ('keyboard' if self.paws[1].target else 'free')

