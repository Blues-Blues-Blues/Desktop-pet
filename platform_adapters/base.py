from dataclasses import dataclass
from typing import Callable, Protocol

@dataclass(frozen=True)
class Capabilities:
    ledge: bool=False
    fullscreen: bool=False
    keyboard: bool=False
    mouse: bool=False
    through: bool=True

class Windows(Protocol):
    def list_candidate_windows(self,area): ...
    def read_window(self,window_id): ...
    def read_foreground_window(self,screen): ...

class Monitor(Protocol):
    active:set
    locked:bool
    def available(self): ...
    def reset_pressed(self): ...
    def switch(self,usage,on): ...
    def shutdown(self): ...

@dataclass
class Services:
    caps: Capabilities
    instance: Callable
    windows: Callable[...,Windows]
    monitor: Callable[...,Monitor]
    through: Callable
    configure: Callable=lambda widget,role: None
    listen: Callable=lambda owner: lambda: None

class DesktopOnly:
    def __init__(self,handle,area,screen):
        self.work_area,self.screen_info=area,screen
    def list_candidate_windows(self,area): return []
    def read_window(self,window_id): return None
    def read_foreground_window(self,screen): return None

class NoInput:
    def __init__(self,owner):
        self.active=set()
        self.locked=False
    def available(self): return set()
    def reset_pressed(self): pass
    def shutdown(self): pass
    def switch(self,usage,on):
        if on: raise OSError("此版本暂不支持键鼠同步")
