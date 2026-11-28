# Windows 桌宠 V0.2

原创占位角色“小彗星”，使用 Python 和 PySide6 Qt Widgets 绘制，无外部图片素材。

## 启动

在 Windows PowerShell 中运行（已安装 PySide6 时可直接运行最后一行）：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

左键单击角色会看到抬手；按住并移动至少 6 个逻辑像素可拖起，松手后下落。托盘右键菜单可显示、隐藏和退出；双击托盘图标也可显示。首版只处理主显示器。

V0.2 默认“自由活动”：角色等待 4–8 秒后短距离走动、坐下，并轮流伸懒腰和打盹。待机或坐姿时，鼠标靠近会转头。托盘可切换到“原地待着”；该模式保留点击、拖动和落地。隐藏再显示后保留当前模式，并从待机重新计时。

窗口每帧按角色实际不透明像素设置原生窗口遮罩，透明位置在窗口命中区域之外，鼠标事件由 Windows 直接交给下方窗口。角色控制在 `pet_core.py`，绘制与帧在 `pet_art.py`，Qt 窗口和托盘在 `main.py`。

## 检查

```powershell
python -m unittest discover -s tests -v
python -m compileall -q main.py pet_art.py pet_core.py
```

桌面交互、动画观感、透明区域对下方应用的点穿和托盘行为必须在真实 Windows 图形桌面手动验收。V0.2 的无人操作周期约需持续观察两轮。
