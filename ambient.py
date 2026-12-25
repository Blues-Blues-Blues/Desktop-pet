"""Idle performances are independent from the physical controller."""
from math import sin,cos,pi
from petting import Pose,clamp

class Ambient:
    def __init__(self,rng):
        self.rng=rng
        self.cooldown=self.ears_ready=0
        self.clear()

    def clear(self):
        self.taps=[]
        self.ears=None
        self.cancel()
        self.dream=None
        self.sleep_next=None

    def cancel(self):
        self.sitting=False
        self.candidate=self.action=self.start=None
        self.duration=0

    def tap(self,t):
        if t<self.ears_ready:
            return
        self.taps=[s for s in self.taps if t-s<=1500]+[t]
        if len(self.taps)>=3:
            self.ears=t
            self.ears_ready=t+8000
            self.taps=[]

    def schedule(self,t):
        if self.sitting:
            return
        self.sitting=True
        if t>=self.cooldown:
            self.candidate=self.rng.choice(('knead','loaf',None))
            self.start=t+8000
            self.duration=self.rng.uniform(4000,7000)+1000 if self.candidate=='loaf' else 2400

    def update(self,t,eligible,sleep):
        self.taps=[s for s in self.taps if t-s<=1500]
        if self.ears is not None and t-self.ears>=800:
            self.ears=None
        if not sleep:
            self.dream=self.sleep_next=None
        elif self.sleep_next is None:
            self.sleep_next=t+10000
        elif t>=self.sleep_next:
            self.dream=t
            self.sleep_next=t+self.rng.uniform(15000,30000)
        elif self.dream is not None and t-self.dream>=600:
            self.dream=None
        if not eligible:
            self.cancel()
            return
        self.schedule(t)
        if self.candidate and t>=self.start:
            if not self.action:
                self.cooldown=self.start+30000
            self.action=self.candidate
            if t>=self.start+self.duration:
                self.candidate=self.action=None

    def pose(self,t):
        if self.ears is not None:
            k=sin(pi*clamp((t-self.ears)/800))
            return Pose(ears=k,closed=k)
        if self.dream is not None:
            return Pose(ears=sin(pi*clamp((t-self.dream)/600)),ear_side=1)
        if not self.action:
            return
        dt=t-self.start
        if self.action=='knead':
            a=cos(2*pi*dt/600)
            k=clamp(min(dt,2400-dt)/120)
            return Pose(left=k*(1+a)/2,right=k*(1-a)/2,sink=4*k*abs(a))
        k=clamp(min(dt,self.duration-dt)/500)
        return Pose(tuck=k*2,sink=15*k,closed=max(0,1-abs(dt%2000-1000)/160))

