# 双臂辅助穿衣试验记录

[下载可筛选的 Excel 工作簿](ExperimentLedger.xlsx)

同一批六种体型的双目彩色图复测中，单点法有 4 组达标，曲线法有 6 组达标。每组只跑一次，且在同批照片上调整过跟踪逻辑。若要求最后 20 帧双手持续完整露出袖口，两种方法都没有达标组。

末 20 帧穿衣达标要求双臂贯通袖筒、双肩持续覆盖，夹具仍然夹持。历史阶段的试提放行、曾贯通、末帧覆盖、松夹后保持是不同事件，各行不可直接合并。原始数据归档在 [evidence](evidence)，参考场景和旧方案说明单列。

关键帧误差取每组固定三帧左右两侧共六个点位的三维均值。手底取左右均值。超前误差取曲线法前后相对距离的平均绝对误差。汇总源为 [单点记录](evidence/pixel6/summary.csv) 与 [曲线记录](evidence/curve6/summary.csv)。

## 六组复测

| 体型 | 身高(cm) | 关键帧 | 手底(mm) | 单点(mm) | 曲线(mm) | 曲线最大(mm) | 超前误差(mm) | 单点结果 | 曲线结果 | 触发帧 | 入袖帧 | 贯通帧 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 160 | 93–95 | 1.66 | 2.88 | 0.71 | 1.24 | 0.86 | 成功 | 成功 | 95 | 110 | 159 |
| B | 164 | 99–101 | 2.14 | 2.87 | 0.93 | 1.50 | 1.50 | 未触发 | 成功 | 101 | 119 | 170 |
| C | 170 | 95–97 | 0.78 | 5.43 | 0.81 | 1.28 | 0.85 | 未触发 | 成功 | 97 | 112 | 167 |
| D | 174 | 94–96 | 1.55 | 0.85 | 0.98 | 1.70 | 0.50 | 成功 | 成功 | 96 | 114 | 169 |
| E | 179 | 93–95 | 3.40 | 2.33 | 0.71 | 1.31 | 0.55 | 成功 | 成功 | 95 | 114 | 170 |
| F | 184.8 | 94–96 | 2.15 | 0.37 | 0.56 | 0.97 | 0.39 | 成功 | 成功 | 96 | 114 | 170 |

## 穿衣试验

