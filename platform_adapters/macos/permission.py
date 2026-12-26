"""Permission requests are only reachable from a user toggle."""
import sys
from threading import Thread,Event
from PySide6.QtWidgets import QMessageBox
from PySide6.QtCore import QTimer,QUrl
from PySide6.QtGui import QDesktopServices

def recheck(w):
    m=w.monitor
    m.check()
    w.error=""
    for k in w.supported:
        m.status[k]="已授权" if m.authorized() else "未获授权"
    w.sync_work_state()

def ask(w,k):
    m=w.monitor
    if m.busy: return False
    title="键盘同步" if k==6 else "鼠标同步"
    m.busy=True
    epoch=m.permission_epoch
    box=QMessageBox(w.panel)
    box.setWindowTitle(title)
    box.setText("开启后会观察其他应用中的"+title[:2]+"操作，仅用于实时动画。键盘动画可能暴露密码输入时的按键位置与节奏。「仅左右爪」仍会显示节奏。不会保存输入。可从菜单栏停止工作。")
    accept=box.addButton("继续",QMessageBox.ButtonRole.AcceptRole)
    cancel=box.addButton("取消",QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel)
    box.exec()
    if box.clickedButton()!=accept or m.closed or epoch!=m.permission_epoch:
        m.busy=False
        return False
    if m.authorized():
        m.busy=False
        return True
    done=Event()
    m.status[k]="正在请求权限"
    def run():
        try: m.backend.request()
        except Exception: pass
        finally: done.set()
    Thread(target=run,daemon=True).start()
    def finish():
        if m.closed or epoch!=m.permission_epoch: return
        if not done.is_set():
            QTimer.singleShot(200,w,finish)
            return
        m.busy=False
        if m.authorized():
            m.status[k]="已授权"
            w.error=""
            w.requested.add(k)
            w._render()
            w.sync_panel()
            return
        m.status[k]="同步未获授权"
        w.error=title+"未获授权"
        w.sync_work_state()
        app="LittleComet" if getattr(sys,"frozen",False) else "启动 Python 的终端、编辑器或 Python（以系统列出的主体为准）"
        notice=QMessageBox(w.panel)
        notice.setWindowTitle(title)
        notice.setText(f"请在「系统设置 → 隐私与安全性 → 输入监控」中检查 {app}。必要时退出重开，再手动开启同步。")
        settings=notice.addButton("打开系统设置",QMessageBox.ButtonRole.ActionRole)
        check=notice.addButton("重新检查",QMessageBox.ButtonRole.ActionRole)
        notice.addButton("取消",QMessageBox.ButtonRole.RejectRole)
        notice.exec()
        if notice.clickedButton()==settings:
            QDesktopServices.openUrl(QUrl("x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent"))
        elif notice.clickedButton()==check: recheck(w)
    QTimer.singleShot(200,w,finish)
    return False
