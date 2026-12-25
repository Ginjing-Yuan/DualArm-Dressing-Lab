> 本页存档历史试验。媒体链接已转为文字，启动路径已简化。旧版附件和脚本未全部收录。

# 翻领夹克 · 从脱衣轨迹尝试回穿

双臂能将外套从站姿人物身上完全脱下。将两个前襟抓点沿原路径提起，外套搭回肩膀，两只手均未进入袖筒。即使缩短下放行程，回提时两个袖窿仍从手的后方经过。

## 从哪里开始看

- 双臂穿脱视频（pass1_movie.mp4） 展示两个抓点驱动、衣料连续求解的结果。右上是侧视近景，右下是袖窿与手的侧投影。时间标注使用仿真秒，视频在手腕附近慢放。
- 交互对照（points.html） 默认对照第 413 帧和第 111 帧。绿色是当前袖窿，黄色虚线是相同抓点下的另一程。拖动图形旋转，切换正视、侧视、俯视，或按加减键逐个查看 540 Hz 子步。
- 主试验场景（pass1_physics.blend） 用 Blender 4.4.3 生成。按空格播放，时间线可跳至 1、111、124、262、413、523 帧。大纲的 08 集合控制十点显示，默认渲染隐藏标记。动画采用绝对形态键，每帧对应一次 90 Hz 取样。打开即可播放，改动抓点后需重新求解。
- 短行程场景（early_physics.blend） 在第 144 帧已完全脱离人体时直接回提。此组避开了滑轨干涉，但仍有夹具与衣片相交。
- 倒放对照场景（pass1_reference.blend） 与 倒放视频（pass1_reference_movie.mp4） 将去程记录的全部衣物顶点逆序显示。只用来观察理想的入袖路径，回程没有重新求解布料。

## 抓点相同，袖窿为什么没有回去

侧面配对图（pass1_entry.png） 将脱衣时双侧袖窿最后都与手臂骨线相交的第 111 帧和回穿第 413 帧叠加。两个抓点指令完全相同，但右、左袖窿的 32 点均值分别向后偏了 150.5、151.3 mm，向下偏了 182.5、189.1 mm。回程中袖窿经过手的高度范围时，最靠前的边始终在手的最后缘后面，手指没有进入开口。可见单纯复现抓点路径不能复现脱衣时手臂对布料的支撑。

| 试验 | 换向帧 | 换向时整衣距人体 | 右手最小前后间隙 | 左手最小前后间隙 | 结果 |
|---|---:|---:|---:|---:|---|
| 主试验 pass1 | 262 | 61.23 mm | 87.13 mm | 59.45 mm | 仅搭肩 |
| 短行程 early | 144 | 5.32 mm | 74.13 mm | 44.80 mm | 仅搭肩 |
| 微调路径和布料参数 pass2 | 267 | 14.84 mm | 88.42 mm | 63.92 mm | 未穿袖 |

换向间距按整件衣服与人体网格三角面计算。前后间隙仅在回程中手与袖窿高度有重叠时计算，取手最后缘与袖窿最前缘的前后轴距离。这个量不能直接用作抓点的前移指令。三组比较（comparison.csv） · 逐子步分析（pass1_entry.md）

## 记录

世界坐标以毫米表示。R、A 是人物自身右侧，使用 ROH-AP002。L、B 是左侧，使用二指夹爪。+X 指向人物左侧，−Y 方向是人物前方，+Z 向上。Blender 场景 1 单位为 0.033 米。帧号从 1 开始，子步从 0 开始。第 i 子步的时刻是 i / 540 秒，Blender 帧号是 1 + i / 6。非整数帧的精确数据请查 540 Hz 表，Blender 帧间显示使用线性插值。

| 文件 | 内容 |
|---|---|
| 十点全程（pass1_dense.csv） | 两个抓取区域中心、两个肩点、两个袖底点和前后弧各两个中点，另含手腕、至腕距离、复位误差。主试验共 3,133 个时刻，间隔约 1.852 ms。 |
| 近腕段（pass1_near.csv） | 1,090 行，约 0.552–1.559 s 与 4.241–5.248 s。含袖窿接近手腕前和完全低于手指后各 0.2 s，以及回程镜像时间段。 |
| 完整袖窿轮廓（pass1_rings.csv） | 每侧每帧 32 个点，90 Hz。00 为肩点，16 为袖底点。 |
| 其他中点定义（pass1_arcs.csv） | 按每帧实际弧长重算的前后弧中点与肩点至袖底的直线中点。 |
| 机械臂状态（pass1_goal_robot.csv） | 90 Hz 的双臂末端位置、四个滑台位置和 14 个关节角。 |
| 穿袖检查（pass1_status.csv） | 每侧 24 个袖筒截面与肩肘腕指骨线的穿越数、衣物与人体相交面片数、肩头覆盖情况。 |
| 碰撞与伸长（pass1_micro.csv） | 540 Hz 的衣物与人体、衣物自交检查和网格边长变化。 |
| 夹具与导轨相交（pass1_tools.csv） | 两侧夹具、机械臂本体和安装件逐帧相交情况。交点距抓点的距离不等于穿透深度。 |
| 往返逐点偏差（pass1_return.csv） | 回穿与对应去程 10 个点的三维距离。 |
| 标记定义（pass1_tracking.md） | 顶点、骨线和肩头判定说明。这里的表是 90 Hz 帧表。 |
| 短行程十点（early_dense.csv） | 短行程组的 1,717 个时刻。 |