| 阶段 | 方案 | 指标 | 达标数 | 总数 | 比例 | 说明 | 证据文件 |
|---|---|---|---|---|---|---|---|
| 逆穿 | 原路径、缩短行程、调整布料 | 回程双手入袖 | 0 | 3 | 0.00% | 三次均未进袖。倒放仅供观察。 | [roundtrip/comparison.csv](evidence/roundtrip/comparison.csv) |
| 肩点 | 固定前后位置 | 正面对齐 | 0 | 4 | 0.00% | 横向偏差未达到双侧 5 mm。 | [shoulder/README.md](evidence/shoulder/README.md) |
| 肩点 | 允许提前前移 | 双侧同时触手 | 0 | 2 | 0.00% | 正面对齐通过，未触发提拉。 | [shoulder/README.md](evidence/shoulder/README.md) |
| 肩腕标记 | 调参轨迹 | 续提放行 | 2 | 3 | 66.67% | 含一个漏穿对照，已考虑机械臂遮挡。 | [wrist/decisions.csv](evidence/wrist/decisions.csv) |
| 肩腕标记 | 速度、路径或求解参数变化 | 续提放行 | 1 | 4 | 25.00% | 4 组物理穿袖均通过，3 组被判停。 | [wrist/decisions.csv](evidence/wrist/decisions.csv) |
| 肩腕标记 | 附加初始位置 | 续提放行 | 1 | 8 | 12.50% | 8 组内 2 组因拉伸超限停止。 | [wrist/decisions.csv](evidence/wrist/decisions.csv) |
| 单次示范 | Wear 主试验 | 夹持上肩 | 1 | 1 | 100.00% | 第 131 帧双臂贯通，第 172 帧肩部覆盖。 | [wrist/README.md](evidence/wrist/README.md) |
| 单次示范 | 夹克对角限伸 21.5% | 夹持上肩 | 0 | 1 | 0.00% | 初测 150 mm，左腕被挡。 | [wrist/夹克限伸复测.md](evidence/wrist/夹克限伸复测.md) |
| 单次示范 | TwillC 夹克，基线 150 mm | 夹持上肩 | 0 | 1 | 0.00% | 第 85 帧左腕标记缺失。 | [wrist/夹克限伸复测.md](evidence/wrist/夹克限伸复测.md) |
| 单次示范 | Twill120 夹克，基线 120 mm | 夹持上肩 | 1 | 1 | 100.00% | 两腕两肩可见，仍夹住前襟。 | [wrist/夹克限伸复测.md](evidence/wrist/夹克限伸复测.md) |
| 单次示范 | 棉斜纹替代参数 | 夹持上肩 | 0 | 1 | 0.00% | 右侧俯视距离缩短 7.86 mm，低于 10 mm。 | [wrist/夹克限伸复测.md](evidence/wrist/夹克限伸复测.md) |
| 六体型三尺码 | 原机位 | 试提放行 | 3 | 18 | 16.67% | 每组合一次，沿用肩腕标记控制。 | [batch18/all_results.csv](evidence/batch18/all_results.csv) |
| 六体型三尺码 | 原机位 | 正式上提 | 1 | 18 | 5.56% | 每组合一次，沿用肩腕标记控制。 | [batch18/all_results.csv](evidence/batch18/all_results.csv) |
| 六体型三尺码 | 原机位 | 穿通并上肩 | 0 | 18 | 0.00% | 每组合一次，沿用肩腕标记控制。 | [batch18/all_results.csv](evidence/batch18/all_results.csv) |
| 六体型三尺码 | 调整机位 | 试提放行 | 14 | 18 | 77.78% | 每组合一次，沿用肩腕标记控制。 | [batch18/all_results.csv](evidence/batch18/all_results.csv) |
| 六体型三尺码 | 调整机位 | 正式上提 | 1 | 18 | 5.56% | 每组合一次，沿用肩腕标记控制。 | [batch18/all_results.csv](evidence/batch18/all_results.csv) |
| 六体型三尺码 | 调整机位 | 穿通并上肩 | 0 | 18 | 0.00% | 每组合一次，沿用肩腕标记控制。 | [batch18/all_results.csv](evidence/batch18/all_results.csv) |
| 个体定制 | 握拳，S 档 | 20 帧保持 | 1 | 6 | 16.67% | 曾贯通 3 组，末帧达标 1 组。使用网格真值。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 握拳，M 档 | 20 帧保持 | 0 | 6 | 0.00% | 曾贯通 6 组，末帧达标 2 组。使用网格真值。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 握拳，L 档 | 20 帧保持 | 0 | 6 | 0.00% | 曾贯通 6 组，末帧达标 3 组。使用网格真值。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 半握拳，S 档 | 20 帧保持 | 1 | 6 | 16.67% | 曾贯通 5 组，末帧达标 3 组。使用网格真值。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 半握拳，M 档 | 20 帧保持 | 0 | 6 | 0.00% | 曾贯通 6 组，末帧达标 3 组。使用网格真值。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 半握拳，L 档 | 20 帧保持 | 0 | 6 | 0.00% | 曾贯通 6 组，末帧达标 1 组。使用网格真值。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 两手型、三尺码的基础组合 | 曾双袖贯通 | 32 | 36 | 88.89% | 与上方六个分组属于同一批试验。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 两手型、三尺码的基础组合 | 末帧达标 | 13 | 36 | 36.11% | 与上方六个分组属于同一批试验。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 两手型、三尺码的基础组合 | 20 帧保持 | 2 | 36 | 5.56% | 与上方六个分组属于同一批试验。 | [fit6/基础36组.csv](evidence/fit6/基础36组.csv) |
| 个体定制 | 宽松档半握拳，调整收尾 | 20 帧保持 | 6 | 6 | 100.00% | 内部网格判定。修改第 169 帧后动作。 | [fit6/六组复验.csv](evidence/fit6/六组复验.csv) |
| 松夹 | 直接松开 | 保持穿稳 | 0 | 6 | 0.00% | 0.544–0.611 秒后两袖圈数归零。 | [fit6/free_check.csv](evidence/fit6/free_check.csv) |
| 松夹 | 先降低抓点再松开 | 保持穿稳 | 0 | 2 | 0.00% | 仅 A、F，分别在 0.856、0.933 秒归零。 | [fit6/free_check.csv](evidence/fit6/free_check.csv) |
| 入袖顺序 | S 预设同步 | 20 帧保持 | 5 | 6 | 83.33% | 双袖均贯通。相对轨迹三维均误差 14.06 mm。 | [front1/分组对照.csv](evidence/front1/分组对照.csv) |
| 入袖顺序 | R40 右手先入 | 20 帧保持 | 6 | 6 | 100.00% | 双袖均贯通。相对轨迹三维均误差 16.61 mm。 | [front1/分组对照.csv](evidence/front1/分组对照.csv) |
| 入袖顺序 | L40 左手先入 | 20 帧保持 | 5 | 6 | 83.33% | 双袖均贯通。相对轨迹三维均误差 17.3 mm。 | [front1/分组对照.csv](evidence/front1/分组对照.csv) |
| 入袖顺序 | V 正面双目初始化，同步复试 | 20 帧保持 | 5 | 6 | 83.33% | 双袖均贯通。相对轨迹三维均误差 13.9 mm。 | [front1/分组对照.csv](evidence/front1/分组对照.csv) |
| 肩部收尾 | C 组右肩调整四条路径 | 右肩全覆盖 | 0 | 4 | 0.00% | 最多覆盖 6/9 点。 | [front1/实验说明.md](evidence/front1/实验说明.md) |
| 前下余量 | 预测阈值 5 mm | 放行且真值>5 mm | 4 | 6 | 66.67% | 离线复算，6 组截止前放行。 | [front1/提拉余量复核.csv](evidence/front1/提拉余量复核.csv) |
| 前下余量 | 预测阈值 10 mm | 放行且真值>5 mm | 5 | 6 | 83.33% | 离线复算，6 组截止前放行。 | [front1/提拉余量复核.csv](evidence/front1/提拉余量复核.csv) |
| 前下余量 | 预测阈值 15 mm | 放行且真值>5 mm | 6 | 6 | 100.00% | 离线复算，6 组截止前放行。 | [front1/提拉余量复核.csv](evidence/front1/提拉余量复核.csv) |
| 前下余量 | 预测阈值 20 mm | 放行且真值>5 mm | 2 | 6 | 33.33% | 离线复算，2 组截止前放行。 | [front1/提拉余量复核.csv](evidence/front1/提拉余量复核.csv) |
| 前下余量 | 预测阈值 25 mm | 放行且真值>5 mm | 0 | 6 | 0.00% | 离线复算，0 组截止前放行。 | [front1/提拉余量复核.csv](evidence/front1/提拉余量复核.csv) |
| 改抓前襟 | 悬挂等高、版型、旧夹点等 | 试提放行 | 4 | 15 | 26.67% | 仅 F 组，11 组因伸长超限停止。 | [midgrip/Summary.csv](evidence/midgrip/Summary.csv) |
| 改抓前襟 | 同一批 15 条路径 | 双侧同时入袖 | 0 | 15 | 0.00% | 内部网格，未进入换抓阶段。 | [midgrip/Summary.csv](evidence/midgrip/Summary.csv) |
| 轨迹筛选 | 24 条含中止路径 | 布料穿衣达标 | 14 | 24 | 58.33% | 复用路径前段，属于候选筛选。 | [sweep/Trials.csv](evidence/sweep/Trials.csv) |
| 轨迹筛选 | S8T4 前移后试提 | 夹持上肩 | 1 | 1 | 100.00% | 帧 100 触发，174 双臂贯通。已知点位。 | [sweep/试验说明.md](evidence/sweep/试验说明.md) |
| 已知点位 | 双侧均可见，超前 10–20 mm | 20 帧保持 | 5 | 6 | 83.33% | C 组未连续达标 3 帧。 | [lead6/summary.csv](evidence/lead6/summary.csv) |
| 已知对应 | 短时预测，超前 8–22 mm | 20 帧保持 | 6 | 6 | 100.00% | 理想投影加入噪声，非像素级提取。 | [predict6/summary.csv](evidence/predict6/summary.csv) |
| 机位主试验 | 原高位 | 20 帧保持 | 6 | 6 | 100.00% | 理想标记投影，第 0 号噪声样本。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 机位主试验 | 红圈机位 | 20 帧保持 | 0 | 6 | 0.00% | 理想标记投影，第 0 号噪声样本。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 机位主试验 | 新机位 | 20 帧保持 | 6 | 6 | 100.00% | 理想标记投影，第 0 号噪声样本。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 双目彩色图 | 单点识别 | 20 帧保持 | 4 | 6 | 66.67% | 同批 Blender 照片。每体型一次。 | [pixel6/metrics.json](evidence/pixel6/metrics.json) |
| 双目彩色图 | 单点识别 | 双手持续露出 | 0 | 6 | 0.00% | 要求末 20 帧双手均完整露出袖口。 | [pixel6/实验报告.md](evidence/pixel6/实验报告.md) |
| 双目彩色图 | 局部曲线与轨迹预测 | 20 帧保持 | 6 | 6 | 100.00% | 同批 Blender 照片。每体型一次。 | [curve6/metrics.json](evidence/curve6/metrics.json) |
| 双目彩色图 | 局部曲线与轨迹预测 | 双手持续露出 | 0 | 6 | 0.00% | 要求末 20 帧双手均完整露出袖口。 | [curve6/实验报告.md](evidence/curve6/实验报告.md) |

