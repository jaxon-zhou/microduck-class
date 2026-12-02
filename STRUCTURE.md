# 仓库地图与学生接口

**第一次上机，先改根目录的 [student_policy.py](student_policy.py)。** 例如，把 `Parameters.stop_margin` 从 `0.004` 改为 `0.020`，就是让鸭子提前 20 毫米发出停车指令。用同一个种子比较两次停靠，看看提前停车后还能不能收到回执。安装和克隆步骤见[新生上机指南](Instruction.md)。

## 我想做什么，该打开哪个文件？

| 想做的实验 | 修改位置 | 如何验证 |
|---|---|---|
| 调整走停、减速、转头 | [student_policy.py](student_policy.py) 的 `Parameters` 和 `act` | 基础练习直接调用 `act`，校园策略也会先调用它。比较终点误差、速度和完成时间。 |
| 修改校园路口礼让、来客响应或交件确认 | 同一文件的 `campus_act` | 运行 `campus.py`。看 JSON 的 `events`（事件）、`receipts`（回执）和违规次数。 |
| 让电脑挑选停车参数 | [evaluate.py](evaluate.py) 的 `search` | 默认就能运行。想改变实验范围时，改三个候选列表，再用另一组种子测选出的参数。 |
| 让鸭子通过试错学习转头 | [learn_greeting.py](learn_greeting.py) 的 `GreetingAgent` | 先用 `--episodes` 改训练局数，再试学习率、探索率或奖励。用同一批测试种子比较冻结的 Q 表。 |
| 单独研究抬脚、步幅和节奏 | [sim/course.py](sim/course.py) 的 `Gait` | 这是步态扩展实验。每次只改一个参数，用侧面视角观察，再运行步态测试。正式行为作业使用统一步态和评分条件。 |

## 策略函数怎样操作机械鸭？

仿真先让鸭子站稳 0.6 秒，随后每 0.02 秒调用一次策略。`obs` 是当前只读观测，`params` 是本次实验的策略参数。学生修改这两个函数的函数体即可，输入和返回顺序如下。

| 运行入口 | 调用接口 | 返回值，按顺序 |
|---|---|---|
| 基础练习 `evaluate.py run` 的默认策略 | `act(obs, params)` | `(power, yaw)` |
| 校园任务 `campus.py` | `campus_act(obs, params)` | `(power, yaw, confirm)` |

- `power` 是向前走的步态幅度，范围 0～1。`0` 请求停步，`1` 使用完整步幅。机械鸭需要时间减速，速度和停靠位置要从观测或记录中读取。
- `yaw` 是头部偏航目标，单位为弧度，控制器限幅至 −0.7～0.7。它控制视线方向，机身沿直道前进。
- `confirm` 是校园任务的布尔值。返回 `True` 表示本次请求确认。站点会逐次检查位置或朝向、就绪状态和连续确认时长，达标才生成回执。

例如，校园策略中已有的 `return power, yaw, obs.ready and power == 0` 表示“对方已就绪且我已发出停步指令时请求确认”。临时把第三项改成 `False`，可以观察鸭子到达寄存柜却始终收不到回执的过程。

| 可以读取的观测 | 含义 |
|---|---|
| `task`、`time`、`station_number` | 任务名、已过仿真秒数、当前站号（从 1 开始）。 |
| `x`、`y`、`speed` | 机身沿路线的位置、横向位置（米），以及沿路线的速度（米/秒）。 |
| `station_x`、`line_x`、`red` | 当前站点和停止线的纵向位置（米），以及是否亮红灯。 |
| `head_yaw`、`target_angle` | 实际头部偏航角、当前来客的目标方位角（弧度）。 |
| `ready`、`occupied`（校园版） | 当前服务对象是否就绪、行人是否占用斑马线。绿灯和行人离开可以发生在不同时间。 |

## 之前采用了什么控制和训练方法？

**行走用周期关节控制。** 程序把 `power` 转成左右腿相差半个周期的髋、膝、踝目标角，将这些角度和头部目标写入 MuJoCo 的位置执行器。仿真以 0.002 秒为步长计算关节运动和足地接触，机身由此向前移动。当前课程使用已在本地仿真验证过的步态参数。

