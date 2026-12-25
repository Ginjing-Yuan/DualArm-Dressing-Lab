# 场景清单

场景在完整 Release 包的 scenes 目录。默认推荐第一项。

|文件|用途|查看步骤|
|---|---|---|
|C_Dressing.blend|最终 C 组完整提拉，1–262 帧，含双目与正视相机|Blender 4.4.3 打开，空格播放，Shift 加左箭头回起点|
|Stereo_C.blend|C 组单独观察，76–101 帧，97 帧为默认视角|Blender 4.4.3，切换 Stereo_L 与 Stereo_R 对照，F12 渲染|
|Wear.blend|历史腕肩标策略的成功样例，未限伸|用 Blender 打开时间轴。局部峰值伸长曾达 67.37%|
|Twill120.blend|历史限伸夹克及 120 mm 基线样例|用 Blender 打开。单模特试验局部峰值约 7.45%|
|DressingRobot_Dual.ttt|壁挂双臂参考装置|在 CoppeliaSim 中选择 File → Open scene|
|DressingRobot_ForwardDown.ttt|保留的前下方运动参考|在 CoppeliaSim 中单独打开。未在本次复现中验证历史回放依赖|

后四份保留原件，未改动内部引用。本轮验证的是前两份 Blender 场景及 Python 复算链路。旧工程的纹理或外部脚本可能仍引用原路径。两份 .ttt 不参与本轮六组试验。
