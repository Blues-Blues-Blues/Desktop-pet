"""Run a real 25-minute Windows Qt interval with isolated in-memory settings."""
import sys
from pathlib import Path
from time import monotonic
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import QApplication, QMenu, QSystemTrayIcon, QIcon, QPixmap, PetWindow, PetSettings, PetController, QTimer, VERSION

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
w = PetWindow(PetController(), PetSettings())
tray = QSystemTrayIcon(QIcon(QPixmap.fromImage(w.frame.image)))
menu = QMenu()
menu.addMenu(w.pom_menu)
tray.setContextMenu(menu)
w.tray = tray
tray.show()
w.set_requested_visible(True)
w.toggle_snowball()
assert w.snowball_window and w.snowball_window.isVisible()
start = monotonic()
w.commands["start"].trigger()
assert w.pomodoro.active_duration_ms == 1500000 and not w.snowball_window
print(VERSION, app.platformName(), tray.isSystemTrayAvailable(), tray.toolTip(), flush=True)
w.set_requested_visible(False)
tray.hide()
def check():
    if w.pomodoro.status == "ready":
        print(VERSION, monotonic()-start, tray.toolTip(), w.pom_status.text(), flush=True)
        app.exit(0 if w.pomodoro.completed_focus_count == 1 and monotonic()-start >= 1500 else 1)
watch = QTimer()
watch.timeout.connect(check)
watch.start(500)
QTimer.singleShot(1530000, lambda: app.exit(2))
sys.exit(app.exec())