**停靠用规则和网格搜索。** 基线按剩余距离切换巡航、减速、停车。搜索实验把提前停车距离、减速距离和近站幅度组成 12 组参数，每组在 5 个开发种子上运行，再按通过数、平均绝对误差和用时选择参数。

**迎新选做实验用表格 Q-learning。** 状态是六档来客方位，动作是六个头部目标角。程序从全零的 6×6 表开始，根据签收、超时或回合结束时的反馈更新相应的 Q 值。测试时冻结表格，每次选当前状态下 Q 值最大的动作。这张表学习的是转头决策，双足协调由上面的步态控制器负责。

## 从仓库根目录复现实验

以下 `python` 指课程虚拟环境的解释器。Windows 按上机指南安装后，可把它写成 `.\.venv\Scripts\python.exe`。

```sh
# 保存基线。修改 student_policy.py 后运行第二条，对比同一局的两份 JSON。
python campus.py --task dock --seed 100 --out runs/before
python campus.py --task dock --seed 100 --out runs/after

# 看窗口中的路口礼让。把 --viewer 换成 --video 可录制 MP4。
python campus.py --task crossing --seed 100 --viewer --out runs/live

# 课堂实时调试：P 暂停，方括号调下一轮停车距离，R 用同一场景再试。
python campus_live.py --task crossing --seed 100 --out runs/classroom

# 同一批基础路口：赶时间策略与礼让策略。
python evaluate.py run --task crossing --policy hurry --seed 0 --count 5 --out runs/hurry
python evaluate.py run --task crossing --seed 0 --count 5 --out runs/yield

# 基础停靠：用开发种子搜索，再用另外十个种子评估。
python evaluate.py search --seed 0 --count 5 --out runs/search
python evaluate.py run --task dock --params runs/search/params.json --seed 100 --count 10 --out runs/tuned

# 基础迎新：训练 60 局，保存 Q 表，再冻结评测。
python learn_greeting.py --episodes 60 --out runs/q
python evaluate.py run --task welcome --policy qtable --table runs/q/table.json --seed 100 --count 10 --out runs/q-test
```

## 各文件夹的作用

| 位置 | 用途 |
|---|---|
| 根目录 | `campus.py` 启动校园任务，`campus_live.py` 打开可暂停、调参和重跑的课堂窗口。`evaluate.py` 运行基础练习、评测和搜索；`student_policy.py` 和 `learn_greeting.py` 是学生的策略与训练入口。 |
| [sim/](sim/) | 仿真实现。`observations.py` 定义策略输入，`course.py` 管理步态、基础任务与物理循环，`campus_scene.py` 管理校园布局、行人和电子签收。两个录像模块分别服务基础版和校园版。 |
| [model/](model/) 和 [model/assets/](model/assets/) | 本地运行使用 `scene_local.xml` 和 `robot_local.xml`；`assets/` 保存 STL 网格。原始 XML、来源说明和许可供对照。 |
| [docs/](docs/) | [教师课程计划](docs/COURSE.md)、[基础练习任务卡](docs/TASKS.md)和[本地实验结果](docs/RESULTS.md)。校园版验收条件另见 [Instruction.md](Instruction.md)。 |
| [examples/](examples/) | 可直接观看的录像与同局记录。[campus/](examples/campus/) 是校园任务，[reference/](examples/reference/) 是基础规则策略，[hurry/](examples/hurry/) 是闯红灯的失败对照。 |
| [evidence/](evidence/) | 已发布的批量实验数据。[campus/](evidence/campus/) 保存校园任务种子 101～109 的验收记录，种子 100 的记录与录像一同放在示例目录。[reference/](evidence/reference/) 与 [hurry/](evidence/hurry/) 保存基线和赶时间对照；[search/](evidence/search/) 与 [tuned/](evidence/tuned/) 保存停车参数搜索和留出评测；[q-training/](evidence/q-training/) 与 [q-test/](evidence/q-test/) 保存训练记录、Q 表和冻结评测。 |
| [tests/](tests/) | 用脚底接触与离地高度检查步态。在根目录执行 `python -m unittest discover -s tests`。 |
| `runs/` | 本机每次实验的输出目录，运行命令时自动创建。每个方案使用不同子目录，方便比较。 |

已有的课堂启动命令仍从根目录运行。如果你在自己的笔记本里直接导入了底层类，例如 `from course import Gait`，请改用 `from sim.course import Gait`。
