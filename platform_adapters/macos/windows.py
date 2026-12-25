"""Read only geometry, stacking and process identity. Never use window titles."""
import os
from math import isfinite
from time import monotonic
from fullscreen import ForegroundWindowSnapshot,is_fullscreen_on
from pet_core import WindowId,WindowSnapshot,Rect
from .coordinates import convert,intersect,pair_displays

class QuartzSource:
    def __init__(self):
        import AppKit,Quartz
        self.a,self.q=AppKit,Quartz
        self.maps=None

    def foreground(self):
        app=self.a.NSWorkspace.sharedWorkspace().frontmostApplication()
        return app.processIdentifier() if app else None

    def rows(self):
        q=self.q
        if not self.maps: self.maps=pair_displays(q,self.a)
        if not self.maps: raise OSError()
        items=q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly |
                                           q.kCGWindowListExcludeDesktopElements,q.kCGNullWindowID)
        if items is None: raise OSError()
        for row in items:
            if row.get(q.kCGWindowLayer)!=0 or not row.get(q.kCGWindowIsOnscreen,True) or row.get(q.kCGWindowAlpha,1)<=0:
                continue
            pid=row.get(q.kCGWindowOwnerPID)
            number=row.get(q.kCGWindowNumber)
            if not pid or not number or pid==os.getpid(): continue
            app=self.a.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            if not app or app.isHidden() or app.activationPolicy()!=self.a.NSApplicationActivationPolicyRegular: continue
            try:
                b=row[q.kCGWindowBounds]
                x,y,w,h=[float(b[k]) for k in ("X","Y","Width","Height")]
                if not all(map(isfinite,(x,y,w,h))) or w<=1 or h<=1: continue
                bounds=convert(Rect(x,y,x+w,y+h),self.maps)
                if bounds: yield WindowId(number,pid),bounds
            except (KeyError,ValueError,TypeError):
                continue

class Windows:
    def __init__(self,handle,area,screen,source=None,now=monotonic):
        self.work_area,self.screen_info=area,screen
        self.source=source or QuartzSource()
        self.now=now
        self.last=None

    def invalidate(self):
        self.last=None
        self.source.maps=None

    def _visible(self):
        front=[]
        for z,(key,b) in enumerate(self.source.rows()):
            if key.process_id==os.getpid() or b.right<=b.left or b.bottom<=b.top: continue
            yield WindowSnapshot(key,b,z,tuple(front))
            front.append(b)

    def list_candidate_windows(self,area):
        try:
            return [w for w in self._visible() if intersect(area,w.bounds) and
                    not is_fullscreen_on(self.screen_info,ForegroundWindowSnapshot(w.window_id,w.bounds))]
        except Exception:
            return []

    def read_window(self,key):
        try:
            result=next((w for w in self._visible() if w.window_id==key),None)
            if result and is_fullscreen_on(self.screen_info,ForegroundWindowSnapshot(key,result.bounds)):
                result=None
            self.last=(self.now(),result) if result else None
            return result
        except Exception:
            if self.last and 0<=self.now()-self.last[0]<.15 and self.last[1].window_id==key:
                return self.last[1]
            self.last=None
            return None

    def read_foreground_window(self,screen):
        try:
            pid=self.source.foreground()
            if not pid or pid==os.getpid(): return None
            for w in self._visible():
                b=w.bounds
                if w.window_id.process_id!=pid or b.right-b.left<80 or b.bottom-b.top<60: continue
                snap=ForegroundWindowSnapshot(w.window_id,b)
                if is_fullscreen_on(screen,snap):
                    if b==screen.work_area: return None
                    g=screen.geometry or screen.work_area
                    if any(abs(a-c)>2 for a,c in zip((b.left,b.top,b.right,b.bottom),(g.left,g.top,g.right,g.bottom))):
                        return None
                return snap
        except Exception:
            return None
