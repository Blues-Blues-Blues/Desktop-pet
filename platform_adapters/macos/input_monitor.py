"""Opt-in listen-only animation. Native taps run on the main CF loop.
Keep current contacts only. No text conversion, input history or event logging.
"""
from time import monotonic
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QCursor
from keyboard_layout import resolve_slot

KEYBOARD,MOUSE=6,2
# ANSI physical positions. Command shares Control, Option shares Alt.
POSITIONS={
    0:30,1:31,2:32,3:33,4:35,5:34,6:44,7:45,8:46,9:47,11:48,
    12:16,13:17,14:18,15:19,16:21,17:20,18:2,19:3,20:4,21:5,
    22:7,23:6,24:13,25:10,26:8,27:12,28:9,29:11,30:27,31:24,
    32:22,33:26,34:23,35:25,36:28,37:38,38:36,39:40,40:37,41:39,
    42:43,43:51,44:53,45:49,46:50,47:52,48:15,49:57,
    54:285,55:29,56:42,58:56,59:29,60:54,61:312,62:285,
    65:83,67:55,69:78,71:69,75:309,76:284,78:74,81:71,
    82:82,83:79,84:80,85:81,86:75,87:76,88:77,89:71,91:72,92:73,
    123:331,124:333,125:336,126:328,
}
TOKENS={key:object() for key in POSITIONS}

