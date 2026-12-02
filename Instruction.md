# 第一次上机：让 MicroDuck 在校园路口完成一次投递

准备一台 64 位 Windows 电脑或 Mac。Windows 使用下面的 PowerShell 步骤；Mac 可直接按下面的终端步骤操作。第一次上机的目标是亲自跑出一段录像，然后从录像和记录中找出三件事：鸭子何时停稳、何时越线、收件方何时确认。课堂使用桌面比例场景，以电子回执代表交件。

课堂上跟做迎新指路时，打开[课堂 PPT](docs/slides/MicroDuck_校园仿真上机课.pptx)，使用 `--task welcome --seed 100`。本文另外演示停靠和路口礼让。收到课程 ZIP 的同学请先完整解压，进入能看到 `campus.py` 的项目目录，从创建虚拟环境开始。

## 获取课程文件

以下 Windows 和 macOS 命令默认从 [GitCode 国内入口](https://gitcode.com/jaxon_z/microduck-class) 下载。也可以使用 [GitHub](https://github.com/jaxon-zhou/microduck-class)，把下方克隆命令换成 `git clone https://github.com/jaxon-zhou/microduck-class.git`。只需下载一次。

## macOS 从零启动

1. 打开「终端」，运行 `git --version`。如果系统提示安装命令行开发工具，完成安装。安装 [Python 3.12 的 macOS 安装包](https://www.python.org/downloads/release/python-31210/)，重新打开终端，运行 `python3.12 --version`。
2. 复制下面的命令。前三行克隆仓库、进入项目、创建独立环境。已有仓库的同学从项目目录开始。

```bash
git clone https://gitcode.com/jaxon_z/microduck-class.git
cd microduck-class
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r requirements-video.txt
./.venv/bin/python campus.py --task dock --seed 100
./.venv/bin/mjpython campus_live.py --task dock --seed 100
```

图形窗口（包括 `campus.py --viewer`）用 MuJoCo 自带的 `mjpython` 启动；无窗口打分用普通 Python。可按 `P` 暂停、`R` 重跑。没有 Home 键时用 Fn + 左方向键。Apple 芯片请使用原生 arm64 Python；Intel Mac 的依赖文件会选有 x86_64 安装包的 MuJoCo 3.3.7。硬件与版本验证范围见[实测记录](examples/campus/README.md)。

## 1. 安装 Git 和 Python

1. 从 [Git for Windows](https://git-scm.com/install/windows) 下载安装程序，按默认选项完成安装。Git 用于复制和更新课程文件。
2. 安装 64 位 Python 3.12。已有 3.12 的同学可直接检查版本。新安装可从 [Python 3.12.10 下载页](https://www.python.org/downloads/release/python-31210/) 的 Files 中选择 **Windows installer (64-bit)**，保留 Python Launcher，并勾选添加到 PATH。
3. 从开始菜单打开一个新的 **PowerShell** 窗口。下面的代码块可以逐行复制，每行按一次回车。不要复制窗口提示符 `PS C:\...>`。

```powershell
git --version
py -3.12 --version
```

应该分别看到 Git 的版本号和 `Python 3.12.x`。如果提示找不到命令，先关闭并重新打开 PowerShell，再检查相应软件是否安装成功。

有些电脑用 Anaconda 安装 Python，`py -3.12` 可能提示找不到版本。在对应的 Anaconda Prompt 中运行 `python --version`；若显示 3.12.x，第 3 步第一行可改用 `python -m venv .venv`。其余命令仍指向同一套课程环境。

## 2. 下载课程仓库

下面把仓库放在你的 Windows 用户目录。公开仓库可以直接下载，无需登录。

```powershell
cd $HOME
git clone https://gitcode.com/jaxon_z/microduck-class.git
cd microduck-class
dir campus.py
```

看到 `campus.py` 表示位置正确。以后每次重新打开 PowerShell，先输入 `cd "$HOME\microduck-class"`。如果机器上已经克隆过仓库，在项目目录运行 `git status`；工作区干净时用 `git pull --ff-only` 更新。已有作业改动的同学先保存自己的版本。

网络无法完成 clone 时，可从仓库网页下载 ZIP，或向助教领取课程压缩包，解压后打开能看到 `campus.py` 的目录，在资源管理器地址栏输入 `powershell` 并按回车，从下一步继续。

## 3. 创建课程环境

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-video.txt
.\.venv\Scripts\python.exe -c "import mujoco, numpy, PIL, imageio_ffmpeg; print('OK', mujoco.__version__)"
```

看到 `OK 4.0.1` 即可继续。后面的命令直接调用课程环境内的解释器，无需激活环境、修改 PowerShell 执行策略或安装 CUDA。只做无画面评测的同学也可以安装 `requirements.txt`。

**教室网络慢时**，教师可提前在同为 64 位 Windows、Python 3.12 的联网电脑上运行 `py -3.12 -m pip download --only-binary=:all: -r requirements-video.txt -d wheels`，把整个 `wheels` 文件夹发给同学。学生将它放到仓库根目录后，可改用 `.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheels -r requirements-video.txt` 安装。

## 4. 跑第一局，再看全过程

```powershell
.\.venv\Scripts\python.exe campus.py --task crossing --seed 100 --out runs/first
.\.venv\Scripts\python.exe campus.py --task crossing --seed 100 --video --out runs/my-video
Start-Process .\runs\my-video\crossing-100.mp4
```

第一条只计算成绩；第二条用同一个场景重新模拟，边运行边录制；第三条用系统播放器观看。终端打印 `crossing 100 PASS 1` 和完成时间表示已取得一张回执并通过验收。看到 `FAIL` 时仍可检查该局记录，判断失败原因。生成录像比打分慢。

想当场看机械鸭走路，可以单独运行下面这条命令。它会打开 MuJoCo 窗口，以接近实际速度展示同一局；拖动鼠标可以换角度，终端会在任务结束时打印成绩。

```powershell
.\.venv\Scripts\python.exe campus.py --task crossing --seed 100 --viewer --out runs/live
```

观看路口录像时，可以暂停在绿灯刚亮的一帧，检查橙衣行人是否还在斑马线上。继续播放，观察鸭子何时越线、材料柜的指示灯何时变绿，以及右侧何时出现“取得回执 1”。黄色灯代表当前服务目标。

```powershell
$result = Get-Content .\runs\my-video\crossing-100.json -Raw | ConvertFrom-Json
$result.events
$result.receipts
$result | Select-Object success,score,red_violations,occupied_violations,fell,warnings
```

### 实时干预：暂停、调停车距离、重跑同一局

完成第 3 步后，在仓库根目录运行下面的命令。第一轮自动开始，跑完会停在成绩画面，可以接着做第二轮。左上角显示仿真时间、灯色、斑马线占用、已取得的回执和分数。

```powershell
.\.venv\Scripts\python.exe campus_live.py --task crossing --seed 100 --out runs/classroom
```

窗口默认展开左右工具栏。左边可以找到 Simulation、Physics 和 Rendering，右边可以找到 Joint 和 Control。中间是校园全景。点一下中间的 3D 画面，再用英文输入法操作。

![旧版 Windows 窗口布局：左侧 Simulation、中间校园路口、右侧 Joint 和 Control](examples/campus/windows-viewer.png)

| 操作 | 观察什么 |
|---|---|
| 按 `P` 暂停，再按一次继续 | 仿真时间会停住。可以在绿灯亮起时检查 `Crossing` 是否仍显示 `occupied`。 |
| 按 `Home` | 立即回到校园全景，保留当前轮次和成绩。左上角已经显示 PASS 或 FAIL 时，按 `R` 才会开始下一轮。 |
| 按 `[` 或 `]` | 每次把下一轮的提前停车距离减小或增大 2 mm，可调范围为 0～40 mm。`Stop margin` 是本轮设置，`next` 是待试值。 |
| 按 `R` | 立刻从相同种子的起点重跑，并采用 `next`。想同时保留两份成绩时，等本轮结束再按。 |
| 关闭窗口 | 退出课堂演示。加了 `--out` 时，终端会显示本次实验目录，每个已结束的轮次各有一份 JSON。 |

**试一次单变量实验。** 先用默认的 4 mm 完成一轮，按八次 `]` 调到 20 mm，按 `R` 重跑。然后再调到 40 mm，看看“提前停车”到什么时候会影响签收。下表是当前校园版、`crossing`、种子 100 的同参数无窗口对照。误差正值表示越过目标中心，负值表示停在中心前方。

| 提前停车距离 | 分数 | 回执 | 仿真时间 | 终点纵向误差 |
|---:|---:|---:|---:|---:|
| 4 mm | 100 | 1/1 | 23.34 s | +3.20 mm |
| 20 mm | 100 | 1/1 | 22.90 s | -9.81 mm |
| 40 mm | 30 | 0/1 | 60.00 s | -21.19 mm |

40 mm 时，鸭子停在签收区前方，超过了允许的 12 mm 纵向误差。想核对每一轮发生了什么，可以展开 JSON 的 `events` 和 `receipts`。[新版逐轮对照](examples/campus/margin-crossing-100.json)

可以把 `--task` 换成 `dock`、`relay` 或 `welcome`。停车距离适用于行走任务；迎新任务在原地转头、点头并回正。macOS 图形桌面使用 `./.venv/bin/mjpython campus_live.py --task crossing --seed 100 --out runs/classroom`。本次图形窗口复现在 Windows 上完成。

## 5. 四个任务分别练什么

| 参数 | 校园场景与操作 | 本版验收条件 |
|---|---|---|
| `welcome` | 转向来客，点头、看向亮起的路牌，再看回来客。 | 实际偏航误差 ≤5°，俯仰相对站姿达到 0.22 rad 后回到 ±0.10 rad 内；距起点 <1.8 cm，按顺序确认 1.3 秒。 |
| `dock` | 过黄线后停稳 0.4 秒，转向本局左侧或右侧的斜列车位，向后穿过入口。 | 两只脚掌的完整轮廓均在蓝区，机身距车位中心 ≤2.3 cm，与车位方向误差 ≤18°，平面速率 <1.4 cm/s，连续确认 2.5 秒。 |
| `crossing` | 在线前停稳，先左看再右看，等绿灯且所有行人都离开后通过，部分场景有第二人从对面过街。 | 红灯停够 0.4 秒；两次实测头部角度分别超过 +0.29 rad、低于 −0.29 rad，越线前完成检查，终点连续确认 2 秒。 |
| `relay` | 先后签收三站，末站踏步转身，对准斜置读头。 | 前两站分别停稳确认 1.4、2.6 秒；第三站在蓝区内（纵向 ±4 cm、横向 ±5 cm），机身对准左侧或右侧 28° 的读头，容差为 9°，低速确认 1.8 秒。 |

改动前先跑一批基准结果；命令里的 `--count 10` 表示从起始种子起依次跑十个场景。加 `--video` 时每项只录第一局，所有局都会保存 JSON。

```powershell
.\.venv\Scripts\python.exe campus.py --task all --seed 100 --count 10 --out runs/before
notepad student_policy.py
```

[仓库地图与学生接口](STRUCTURE.md)列出了观测单位和动作。打开 `campus_act`，找到最后的 `CampusAction(power, yaw, …, turn, nod, side)`：六项分别是前后步幅、头部偏航、签收请求、机身转向、点头和侧步幅度。把第三项临时改为 `False`，再跑停靠任务。预测机械鸭能否倒回蓝区，以及柜台是否会签收。

```powershell
.\.venv\Scripts\python.exe campus.py --task dock --seed 100 --out runs/no-confirm
```

比较 `runs/before/dock-100.json` 与新文件的 `position_m`、`receipts` 和 `success`。恢复原来的签收条件后，再尝试调整提前停车距离。提交自己的代码、种子、对照结果和一段录像，并用一句话解释你怎么知道投递完成了。

要比较左右两种入库动作，分别用 `--task dock --seed 100` 和 `--task dock --seed 103` 启动。看回执中的 `foot_edge_clearance_mm`（两脚距车位边线的最小余量，毫米）和 `held_s`（连续停稳签收时间）。[右侧录像](examples/campus/dock-100.mp4) · [左侧录像](examples/campus/dock-103.mp4)

## 6. 在随机岔路上找站、避障和交件

完成前面的环境安装后，在项目根目录打开终端。Windows 用下面的命令打开 MuJoCo 窗口。

```powershell
.\.venv\Scripts\python.exe campus_live.py --task navigation --seed 100
```

macOS 在项目根目录运行：

```sh
./.venv/bin/mjpython campus_live.py --task navigation --seed 100
```

先看机械鸭如何从施工围栏旁侧移，再看它在岔口选哪条支路。按 `P` 暂停，`R` 重跑同一地图，`N` 切到下一种子，`Home` 恢复全景。把启动命令里的种子改成 `104`，观察同一张蓝站订单如何走出另一条路线。

第一次动手可以打开 [navigation_policy.py](navigation_policy.py)，在 `plan_route` 里把路障膨胀半径从 10 格缩到 6 格。先预测路径长度和碰撞次数会怎么变，再在修改前后分别运行以下命令，将第二次的输出目录改成 `runs/after-nav`。macOS 无窗口运行时把解释器换成 `./.venv/bin/python`。

```powershell
.\.venv\Scripts\python.exe campus.py --task navigation --seed 100 --count 10 --out runs/before-nav
```

每个 JSON 的 `path` 是规划路线，`trace` 是实际轨迹，`events` 记录通过围栏、识别站牌和屈膝起立的时刻。先比较成功率，再对成功试次比较耗时。看失败原因可以区分碰撞、驶出道路、跌倒和超时。[完整示例和传感器说明](examples/navigation/README.md)

## 遇到问题

| 现象 | 可以怎么检查 |
|---|---|
| 找不到脚本或 requirements 文件 | 运行 `dir`，切到同时包含 `campus.py` 和 `student_policy.py` 的目录。 |
| Python 提示找不到 mujoco 或 PIL | 用第 3 步的完整解释器路径重新安装依赖并验证；确认没有用系统的另一个 Python。 |
| 安装中断或网络超时 | 恢复网络后，重新运行同一条 pip 安装命令即可；课程模型已在仓库内。 |
| 录像时提示 OpenGL 或字体错误 | 先去掉 `--video` 验证物理仿真；可先看仓库的示例录像。Windows 录像使用系统微软雅黑，Linux 可安装 Noto Sans CJK 字体。 |
| 没弹出仿真窗口 | 上面的入口默认在后台打分；加 `--video` 后，运行结束再打开 MP4。 |

macOS/Linux 可用 `python3.12 -m venv .venv` 建环境，并将以上 `.\.venv\Scripts\python.exe` 换为 `./.venv/bin/python`。本次实际验收平台为 Windows。原有 `evaluate.py` 是短时基础练习，参数搜索和 Q-learning 仍可在那里练习；本页的校园场景与电子签收使用 `campus.py`。