肩点和袖底点分别固定在肩缝与袖窿、侧缝与袖窿的交点。前弧和后弧根据初始弧长平分，之后沿用同一对顶点和插值权重，相当于把标签贴在衣服上。这样做能比较同一块布料的位移。抓取点取门襟上部 4 个顶点的中心。

## 适用范围

沿用项目的站姿人物、墙面双滑台与 NERO 双臂。由原翻领夹克版型生成 4,518 顶点网格，保留袖窿，仅把袖子末端逐渐放宽以通过半握拳，袖口周长从约 307 mm 调到 371 mm。两个门襟面片理想平移，夹持方向没有传递给布料，未增加袖窿撑架或隐藏牵引点。回程保留换向时的衣料位置与速度。外部位置动力学求解器包含重力、拉伸、剪切、弯曲、人体距离场、手部保守包络、自接触和地面约束。参数未按真实材料或抓力标定。

主试验换向时整件衣物最高点比双手最低点低 25.49 mm。3,133 次离散检查未检出衣物与人体三角面相交，也未检出不共享顶点的衣片三角面自交。未检验采样间连续碰撞。衣物在低位接触地面约束。右前襟抓点附近局部网格边长最大增加 30.8%，全程逐时刻第 99 百分位的峰值约为 5.50%。

**这些轨迹只能用于仿真分析。** 人体和机器人刚体未见相交，但夹具、导轨对衣物的作用没有参与动力学。事后检查在主试验第 171–394 帧检出衣片与安装件相交，另有 142 帧夹具与衣片交点距抓取中心超过 50 mm。短行程组没有导轨相交，仍有 128 帧出现超过 50 mm 的夹具交点偏距。滑台额定速度、力控、夹持滑移和真实布料均未验证。

后续可优先从短行程场景继续，加入夹具和滑轨碰撞约束，再用袖窿实际位置修正回程。应先确认两侧袖窿前缘已到指尖前方、下缘低于指尖，并检查手指是否真的穿过开口，然后再继续抬升。

## 复现实验

脚本依赖项目原有的 jacket_lab、standing_lab、blender_lab 等目录。所有原场景均保留。新场景可独立播放。重新计算会覆盖本目录同名结果，建议先保留已有输出。下列命令从项目根目录运行，使用项目 Python 环境和 Blender 4.4。Windows 下的 capture.dll 由 kernel.c 编译。视频合成另需 Pillow、OpenCV 与项目的 imageio_ffmpeg。

```powershell
$py = 'python'
$bl = 'blender'
& $py -B -X utf8 roundtrip/solve.py pass1
& $bl -b --factory-startup --python-exit-code 1 --python roundtrip/audit_motion.py -- pass1
& $py -B -X utf8 roundtrip/landmark_log.py roundtrip/pass1.npz
& $py -B -X utf8 roundtrip/dense.py roundtrip/pass1.npz
& $py -B -X utf8 roundtrip/route.py pass1
& $py -B -X utf8 roundtrip/robot_pair.py roundtrip/pass1_goal.npz
& $bl -b --factory-startup --python-exit-code 1 --python roundtrip/robot_pair.py -- roundtrip/pass1_goal.npz
& $bl -b --factory-startup --python-exit-code 1 --python roundtrip/microcheck.py -- pass1
& $bl -b --factory-startup --python-exit-code 1 --python roundtrip/scene.py -- pass1
& $bl -b --factory-startup roundtrip/pass1_physics.blend --python-exit-code 1 --python roundtrip/tool_check.py -- --step 1
& $py -B -X utf8 roundtrip/entry.py
& $py -B -X utf8 roundtrip/inspect_points.py
& $bl -b --factory-startup roundtrip/pass1_physics.blend --python-exit-code 1 --python roundtrip/render.py -- pass1
& $py -B -X utf8 roundtrip/movie.py roundtrip/pass1.npz --speed .34 --wrist-speed .18
& $py -B -X utf8 roundtrip/movie.py roundtrip/pass1.npz --speed .34 --wrist-speed .18 --mode reference
```
