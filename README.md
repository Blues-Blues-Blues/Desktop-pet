# 小彗星 · 桌宠 V2.5.0

小耳朵和壶铃是两只住在电脑桌面上的猫。它们会坐在窗沿看你工作，跟着你敲键盘，也会在换班时碰一下爪子。

**[下载 Mac 测试版 · Apple 芯片](https://github.com/Blues-Blues-Blues/Desktop-pet/raw/main/release/mac-51769055599/LittleComet-2.5.0-arm64.dmg)**　[Mac 安装说明](#macos-测试版)　**[安装小彗星 · Windows x64](release/LittleComet-2.5.0-Setup-x64.exe)**　[下载 V2.5.0 源码](release/LittleComet-2.5.0-source.zip)　[查看验收记录](验收-V2.5.md)

![小耳朵和壶铃从入场、碰爪到交接就位的动作预览](pair.png)

## macOS 测试版

适用于 **Apple 芯片（M 系列）且运行 macOS 15 或更高版本**的 Mac。点开左上角  →「关于本机」可查看芯片和系统版本。暂不支持 Intel Mac。安装包已包含运行环境，无需另装 Python。

### 下载与安装

本文对应修复重复启动报错后的 V2.5.0 测试包（[构建 51769055599](https://github.com/Blues-Blues-Blues/Desktop-pet/actions/runs/51769055599)）。它与初版 DMG 同名，校验值不同，请使用下方链接中的修复版。

1. [下载 LittleComet-2.5.0-arm64.dmg](https://github.com/Blues-Blues-Blues/Desktop-pet/raw/main/release/mac-51769055599/LittleComet-2.5.0-arm64.dmg)。如果已下载同名文件，可核对 [SHA-256 校验文件](release/mac-51769055599/LittleComet-2.5.0-arm64.dmg.sha256) 确认版本。
2. 双击 DMG，把 **LittleComet.app** 拖到 **Applications（应用程序）** 文件夹。复制完成后，在访达侧边栏推出 LittleComet 磁盘映像。
3. 在访达中按 **⇧⌘A** 打开「应用程序」，双击 **LittleComet**。启动后看屏幕顶部菜单栏的猫咪图标，单击即可打开菜单。若提示「小彗星已在运行」，直接使用已有图标。
4. 如果 macOS 提示无法验证开发者，仅在确认来源可信、文件未被篡改后，前往「系统设置 → 隐私与安全性」，找到 LittleComet 对应的「仍要打开」，再确认「打开」。此测试包采用临时签名，未经 Developer ID 签名或 Apple 公证。若提示文件已损坏或将损坏电脑，请停止安装。详见 [Apple 的安全提示说明](https://support.apple.com/zh-cn/102445)。

<details>
<summary>可选：核对本次构建的 SHA-256</summary>

在访达中打开 DMG 所在文件夹。在「终端」输入 `shasum -a 256 `（末尾留一个空格），把 DMG 拖入终端窗口，按回车。输出的第一串字符应与下方一致。若不一致，请勿安装。

```text
c492e031a523ecc8b308723a2e42eb55409acf5f7032810d1307db72e9d852bd
```

</details>

### 第一次和猫咪互动

日常互动和番茄钟无需开启输入监控。下文提到的「菜单」在 Mac 上都可以从顶部猫咪图标打开。

| 想做什么 | 在 Mac 上怎么操作 |
| --- | --- |
| 摸头或移动 | 用鼠标或触控板按住头顶约半秒，再左右轻移。要搬动猫咪，按住身体直接拖动。 |
| 换一只猫 | 选「切换形象」立即切换。想看双猫碰爪，等猫咪在桌面底边停稳后选「换班」。 |
| 开始计时 | 选「番茄钟 → 开始专注」。隐藏猫咪时，倒计时仍会继续。 |
| 找回猫咪 | 先退出全屏，选「显示角色」。仍找不到时选「重置位置」。能看到却点不动时选「恢复互动」。 |
| 退出应用 | 选「退出」。仅关闭设置窗口或隐藏角色，程序仍在运行。 |

### 可选：让猫咪跟着键盘和鼠标动

1. 单击菜单栏猫咪 →「工作模式」，按需勾选「键盘同步」或「鼠标同步」，阅读说明后选「继续」。两项每次启动默认关闭。
2. 若提示未获授权，点「打开系统设置」，或进入「系统设置 → 隐私与安全性 → 输入监控」（Input Monitoring）。按系统列出的名称找到 LittleComet，只在同意它观察其他应用中的输入事件时开启。源码运行时，系统可能列出终端、Python 或编辑器。可随时在此撤销[输入监控权限](https://support.apple.com/zh-cn/guide/mac-help/mchl4cedafb6/mac)。
3. 回到「工作模式 → 重新检查权限」，再手动勾选所需项目。若系统要求重启应用，请从猫咪菜单「退出」后重新打开。若显示「已暂停同步」，先结束专注或换班、显示角色，再检查状态。
4. 输入密码或共享屏幕前，选择「工作模式 → 停止工作」。程序不记录输入文本或按键历史，但动画可能暴露按键位置。「仅左右爪」仍会显示节奏。

### 升级、卸载与测试范围

- **升级与卸载**　先从菜单退出。升级时用新版本替换「应用程序」中的 LittleComet，卸载时将它移到废纸篓。偏好会保留。要彻底重置，可在退出后用访达的 **⇧⌘G** 前往 `~/Library/Application Support/LittleComet/`，备份后移走 `settings.json`。
- **已验证**　上述 GitHub Actions 构建在 macOS 15.8.3 arm64 上通过 127 项自动化测试。挂载 DMG、复制应用并推出镜像后，使用系统 open 命令启动，检测到菜单栏和移动中的角色窗口，应用可正常退出。源码在 Cocoa 下通过菜单动作、形象切换、穿透开关、专注暂停与外部窗口位置读取测试。此结果晚于 [V2.5 验收记录](验收-V2.5.md)。
- **待实机验证**　访达首次打开、菜单栏、触控板、透明置顶、窗沿跟随和权限弹窗仍需人工确认。打包时出现 Carbon 框架加载警告，安全输入期间的自动暂停尚未实测，请主动停止同步。
- **窗口与键位限制**　全屏判断使用[窗口边界](https://developer.apple.com/documentation/coregraphics/cgwindowlistcopywindowinfo%28_%3A_%3A%29)与前台进程，不读取标题或截图。多桌面空间、自动隐藏 Dock 或复杂遮挡可能影响判断，可手动隐藏。Command 与 Control 共用同侧动画键位，Option 对应 Alt，方向键与小键盘共用辅助区。连续按住超过 5 秒可能提前收爪，程序不会根据空闲时长判断设备断连。

## Windows 第一次使用

1. 双击上方安装包，按提示为当前 Windows 用户安装。无需另装 Python 或 PySide6。安装包尚未使用代码签名证书签名。
2. 从开始菜单打开 **Little Comet**。程序只运行一个实例，右键单击任务栏通知区域的猫咪图标即可打开托盘菜单。
3. 等猫咪停稳，按住头顶约半秒。看到它眯眼后，保持按住并左右轻抚。想把猫咪搬到别处，直接拖动身体即可。
4. 在托盘「切换形象」里选择小耳朵或壶铃。想看两只猫碰爪，先把猫咪放回桌面底边，再打开「换班」。

升级前请从托盘选择「退出」，再安装新版。各版本共用应用标识，覆盖安装会沿用已有偏好。可在 Windows「已安装的应用」中卸载。卸载后用户配置仍保留在 `%APPDATA%\LittleComet\settings.json`。

## 和猫咪互动

### 抚摸、击掌与拖动

![两只猫的待机、摸耳朵、蹭手、抬下巴和击掌姿态](touch.png)

| 想做什么 | 操作与反馈 |
| --- | --- |
| 轻点 | 点头顶会眯眼低头，点耳朵会抖耳，点脸颊会歪头，点下巴会抬头。点身体会抬爪并飘出雪花。 |
| 连续抚摸 | 在头顶、耳朵、脸颊或下巴按住 **350 毫秒**后再移动。轻抚约 2 秒开始蹭手，累计 4 秒浮出一次爱心，6 秒后地面上的猫会伏低身体。停手时进度暂停。 |
| 击掌 | 轻点露出的前爪，猫咪会抬起同侧爪子回应。 |
| 看飞机耳 | 1.5 秒内轻点头部三次，触发后需等 8 秒才能再次触发。 |
| 拖动 | 按下后立即移动至少 6 个逻辑像素，或从身体起拖。进入抚摸后要先松手再拖。支持跨屏拖放。 |
| 坐窗沿 | 把猫咪拖到普通窗口标题栏上方松手。它会坐在可用的窗沿上，随窗口移动，快速平移时会伸爪抓稳。失去支撑后会落回桌面底边。 |
| 玩雪球 | 在地面停稳后从菜单选择「玩雪球」，单击出现的雪球，猫咪会追过去扑球。选择「结束玩雪球」或拖起猫咪可提前结束。 |

### 切换形象与双猫换班

- **直接切换**　在菜单「切换形象」或「设置… → 外观 → 形象」选择猫咪，立即生效。通过「装扮」选择无装扮、红围巾、圣诞帽或两件一起穿。切换形象保留配饰。
- **动画换班**　地面待机或坐稳后选择「换班 → 指定接班形象」或「随机换班」。目前只有两只猫，两种方式都会请另一只来接班。
- **交接过程**　接班猫探头、小跑过来，两只猫对视碰爪，再交错离开和就位。标准交接约 3.8 秒，空间不足时改为约 0.9 秒的原地淡入淡出。新猫就位后才会保存选择。中途可在「换班」菜单取消。

[查看普通模式实机画面](evidence/2.5/native-normal.png) · [低功耗模式实机画面](evidence/2.5/native-low.png) · [两只猫的装扮与大小对照](characters-48.png)

### 自由活动与作息

默认「自由活动」下，猫咪会短距离巡走、坐下、伸懒腰和打盹。在地面坐稳约 8 秒后，还有机会踩奶或把爪子揣起来。切换到「原地待着」可停止巡走，仍能摸头和拖动。

工作模式下，猫咪空闲约 10 秒会张望，30 秒舔爪，60 秒打哈欠，默认 2 分钟入睡。睡着后偶尔会动耳尖或爪子。再次使用已同步的设备就能唤醒它。设置中可改为 5 分钟、10 分钟或关闭自动睡眠。

[日常动作预览](daily.png) · [键鼠同步预览](work-preview.png) · [双向交接与工作姿态](handover.png)

## 陪你工作

### 键盘与鼠标同步

在 Mac 上单击菜单栏猫咪，在 Windows 上右键单击托盘图标，打开「工作模式」，按需开启「键盘同步」或「鼠标同步」。首次开启需要确认。猫咪会跟随你的操作敲迷你键盘、握鼠标或拨动滚轮。退出程序后两项都会关闭。

> **输入隐私**　开启键盘同步后，其他应用中的物理按键也会触发动画，包括输入密码时。程序不保存输入内容或按键历史。「仅左右爪」隐藏具体键位，仍能看出操作节奏。输入敏感信息或共享屏幕前，可选「工作模式 → 停止工作」。

专注及暂停专注、隐藏、全屏避让、拖动、玩雪球和换班期间会暂挂同步。回到可工作状态后，按当前勾选恢复。

### 番茄钟

1. 选择「番茄钟 → 开始专注」。默认专注 **25 分钟**，猫咪会安静陪伴。仍可抚摸，专注期间省略爱心。隐藏角色或全屏避让不会中断倒计时。
2. 到点后从菜单手动开始下一段。前三次专注后各短休 **5 分钟**，第四次后长休 **15 分钟**。休息开始时，空闲的猫咪会伸懒腰或打哈欠。
3. 「暂停」冻结剩余时间，「继续」接着倒数。「结束本段」重置当前段，保留已完成次数。完成长休后开始新一轮。退出程序会清空计时与本轮次数，不保存专注历史。

在「番茄钟 → 设置…」可将专注设为 1–90 分钟、短休设为 1–30 分钟、长休设为 1–60 分钟。长休不能短于短休。新时长从下一次开始计时生效。

## 设置与常见问题

菜单中的「设置…」可调节大小（75%、100%、125%）、透明度、活动模式、低功耗和点击穿透。大小、装扮、形象、活动模式、最近拖放的位置及番茄钟时长会保留。

| 遇到的情况 | 可以这样处理 |
| --- | --- |
| 找不到猫咪 | 从菜单选择「显示角色」，或选择「重置位置」移到主屏右下方。只想暂时收起时选「隐藏角色」。 |
| 全屏时消失 | 角色所在屏幕的前台应用进入全屏时会自动避让，退出全屏后恢复。避让期间手动隐藏过的角色会保持隐藏。普通最大化窗口和另一屏全屏不会触发。 |
| 摸不到或拖不动 | 在菜单中选「恢复互动」关闭完全点击穿透。完全穿透仅本次启动有效。正常模式下，角色周围的透明区域仍可点击下方窗口。 |
| 换班选项不可用 | 查看「换班」菜单中的原因。松开鼠标，把猫咪放回地面，等当前动作结束。专注暂停期间也不能换班。 |
| 键鼠同步没有反应 | 查看「工作模式」首行的状态。设备重新连接后，可以关闭对应同步项再开启。 |
| 想完全关闭程序 | 在托盘或菜单栏选择「退出」。关闭设置窗口只会收起面板。 |

## 从源码运行

### macOS 运行与打包

在 Mac 项目根目录用 Python 3.14 执行以下命令。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
.venv/bin/python -B -m unittest discover -s tests
# 构建测试镜像
.venv/bin/python -m pip install -r requirements-build.txt
bash build_mac.sh
```

两端使用 `assets.txt` 核对素材。Mac 构建脚本生成的测试镜像位于 `release/`。本次云端构建使用[独立分支上的工作流](https://github.com/Blues-Blues-Blues/Desktop-pet/blob/a6a22189a1c427c5f0de18e5485d961e81eadc3e/.github/workflows/build.yml)，没有自动发布 Release。

### Windows 运行环境

使用 Windows x64、Python 和 PySide6 Qt Widgets。以下 PowerShell 命令在项目根目录执行。当前开发环境使用 Python 3.14.3，依赖版本见 [requirements.txt](requirements.txt)。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### Windows 测试与动作预览

```powershell
.\.venv\Scripts\python.exe main.py --check-art
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B tools\preview_touch.py
.\.venv\Scripts\python.exe -B tools\preview_daily.py
```

- `--check-art` 执行离线绘制检查，成功时退出码为 0。两个预览脚本分别生成 `touch.png` 和 `daily.png`、`pair.png`。
- `tools/preview_characters.py` 和 `tools/preview_work.py` 可重新生成形象与工作预览。`tools/preview_v11.py` 和 `tools/preview_v15.py` 保留早期动作检查。
- Windows 实机脚本会影响桌面显示。`tools/check_pair.py` 显示测试角色并采样双向换班，`tools/check_desktop.py` 短暂打开测试窗和全屏窗口，`tools/check_focus.py` 运行一段真实的 25 分钟专注。

[V2.5 验收记录](验收-V2.5.md)覆盖 Windows 11 x64 单屏 150% 缩放下的换班和覆盖升级。混合缩放双屏、拔屏、干净系统安装、真实编辑器输入和物理鼠标操作手感仍待人工验证。装扮边缘的触摸区域为近似值。

### 构建 Windows 安装包

准备 64 位 Python 环境和 [Inno Setup 6](https://jrsoftware.org/isdl.php)，在已创建 `.venv` 的项目根目录执行以下命令。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

[build.ps1](build.ps1) 先检查素材，再通过 PyInstaller 和 [installer.iss](installer.iss) 生成安装包，输出到 `release/`。

### 代码导航

| 功能 | 主要文件 |
| --- | --- |
| 窗口、托盘、配置 | `main.py`、`companion.py`、`settings.py`、`settings_dialog.py` |
| 角色行为与抚摸 | `pet_core.py`、`ambient.py`、`petting.py`、`touch_art.py` |
| 形象与素材 | `pet_art.py`、`huling_art.py`、`assets/portraits/`、`assets/huling/` |
| 换班与雪球 | `shift_controller.py`、`shift_window.py`、`snowball_window.py` |
| 工作同步与番茄钟 | `input_monitor.py`、`work_controller.py`、`work_art.py`、`pomodoro.py`、`pomodoro_dialog.py` |
| 窗沿、多屏与全屏 | `windows_adapter.py`、`screen_utils.py`、`fullscreen.py` |

## V2.5 额外验证

在项目根目录用虚拟环境执行 `python -B tools/check_v25.py` 可运行两档加速循环。加上 `--minutes 30` 可在每档额外观察半小时。脚本使用模拟订阅、模拟全屏和无界面 Qt，按进程读取 CPU 累计秒数和常驻内存。真实系统的功耗、触控板、菜单和权限仍须在目标机单独验证。

## 版本与验收记录

[开发要求与验收标准](要求.md) 按版本列出设计目标。各版实际验证范围见下表。V1.9 系列采用双猫交接版 V1.9.1，早期 V1.9.0 使用装扮交接。

| 版本 | 主要变化 |
| --- | --- |
| [V2.5.0](验收-V2.5.md) | Mac 窗沿、全屏和可选同步测试版 |
| [V2.4.0](验收-V2.4.md) | Mac 基础测试版 |
| [V2.3.0](验收-V2.3.md) | 日常动作与双猫换班升级 |
| [V2.1.0](验收-V2.1.md) | 连续抚摸与分区互动 |
| [V2.0.0](验收-V2.0.md) | 作息、设置与低功耗 |
| [V1.9.1](验收-V1.9.md) | 双猫交接 |
| [V1.8.0](验收-V1.8.md) | 双形象切换 |
| [V1.7.0](验收-V1.7.md) | 鼠标同步 |
| [V1.6.0](验收-V1.6.md) | 键盘同步 |
| [V1.5.0](验收-V1.5.md) | 休息陪伴动作 |
| [V1.4.0](验收-V1.4.md) | 自定义计时时长 |
| [V1.3.0](验收-V1.3.md) | 番茄钟 |
| [V1.2.0](验收-V1.2.md) | 雪球与全屏避让 |
| [V1.1.0](验收-V1.1.md) | 摸头、窗沿平衡与装扮 |
