# 董泽豪 · 三项目精简版作品集

作品集收录覆盖路径规划、草坪激光 SLAM 与多传感器融合、ROS 2 农田自主导航三个项目。站点使用 HTML、CSS 与 JavaScript。

## 文案规范与最新修订

导航、栏目标题和项目介绍统一使用专业技术表述，以研究对象、实现方法与展示范围组织内容，避免口号式标题和口语化设问。
第三个项目用静态图解说明农田机器人如何定位、规划、对动态障碍作出决策，并根据底盘和工具反馈推进作业。技术栏目包括「导航与路径规划」「视觉感知与融合定位」「行为决策与动态避障」「运动控制与执行反馈」「系统架构」。[ROS 2 工程仓库](https://github.com/caihao1B/ROS2-Navigation)
旧版 Dino 与机械臂页面的取材说明见 `docs/DINO_P13_SHOWCASE_ZH.md`。`reports/research-first-*`、`professional-*`、`dino-p13-*` 和 `merged-*` 是此前版本的检查记录。
此前文案修订摘要见 `docs/PROFESSIONAL_COPY_REVISION_ZH.md`。

## 本地打开

Windows 双击 START_PREVIEW.cmd。它会检查可用的 Python 3（先 py，后 python），并打开实际的本地地址。
也可在本目录执行 `python preview_server.py`；默认端口 8000，冲突时自动换端口。Ctrl+C 停止。
不启动服务时可直接双击 index.html。保留完整 assets 文件夹。

## 三个项目

- index.html：简短介绍、三个项目入口、教育与联系方式。
- ccpp.html：覆盖路线、全部案例、三层视图与两段转弯视频；首页项目卡片和此详情页均提供 [CCPP 工程源码](https://github.com/caihao1B/CCPP) 入口，对应 CCPP Mowing Planner v2.1.0。
- [草坪激光 SLAM 与多传感器融合](grassland-slam.html) 展示扫描配准、平面状态估计、真实重访位姿图和外部农田选点对照，页面内提供农田实测点云视频、RTK 轨迹对照与草坪 GNSS 留出评价，代码见授权项目仓库。
- `ros2.html` 展示 ROS 2 农田多任务自主导航。首页第三张卡打开技术详情，项目总览中的架构图链接到 `ros2.html#system`。旧书签 `ros2.html#coverage` 继续可用。
- projects.html：三个项目之间的关系。

第一项保留原始覆盖路径回放。第二项使用公开实测点云与参考轨迹制作同步视频，并按连续留出时段展示草坪定位结果。第三个项目的图解说明观测、决策和执行反馈的关系，详细算法及复算命令见工程仓库。

## 修改位置

介绍文字修改对应 HTML。统一样式在 `assets/portfolio.css`，三项目布局在 `assets/merged.css`。第三项的本地图示在 `assets/field-navigation/`。
首页照片为 assets/images/zehao-dong-portrait.png，使用原始照片文件，通过 CSS 控制显示尺寸。
不要为了页面效果修改原始轨迹、模型参数或结果数据。

## 检查与打包

```text
python tools/check_site.py
python tools/check_preview.py
python tools/package_portfolio.py
```

打包脚本更新文件哈希清单，在本目录上一级生成 Zehao_Portfolio_Concise_All.zip。
预览服务器支持第一项覆盖规划的媒体区间读取。第三项的图示可以直接在本地浏览器中打开。
历史合并检查见 docs/MERGED_SITE_VALIDATION_ZH.md，对应 reports/merged- 前缀。
其余 reports 与 PROJECT03_VALIDATION_ZH.md 属于原包历史材料，不代表本版测试结果。
可选旧浏览器回归工具 tools/browser_smoke.py 仅覆盖前两项及概述页，需已有 Playwright 与浏览器；不需要为了浏览本站安装它。

## GitHub Pages 同步

发布目标为 https://github.com/caihao1B/caihao1b.github.io 的 main 分支，网站地址为 https://caihao1b.github.io/ 。将本目录内容放在仓库根目录，使 index.html 和 assets 直接位于发布根目录。
本地编辑后需另行提交并同步，再核对相应提交的 Pages 部署结果。
后续修改先读 `AGENTS.md`。农田导航的素材来源见[工程仓库资源说明](https://github.com/caihao1B/ROS2-Navigation/blob/main/THIRD_PARTY_NOTICES.md)。旧版机械臂资料的归属见 `assets/source/yzbot/SOURCE-NOTES.txt`。