## 定位对照

| 阶段 | 方案 | 指标 | 达标数 | 总数 | 比例 | 均误差(mm) | P95(mm) | 说明 | 证据文件 |
|---|---|---|---|---|---|---|---|---|---|
| 标记布置 | 整圈内外同印 32 点 | 双侧均有标记 | 50 | 93 | 53.76% | — | — | 相机采样。点可见不保证定位准确。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 整圈内外同印 32 点 | 双侧均 <10 mm | 185 | 272 | 68.01% | 5.86 | 17.48 | 控制采样。按记录的百分比还原计数。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 缝边 5 点 | 双侧均有标记 | 24 | 93 | 25.81% | — | — | 相机采样。点可见不保证定位准确。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 缝边 5 点 | 双侧均 <10 mm | 162 | 272 | 59.56% | 7.76 | 17.67 | 控制采样。按记录的百分比还原计数。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 前片 3 点 | 双侧均有标记 | 93 | 93 | 100.00% | — | — | 相机采样。点可见不保证定位准确。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 前片 3 点 | 双侧均 <10 mm | 180 | 272 | 66.18% | 6.84 | 18.54 | 控制采样。按记录的百分比还原计数。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 衣片 7 点 | 双侧均有标记 | 93 | 93 | 100.00% | — | — | 相机采样。点可见不保证定位准确。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 衣片 7 点 | 双侧均 <10 mm | 178 | 272 | 65.44% | 6.52 | 19.03 | 控制采样。按记录的百分比还原计数。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 衣片和袖筒 11 点 | 双侧均有标记 | 93 | 93 | 100.00% | — | — | 相机采样。点可见不保证定位准确。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 衣片和袖筒 11 点 | 双侧均 <10 mm | 183 | 272 | 67.28% | 6.13 | 19.39 | 控制采样。按记录的百分比还原计数。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 全部 16 点 | 双侧均有标记 | 93 | 93 | 100.00% | — | — | 相机采样。点可见不保证定位准确。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 标记布置 | 全部 16 点 | 双侧均 <10 mm | 184 | 272 | 67.65% | 6.11 | 19.37 | 控制采样。按记录的百分比还原计数。 | [front2/布点对照.csv](evidence/front2/布点对照.csv) |
| 模板匹配 | 上轮通用轨迹 | 双侧均 <10 mm | 69 | 272 | 25.37% | 13.89 | 25.94 | 544 个单侧观测，百分比还原 272 对。 | [front2/三维误差对照.csv](evidence/front2/三维误差对照.csv) |
| 模板匹配 | 标记匹配 移除同款 | 双侧均 <10 mm | 35 | 272 | 12.87% | 13.88 | 26.16 | 544 个单侧观测，百分比还原 272 对。 | [front2/三维误差对照.csv](evidence/front2/三维误差对照.csv) |
| 模板匹配 | 标记线性修正 移除同款 | 双侧均 <10 mm | 69 | 272 | 25.37% | 11.38 | 23.81 | 544 个单侧观测，百分比还原 272 对。 | [front2/三维误差对照.csv](evidence/front2/三维误差对照.csv) |
| 模板匹配 | 已知同款 无实时标记 | 双侧均 <10 mm | 189 | 272 | 69.49% | 5.84 | 21.76 | 544 个单侧观测，百分比还原 272 对。 | [front2/三维误差对照.csv](evidence/front2/三维误差对照.csv) |
| 模板匹配 | 含同款库 标记实时修正 | 双侧均 <10 mm | 184 | 272 | 67.65% | 6.11 | 19.37 | 544 个单侧观测，百分比还原 272 对。 | [front2/三维误差对照.csv](evidence/front2/三维误差对照.csv) |
| 三点下弧 | 三点直接估计 | 双侧均 <10 mm | 178 | 272 | 65.44% | 6.76 | 18.18 | 544 个单侧观测，百分比还原 272 对。 | [front3/定位方法对照.csv](evidence/front3/定位方法对照.csv) |
| 三点下弧 | 三点重建折线 | 双侧均 <10 mm | 200 | 272 | 73.53% | 6.48 | 21.28 | 544 个单侧观测，百分比还原 272 对。 | [front3/定位方法对照.csv](evidence/front3/定位方法对照.csv) |
| 三点下弧 | 三点重建三次样条 | 双侧均 <10 mm | 173 | 272 | 63.60% | 7.42 | 15.74 | 544 个单侧观测，百分比还原 272 对。 | [front3/定位方法对照.csv](evidence/front3/定位方法对照.csv) |
| 三点下弧 | 指定同款无更新 | 双侧均 <10 mm | 189 | 272 | 69.49% | 5.85 | 21.76 | 544 个单侧观测，百分比还原 272 对。 | [front3/定位方法对照.csv](evidence/front3/定位方法对照.csv) |
| 三点下弧 | 去掉同款直接估计 | 双侧均 <10 mm | 19 | 272 | 6.99% | 15.48 | 28.39 | 544 个单侧观测，百分比还原 272 对。 | [front3/定位方法对照.csv](evidence/front3/定位方法对照.csv) |
| 三点下弧 | 去掉同款重建折线 | 双侧均 <10 mm | 25 | 272 | 9.19% | 15.34 | 28.51 | 544 个单侧观测，百分比还原 272 对。 | [front3/定位方法对照.csv](evidence/front3/定位方法对照.csv) |
| 机位 | 原高位 | 双袖窿直接可见 | 17 | 18 | 94.44% | 3.50 | — | 误差含估计。双手及两袖窿同时可见均为 0/18。 | [rig6/实验报告.md](evidence/rig6/实验报告.md) |
| 机位 | 红圈机位 | 双袖窿直接可见 | 0 | 18 | 0.00% | — | — | 误差含估计。双手及两袖窿同时可见均为 0/18。 | [rig6/实验报告.md](evidence/rig6/实验报告.md) |
| 机位 | 新机位 | 双袖窿直接可见 | 17 | 18 | 94.44% | 2.14 | — | 误差含估计。双手及两袖窿同时可见均为 0/18。 | [rig6/实验报告.md](evidence/rig6/实验报告.md) |
| 关键窗口 | 单点识别 | 单侧 ≤10 mm | 31 | 36 | 86.11% | 2.45 | 14.14 | 误差均值按有效 36 点计算。达标率计入缺测。 | [pixel6/metrics.json](evidence/pixel6/metrics.json) |
| 各自全程 | 单点识别 | 单侧 ≤10 mm | 64 | 250 | 25.60% | 27.51 | 94.55 | 误差均值按有效 146 点计算。达标率计入缺测。 | [pixel6/metrics.json](evidence/pixel6/metrics.json) |
| 各自全程 | 单点识别 | 双侧均有估计 | 60 | 125 | 48.00% | — | — | 从开始判定到触发或停止。 | [pixel6/metrics.json](evidence/pixel6/metrics.json) |
| 共同窗口 | 单点识别 | 单侧 ≤10 mm | 54 | 236 | 22.88% | 17.83 | — | 有估计 132 点。均误差仅计双方均可测的 101 点。 | [curve6/metrics.json](evidence/curve6/metrics.json) |
| 关键窗口 | 局部曲线与预测 | 单侧 ≤10 mm | 36 | 36 | 100.00% | 0.78 | 1.46 | 误差均值按有效 36 点计算。达标率计入缺测。 | [curve6/metrics.json](evidence/curve6/metrics.json) |
| 各自全程 | 局部曲线与预测 | 单侧 ≤10 mm | 56 | 236 | 23.73% | 15.82 | 70.49 | 误差均值按有效 101 点计算。达标率计入缺测。 | [curve6/metrics.json](evidence/curve6/metrics.json) |
| 各自全程 | 局部曲线与预测 | 双侧均有估计 | 43 | 118 | 36.44% | — | — | 从开始判定到触发或停止。 | [curve6/metrics.json](evidence/curve6/metrics.json) |
| 共同窗口 | 局部曲线与预测 | 单侧 ≤10 mm | 56 | 236 | 23.73% | 15.82 | — | 有估计 101 点。均误差仅计双方均可测的 101 点。 | [curve6/metrics.json](evidence/curve6/metrics.json) |

