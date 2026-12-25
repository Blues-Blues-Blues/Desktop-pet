"""Read-only Windows Raw Input, scoped to an explicitly enabled animation."""
import ctypes as C
import os
import struct
from time import monotonic
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QCursor
from PySide6.QtCore import QTimer
from keyboard_layout import resolve_slot
from ctypes.wintypes import MSG

class Device(C.Structure):
    _fields_=[('page',C.c_ushort),('usage',C.c_ushort),('flags',C.c_uint),('window',C.c_void_p)]

class InputMonitor(QWidget):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.active=set()
        self.generation=0
        self.enabled_at={}
        self.tokens={}
        self.locked=False
        self.api=None
        if os.name=='nt' and QApplication.platformName()=='windows':
            self.api=C.windll.user32
            self.api.GetForegroundWindow.restype=C.c_void_p
            self.wts=C.windll.wtsapi32
            self.registered=self.wts.WTSRegisterSessionNotification(C.c_void_p(int(self.winId())),0)

    def switch(self,usage,on):
        if on==(usage in self.active):
            return
        if not self.api or not self.registered:
            raise OSError('Windows 输入或锁屏通知不可用')
        dev=Device(1,usage,0x2100 if on else 1,int(self.winId()) if on else None)
        if not self.api.RegisterRawInputDevices(C.byref(dev),1,C.sizeof(dev)):
            raise OSError('设备注册失败')
        if on:
            self.active.add(usage)
            self.enabled_at[usage]=C.windll.kernel32.GetTickCount()
        else:
            self.active.remove(usage)
            self.generation+=1
            if usage==6:
                self.tokens.clear()

    def reset_pressed(self):
        self.tokens.clear()

    def shutdown(self):
        for u in list(self.active):
            self.switch(u,False)
        if self.api and self.registered:
            self.wts.WTSUnRegisterSessionNotification(C.c_void_p(int(self.winId())))
        self.deleteLater()

    def nativeEvent(self,kind,ptr):
        msg=MSG.from_address(int(ptr))
        if msg.message==0x2B1 and msg.wParam in (7,8):
            self.locked=msg.wParam==7
            self.owner.lock_changed()
        elif msg.message==0xfe and self.active:
            self.tokens.clear()
            self.owner.device_change(msg.wParam==2)
        elif msg.message==0xff and self.active:
            try:
                self.consume(msg.lParam,self.generation)
            except (OSError,ValueError,struct.error):
                self.owner.failed()
        return False,0

    def consume(self,handle,generation):
        raw=C.create_string_buffer(128)
        length=C.c_uint(128)
        offset=8+2*C.sizeof(C.c_void_p)
        size=self.api.GetRawInputData(C.c_void_p(handle),0x10000003,raw,C.byref(length),offset)
        if size<offset:
            raise OSError()
        kind=struct.unpack_from('I',raw)[0]
        usage={0:2,1:6}.get(kind)
        if usage not in self.active or generation!=self.generation:
            return
        if C.c_int32(self.api.GetMessageTime()-self.enabled_at[usage]).value<0:
            return
        w=self.owner.work
        now=monotonic()*1000
        pid=C.c_uint()
        self.api.GetWindowThreadProcessId(C.c_void_p(self.api.GetForegroundWindow()),C.byref(pid))
        own=pid.value==os.getpid() or QApplication.activePopupWidget() is not None
        if usage==6:
            scan,flags=struct.unpack_from('HH',raw,offset)
            code=scan+(256 if flags&2 else 0)
            slot=resolve_slot(code,w.coarse)
            if not slot:
                return
            key=(struct.unpack_from('P',raw,8)[0],code)
            if flags&1:
                token=self.tokens.pop(key,None)
            elif not own:
                token=self.tokens.setdefault(key,object())
            else:
                return
            if token:
                w.on_key(token,slot,not flags&1,now)
        else:
            flags,delta=struct.unpack_from('Hh',raw,offset+4)
            own=own or QApplication.widgetAt(QCursor.pos()) is not None or self.owner.over_tray()
            for i in (0,1):
                if flags&(1<<(2*i)) and not own:
                    w.button(i,True,now)
                if flags&(2<<(2*i)):
                    w.button(i,False,now)
            if flags&0x400 and not own:
                w.scroll(delta,now)
        self.owner.request_frame()


    def available(self):
        class Entry(C.Structure):
            _fields_=[('handle',C.c_void_p),('kind',C.c_uint)]
        count=C.c_uint()
        get=self.api.GetRawInputDeviceList
        get(None,C.byref(count),C.sizeof(Entry))
        entries=(Entry*count.value)()
        if get(entries,C.byref(count),C.sizeof(Entry))<0:
            return set()
        return {2 if e.kind==0 else 6 for e in entries if e.kind<2}
