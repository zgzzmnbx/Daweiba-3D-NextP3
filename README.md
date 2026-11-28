# 全新小鹏 P7 · 模型与车机界面

版本 0.1.2。车型为 2025 年发布的第二代 P7（E29）。模型采用新月银外观，以小鹏公布的车身尺寸、侧照、灯组近照和配置器图片为参考。车机界面为面向横屏的原创中文交互原型。

## 打开成品

[打开公网车机预览](http://118.196.107.182:1244/)。手机横屏可拖动车身环视，也可直接查看[车机首页大图](http://118.196.107.182:1244/preview.png)。

| 文件 | 用途 |
| --- | --- |
| [Blender 工程](model/P7-E29.blend) | 用 Blender 5.3 打开。车身面板、玻璃、灯具、轮组、座舱与中控屏可分别编辑。 |
| [通用三维文件](model/P7-E29.glb) | 面向支持 glTF 2.0 的三维工具，包含车辆、材质和中控屏贴图。 |
| [车机界面](cockpit/index.html) | 双击后在现代浏览器中打开。也可将整个 `cockpit` 目录作为 WebView 的本地资源，入口为 `index.html`。 |
| [座舱离线包](P7-座舱离线包.zip) | 用于复制到其他设备。解压后打开包内 `index.html` 即可。 |
| [官图与模型对照](reference/E29-comparison.png) | 上排为前侧对照，下排为按两轮中心对齐的右侧视图。紫线来自实际模型渲染的上轮廓。 |
| [界面预览](cockpit/preview.png) | 实际浏览器截图，已作为贴图打包进 Blender 工程的中控屏。 |
| [座舱内的中控屏](cockpit/in-car.png) | 从 Blender 座舱内相机拍摄，可检查屏幕大小、朝向及界面贴图。 |

## 公网预览

火山云 Caddy 接收 `118.196.107.182:1244` 的 HTTP 请求，经 Tailscale 转发给 SM-4070 的 `100.89.168.97:18766`。源站直接读取本项目的 `cockpit/`。修改页面或环视图后刷新公网地址即可看到更新。访问期间，4070 需要开机并连上 Tailscale。

- Windows 计划任务 `XPeng-P7-Origin` 开机运行，以 LOCAL SERVICE 身份启动[源站程序](ops/serve_cockpit.py)。运行副本位于 `C:\Program Files\XPeng P7 Origin\serve_cockpit.py`，使用本机 Blender 5.3 自带的 Python。修改源站程序后需更新运行副本并重新启动任务。
- 云端服务为 `xpeng-p7-cockpit.service`，其[代理配置](ops/Caddyfile)位于 `/opt/xpeng-p7-cockpit/Caddyfile`。本机私网端口的入站规则仅放行火山云的 Tailscale 地址。
- 已在本地新增、改写并删除测试文件，从公网依次读到初始内容、新内容和 HTTP 404。云端移除静态副本后，再次验证了首页、横屏触控环视和位置灯切换。

## 操作

- 在车辆区域水平拖动即可环视一周。也可选前侧、侧面、后侧。键盘聚焦车辆后，用方向键旋转、Home 复位。
- 点位置灯后，前后灯效随角度切换。中央门锁显示锁定状态。
- 点续航卡可设置充电上限。最近行程可查看行驶时间、平均速度和能耗曲线。
- 空调可设置电源、16–30 °C 温度和六种风量状态。驾驶模式提供节能、标准、运动。设置保存在当前浏览器。
- 右上角可进入全屏。面板通过关闭按钮或 Esc 退出。

## 建模与显示

- Blender 使用米制，前方为 −X。参考长宽高为 5017 × 1970 × 1427 mm，前后轴距 3008 mm，标称宽度不含后视镜。轮圈造型取自银色官图；配置器前侧参考展示另一种轮圈和车色。
- 在大纲中开启 `Reference | E29 right side`、打开视图叠加层，从 +Y 方向使用正交视图，可对照轮心标定的右侧照片。参考照片保留拍摄透视。相机 `Camera | centre display` 提供简化座舱内的屏幕视图。
- 网页使用同一工程渲染的 36 个方位，每 10° 一帧。开灯与关灯各一组，WebP 透明背景，资源和字体均随目录交付。
- 「liner」在本版按 Linear 处理。石墨色底、细边框和淡紫色用于层级和选中态。示例电量为 82%，续航数字由 820 km 乘以示例电量并取整，行程与能耗为演示数据。
- 车身曲面依据公开照片重建，座椅、仪表台和屏幕支架为简化结构。实车安装、车机系统权限、车辆信号和控制接口均需在目标设备上对接验证。

## 本机验证

- 在 Blender 5.3 重开工程，读取求值后的几何顶点，排除两侧后视镜后得到外包络 5017.0 × 1970.0 × 1427.0 mm。由前后轮胎网格分别求中心，实测轴距 3008.0 mm。
- 将 GLB 导入空白场景，读回 342 个网格节点。中控屏贴图与网页截图的 SHA-256 一致，侧照与棚拍光照均已打包。
- 在断网的 Edge 中逐帧打开 72 张车身图，验证触控拖动、键盘、预设视角、开关灯、门锁、充电上限、温度边界、模式保存、全屏和弹层退出。横屏尺寸及验收口径见[版本计划](00-docs/00-PRD/02-当前版本计划.md)。

## 重新生成

使用 Blender 5.3 与 Python 3。仅转换 WebP 时需要 Pillow。以下命令从项目根目录执行，将 `blender` 替换为本机 Blender 可执行文件路径。打开现有成品无需运行这些命令。

```text
blender -b --factory-startup --python-exit-code 1 -P model/build.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --orbit
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --orbit --off
python model/pack_frames.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --pack-display
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --export
```

更新屏幕贴图前，把新界面截图保存为 `cockpit/preview.png`。渲染中间文件位于 `Codex-Temp/turntable/`。Blender 工程已打包屏幕、参考侧照和棚拍环境。

## 资料来源

| 用途 | 来源 |
| --- | --- |
| E29 身份与设计师发布的外观图 | [小鹏全球新闻中心](https://www.xpeng.com/pressroom/blog/1) |
| 外形、车身比例与座舱 | [小鹏 P7 中国官网](https://www.xiaopeng.com/p7n.html) |
| 整车尺寸、轴距、续航和 15.6 英寸三轴灵动屏 | [官方参数配置表](https://www.xiaopeng.com/p7n/configuration.html) |
| 侧窗、肩线、轮圈与两轮中心 | [官方右侧照片原图](https://xps01.xiaopeng.com/cms/material/pic/2025/08-23/pic_20250823215330_16201.jpg) |
| 机盖分缝、折角灯组、矩阵灯与下格栅 | [官方前脸近照](https://xps01.xiaopeng.com/cms/material/pic/2025/08-23/pic_20250823215330_31267.jpg) |
| 后风挡、尾灯与后肩 | [官方后侧照片](https://s-cdn.xpeng.com/commoncms/prod/2025-06-02/29638e042b114d92aab9c6b6f0cf1d70.png) |
| 820 车型前侧构图参照 | [小鹏配置器公开图片](https://xps001.x-peng.com/2026-03-13/xp/0de4e602941e46228b68e9fb2b8b95ed.png) |
| 棚拍环境光 | [Poly Haven · Studio Small 09](https://polyhaven.com/a/studio_small_09)，CC0。 |
| 西文字体 | [Vercel Geist](https://github.com/vercel/geist-font)，授权随附于 [字体许可](cockpit/assets/Geist-LICENSE.txt)。 |

官方图片保存在 `reference`，用于车型研究、对照和 Blender 辅助定位。车机里的全部车身环视帧均由本项目的几何模型渲染。