## 噪声复测

| 阶段 | 方案 | 噪声(px) | 通过数 | 总数 | 比例 | 指标 | 说明 | 证据文件 |
|---|---|---|---|---|---|---|---|---|
| 肩腕标记 | pilot0 1600×960 | 0.25 | 100 | 100 | 100.00% | 完成监测 | 试提 100 次，续提 100 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot0 1600×960 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 29 次，续提 11 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot0 1600×960 | 1.00 | 0 | 100 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot1 1600×960 | 0.25 | 0 | 100 | 0.00% | 完成监测 | 试提 100 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot1 1600×960 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 28 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot1 1600×960 | 1.00 | 0 | 100 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot2 1600×960 | 0.25 | 100 | 100 | 100.00% | 完成监测 | 试提 100 次，续提 100 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot2 1600×960 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 28 次，续提 12 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot2 1600×960 | 1.00 | 0 | 100 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | test0 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | test1 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | test2 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | test3 1600×960 | 0.25 | 25 | 25 | 100.00% | 完成监测 | 试提 25 次，续提 25 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_align1 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_align3 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_behind2 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_broad0 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_broad2 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_broad3 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 25 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_soft0 1600×960 | 0.25 | 0 | 25 | 0.00% | 完成监测 | 试提 25 次，续提 0 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | val_soft1 1600×960 | 0.25 | 25 | 25 | 100.00% | 完成监测 | 试提 25 次，续提 25 次。 | [wrist/noise.csv](evidence/wrist/noise.csv) |
| 肩腕标记 | pilot0 3200×1920 | 0.50 | 100 | 100 | 100.00% | 完成监测 | 试提 100 次，续提 100 次。 | [wrist/resolution.csv](evidence/wrist/resolution.csv) |
| 肩腕标记 | pilot0 3200×1920 | 1.00 | 0 | 100 | 0.00% | 完成监测 | 试提 27 次，续提 13 次。 | [wrist/resolution.csv](evidence/wrist/resolution.csv) |
| 肩腕标记 | pilot1 3200×1920 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 100 次，续提 0 次。 | [wrist/resolution.csv](evidence/wrist/resolution.csv) |
| 肩腕标记 | pilot1 3200×1920 | 1.00 | 0 | 100 | 0.00% | 完成监测 | 试提 28 次，续提 0 次。 | [wrist/resolution.csv](evidence/wrist/resolution.csv) |
| 肩腕标记 | pilot2 3200×1920 | 0.50 | 100 | 100 | 100.00% | 完成监测 | 试提 100 次，续提 100 次。 | [wrist/resolution.csv](evidence/wrist/resolution.csv) |
| 肩腕标记 | pilot2 3200×1920 | 1.00 | 0 | 100 | 0.00% | 完成监测 | 试提 27 次，续提 11 次。 | [wrist/resolution.csv](evidence/wrist/resolution.csv) |
| 肩腕标记 | 150 mm 基线，限伸夹克 | 0.25 | 0 | 100 | 0.00% | 完成监测 | 试提 100 次，续提 0 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 肩腕标记 | 150 mm 基线，限伸夹克 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 29 次，续提 0 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 肩腕标记 | 120 mm 基线，限伸夹克 | 0.25 | 95 | 100 | 95.00% | 完成监测 | 试提 96 次，续提 95 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 肩腕标记 | 120 mm 基线，限伸夹克 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 4 次，续提 1 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 肩腕标记 | 100 mm 基线，限伸夹克 | 0.25 | 83 | 100 | 83.00% | 完成监测 | 试提 84 次，续提 83 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 肩腕标记 | 100 mm 基线，限伸夹克 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 1 次，续提 0 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 肩腕标记 | 90 mm 基线，限伸夹克 | 0.25 | 64 | 100 | 64.00% | 完成监测 | 试提 68 次，续提 64 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 肩腕标记 | 90 mm 基线，限伸夹克 | 0.50 | 0 | 100 | 0.00% | 完成监测 | 试提 0 次，续提 0 次。 | [wrist/jacket_noise.csv](evidence/wrist/jacket_noise.csv) |
| 单帧深度 | S8T4，固定第 100 帧 | 0.25 | 7481 | 10000 | 74.81% | 双侧同时超前 | 已知手底及对应关系。 | [sweep/试验说明.md](evidence/sweep/试验说明.md) |
| 固定三帧 | 10–20 mm，双侧每帧可见 | 0.25 | 2385 | 5000 | 47.70% | 窗口复测通过 | 仅五组已触发轨迹。C 组没有试验分母。 | [lead6/summary.csv](evidence/lead6/summary.csv) |
| 理想投影 | 10–20 mm，不预测 | 0.25 | 2712 | 6000 | 45.20% | 首次触发 | 同六条接近轨迹，C 组 0 / 1,000。 | [predict6/summary.csv](evidence/predict6/summary.csv) |
| 理想投影 | 8–22 mm，不预测 | 0.25 | 4588 | 6000 | 76.47% | 首次触发 | 同六条接近轨迹，C 组 0 / 1,000。 | [predict6/summary.csv](evidence/predict6/summary.csv) |
| 理想投影 | 10–20 mm，含预测 | 0.25 | 2971 | 6000 | 49.52% | 首次触发 | 同六条接近轨迹，C 组 121 / 1,000。 | [predict6/summary.csv](evidence/predict6/summary.csv) |
| 理想投影 | 8–22 mm，含预测 | 0.25 | 5357 | 6000 | 89.28% | 首次触发 | 同六条接近轨迹，C 组 700 / 1,000。 | [predict6/summary.csv](evidence/predict6/summary.csv) |
| 理想投影 | 8–22 mm，含预测 | 0.25 | 5200 | 6000 | 86.67% | 真值合规且穿衣 | 排除 157 个真实超前量不合规窗口。 | [predict6/实验说明.md](evidence/predict6/实验说明.md) |
| 机位对照 | 原高位 | 0.25 | 5342 | 6000 | 89.03% | 分支匹配达标 | 已知对应。复用已验证的动作分支。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 机位对照 | 原高位 | 0.25 | 5190 | 6000 | 86.50% | 真值合规且穿衣 | 已知对应。复用已验证的动作分支。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 机位对照 | 红圈机位 | 0.25 | 0 | 6000 | 0.00% | 分支匹配达标 | 已知对应。复用已验证的动作分支。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 机位对照 | 红圈机位 | 0.25 | 0 | 6000 | 0.00% | 真值合规且穿衣 | 已知对应。复用已验证的动作分支。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 机位对照 | 新机位 | 0.25 | 5912 | 6000 | 98.53% | 分支匹配达标 | 已知对应。复用已验证的动作分支。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 机位对照 | 新机位 | 0.25 | 5869 | 6000 | 97.82% | 真值合规且穿衣 | 已知对应。复用已验证的动作分支。 | [rig6/summary.csv](evidence/rig6/summary.csv) |
| 局部曲线 | A 组 | 0.10 | 50 | 50 | 100.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | B 组 | 0.10 | 32 | 50 | 64.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | C 组 | 0.10 | 13 | 50 | 26.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | D 组 | 0.10 | 36 | 50 | 72.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | E 组 | 0.10 | 39 | 50 | 78.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | F 组 | 0.10 | 40 | 50 | 80.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | 六组合计 | 0.10 | 210 | 300 | 70.00% | 触发提拉 | 每档每组 50 次。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | A 组 | 0.25 | 42 | 50 | 84.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | B 组 | 0.25 | 19 | 50 | 38.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | C 组 | 0.25 | 2 | 50 | 4.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | D 组 | 0.25 | 14 | 50 | 28.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | E 组 | 0.25 | 28 | 50 | 56.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | F 组 | 0.25 | 17 | 50 | 34.00% | 触发提拉 | 固定已配对色标和手底。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |
| 局部曲线 | 六组合计 | 0.25 | 122 | 300 | 40.67% | 触发提拉 | 每档每组 50 次。未重跑穿衣。 | [curve6/sensitivity.json](evidence/curve6/sensitivity.json) |

