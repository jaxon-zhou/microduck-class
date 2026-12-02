# 本地场景来源

基础评测和校园演示分别由 `evaluate.py` 和 `campus.py` 启动，仿真代码在 `sim/` 中加载 `scene_local.xml` 和 `robot_local.xml`。

基础场景来自 [MicroDuck 复刻工程的训练目录](https://github.com/fanhao375/microduck-replica/tree/967ba4c1718f61df0171a078f4a20fbc81c1a8e9/software/training/src/mjlab_microduck/robot/microduck)。原始场景和机器人 XML 分别保存在 `scene.xml`、`robot_allcollisions.xml`。训练目录的上游与许可说明见 `UPSTREAM.md`。

30 个 STL 按对应提交的 Git 对象哈希核对。左右机壳、头部下壳、电池和髋部的 5 个 STL，由本机 MicroDuck 镜像内 Studio 2026.11.25 的量化网格按包围盒与索引还原。仅移除了两种内部轴承和一块电路板的可视网格。保留原 XML 的惯性、关节、碰撞几何定义与力矩限幅。

本例使用 14 个位置执行器，在内存中设置比例增益为 3.0、速度反馈增益为 0.10。低层步态由课程代码的周期关节目标产生，浮动机身通过地面接触移动。没有加载预训练神经步态或飞特 HD-1910 BAM 执行器模型。场景采用上游 MicroDuck 几何和仿真惯性，并非飞特实机参数辨识结果。

原始几何和网格来自 Pollen Robotics / MicroDuck，经 fanhao375/microduck-replica 整理，本课程作上述适配。保留上游对几何和网格的 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 声明，训练源码的许可证另见 [LICENSE.training](LICENSE.training)。归属与上游路径见 [原仓说明](https://github.com/fanhao375/microduck-replica/blob/967ba4c1718f61df0171a078f4a20fbc81c1a8e9/software/training/UPSTREAM.md)。

校园版使用约 250 KB 的 `campus_visuals.npz` 保存简化显示网格，面板和头壳保留原网格。接触碰撞和刚体惯量沿用上游模型。助教可运行 `python model/make_campus_visuals.py` 从本目录的 STL 重建缓存。简化网格的来源及许可与原几何相同。
