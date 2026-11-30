# 农田激光特征与 RTK 对照的媒体来源

AG-LOAM C1 数据由 University of California, Riverside 的 Hanzhe Teng、Yipeng Wang、Dimitrios Chatziparaschis 和 Konstantinos Karydis 发布。项目对公开扫描执行几何选点和激光配准，将轨迹与接收机的 RTK 固定解位置关联后重新制图。视频、海报和 C1 轨迹对照图沿用 CC BY-SA 4.0。[数据说明](https://github.com/UCR-Robotics/AG-LOAM#dataset) · [数据登记](https://registry.opendata.aws/ag-loam/) · [数据许可](https://creativecommons.org/licenses/by-sa/4.0/)

视频取序列的 106–130 秒，覆盖地头转向。左图以雷达为原点，显示当前扫描的有效回波及进入几何组的原始回波；右图显示同一时间的平面激光轨迹和 RTK 天线参考。相机方位、地图比例尺和播放速率在片段中固定。激光组使用前 60 秒的平面旋转和平移对齐参考，全程固定尺度为 1。RTK 观测只用于坐标对齐和评价。

轨迹图使用共同匹配时刻。上图显示全程平面轨迹，下图画出后续评价段各时刻的水平位置差。数据检查依据每对坐标重新计算欧氏距离与 RMSE。几何组相对同点数的空间采样组，水平位置差 RMSE 降低 9.70 cm。全量回波、空间采样和几何选点的 RMSE 分别为 0.807、0.896 和 0.799 m。几何选点的轨迹由纯激光里程计生成。比较对象是雷达估计位置和天线参考位置，结果随对齐时段、杆臂与时间约定而变。

使用完整的 C1 实验输出复算时，输入目录应含 `frontend/cache/*.npz` 和 `rtk/results/{paired_positions.csv,metrics.json}`。命令依赖 NumPy、Pillow、Matplotlib、含 libx264 的 FFmpeg 和中文字体。

```bash
python render_c1.py --study /data/ag_loam_c1_study --font /fonts/cjk.ttc --ffmpeg /usr/bin/ffmpeg --out /output/field-visuals
```

[视频](c1-feature-motion.mp4) · [海报](c1-feature-motion.jpg) · [对照图](c1-rtk-evaluation.png) · [数值、解码与哈希检查](c1-visual-verification.json)
