# 第一次上机：让 MicroDuck 在校园路口完成一次投递

准备一台 64 位 Windows 电脑和网络即可。第一次上机的目标是亲自跑出一段录像，然后从录像和记录中找出三件事：鸭子何时停稳、何时越线、收件方何时确认。课堂使用桌面比例场景，以电子回执代表交件。

## 1. 安装 Git 和 Python

1. 从 [Git for Windows](https://git-scm.com/install/windows) 下载安装程序，按默认选项完成安装。Git 用于从 GitHub 复制和更新课程文件。
2. 安装 64 位 Python 3.12。已有 3.12 的同学可直接检查版本。新安装可从 [Python 3.12.10 下载页](https://www.python.org/downloads/release/python-31210/) 的 Files 中选择 **Windows installer (64-bit)**，保留 Python Launcher，并勾选添加到 PATH。
3. 从开始菜单打开一个新的 **PowerShell** 窗口。下面的代码块可以逐行复制，每行按一次回车。不要复制窗口提示符 `PS C:\...>`。

```powershell
git --version
py -3.12 --version
```

应该分别看到 Git 的版本号和 `Python 3.12.x`。如果提示找不到命令，先关闭并重新打开 PowerShell，再检查相应软件是否安装成功。

有些电脑用 Anaconda 安装 Python，`py -3.12` 可能提示找不到版本。在对应的 Anaconda Prompt 中运行 `python --version`；若显示 3.12.x，第 3 步第一行可改用 `python -m venv .venv`。其余命令仍指向同一套课程环境。

## 2. 从 GitHub 拉取课程仓库

下面把仓库放在你的 Windows 用户目录。公开仓库可以直接下载，无需注册 GitHub 账号。

```powershell
cd $HOME
git clone https://github.com/jaxon-zhou/microduck-class.git
cd microduck-class
dir campus.py
```

看到 `campus.py` 表示位置正确。以后每次重新打开 PowerShell，先输入 `cd "$HOME\microduck-class"`。如果机器上已经克隆过仓库，在项目目录运行 `git status`；工作区干净时用 `git pull --ff-only` 更新。已有作业改动的同学先保存自己的版本。

网络无法完成 clone 时，可在仓库网页选择 **Code → Download ZIP**，解压后打开能看到 `campus.py` 的目录，在资源管理器地址栏输入 `powershell` 并按回车，从下一步继续。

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

![Windows 实测窗口：左侧 Simulation、中间校园路口、右侧 Joint 和 Control](examples/campus/windows-viewer.png)

| 操作 | 观察什么 |
|---|---|
| 按 `P` 暂停，再按一次继续 | 仿真时间会停住。可以在绿灯亮起时检查 `Crossing` 是否仍显示 `occupied`。 |
| 按 `Home` | 立即回到校园全景，保留当前轮次和成绩。左上角已经显示 PASS 或 FAIL 时，按 `R` 才会开始下一轮。 |
| 按 `[` 或 `]` | 每次把下一轮的提前停车距离减小或增大 2 mm，可调范围为 0～40 mm。`Stop margin` 是本轮设置，`next` 是待试值。 |
| 按 `R` | 立刻从相同种子的起点重跑，并采用 `next`。想同时保留两份成绩时，等本轮结束再按。 |
| 关闭窗口 | 退出课堂演示。加了 `--out` 时，终端会显示本次实验目录，每个已结束的轮次各有一份 JSON。 |

**试一次单变量实验。** 先用默认的 4 mm 完成一轮，按八次 `]` 调到 20 mm，按 `R` 重跑。然后再调到 40 mm，看看“提前停车”到什么时候会影响签收。下表是当前步态、`crossing`、种子 100 的对照。误差正值表示越过目标中心，负值表示停在中心前方。

| 提前停车距离 | 分数 | 回执 | 仿真时间 | 终点纵向误差 |
|---:|---:|---:|---:|---:|
| 4 mm | 100 | 1/1 | 19.94 s | +3.58 mm |
| 20 mm | 100 | 1/1 | 19.52 s | −9.86 mm |
| 40 mm | 30 | 0/1 | 60.00 s | −20.22 mm |

40 mm 时，鸭子停在签收区前方，超过了允许的 12 mm 纵向误差。想核对每一轮发生了什么，可以展开 JSON 的 `events` 和 `receipts`。[实时窗口逐轮实测记录](examples/campus/live-crossing-100.json)

可以把 `--task` 换成 `dock`、`relay` 或 `welcome`。停车距离适用于行走任务；迎新任务在原地转头。macOS 图形桌面使用 `./.venv/bin/mjpython campus_live.py --task crossing --seed 100 --out runs/classroom`。本次图形窗口复现在 Windows 上完成。

## 5. 四个任务分别练什么

| 参数 | 校园场景与操作 | 本版验收条件 |
|---|---|---|
| `welcome` | 三位来客按时呼叫。转向当前亮灯者并确认回应。 | 每次朝向误差 ≤5°，机身距起点 <1.8 cm，连续确认 1.3 秒，共三张回执。 |
| `dock` | 走到寄存柜前的蓝色区，减速，向柜台发送电子材料。 | 纵向误差 ≤1.2 cm、横向误差 ≤3.5 cm、纵向速度绝对值 <1.2 cm/s，连续确认 2.5 秒。 |
| `crossing` | 红灯前停稳，观察独立的行人占用信号，通行后在柜台交件。 | 红灯等待区内停稳 0.4 秒，绿灯越线；行人占用期间不能进入斑马线区，终点连续确认 2 秒。 |
| `relay` | 沿服务通道依次访问三个柜台，当前接收站用黄灯标出。 | 每站均满足停靠条件，按顺序连续确认 1.4、2.6、1.8 秒，取齐三张回执。 |

改动前先跑一批基准结果；命令里的 `--count 10` 表示从起始种子起依次跑十个场景。加 `--video` 时每项只录第一局，所有局都会保存 JSON。

```powershell
.\.venv\Scripts\python.exe campus.py --task all --seed 100 --count 10 --out runs/before
notepad student_policy.py
```

[仓库地图与学生接口](STRUCTURE.md)列出了每个观测的单位、动作返回值及训练命令。找到 `campus_act`。它返回步态幅度、头部目标角和“请求确认”的布尔值。先做一个可解释的实验：把最后一行的第三个返回值临时改为 `False`，保存，再跑停靠任务。预测鸭子是否能到达、柜台会不会签收。用另一个文件夹保存结果。

```powershell
.\.venv\Scripts\python.exe campus.py --task dock --seed 100 --out runs/no-confirm
```

比较 `runs/before/dock-100.json` 与新文件的 `position_m`、`receipts` 和 `success`。恢复为 `obs.ready and power == 0` 后，再尝试调整提前停车距离。提交自己的代码、种子、对照结果和一段录像，并用一句话解释你怎么知道投递完成了。

## 遇到问题

| 现象 | 可以怎么检查 |
|---|---|
| 找不到脚本或 requirements 文件 | 运行 `dir`，切到同时包含 `campus.py` 和 `student_policy.py` 的目录。 |
| Python 提示找不到 mujoco 或 PIL | 用第 3 步的完整解释器路径重新安装依赖并验证；确认没有用系统的另一个 Python。 |
| 安装中断或网络超时 | 恢复网络后，重新运行同一条 pip 安装命令即可；课程模型已在仓库内。 |
| 录像时提示 OpenGL 或字体错误 | 先去掉 `--video` 验证物理仿真；可先看仓库的示例录像。Windows 录像使用系统微软雅黑，Linux 可安装 Noto Sans CJK 字体。 |
| 没弹出仿真窗口 | 上面的入口默认在后台打分；加 `--video` 后，运行结束再打开 MP4。 |

macOS/Linux 可用 `python3.12 -m venv .venv` 建环境，并将以上 `.\.venv\Scripts\python.exe` 换为 `./.venv/bin/python`。本次实际验收平台为 Windows。原有 `evaluate.py` 是短时基础练习，参数搜索和 Q-learning 仍可在那里练习；本页的校园场景与电子签收使用 `campus.py`。
