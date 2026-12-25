from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QSpinBox
from settings import PomodoroSettings


class PomodoroDialog(QDialog):
    def __init__(self, settings):
        super().__init__()
        self.setWindowTitle("小彗星 · 番茄钟设置")
        form = QFormLayout(self)
        form.setContentsMargins(22, 20, 22, 18)
        form.setSpacing(12)
        self.fields = []
        for title, maximum in (("专注", 90), ("短休", 30), ("长休", 60)):
            spin = QSpinBox()
            spin.setRange(1, maximum)
            spin.setSuffix(" 分钟")
            form.addRow(title, spin)
            self.fields.append(spin)
        self.preview = QLabel()
        form.addRow(self.preview)
        buttons = QDialogButtonBox()
        role = buttons.ButtonRole
        buttons.addButton("恢复默认", role.ResetRole).clicked.connect(lambda: self.fill(PomodoroSettings()))
        buttons.addButton("取消", role.RejectRole).clicked.connect(self.reject)
        self.save = buttons.addButton("保存", role.AcceptRole)
        self.save.setDefault(True)
        self.save.clicked.connect(self.accept)
        form.addRow(buttons)
        for field in self.fields:
            field.valueChanged.connect(self.refresh_preview)
        self.fill(settings)

    def fill(self, settings):
        for field, value in zip(self.fields, (settings.focus_minutes, settings.short_break_minutes,
                                               settings.long_break_minutes)):
            field.setValue(value)
        self.refresh_preview()

    def values(self):
        return PomodoroSettings(*(field.value() for field in self.fields))

    def refresh_preview(self):
        f, s, l = (field.value() for field in self.fields)
        self.save.setEnabled(l >= s)
        self.preview.setText(f"专注 {f} 分钟，短休 {s} 分钟，每 4 段后长休 {l} 分钟"
                             if l >= s else "长休不能短于短休，请调整休息时长。")
