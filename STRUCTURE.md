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

随机岔路综合挑战的学生入口是 [navigation_policy.py](navigation_policy.py)。`plan_route(rgb, requested)` 从俯视 RGB 图中定位指定色块、避开橙色路障，返回以米为单位的二维路径。`read_sign(pixels)` 从头部近场采样识别站牌颜色。`Navigator.act(xy, heading, height, speed, sign_matches)` 使用自身位置（米）、航向（弧度）、机身高度（米）、速度（米/秒）及站牌匹配结果，返回 `Drive(forward, side, turn, crouch, head_yaw)`。前三项取 −1 至 1，屈膝取 0 至 1，头部偏航单位为弧度。

地图、传感器和验收逻辑在 [sim/navigation.py](sim/navigation.py)，实时显示与录像在 [sim/navigation_view.py](sim/navigation_view.py)，录像和逐种子测试结果在 [examples/navigation/](examples/navigation/)。实验时可以只改学生入口，再用同一批地图比较成绩。

仿真先让鸭子站稳 0.6 秒，随后每 0.02 秒调用一次策略。`obs` 是当前只读观测，`params` 是本次实验的策略参数。学生修改这两个函数的函数体即可，输入和返回顺序如下。

| 运行入口 | 调用接口 | 返回值，按顺序 |
|---|---|---|
| 基础练习 `evaluate.py run` 的默认策略 | `act(obs, params)` | `(power, yaw)` |
| 迎新、停靠、礼让、接力四项校园任务 | `campus_act(obs, params)` | `CampusAction(power, yaw, confirm, turn, nod, side)` |

- `power` 在基础作业中范围为 0～1；校园版可用 −1～0 倒走。`0` 请求停步，`1` 使用完整步幅。机械鸭需要时间减速，速度和停靠位置要从观测或记录中读取。
- `yaw` 是头部偏航目标，单位为弧度，控制器限幅至 −0.7～0.7。它控制视线方向。
- `confirm` 是校园任务的布尔值。返回 `True` 表示本次请求确认。站点会逐次检查位置或朝向、就绪状态和连续确认时长，达标才生成回执。

- `turn` 为踏步转身量，范围 −1～1，正值向左。`nod` 是相对站姿的头部俯仰目标（弧度），范围 −0.45～0.45。`side` 表示侧步幅度，范围 −1～1，正值向机械鸭左侧。倒车时将车位位置误差换算到机身坐标，分别调整后退和侧步幅度。
- 现有三项返回值仍可执行；缺省的转身和点头量均为零。新作业请返回命名的 `CampusAction`，例如 `CampusAction(0, obs.target_angle, False, nod=0.34)` 表示面向来客并点头。

| 可以读取的观测 | 含义 |
|---|---|
| `task`、`time`、`station_number` | 任务名、已过仿真秒数、当前站号（从 1 开始）。 |
| `x`、`y`、`speed` | 机身沿路线的位置、横向位置（米），以及沿路线的速度（米/秒）。 |
| `station_x`、`line_x`、`red` | 当前站点和停止线的纵向位置（米），以及是否亮红灯。 |
| `head_yaw`、`target_angle` | 实际头部偏航角、当前来客的目标方位角（弧度）。 |
| `station_y`、`planar_speed`、`guide_angle` | 路侧车位横坐标（米）、实际平面速率（米/秒）、指路时的路牌方位（弧度）。 |
| `phase`、`marker_x` | 当前验收阶段、倒车换向线的位置（米）。 |
| `heading`、`target_heading`、`head_pitch` | 机身实际与目标朝向、头部相对站姿的俯仰（弧度）。 |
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
| [docs/](docs/) | [课堂 PPT](docs/slides/MicroDuck_校园仿真上机课.pptx)、[教师课程计划](docs/COURSE.md)、[基础练习任务卡](docs/TASKS.md)和[本地实验结果](docs/RESULTS.md)。校园版验收条件另见 [Instruction.md](Instruction.md)。 |
| [examples/](examples/) | 可直接观看的录像与同局记录。[campus/](examples/campus/) 是校园任务，[reference/](examples/reference/) 是基础规则策略，[hurry/](examples/hurry/) 是闯红灯的失败对照。 |
| [evidence/](evidence/) | [校园逐局成绩和记录](evidence/campus/)与[随机岔路投递成绩](evidence/navigation/)可与示例录像对照。[reference/](evidence/reference/) 与 [hurry/](evidence/hurry/) 保存基线和赶时间对照；[search/](evidence/search/) 与 [tuned/](evidence/tuned/) 保存停车参数搜索和留出评测；[q-training/](evidence/q-training/) 与 [q-test/](evidence/q-test/) 保存训练记录、Q 表和冻结评测。 |
| [tests/](tests/) | 用脚底接触与离地高度检查步态。在根目录执行 `python -m unittest discover -s tests`。 |
| `runs/` | 本机每次实验的输出目录，运行命令时自动创建。每个方案使用不同子目录，方便比较。 |

已有的课堂启动命令仍从根目录运行。如果你在自己的笔记本里直接导入了底层类，例如 `from course import Gait`，请改用 `from sim.course import Gait`。
