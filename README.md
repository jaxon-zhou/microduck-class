# 任务背景

[新生从零上机指南](Instruction.md) · [校园场景完整演示与验收记录](examples/campus/README.md)

开学第一周，学院想试用一只MicroDuck，帮忙接待新生、把活动材料送到快递柜和实验室。看似简单的跑腿任务，真正做起来却有不少细节：有人从侧面招手，鸭子怎样表示自己注意到了？到了柜台附近，是经过就算送达，还是必须停稳等到签收？如果闯一次红灯能早到五秒，学校该怎样评价这次投递？

学生以小组为单位，在 MuJoCo 仿真中为机械鸭设计行为策略。课程提供了基础步态，学生主要负责决定朝哪边看、什么时候减速、在哪里等待、收到什么信号后再出发。可以用规则控制和小规模参数搜索完成，使用普通电脑的 CPU 即可。对强化学习感兴趣的同学，可以在迎新任务中用一张小型 Q 表学习转头动作，再与简单规则比较。

基础练习、校园任务和参数搜索共用同一套交替抬脚步态。可以先看小鸭子怎样起步、换脚和停稳，再观察它如何通过路口。[7 秒步态特写](examples/campus/walk.mp4) · [校园路口录像](examples/campus/crossing-100.mp4)

各组在相同场景下比较完成时间、停靠误差、违规次数和任务通过率，并结合录像解释一次成功或失败。

课程最后希望学生能回答一个更实际的问题：如果这只机械鸭真要进入校园，校方、行人和收件人各自会怎样定义“任务完成”？

## 四个子任务

| 子任务 | 校园情境与任务目标 | 完成标准 |
| --- | --- | --- |
| **一、迎新指路员** | 三批新生依次从不同方向招手。MicroDuck 在迎新点转头朝向代表来客的橙色标志，让对方确认自己得到了回应。 | 依次回应三个方向，每次朝向误差不超过 **5°**，连续保持至少 **0.45 秒**，机身距起点不超过 **1.8 厘米**。 |
| **二、快递柜停靠** | MicroDuck 要走到蓝色签收区交接材料。学生可以调整减速距离和停车时机，比较哪套策略停得更准。 | 前后误差不超过 **1.2 厘米**，横向偏差不超过 **3.5 厘米**，纵向速度的绝对值低于 **1.2 厘米/秒**，连续保持至少 **0.75 秒**。 |
| **三、斑马线礼让** | 投递途中遇到红灯。MicroDuck 要在停止线前等待，绿灯亮起后再通过。学生可以比较不同策略的用时和违规次数。 | 红灯时在规定等待区停稳至少 **0.4 秒**，绿灯后越过停止线，并在终点停稳至少 **0.65 秒**完成签收。 |
| **四、三间实验室接力** | MicroDuck 沿直道依次给三间实验室送材料。第二站核验时间更长，每次收到本站的回执后才能前往下一站。 | 按顺序在三个站点停稳，分别驻留至少 **0.5 秒、1.0 秒和 0.7 秒**，取得三次签收。 |

查看[完整任务卡与统一验收规则](TASKS.md)及[仿真示例录像](examples/)。

# MicroDuck 仿真环境搭建与简单动作演示

## 十分钟上手

使用 64 位 Python 3.12。打分和两项训练均在 CPU 单进程运行。网格随仓库提供。首次安装依赖需要网络；安装好后可断网完成所有课程实验。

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
