import sys
from PySide6.QtCore import QObject,QEvent,QTimer

def create_services(platform=None):
    platform=platform or sys.platform
    if platform=="win32":
        from .windows import create
    elif platform=="darwin":
        from .macos import create
    else:
        raise RuntimeError(f"暂不支持当前系统 {platform}，请使用 Windows 或 macOS")
    return create()

class WindowPolicy(QObject):
    def __init__(self,widget,role,services):
        super().__init__(widget)
        self.widget,self.role,self.services=widget,role,services
        widget.installEventFilter(self)
        self.apply()

    def apply(self):
        w=self.widget
        self.services.configure(w,self.role)
        if getattr(w,"click_through",False) and not self.services.through(w,True):
            w.set_click_through(False)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.WinIdChange and obj.isVisible():
            QTimer.singleShot(0,self,self.apply)
        return False

def configure_window(widget,role,services):
    widget.policy=WindowPolicy(widget,role,services)
