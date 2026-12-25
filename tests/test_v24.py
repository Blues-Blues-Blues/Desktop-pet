import os,sys,tempfile,unittest,subprocess
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from pathlib import Path
from unittest.mock import Mock,patch
from main import PetWindow,PetSettings,PetController,QApplication,Qt
from platform_adapters import create_services
from platform_adapters.macos import SingleInstance
from platform_adapters.base import DesktopOnly,NoInput,Capabilities
from settings import settings_path,load_settings,save_settings

class Platform(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def pet(self):
        s=create_services("darwin")
        s.caps=Capabilities()
        s.windows,s.monitor=DesktopOnly,NoInput
        w=PetWindow(PetController(),PetSettings(),s)
        self.addCleanup(w.quit)
        return w

    def test_factory(self):
        with self.assertRaises(RuntimeError): create_services("linux")
        subprocess.run([sys.executable,"-B","-c","import main,sys;main.create_services('darwin');assert not {'input_monitor','windows_adapter'} & set(sys.modules)"],check=True)

    def test_mac_duplicate_launch(self):
        import main
        with patch.object(main, "QApplication", return_value=self.app), \
             patch.object(main, "create_services") as factory, \
             patch.object(main.QMessageBox, "information") as notice, \
             patch.object(sys, "platform", "darwin"):
            lock = factory.return_value.instance.return_value
            lock.already_running = True
            self.assertEqual(main.main(), 0)
            notice.assert_called_once()
            lock.close.assert_called_once()

    def test_lock(self):
        with tempfile.TemporaryDirectory() as d:
            a=SingleInstance(Path(d))
            b=SingleInstance(Path(d))
            self.assertFalse(a.already_running)
            self.assertTrue(b.already_running)
            b.close()
            a.close()
            c=SingleInstance(Path(d))
            self.assertFalse(c.already_running)
            c.close()

    def test_config(self):
        with patch.object(sys,"platform","darwin"):
            self.assertEqual(settings_path(),Path.home()/"Library/Application Support/LittleComet/settings.json")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"settings.json"
            p.write_text("{")
            self.assertEqual(load_settings(p),PetSettings())
            p.write_text('{"schema_version":1,"character":"huling","size_percent":75,"outfit":"christmas","opacity_percent":70,"mode":"stay","low_power":true,"sleep_after_s":300,"coarse_paws":true,"pomodoro":{"focus_minutes":12,"short_break_minutes":3,"long_break_minutes":8},"saved_position":{"screen_id":"B","horizontal_ratio":0.3}}')
            v=load_settings(p)
            self.assertEqual((v.character,v.size_percent,v.outfit,v.opacity_percent,v.mode.value,v.low_power,v.sleep_after_s,v.coarse_paws,v.pomodoro.focus_minutes,v.pomodoro.short_break_minutes,v.pomodoro.long_break_minutes,v.saved_position.horizontal_ratio),("huling",75,"christmas",70,"stay",True,300,True,12,3,8,0.3))
            save_settings(v,p)
            self.assertEqual(load_settings(p),v)

    def test_disabled(self):
        w=self.pet()
        self.assertFalse(w.fullscreen_timer.isActive())
        self.assertFalse(any(a.isEnabled() for a in w.checks.values()))
        self.assertIn("暂不支持",w.status.text())
        with self.assertRaises(OSError): w.monitor.switch(6,True)
        self.assertFalse(w.windows.list_candidate_windows(None))
        self.assertIsNone(w.windows.read_window(None))
        w.monitor.shutdown()

    def test_recover(self):
        w=self.pet()
        w.tray=Mock()
        w.services.through=Mock(side_effect=[False,True,True,True])
        with patch.object(w,"menu_ready",return_value=True):
            self.assertFalse(w.set_click_through(True))
            self.assertFalse(w.click_through)
            self.assertTrue(w.set_click_through(True))
        with patch.object(w,"menu_ready",return_value=False):
            w.check_menu()
        self.assertFalse(w.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        self.assertTrue(w.recovery.isVisible())

    def test_session(self):
        w=self.pet()
        w.toggle_snowball()
        w.session("sleep",True)
        self.assertFalse(w.timer.isActive())
        self.assertIsNone(w.snowball_window)
        w.session("lock",True)
        w.session("sleep",False)
        self.assertTrue(w.monitor.locked)
        w.set_visible(False)
        w.session("lock",False)
        self.assertFalse(w.controller.visible)
        w.quit()
