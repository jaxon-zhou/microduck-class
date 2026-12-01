# MicroDuck 校园投递员

信息学院大一《科学与社会研讨课》课程实验。两只鸭子都把材料送到了，一只早到五秒，却闯了红灯。校方会接收哪套系统？本课用四个短任务让小组自己收集证据，提出验收标准。

[六次课教案与作业](COURSE.md) · [任务和评分细则](TASKS.md) · [本机复现报告](RESULTS.md) · [守灯录像](examples/reference/crossing-100.mp4) · [闯灯录像](examples/hurry/crossing-100.mp4)

## 十分钟上手

使用 64 位 Python 3.12。每台电脑安装一份即可，打分和两项训练均在 CPU 单进程运行。网格随仓库提供。首次安装依赖需要网络；安装好后可断网完成所有课程实验。先打开上面的两段录像，猜猜到站时间和得分，再运行程序验证。

Windows PowerShell，在仓库根目录执行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-video.txt
.\.venv\Scripts\python.exe evaluate.py run --task dock --seed 0 --out runs/first
```

Linux 或 macOS 的对应命令如下。本仓库的实测平台为 Windows。

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-video.txt
python evaluate.py run --task dock --seed 0 --out runs/first
```

下文使用环境内的 `python`。Windows 未激活环境时，用 `.\.venv\Scripts\python.exe` 替换。只做打分可以安装 `requirements.txt`，录制 MP4 需要 `requirements-video.txt` 和可用的 OpenGL 渲染。录制慢时先去掉 `--video`，再选代表局录制。

## 从哪里改

打开 `student_policy.py`，函数 `act(obs, params)` 每 20 毫秒接收一次观测，返回“步态幅度 0 至 1”和“头部偏航目标，单位弧度”。地面任务由关节动作及足地接触实际推进。三个停靠站处于同一条直道上；目标位置、定位和灯色由仿真提供。课程聚焦行为决策，不要求视觉识别。计分器在驻留达标后提供下一站编号，模拟站点签收。

1. 将提前停车距离从 4 毫米改成 20 毫米，预测哪项指标先变差。运行同一组种子检验。
2. 用相同种子比较两种红灯策略，保留逐局结果。再实现或修改自己的方案。
3. 比较修改前后通过率、平均用时、停靠误差和违规次数；给成绩最差的一局写一段解释。

```sh
python evaluate.py run --task crossing --policy hurry --seed 0 --count 5 --out runs/hurry
python evaluate.py run --task crossing --seed 0 --count 5 --out runs/yield
python evaluate.py search --seed 0 --count 5 --out runs/search
python evaluate.py run --task dock --params runs/search/params.json --seed 100 --count 10 --out runs/tuned
python evaluate.py run --task all --seed 100 --count 10 --video --out runs/submission
```

最后一条命令会对四个任务各跑 10 局。每项任务保存首个指定种子的录像和首个失败种子的录像（如有），写出对应的同局 JSON，以及全部逐局 CSV、JSON。请给不同方案使用不同输出目录。发布包里已有五段录像，无需先渲染才能看示范。

## 想试强化学习

从迎新任务开始。把来客方位分成六档，每次从六个转头动作中选一个。用一张从零初始化的 Q 表学习，转对并保持够久才能获得一次签收奖励。

```sh
python learn_greeting.py --episodes 60 --out runs/q
python evaluate.py run --task welcome --policy qtable --table runs/q/table.json --seed 100 --count 10 --out runs/q-test
```

对照 `evidence/q-training` 的训练记录与 `evidence/q-test` 的留出结果。主线鼓励规则控制与小规模参数搜索。学习任务的价值在于弄清奖励、观测与评价的关系，算法名称不给额外分。

## 仓库结构

| 位置 | 内容 |
|---|---|
| `student_policy.py` | 学生策略、可搜索参数 |
| `course.py` | 任务生成、14 执行器基础步态与计分 |
| `evaluate.py`、`recording.py` | 统一验收、搜索与同局录像 |
| `learn_greeting.py` | 可选的表格 Q-learning |
| `model/` | MuJoCo 场景、网格与上游来源 |
| `examples/`、`evidence/` | 可播放的成功与失败示例、实际实验记录 |

模型引用及本地适配见 [模型来源](model/LOCAL_MODEL.md)。课程验证范围为仿真，没有实机行走或投递结果。
