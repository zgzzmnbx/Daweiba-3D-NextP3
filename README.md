# 全新小鹏 P7 · 模型与车机界面

车机版本 0.2.1，Blender 模型版本 0.2.0。车型为 2025 年发布的第二代 P7（E29）。默认外观为星瀚绿，提供七种车漆。掀背尾门、尾翼及尾灯依据实车照片重建，车机支持连续触控环视。

## 打开成品

[打开公网车机预览](http://118.196.107.182:1244/) · [直接看正后方](http://118.196.107.182:1244/?view=rear) · [车机首页大图](http://118.196.107.182:1244/preview.png)

| 文件 | 用途 |
| --- | --- |
| [Blender 工程](model/P7-E29.blend) | 用 Blender 5.3 打开。车身面板、玻璃、灯具、轮组、座舱与中控屏可分别编辑。 |
| [通用三维文件](model/P7-E29.glb) | glTF 2.0 车辆及中控屏贴图，包含七个具名的 `KHR_materials_variants` 车漆方案。 |
| [车机界面](cockpit/index.html) | 双击后在现代浏览器中打开。也可将整个 `cockpit` 目录作为 WebView 的本地资源，入口为 `index.html`。 |
| [座舱离线包](P7-座舱离线包.zip) | 用于复制到其他设备。解压后打开包内 `index.html` 即可。 |
| [官图与模型对照](reference/E29-comparison.png) | 上排为前侧对照，下排为按两轮中心对齐的右侧视图。紫线来自实际模型渲染的上轮廓。 |
| [车尾修改前后对照](reference/E29-rear-comparison.png) | 新月银、同一机位与灯态，对比 0.1.2 和 0.2.0 的后侧与正后方。 |
| [界面预览](cockpit/preview.png) | 实际浏览器截图，已作为贴图打包进 Blender 工程的中控屏。 |
| [座舱内的中控屏](cockpit/in-car.png) | 从 Blender 座舱内相机拍摄，可检查屏幕大小、朝向及界面贴图。 |

项目根目录随附本地 Git 备份 `P7-本地Git备份.bundle`。用 `git clone P7-本地Git备份.bundle P7` 可还原仓库。`v0.1.2` 为早期外观，`v0.2.0` 为七色车尾版，`v0.2.1` 为连续环视版。

## 公网预览

火山云 Caddy 接收 `118.196.107.182:1244` 的 HTTP 请求，经 Tailscale 转发给 SM-4070 的 `100.89.168.97:18766`。源站直接读取本项目的 `cockpit/`。修改页面或环视图后刷新公网地址即可看到更新。访问期间，4070 需要开机并连上 Tailscale。

- Windows 计划任务 `XPeng-P7-Origin` 开机运行，以 LOCAL SERVICE 身份启动[源站程序](ops/serve_cockpit.py)。运行副本位于 `C:\Program Files\XPeng P7 Origin\serve_cockpit.py`，使用本机 Blender 5.3 自带的 Python。修改源站程序后需更新运行副本并重新启动任务。
- 首次打开或更换车漆、灯态时，浏览器先载入覆盖一整圈的小图集，再补充细节。拖动途中连续使用本机资源，松手后再应用已到达的高清图集。首次下载时间随公网链路变化。
- 云端服务为 `xpeng-p7-cockpit.service`，其[代理配置](ops/Caddyfile)位于 `/opt/xpeng-p7-cockpit/Caddyfile`。本机私网端口的入站规则仅放行火山云的 Tailscale 地址。
- 已在本地新增、改写并删除测试文件，从公网依次读到初始内容、新内容和 HTTP 404。云端移除静态副本后，再次验证了首页、横屏触控环视和位置灯切换。

## 操作

- 点车型名称下方的色块选漆。新用户默认星瀚绿，另有新月银、微星灰、星暮紫、星芒蓝、律动黄和哑光新月银。浏览器记住选择，切换车色时保留当前角度和灯态。
- 在车辆区域水平拖动可连续旋转，松手停在当前角度。可直接选前侧、侧面、后侧或正后。聚焦车辆后，方向键每次转 10°，Home 回到前侧。
- 点位置灯后，前后灯效随角度切换。中央门锁显示锁定状态。
- 点续航卡可设置充电上限。最近行程可查看行驶时间、平均速度和能耗曲线。
- 空调可设置电源、16–30 °C 温度和六种风量状态。驾驶模式提供节能、标准、运动。设置保存在当前浏览器。
- 右上角可进入全屏。面板通过关闭按钮或 Esc 退出。

## 建模与显示

- Blender 使用米制，前方为 −X。参考长宽高为 5017 × 1970 × 1427 mm，前后轴距 3008 mm，标称宽度不含后视镜。轮圈造型取自银色官图；配置器前侧参考展示另一种轮圈和车色。
- 在大纲中开启 `Reference | E29 right side`、打开视图叠加层，从 +Y 方向使用正交视图，可对照轮心标定的右侧照片。参考照片保留拍摄透视。相机 `Camera | centre display` 提供简化座舱内的屏幕视图。
- 尾翼采用小幅抬起的展示姿态。下方可见升降支架、贯穿灯带与外张的分段角灯。后杠包含独立的反光条、车身色饰面和中央牌照座。
- 在 Blender 的 glTF 2.0 插件设置中启用 **Material Variants**，打开 3D 视图侧栏的 **glTF Variants**，选中车色后点 **Display Variant**。53 个车漆材质槽同步切换。车漆依官网色卡和实拍图近似匹配。
- 每种车漆均用 Cycles 单独渲染 36 个方位，每 10° 一帧，开灯与关灯各一组。共 504 张透明 WebP，随车机目录和离线包交付。
- 拖动时，WebGL 把相邻两张 Cycles 图按原相机投影到车身网格，并用深度判断遮挡。环视网格有 18,650 个三角面。未启用 WebGL 的浏览器使用每圈 180 个角度的本地图集。预设视角使用 1120 × 510 的原始渲染。
- 「liner」在本版按 Linear 处理。石墨色底、细边框和淡紫色用于层级和选中态。示例电量为 82%，续航数字由 820 km 乘以示例电量并取整，行程与能耗为演示数据。
- 车身曲面依据公开照片重建，座椅、仪表台和屏幕支架为简化结构。实车安装、车机系统权限、车辆信号和控制接口均需在目标设备上对接验证。

## 本机验证

- 在 Blender 5.3 重开工程，读取求值后的几何顶点，排除两侧后视镜后得到外包络 5017.0 × 1970.0 × 1427.0 mm。由前后轮胎网格分别求中心，实测轴距 3008.0 mm。
- 在 Blender 和 GLB 中核对了七种车漆的名称、基色与材质槽。GLB 导入空场景后共 397 个车辆网格节点。中控屏贴图与网页截图的 SHA-256 一致，侧照与棚拍环境已打包。
- 在 Edge 中从本地文件逐帧解码 504 张车身图。核对了切色、切灯、键盘、窄屏布局、旧设置升级和刷新保留，再通过公网入口实测触控与选色。横屏尺寸及既有车机控制的验收口径见[版本计划](00-docs/00-PRD/02-当前版本计划.md)。
- [触控回归测试](tests/orbit-drag.cjs)在模拟 150 ms 图片请求延迟的条件下执行往返拖动，读取画面像素，检查中途变化、跨零度反向、松手角度，以及切色、关灯和正后预设。测试覆盖 WebGL 和关闭 WebGL 的 Canvas 2D 模式。

## 重新生成

使用 Blender 5.3 与 Python 3。图集打包需要 Pillow。生成软件绘制图集和运行触控回归时使用 Node.js、Playwright Core 和 Chromium。可通过 `P7_PLAYWRIGHT`、`P7_CHROMIUM` 指定本机已有的模块与浏览器路径。以下命令从项目根目录执行。

```text
blender -b --factory-startup --python-exit-code 1 -P model/build.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --orbit --all-paints
python model/pack_frames.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/pack_orbit_mesh.py
python model/pack_orbit_atlases.py
node model/pack_orbit_fallback.cjs
node tests/orbit-drag.cjs
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --pack-display
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --export
```

更新屏幕贴图前，把新界面截图保存为 `cockpit/preview.png`。渲染中间文件位于 `Codex-Temp/paint-turntable/<车漆>/<on 或 off>/`。Blender 工程已打包屏幕、参考侧照和棚拍环境。

## 资料来源

| 用途 | 来源 |
| --- | --- |
| E29 身份与设计师发布的外观图 | [小鹏全球新闻中心](https://www.xpeng.com/pressroom/blog/1) |
| 外形、车身比例与座舱 | [小鹏 P7 中国官网](https://www.xiaopeng.com/p7n.html) |
| 整车尺寸、轴距、续航和 15.6 英寸三轴灵动屏 | [官方参数配置表](https://www.xiaopeng.com/p7n/configuration.html) |
| 侧窗、肩线、轮圈与两轮中心 | [官方右侧照片原图](https://xps01.xiaopeng.com/cms/material/pic/2025/08-23/pic_20250823215330_16201.jpg) |
| 机盖分缝、折角灯组、矩阵灯与下格栅 | [官方前脸近照](https://xps01.xiaopeng.com/cms/material/pic/2025/08-23/pic_20250823215330_31267.jpg) |
| 后风挡、尾灯与后肩 | [官方后侧照片](https://s-cdn.xpeng.com/commoncms/prod/2025-06-02/29638e042b114d92aab9c6b6f0cf1d70.png) |
| 活动尾翼、灯带边界与牌照座 | [小鹏官方尾部近照](https://xps01.xiaopeng.com/cms/material/pic/2026/03-12/pic_20260312093325_55882.jpg)及[新出行多角度实拍](https://www.xchuxing.com/article/156110) |
| 七种首发车漆及正式名称 | [小鹏上市公告](https://www.xiaopeng.com/news/company_news/5494.html) |
| 820 车型前侧构图参照 | [小鹏配置器公开图片](https://xps001.x-peng.com/2026-03-13/xp/0de4e602941e46228b68e9fb2b8b95ed.png) |
| 棚拍环境光 | [Poly Haven · Studio Small 09](https://polyhaven.com/a/studio_small_09)，CC0。 |
| 西文字体 | [Vercel Geist](https://github.com/vercel/geist-font)，授权随附于 [字体许可](cockpit/assets/Geist-LICENSE.txt)。 |

官方图片保存在 `reference`，用于车型研究、对照和 Blender 辅助定位。车机里的全部车身环视帧均由本项目的几何模型渲染。