## 早期与筛选

| 阶段 | 方案 | 观察结果 | 适用范围 | 证据文件或场景 |
|---|---|---|---|---|
| 早期探索 | 单臂与双臂导轨平台 | 保留双臂参考场景 | 无同口径的成功次数。 | DressingRobot_Dual.ttt |
| 抓取识别 | 前襟与领口分割、交点、人工修正 | 旧训练素材和模型已清理 | 未留存可核实的测试分母、命中数及容差。 | 早期方案记录 |
| CoppeliaSim | 刚性校服、柔性开衫、桌面依次抓取 | 观察内外侧及袖窿形变 | 未留存能计算成功率的逐次记录。 | 早期方案记录 |
| CoppeliaSim | 逆穿、指尖复位、前移约 1 cm | 检查腕部、拇指及截面通过 | 无完整试验分母。 | 早期方案记录 |
| CoppeliaSim | 袖窿顶点对齐，单侧或双侧接触 | 1 cm、3 cm 容差和接触后前送 | 无独立试验台账。 | 早期方案记录 |
| CoppeliaSim | 下缘前下方包络、双手靠拢与前下送 | 保留前下送场景 | 无已核实的穿衣成功统计。 | DressingRobot_ForwardDown.ttt |
| Blender | 双手触及衣片后向前下送 10° | 第 134 帧进入 7.5 mm 碰撞范围 | 第 147 帧两侧下缘均未越过整手前缘。 | [blender_lab/说明.md](evidence/blender_lab/说明.md) |
| 卧姿对照 | 短袖后开襟病号服 | 整手于 135、141 帧穿出袖口 | 肩部整理、背部系合与松爪未完成。 | [gown_lab/说明.md](evidence/gown_lab/说明.md) |
| 早期站姿 | 肩前侧抓持 | 205 帧门襟间距 347.1 mm | 布料自交 18 帧。每种位置仅一次试算。 | [standing_lab/实验记录.md](evidence/standing_lab/实验记录.md) |
| 早期站姿 | 肩与门襟之间 | 205 帧门襟间距 165.0 mm | 布料自交 157 帧。 | [standing_lab/实验记录.md](evidence/standing_lab/实验记录.md) |
| 早期站姿 | 靠近门襟上端 | 205 帧门襟间距 18.6 mm | 布料自交 0 帧。继续运动出现衣人交面。 | [standing_lab/实验记录.md](evidence/standing_lab/实验记录.md) |
| 翻领夹克 | 已穿好姿态静态试穿 | 两套网格各复核 60 帧 | 最高边长比 1.0731。未测试入袖。 | [jacket_lab/说明.md](evidence/jacket_lab/说明.md) |
| 逆穿 | 原路径、短行程、调整布料参数 | 262、144、267 帧换向 | 手和袖窿仍有前后间隙，三组均未入袖。 | [roundtrip/comparison.csv](evidence/roundtrip/comparison.csv) |
| 材料 | Wear 与 Twill120 最大局部伸长 | 67.37% 降至 7.45% | 两次完整动作各检查 1,195 个时刻。 | [wrist/夹克限伸复测.md](evidence/wrist/夹克限伸复测.md) |
| 搜索 | 前襟夹点、宽度与角度初筛 | 144 个姿态方案和 61 次短程微调 | 按几何外形筛选，完整路径另列。 | [sweep/试验说明.md](evidence/sweep/试验说明.md) |
| 搜索 | 六体型、夹点和动作参数 | 记录 292 组组合 | 仅仿真接近动作，未逐一试穿。 | [lead6/实验说明.md](evidence/lead6/实验说明.md) |
| 搜索 | 机位高度、距离和俯角 | 682 个位置，22,506 种组合 | 53 个可见性并列，25 个进入噪声筛选。 | [rig6/实验报告.md](evidence/rig6/实验报告.md) |
| 局部曲线 | 首版轨迹保持 | B 组达标，C 组仅连续 2 帧 | C 组遮挡标记重现后仍保持旧点过久。 | [curve6/实验报告.md](evidence/curve6/实验报告.md) |

