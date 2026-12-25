# C 组完整穿衣回放

[打开独立 Blender 文件](../../scenes/C_Dressing.blend)即可查看。已在 Blender 4.4.3 验证，5 张纹理已打包。播放时不需要项目的 Python 环境、额外插件或外部轨迹文件。

## 看动作

- 在 Blender 中按空格播放或暂停。按 Shift + 左方向键回到开头。时间轴中的帧号与实验记录一致，90 Hz 的原始数据按 30 帧/秒慢放，全程约 8.7 秒。
- 默认展示相机是 `Front | Dressing`。需要查看双目画面时，在场景属性的活动相机栏选择 `Stereo_L` 或 `Stereo_R`，按小键盘 0 切换相机视图，F12 渲染当前帧。视口采用简化材质，颜色和光照以渲染为准。
- 第 97 帧是触发帧，随后开始提拉。第 112 帧双手入袖，第 167 帧双臂贯通袖筒，第 243 至 262 帧双肩保持覆盖。末帧仍夹持前襟，左手没有完全露出袖口。
- 回放保存了 262 帧衣物形态键、两台机器人的导轨和关节运动、64 个袖窿色标的位置及 6 个固定手标。场景播放已有的布料动力学结果，修改姿态后需另行求解才能获得新轨迹。
- 独立文件 `scenes/Stereo_C.blend` 保留此前的接近观测，第 97 帧之后仍继续接近。完整回放在触发后转为提拉，两个场景的后续动作不同。

## 重新制作场景

在解压后的项目根目录中使用 Blender 自带 Python。下列命令假定 `blender` 已加入可执行程序搜索路径，也可换成 Blender 4.4.3 的完整路径。

```powershell
blender -b --factory-startup --python-exit-code 1 -P tools/scene_build/build.py -- --verify-only
```

以上命令只复核已有场景。如果要从头生成，准备好 `scenes/Stereo_C.blend`、`project/curve6/C.npz`、`project/curve6/C_q.npy` 和 `project/curve6/C_result.json`，再执行以下命令。输出使用新文件名以保留原回放。

```powershell
blender -b --factory-startup --python-exit-code 1 -P tools/scene_build/build.py -- --output scenes/C_Rebuilt.blend --report tools/scene_build/recheck.json
```

脚本专用于本次 C 组的触发、入袖与贯通帧。逐帧核查外套的实际求值网格、色标、两臂关节和双夹点坐标，检查相机标定及纹理。原结果见 [check.json](check.json)。这里测量的是保存回放相对仿真轨迹的偏差，双目定位误差另见实验统计表。

需要导出汇报用正面图片时，可在命令末尾追加 `--previews renders`。这些图采用较高采样、分辨率和较低曝光，不作为视觉判定输入。
