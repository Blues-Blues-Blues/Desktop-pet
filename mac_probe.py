import sys, subprocess, time, traceback
from pathlib import Path
import AppKit as A, Quartz as Q
def bounds(pid):
    return [dict(x[Q.kCGWindowBounds]) for x in Q.CGWindowListCopyWindowInfo(1,0) if x[Q.kCGWindowOwnerPID]==pid]
if sys.argv[1]=='packaged':
    path=Path.home()/'Applications/LittleComet.app'
    subprocess.run(['codesign','--verify','--deep','--strict',path],check=True)
    subprocess.run(['open',path],check=True)
    time.sleep(6)
    apps=A.NSRunningApplication.runningApplicationsWithBundleIdentifier_('io.github.blues-blues-blues.LittleComet')
    print('PROBE apps',len(apps))
    if not apps:
        subprocess.run([path/'Contents/MacOS/LittleComet'],timeout=10,check=True)
        raise RuntimeError('launch failed')
    app=apps[0]
    try:
        pid=app.processIdentifier()
        for _ in range(3):
            print('PROBE windows',pid,bounds(pid))
            assert any(b['Width']>=70 and b['Height']>=70 for b in bounds(pid))
            time.sleep(3)
    finally:
        app.terminate()
        for _ in range(30):
            A.NSRunLoop.currentRunLoop().runUntilDate_(A.NSDate.dateWithTimeIntervalSinceNow_(0.1))
            if app.isTerminated(): break
        print('PROBE terminated',app.isTerminated())
        if not app.isTerminated(): app.forceTerminate()
    sys.exit()
import main as m
from PySide6.QtTest import QTest
from platform_adapters.macos import native
from platform_adapters.macos.windows import QuartzSource
from platform_adapters.macos.input_monitor import QuartzTap
wait=QTest.qWait
errors=[]
def fail(*args):
    traceback.print_exception(*args)
    errors.append(1)
sys.excepthook=fail
if sys.argv[1]=='host':
    app=m.QApplication([])
    A.NSApplication.sharedApplication().setActivationPolicy_(A.NSApplicationActivationPolicyRegular)
    win=m.QWidget()
    win.setGeometry(100,360,510,180)
    win.show()
    for line in sys.stdin:
        if line.strip()=='move':win.move(win.x()+32,win.y()+15)
        if line.strip()=='hide':win.hide()
        wait(240)
        print('ready')
    sys.exit()
def check():
    try:
        w=next(w for w in m.QApplication.topLevelWidgets() if isinstance(w,m.PetWindow))
        n=native(w)
        print('PROBE desktop',m.QApplication.platformName(),w.isVisible(),n.isVisible(),w.tray.isVisible(),w.tray.isSystemTrayAvailable(),n.hidesOnDeactivate(),n.hasShadow())
        assert m.QApplication.platformName()=='cocoa' and n.isVisible() and w.tray.isVisible()
        print('PROBE services',type(w.windows),type(w.monitor),len(list(QuartzSource().rows())),type(QuartzTap().secure))
        assert not w.monitor.active
        menu={a.text():a for a in w.tray.contextMenu().actions()}
        print('PROBE menu',list(menu))
        for label,visible in [('隐藏角色',False),('显示角色',True)]:
            menu[label].trigger(); wait(350); assert w.isVisible()==visible
        menu['重置位置'].trigger(); wait(250)
        for key,size in [('comet',75),('huling',125)]:
            w.set_character(key); w.set_size_percent(size); wait(300)
            assert w.effective_character==key
            assert w.grab().save('probe-'+key+'.png')
            print('PROBE character',key,w.size(),m.load_settings().character)
        w.set_click_through(True); wait(250)
        print('PROBE pass through',native(w).ignoresMouseEvents())
        assert native(w).ignoresMouseEvents()
        menu['恢复互动'].trigger(); wait(250)
        assert not native(w).ignoresMouseEvents()
        w.pom_command('start');wait(300)
        assert w.controller.focus_active
        w.pom_command('pause');wait(200)
        print('PROBE focus',vars(w.pomodoro))
        assert w.pomodoro.status=='paused'
        w.pom_command('stop')
        child=subprocess.Popen([sys.executable,'-u',__file__,'host'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        try:
            def send(cmd):
                print(cmd,file=child.stdin,flush=True)
                assert child.stdout.readline().strip()=='ready'
                wait(350)
            send('show')
            print('PROBE host',bounds(child.pid))
            rows=w.windows.list_candidate_windows(w.controller.work_area)
            print('PROBE candidates',rows)
            first=next(x for x in rows if x.window_id.process_id==child.pid)
            send('move')
            second=w.windows.read_window(first.window_id)
            print('PROBE moved',second)
            assert second.bounds.left-first.bounds.left==32 and second.bounds.top-first.bounds.top==15
            send('hide')
            assert w.windows.read_window(first.window_id) is None
        finally:
            child.terminate()
            child.wait(5)
        menu['退出'].trigger()
        print('PROBE exit')
    except BaseException:
        fail(*sys.exc_info())
        m.QApplication.quit()
old=m.PetWindow.check_menu
def hook(self):
    old(self)
    if not hasattr(self,'probe'):
        self.probe=True
        m.QTimer.singleShot(1300,check)
m.PetWindow.check_menu=hook

result=m.main()
assert not errors and result==0
print('PROBE success')