class QuartzTap:
    def __init__(self):
        import Quartz
        self.q=Quartz
        import ctypes
        try:
            self.secure=ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon").IsSecureEventInputEnabled
            self.secure.restype=ctypes.c_bool
        except (OSError,AttributeError):
            self.secure=lambda:False

    def allowed(self):
        return self.q.CGPreflightListenEventAccess()

    def request(self):
        return self.q.CGRequestListenEventAccess()

    def start(self,k,emit):
        import CoreFoundation as cf
        q=self.q
        keys=(q.kCGEventKeyDown,q.kCGEventKeyUp,q.kCGEventFlagsChanged)
        buttons=(q.kCGEventLeftMouseDown,q.kCGEventLeftMouseUp,q.kCGEventRightMouseDown,q.kCGEventRightMouseUp)
        events=keys if k==KEYBOARD else (*buttons,q.kCGEventScrollWheel)
        def callback(proxy,kind,event,context):
            try:
                if kind not in events:
                    emit("disabled")
                elif k==KEYBOARD:
                    code=q.CGEventGetIntegerValueField(event,q.kCGKeyboardEventKeycode)
                    if code in POSITIONS:
                        down=kind==keys[0]
                        if kind==keys[2]:
                            down=q.CGEventSourceKeyState(q.kCGEventSourceStateCombinedSessionState,code)
                        emit("key",TOKENS[code],POSITIONS[code],down)
                elif kind in buttons:
                    i=buttons.index(kind)
                    emit("button",i//2,i%2==0)
                else:
                    continuous=q.CGEventGetIntegerValueField(event,q.kCGScrollWheelEventIsContinuous)
                    field=q.kCGScrollWheelEventPointDeltaAxis1 if continuous else q.kCGScrollWheelEventDeltaAxis1
                    emit("scroll",q.CGEventGetIntegerValueField(event,field)*(1 if continuous else 120))
            except Exception:
                emit("disabled")
            return event
        port=q.CGEventTapCreate(q.kCGSessionEventTap,q.kCGTailAppendEventTap,
                                q.kCGEventTapOptionListenOnly,sum(1<<i for i in events),callback,None)
        if not port: raise OSError()
        source=None
        def close():
            try:
                q.CGEventTapEnable(port,False)
                if source:
                    cf.CFRunLoopRemoveSource(cf.CFRunLoopGetMain(),source,cf.kCFRunLoopCommonModes)
            finally:
                cf.CFMachPortInvalidate(port)
        try:
            source=cf.CFMachPortCreateRunLoopSource(None,port,0)
            if not source: raise OSError()
            cf.CFRunLoopAddSource(cf.CFRunLoopGetMain(),source,cf.kCFRunLoopCommonModes)
            q.CGEventTapEnable(port,True)
            if not q.CGEventTapIsEnabled(port): raise OSError()
        except Exception:
            close()
            raise
        return close

class Monitor:
    def __init__(self,owner,backend=None):
        self.owner=owner
        self.backend=backend or QuartzTap()
        self.active=set()
        self.locked=False
        self.generation={KEYBOARD:0,MOUSE:0}
        self.handles={}
        self.contacts={KEYBOARD:{},MOUSE:{}}
        self.broken=set()
        self.delta=0
        self.closed=False
        self.secure=False
        self.pending=False
        self.busy=False
        self.status={}
        self.permission_epoch=0

    def authorized(self):
        try: return bool(self.backend.allowed())
        except Exception: return False

    def available(self):
        return {KEYBOARD,MOUSE} if self.authorized() else set()

    def switch(self,k,on):
        if (k in self.active)==on: return
        self.generation[k]+=1
        epoch=self.generation[k]
        if on:
            if self.closed or self.locked or not self.authorized():
                self.status[k]="未获授权"
                raise OSError("键盘同步未获授权" if k==KEYBOARD else "鼠标同步未获授权")
            try:
                self.handles[k]=self.backend.start(k,lambda *args:self.accept(k,epoch,*args))
            except Exception:
                self.status[k]="监听启动失败，请重试"
                raise OSError(self.status[k]) from None
            self.active.add(k)
            self.status[k]="已授权"
        else:
            self.active.remove(k)
            self.reset_pressed(k)
            try: self.handles.pop(k)()
            except Exception: self.status[k]="监听已停用"
            self.broken.discard(k)

    def reset_pressed(self,k=KEYBOARD):
        self.contacts[k].clear()
        if k==MOUSE: self.delta=0

    def own(self,k):
        w=self.owner
        if w.tray_menu_open or QApplication.activeModalWidget() or QApplication.activePopupWidget(): return True
        if k==KEYBOARD: return bool(QApplication.activeWindow())
        return bool(QApplication.widgetAt(QCursor.pos()) or w.over_tray())

    def accept(self,k,epoch,kind,*args):
        if self.closed or self.locked or k not in self.active or self.generation[k]!=epoch: return
        contacts=self.contacts[k]
        if kind=="disabled":
            self.broken.add(k)
        elif kind=="scroll":
            if not self.own(k): self.delta=max(-480,min(480,self.delta+args[0]))
        else:
            token,down=args[0],args[-1]
            if down and self.own(k): return
            if not down and token not in contacts: return
            slot=resolve_slot(args[1],self.owner.work.coarse) if k==KEYBOARD else None
            if k==KEYBOARD and not slot: return
            if len(contacts)>=128 and token not in contacts:
                self.broken.add(k)
            else:
                # Preserve a short tap even if released before the next Qt turn.
                contacts[token]=(slot,down,monotonic())
        if not self.pending:
            self.pending=True
            QTimer.singleShot(12 if kind=="scroll" else 0,self.owner,self.flush)

    def flush(self):
        self.pending=False
        if self.closed or self.locked: return
        w=self.owner
        work=w.work
        t=monotonic()*1000
        if self.broken: self.check()
        for k in tuple(self.active):
            for token,(slot,down,stamp) in list(self.contacts[k].items()):
                if k==KEYBOARD:
                    if token not in work.held: work.on_key(token,slot,True,t)
                    if not down: work.on_key(token,slot,False,t)
                else:
                    if token not in work.buttons: work.button(token,True,t)
                    if not down: work.button(token,False,t)
                if not down: self.contacts[k].pop(token,None)
        if self.delta and MOUSE in self.active:
            work.scroll(self.delta,t)
            self.delta=0
        w.request_frame()

    def clear(self):
        self.reset_pressed()
        self.reset_pressed(MOUSE)
        self.owner.work.reset_keys()
        self.owner.work.reset_mouse()

    def check(self):
        w=self.owner
        if self.closed or not w.requested: return
        allowed=self.authorized()
        secure=bool(KEYBOARD in w.requested and getattr(self.backend,"secure",lambda:False)())
        changed=secure!=self.secure
        self.secure=secure
        failed=set(self.broken) if allowed else set(w.requested)
        for k in failed:
            self.status[k]="监听启动失败，请重试" if allowed else "同步未获授权"
            w.error=("键盘" if k==6 else "鼠标")+self.status[k]
            w.requested.discard(k)
            w.suspended.discard(k)
            self.switch(k,False)
        if failed or changed:
            w.update_gear()
            w._render()
            w.sync_panel()
        for k in self.active:
            if any(monotonic()-stamp>=5 for _,_,stamp in self.contacts[k].values()):
                self.reset_pressed(k)
                if k==KEYBOARD: w.work.reset_keys()
                else: w.work.reset_mouse()

    def shutdown(self):
        self.permission_epoch+=1
        self.closed=True
        for k in list(self.active): self.switch(k,False)
