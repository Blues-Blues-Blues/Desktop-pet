from dataclasses import replace
from PySide6.QtWidgets import (QDialog,QTabWidget,QWidget,QFormLayout,QComboBox,
                               QCheckBox,QVBoxLayout,QPushButton,QSpinBox)
from PySide6.QtCore import QSignalBlocker
from settings import CHARACTERS, OUTFITS
from pet_core import PetMode

class Panel(QDialog):
    def __init__(self,w):
        super().__init__()
        self.setWindowTitle('小彗星 · 设置')
        self.setMinimumWidth(350)
        self.w=w
        self.controls={}
        outer=QVBoxLayout(self)
        tabs=QTabWidget()
        outer.addWidget(tabs)
        def page(name):
            widget=QWidget()
            tabs.addTab(widget,name)
            layout=QFormLayout(widget)
            layout.setSpacing(14)
            return layout
        def combo(key,label,choices,callback):
            box=QComboBox()
            for v,text in choices.items():
                box.addItem(text,v)
            box.activated.connect(lambda i:callback(box.itemData(i)))
            self.controls[key]=box
            form.addRow(label,box)
        def check(key,title,callback):
            box=QCheckBox(title)
            self.controls[key]=box
            box.clicked.connect(callback)
            form.addRow(box)
        form=page('外观')
        combo('size_percent','大小',{n:f'{n}%' for n in (75,100,125)},w.set_size_percent)
        combo('character','形象',CHARACTERS,w.set_character)
        combo('outfit','装扮',OUTFITS,w.set_outfit)
        opacity=QSpinBox()
        opacity.setRange(40,100)
        opacity.setSuffix('%')
        opacity.setKeyboardTracking(False)
        opacity.valueChanged.connect(lambda n:self.pref(opacity_percent=n))
        self.controls['opacity_percent']=opacity
        form.addRow('不透明度',opacity)
        form=page('陪伴')
        combo('mode','活动模式',{PetMode.ROAM.value:'自由活动',PetMode.STAY.value:'原地待着'},lambda v:w.set_mode(PetMode(v)))
        check(6,'键盘同步 · 仅本次',lambda on:w.toggle_source(6,on))
        check(2,'鼠标同步 · 仅本次',lambda on:w.toggle_source(2,on))
        check('coarse_paws','仅左右爪',lambda on:w.toggle_source(0,on))
        combo('sleep_after_s','空闲后睡眠',{120:'2 分钟',300:'5 分钟',600:'10 分钟',0:'关闭'},lambda v:self.pref(sleep_after_s=v))
        for k in (2,6):
            self.controls[k].setEnabled(k in w.supported)
        self.controls["coarse_paws"].setEnabled(6 in w.supported)
        self.controls["sleep_after_s"].setEnabled(bool(w.supported))
        if not w.supported:
            form.addRow("此版本暂不支持键鼠同步")
        if not w.services.caps.ledge:
            form.addRow("目前只能停在桌面底边，可从菜单栏手动隐藏")
        form=page('常规')
        check('low_power','低功耗模式',lambda on:self.pref(low_power=on))
        check('click_through','完全点击穿透 · 仅本次',w.set_click_through)
        b=QPushButton('番茄钟设置…')
        b.clicked.connect(w.open_pomodoro_settings)
        form.addRow(b)
        if w.level<20:
            tabs.setTabVisible(2,False)
            for key in ('opacity_percent','sleep_after_s'):
                box=self.controls[key]
                box.parentWidget().layout().setRowVisible(box,False)

    def pref(self,**changes):
        w=self.w
        w._persist(replace(w.settings,**changes))
        w.setWindowOpacity(w.settings.opacity_percent/100)
        if w.gear:
            w.gear.setWindowOpacity(w.windowOpacity())
        w._render()

    def sync(self):
        w=self.w
        for key,b in self.controls.items():
            value=(key in w.requested if isinstance(key,int) else w.click_through
                   if key=='click_through' else getattr(w.settings,key))
            with QSignalBlocker(b):
                if isinstance(b,QComboBox):
                    b.setCurrentIndex(b.findData(value.value if key=='mode' else value))
                elif isinstance(b,QSpinBox):
                    b.setValue(value)
                else:
                    b.setChecked(value)
        self.controls['outfit'].setEnabled(not w.shift)
        self.sync_character(w.effective_character)

    def sync_character(self,key):
        box=self.controls['character']
        if box.currentData()!=key:
            with QSignalBlocker(box):
                box.setCurrentIndex(box.findData(key))
        box.setEnabled(self.w.can_switch_character())

