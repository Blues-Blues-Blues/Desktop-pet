from PySide6.QtCore import QLockFile,Qt
from PySide6.QtWidgets import QApplication
from settings import settings_path
from ..base import Services,Capabilities,DesktopOnly,NoInput

class SingleInstance:
    def __init__(self,folder=None):
        folder=folder or settings_path().parent
        folder.mkdir(parents=True,exist_ok=True)
        self.lock=QLockFile(str(folder/"LittleComet.lock"))
        self.lock.setStaleLockTime(0)
        self.already_running=not self.lock.tryLock(0)
        if self.already_running and self.lock.error()!=QLockFile.LockError.LockFailedError:
            raise OSError(f"无法写入 {folder}，请检查目录权限与剩余空间")
    def close(self):
        if self.lock.isLocked(): self.lock.unlock()

def native(widget):
    import objc
    return objc.objc_object(c_void_p=int(widget.winId())).window()

def configure(widget,role):
    if role=="dialog" or QApplication.platformName()!="cocoa": return
    widget.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
    widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    widget.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint,True)
    try:
        import AppKit
        window=native(widget)
    except (ImportError,AttributeError,TypeError):
        return
    window.setHasShadow_(False)
    window.setHidesOnDeactivate_(False)
    # Join ordinary desktops without requesting a full-screen auxiliary window.
    behavior=window.collectionBehavior()
    behavior &= ~(AppKit.NSWindowCollectionBehaviorMoveToActiveSpace |
                  AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary)
    window.setCollectionBehavior_(behavior | AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces)
    if role in ("visitor","paint"): window.setIgnoresMouseEvents_(True)

def through(widget,on):
    window=native(widget)
    window.setIgnoresMouseEvents_(on)
    return bool(window.ignoresMouseEvents())==on

def listen(owner):
    if QApplication.platformName()!="cocoa": return lambda: None
    try:
        import AppKit as A
    except ImportError:
        return lambda:None
    workspace=A.NSWorkspace.sharedWorkspace().notificationCenter()
    distributed=A.NSDistributedNotificationCenter.defaultCenter()
    tokens=[]
    def watch(center,name,callback):
        def dispatch(note):
            if not owner._quitting: callback()
        try:
            token=center.addObserverForName_object_queue_usingBlock_(name,None,A.NSOperationQueue.mainQueue(),dispatch)
        except Exception:
            return
        tokens.append((center,token))
    for center,start,end,kind in [
        (workspace,A.NSWorkspaceWillSleepNotification,A.NSWorkspaceDidWakeNotification,"sleep"),
        (workspace,A.NSWorkspaceSessionDidResignActiveNotification,A.NSWorkspaceSessionDidBecomeActiveNotification,"session"),
        (distributed,"com.apple.screenIsLocked","com.apple.screenIsUnlocked","lock")]:
        watch(center,start,lambda k=kind:owner.session(k,True))
        watch(center,end,lambda k=kind:owner.session(k,False))
    watch(workspace,A.NSWorkspaceActiveSpaceDidChangeNotification,owner._screens_changed)
    def close():
        while tokens:
            center,token=tokens.pop()
            center.removeObserver_(token)
    return close

def create():
    windows,monitor=DesktopOnly,NoInput
    try:
        import Quartz,AppKit
        from .windows import Windows
        if hasattr(Quartz,"CGWindowListCopyWindowInfo"): windows=Windows
        from .input_monitor import Monitor
        if hasattr(Quartz,"CGEventTapCreate"): monitor=Monitor
    except (ImportError,OSError):
        pass
    edges=windows is not DesktopOnly
    sync=monitor is not NoInput
    return Services(Capabilities(edges,edges,sync,sync),SingleInstance,windows,monitor,through,configure,listen)
