import ctypes
import sys
from input_monitor import InputMonitor
from windows_adapter import WindowAdapter
from ..base import Capabilities, Services

class SingleInstance:
    def __init__(self) -> None:
        self.handle = None
        self.already_running = False
        if sys.platform == "win32":
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
            kernel32.CreateMutexW.restype = ctypes.c_void_p
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            self.kernel32 = kernel32
            self.handle = kernel32.CreateMutexW(None, False, "Local\\LittleComet_V1")
            if not self.handle:
                raise OSError(ctypes.get_last_error(), "Could not create application mutex")
            self.already_running = ctypes.get_last_error() == 183

    def close(self) -> None:
        if self.handle:
            self.kernel32.CloseHandle(self.handle)
            self.handle = None



def through(widget,on):
    api=ctypes.windll.user32
    hwnd=ctypes.c_void_p(int(widget.winId()))
    old=api.GetWindowLongW(hwnd,-20)
    api.SetWindowLongW(hwnd,-20,(old|0x80020) if on else (old & ~0x20))
    return bool(api.GetWindowLongW(hwnd,-20)&0x20)==on

def create():
    return Services(Capabilities(True,True,True,True),SingleInstance,WindowAdapter,InputMonitor,through)
