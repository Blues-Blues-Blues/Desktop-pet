# Windows 桌宠 V0.3

原创占位角色“小彗星”，使用 Python 和 PySide6 Qt Widgets 绘制，无外部图片素材。
目标是作为圣诞节的礼物，为用户带来一些快乐和温暖，有圣诞氛围的互动。

## 启动

在 Windows PowerShell 中运行（已安装 PySide6 时可直接运行最后一行）：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

左键单击角色会看到抬手；按住并移动至少 6 个逻辑像素可拖起，松手后下落。托盘右键菜单可显示、隐藏和退出；双击托盘图标也可显示。首版只处理主显示器。

V0.2 默认“自由活动”：角色等待 4–8 秒后短距离走动、坐下，并轮流伸懒腰和打盹。待机或坐姿时，鼠标靠近会转头。托盘可切换到“原地待着”；该模式保留点击、拖动和落地。隐藏再显示后保留当前模式，并从待机重新计时。

V0.3 可将角色拖到普通应用窗口的标题栏上方松手。它下落到可见窗沿后缓冲并保持坐姿；移动或缩放窗口时跟随。承载窗口最小化、关闭、隐藏、最大化或失去可用窗沿时，角色从当前位置落回工作区底边。拖动中意外失去鼠标捕获也只落回工作区底边。窗沿查询仅支持主显示器上的普通顶层窗口。

窗口每帧按角色实际不透明像素设置原生窗口遮罩，透明位置在窗口命中区域之外，鼠标事件由 Windows 直接交给下方窗口。角色控制在 `pet_core.py`，绘制与帧在 `pet_art.py`，Qt 窗口和托盘在 `main.py`，只读 Win32 窗口查询在 `windows_adapter.py`。

## 检查

```powershell
python -m unittest discover -s tests -v
python -m compileall -q main.py pet_art.py pet_core.py windows_adapter.py
```

V0.3 的真实窗口识别、移动和缩放跟随、100% 及非 100% 缩放对齐、透明区域点穿和托盘操作必须在 Windows 图形桌面手动验收。
