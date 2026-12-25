# 双臂辅助穿衣研究

**如何只凭正面双目图像判断何时能够提起夹克，让静止、半握拳的双手进入两侧袖窿？** 本项目保留了从单点检测到局部曲线跟踪的同图对照、六体型穿衣仿真和下一轮人模台架实验设计。

[完整提案 PDF](Proposal.pdf)　[可编辑 Word](Proposal.docx)　[逐文件索引](FileIndex.html)　[三页汇报稿](docs/Proposal.pdf)　[实验工作簿](experiments/ExperimentLedger.xlsx)　[63 秒视频](media/curve6_Compare.mp4)

## 完整版快速开始

根目录提案的第 1–3 页是研究正文，第 4–5 页是运行说明，第 6–18 页介绍程序、图片、模型与依赖，第 19–25 页整理历史实验。双击本地 `FileIndex.html` 可检索全部 1,058 个交付文件的用途。输入 `photos/C/097` 可同时找到 C 组触发帧的左右图。

- 已拿到 `DressingLab-Full-v1.2.zip` 时，解压一次即可使用。
- 从私有 GitHub 下载时，先解压 [v1.0 完整运行包](https://github.com/Ginjing-Yuan/DualArm-Dressing-Lab/releases/download/v1.0/DressingLab-Full-v1.0.zip)，再将 [v1.2 提案与说明更新包](https://github.com/Ginjing-Yuan/DualArm-Dressing-Lab/releases/download/v1.2/DressingLab-Guide-v1.2.zip) 解压到同一父目录，合并 `DressingLab` 并覆盖同名文件。请使用刚解压的副本，避免覆盖自己改过的文档。两种获取方式得到相同的文件与校验清单。
- 在 Windows x64 安装 64 位 CPython 3.12。进入同时包含 `Setup.cmd`、`Run.cmd` 和 `wheels` 的文件夹，在资源管理器地址栏输入 `powershell` 并回车。依次运行下面三行。

```powershell
.\Setup.cmd
.\Run.cmd integrity
.\Run.cmd all --jobs 2
```

**双击 Run.cmd 只复核视觉判定。** 完整运行看到 `Finished: all` 后，打开 [结果汇总](project/curve6/summary.csv) 和 `project/curve6/Compare.mp4`。根目录 `media/` 里的演示副本保持原样。首次校验应通过 1,057 个文件，清单自身不计入。重新计算会更新同名结果，建议保留压缩包。

![C 组双臂刚贯通夹克袖筒](media/C_167.png)

## 先看结论

同一批 Blender 双目照片和相同提拉门槛下，旧单点法 4/6 达标，局部曲线与轨迹预测 6/6 达标。B 组在第 101 帧触发，C 组在第 97 帧触发。每组固定三帧的袖窿三维均误差由 2.45 mm 降至 0.78 mm。使用[逐帧对照](project/curve6/comparison.csv)可以核对误选色标及实际超前量。

- 达标指最后 20 帧两臂贯通、双肩覆盖，夹具仍然夹着前襟。若要求末 20 帧双手均完全露出袖口，达标为 0/6。每组各试一次，使用同批图像调试过跟踪规则。
- 在相同的 236 个单侧观测位置中，单点法有 132 个估计，曲线法有 101 个。共同检出的平均误差从 17.83 mm 降至 15.82 mm。关键帧的精度不能外推到整个接近过程。
- 额外给色标中心加入 0.25 px 标准差的模拟扰动，C 组仅 2/50 触发。这是触发测试，未继续仿真穿衣。六种体型来自同一模型的变形。尚无真实相机及人体试验结果。

## 不安装 Python 也能看

1. 用阅读器打开 [Proposal.pdf](Proposal.pdf)，再看 [六组对比](media/curve6_Compare.mp4)。[旧方案视频](media/pixel6_Compare.mp4)保留了 B、C 未触发的过程。
2. 需要查看场景或重算时，按本页顶部的说明解压完整包。**仅克隆源码或使用 GitHub 自动生成的 Source code 压缩包不含大型数据、场景与本机依赖。**
3. 用 Blender 4.4.3 打开 `scenes/C_Dressing.blend`，按空格播放。查看第 97、112、167、262 帧。90 Hz 采样以 30 fps 慢放。场景内嵌人体和贴图，保存已求解动画。修改材料后需重新仿真。[场景及镜头说明](tools/scene_build/README.md)
4. `scenes/Stereo_C.blend` 仅为第 76 至 101 帧的接近观测。第 97 帧后它继续接近，完整场景则开始提拉。另保留早期成功的 Wear、Twill120 和双臂基础场景、ForwardDown 两份 CoppeliaSim 参考文件。以 [场景清单](scenes/README.md) 为准。

## 分步复算和可选检查

完整包按 **Windows x64、64 位 CPython 3.12** 制作。安装 Python 时勾选 Windows 启动器或将 Python 加入 PATH。在独立工作目录解压，建议选择短路径并预留 5 GB。仿真不连接实际硬件。安装脚本只在当前目录的 .venv 内使用随包离线依赖。生成文件会更新项目内的同名派生结果，需要保留初始包时请在副本上运行。

如需分步排查，可在同一个 PowerShell 窗口按以下顺序执行。已完成 all 时无需重复运行。

```powershell
.\Setup.cmd
.\Run.cmd integrity
.\Run.cmd verify
.\Run.cmd control
.\Run.cmd physics --jobs 2
.\Run.cmd video
```

|命令|作用|
|---|---|
|双击 Run.cmd 或执行 verify|从标定与场景照片重算至触发帧，限制读取仿真坐标及未来图片，检查六组判定|
|integrity|核对初始压缩包内 MANIFEST.sha256。重新计算后文件可发生变化，宜在重算前核对|
|control|从双目 PNG 读取色标和手部，输出 detection.json、gates.json 和锁定摘要|
|physics --jobs 2|按已选运动计划重新计算双臂提拉、布料和逆运动学，并调用离线评分。计算机资源充足时可改为 6|
|score|使用已存在的六组轨迹与冻结判定重新核对定位和穿衣结果|
|noise|单独进行两档中心扰动测试，输出 sensitivity.csv|
|video|使用六组求解结果生成 project/curve6/Compare.mp4 并逐帧解码核验。需要可用的 OpenGL 3.3、微软雅黑字体和随包 FFmpeg|
|all --jobs 2|依次完成控制、判定复核、动力学、评分和成片。附加扰动与 Blender 几何审查分开运行|
|audit --jobs 2|在 physics 后运行。需要把 Blender 4.4.3 加入 PATH 或设置 BLENDER_EXE，按六个子步复查几何交面|

使用独立环境时可执行 `python -X utf8 -B run.py verify` 等同名任务。[物理复现说明](docs/physics.md)记录了检查点重算、输出和审查方法。[交付副本验证](docs/runtime_verified.json)记录了六组共 9,390 个子步和逆运动学逐项比对。仅模拟已知抓取后的阶段，不包括从桌面抓起衣物或识别无标记衣物。原始场景图像来自 Blender，实验程序直接复用图像，不依赖 Blender 实时渲染。

## 文件与可追溯性

|路径|内容|
|---|---|
|Proposal.pdf、Proposal.docx、FileIndex.html|含运行附录的完整提案与离线用途索引。GitHub 网页中可直接读 PDF，HTML 请下载后用浏览器打开|
|docs/|三页提案、独立复核、成像与人模台架记录表|
|experiments/|分类工作簿、19 个阶段的记录摘存。历史说明中部分旧视频或已删除的场景不在包内，以工作簿和实际文件清单为准|
|project/curve6/|[识别算法](project/curve6/controller.py)、[提拉仿真](project/curve6/motion.py)、[离线评分](project/curve6/score.py)、[噪声试验](project/curve6/sensitivity.py)、[视频生成](project/curve6/movie.py)、[复核](project/curve6/verify.py)|
|project/pixel6/|原单点法、固定双目标定、454 张场景图像与 156 张手型标定照片。完整包已无损重编码，逐张比对像素一致，文件字节摘要随编码变化|
|project/ 其他目录|人体、夹克、相机、机器人模型、历史物理检查点及必要代码。仅支持上述最终链路，不承诺所有历史脚本可以单独重跑|
|media/|对比视频、关键帧和误差图|
|scenes/、tools/scene_build/|Blender 回放及重建脚本、CoppeliaSim 参考场景|

## 下阶段建议

使用 [成像标定记录](docs/Calibration.csv)、[60 次只观察对照](docs/Observation.csv)、[30 次人模提拉记录](docs/Mannequin.csv)。预排顺序为建议方案，尚无实测填值。建议把标定和算法调试数据与盲测数据分开，分别记缺测、早触发、漏触发和提拉后中断。当前软件没有真实机器人控制接口。

私有研究资料。项目内含第三方人体、纹理、CAD 及依赖，保留其原有权利与许可。仅向经授权的合作人员共享。未向任何人自动发出邀请。