## 档案目录

原报告保留历史口径，旧媒体文件与部分执行脚本不在档案内。各目录还保存了参数扫描、分组与噪声复测等可核查记录。

- [blender_lab](evidence/blender_lab)　[说明.md](evidence/blender_lab/说明.md)
- [gown_lab](evidence/gown_lab)　[说明.md](evidence/gown_lab/说明.md)
- [standing_lab](evidence/standing_lab)　[实验记录.md](evidence/standing_lab/实验记录.md)
- [jacket_lab](evidence/jacket_lab)　[说明.md](evidence/jacket_lab/说明.md)
- [roundtrip](evidence/roundtrip)　[early_tracking.md](evidence/roundtrip/early_tracking.md)、[pass1_entry.md](evidence/roundtrip/pass1_entry.md)、[pass1_tracking.md](evidence/roundtrip/pass1_tracking.md)、[pass2_tracking.md](evidence/roundtrip/pass2_tracking.md)、[README.md](evidence/roundtrip/README.md)
- [shoulder](evidence/shoulder)　[README.md](evidence/shoulder/README.md)
- [wrist](evidence/wrist)　[README.md](evidence/wrist/README.md)、[夹克限伸复测.md](evidence/wrist/夹克限伸复测.md)
- [batch18](evidence/batch18)　[实验报告.md](evidence/batch18/实验报告.md)
- [fit6](evidence/fit6)　[测量说明.md](evidence/fit6/测量说明.md)、[穿衣方案与结果.md](evidence/fit6/穿衣方案与结果.md)
- [front1](evidence/front1)　[实验说明.md](evidence/front1/实验说明.md)
- [front2](evidence/front2)　[正面双目标记试验.md](evidence/front2/正面双目标记试验.md)
- [front3](evidence/front3)　[三点重建试验.md](evidence/front3/三点重建试验.md)
- [midgrip](evidence/midgrip)　[说明.md](evidence/midgrip/说明.md)
- [sweep](evidence/sweep)　[试验说明.md](evidence/sweep/试验说明.md)
- [lead6](evidence/lead6)　[实验说明.md](evidence/lead6/实验说明.md)
- [predict6](evidence/predict6)　[实验说明.md](evidence/predict6/实验说明.md)
- [rig6](evidence/rig6)　[实验报告.md](evidence/rig6/实验报告.md)
- [pixel6](evidence/pixel6)　[实验报告.md](evidence/pixel6/实验报告.md)
- [curve6](evidence/curve6)　[实验报告.md](evidence/curve6/实验报告.md)
