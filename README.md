# 全新小鹏 P7 · 模型与车机界面

车机 **0.3.0** 使用 WebGL 2 实时绘制第二代小鹏 P7（E29）的完整 Blender 模型。默认星瀚绿、原款分叉轮毂，可选白色十字轮毂。七种车漆和前后位置灯随当前视角着色。车机版本常驻左下角，模型几何版本为 **0.4.0**。

GitHub 首页收录当前进度和实际界面截图。下一阶段优先在车内安卓平板上跑通座舱，并与原车仪表核对第一条真实电量。[GitHub 项目首页](https://github.com/zgzzmnbx/Daweiba-3D-NextP3) · [安卓车载中枢路线图](00-docs/00-PRD/03-安卓车载中枢路线图.md)

## 打开成品

[局域网车机](http://192.168.31.102:1244/) · [公网车机](http://118.196.107.182:1244/) · [轮毂与灯组细节对照](http://118.196.107.182:1244/realtime-detail.webp) · [公网正后方](http://118.196.107.182:1244/?view=rear) · [风挡、车尾和两套轮毂对照](http://118.196.107.182:1244/shape-wheel-review.png) · [车机首页大图](http://118.196.107.182:1244/preview.png)

| 文件 | 用途 |
| --- | --- |
| [Blender 工程](model/P7-E29.blend) | 用 Blender 5.3 打开。车身面板、玻璃、灯具、轮组、座舱与中控屏可分别编辑。 |
| [原款轮毂 GLB](model/P7-E29.glb) · [白色十字轮毂 GLB](model/P7-E29-白色十字.glb) | 两套独立轮组，各自包含中控屏贴图和七个具名的 `KHR_materials_variants` 车漆方案。 |
| [同机位实时细节](cockpit/realtime-detail.webp) | 并排查看旧环视与实时 3D 的前轮、车漆和前灯，下方为白色十字轮毂。 |
| [本版实车与模型对照](reference/E29-shape-wheel-review.png) | 银色前侧与正侧官图、蓝车收翼实拍，以及同机位的 0.3.0、0.4.0 模型。末行是两种可选轮毂的正面渲染。 |
| [车机界面](cockpit/index.html) | 双击后在现代浏览器中打开。也可将整个 `cockpit` 目录作为 WebView 的本地资源，入口为 `index.html`。 |
| [座舱离线包](P7-座舱离线包.zip) | 用于复制到其他设备。解压后打开包内 `index.html` 即可。 |
| [官图与模型对照](reference/E29-comparison.png) | 左列为银色官图，中列为 0.2.0，右列为 0.3.0。前侧、后侧按可见轮圈标定相机，正侧按轮心对齐。新旧模型使用相同的对照光照。 |
| [车尾修改前后对照](reference/E29-rear-comparison.png) | 新月银、同一机位与灯态，对比 0.1.2 和 0.2.0 的后侧与正后方。 |
| [界面预览](cockpit/preview.png) | 实际浏览器截图，已作为贴图打包进 Blender 工程的中控屏。 |
| [座舱内的中控屏](cockpit/in-car.png) | 从 Blender 座舱内相机拍摄，可检查屏幕大小、朝向及界面贴图。 |

项目根目录随附本地 Git 备份 `P7-本地Git备份.bundle`。用 `git clone P7-本地Git备份.bundle P7` 可还原仓库。`v0.4.0` 与 `cockpit-v0.3.0` 对应本版模型和车机。

## 局域网与公网预览

与 SM-4070 在同一局域网的手机或电脑可直接打开 `http://192.168.31.102:1244/`。Windows IP Helper 的 IPv4 端口转发把该地址接到本机源站 `100.89.168.97:18766`。入站规则 `XPeng-P7-Cockpit-LAN-1244` 限定本机以太网接口、TCP 1244 与来源网段 `192.168.31.0/24`。如果路由器重新分配 4070 的地址，需要相应更新转发和规则。

火山云 Caddy 接收 `118.196.107.182:1244` 的 HTTP 请求，经 Tailscale 转发给 SM-4070 的 `100.89.168.97:18766`。源站直接读取本项目的 `cockpit/`。修改页面或环视图后刷新公网地址即可看到更新。访问期间，4070 需要开机并连上 Tailscale。

- Windows 计划任务 `XPeng-P7-Origin` 开机运行，以 LOCAL SERVICE 身份启动[源站程序](ops/serve_cockpit.py)。运行副本位于 `C:\Program Files\XPeng P7 Origin\serve_cockpit.py`，使用本机 Blender 5.3 自带的 Python。修改源站程序后需更新运行副本并重新启动任务。
- 首次打开先显示前侧预览，随后载入随站点提供的实时引擎、完整车辆和棚拍环境。之后拖动、换漆、换轮毂及切灯都在本机完成。WebGL 2 或所需浮点渲染能力不可用时，车机自动载入原有的多机位环视。
- 云端服务为 `xpeng-p7-cockpit.service`，其[代理配置](ops/Caddyfile)位于 `/opt/xpeng-p7-cockpit/Caddyfile`。Caddy 连接源站的超时为 10 秒，连接失败时可在 20 秒窗口内重试，以适应 Tailscale 中继。源站的私网入站规则仅放行火山云节点。
- 已在本地新增、改写并删除测试文件，从公网依次读到初始内容、新内容和 HTTP 404。云端移除静态副本后，再次验证了首页、横屏触控环视和位置灯切换。

## 操作

- 点车型名称下方的色块选漆。新用户默认星瀚绿，另有新月银、微星灰、星暮紫、星芒蓝、律动黄和哑光新月银。浏览器记住选择，切换车色时保留当前角度和灯态。
- 点车漆旁的「原款轮毂」选择「白色十字」。四个车轮同步更换。浏览器记住轮毂选择，换轮毂时保留当前的水平角度、俯仰、车漆和灯态。
- 在车辆区域左右拖动可绕车一圈，上拖看车顶，下拖看车底，斜拖可同时调整两个方向。俯仰范围为 −88° 至 +88°。松手、换色和切灯都保留视角。窄屏上可从车辆区域外滑动页面。
- 点前侧、侧面、后侧或正后可回到对应的平视角度。键盘聚焦车辆后，左右键旋转，上下键俯仰，每次 10°，Home 恢复初始前侧。
- 点位置灯后，前后灯效随角度切换。中央门锁显示锁定状态。
- 点续航卡可设置充电上限。最近行程可查看行驶时间、平均速度和能耗曲线。
- 空调可设置电源、16–30 °C 温度和六种风量状态。驾驶模式提供节能、标准、运动。设置保存在当前浏览器。
- 右上角可进入全屏。面板通过关闭按钮或 Esc 退出。

## 建模与显示

- Blender 使用米制，前方为 −X。参考长宽高为 5017 × 1970 × 1427 mm，前后轴距 3008 mm，标称宽度不含后视镜。在场景自定义属性「轮毂样式」中，选 0 显示原款分叉轮毂，选 1 显示四片宽白辐条的十字轮毂。两套轮组都可在「05 | Wheels」集合中编辑。
- 在大纲中开启 `Reference | E29 right side`、打开视图叠加层，从 +Y 方向使用正交视图，可对照轮心标定的右侧照片。两台 `Camera | E29 front-quarter`、`Camera | E29 rear-quarter` 相机带有官图背景。查斜视角时把输出尺寸设为 904 × 508，再选相机按 Ctrl + 小键盘 0。相机 `Camera | centre display` 提供简化座舱内的屏幕视图。
- 前灯由机盖灯段、贯穿日行灯、矩阵光学件和下折灯段组成。侧窗分为前门、后门和后三角窗，机盖及后肩接在玻璃开口边缘。尾翼沿掀背曲面收起，叶片、尾灯与后杠可分别编辑。
- 在 Blender 的 glTF 2.0 插件设置中启用 **Material Variants**，打开 3D 视图侧栏的 **glTF Variants**，选中车色后点 **Display Variant**。56 个车漆材质槽同步切换。车漆依官网色卡和实拍图近似匹配。
- 实时模式直接使用 Blender 求值后的网格、分裂法线和中控屏 UV。原款 463 个网格对象、394,698 个三角面，白色十字 459 个、391,514 个。按材质和可见性合批，四个轮组连同卡钳、刹车盘、侧壁字样均有独立几何。
- 实时棚拍采用空影棚 HDR 环境和五盏面光源。车漆的金属度、底漆与清漆粗糙度，以及灯组的发光状态在浏览器中计算。预先保存的是地面接触阴影、局部环境遮蔽和五盏固定灯的可见度。车漆高光、玻璃反射随视角变化。
- 画布按设备像素绘制，长边上限为 3584 像素。按住拖动与松手使用同一网格和分辨率。实时上下文丢失时暂用原环视，恢复后继续原视角及当前外观。
- 为兼容模式，每种车漆均用 Cycles 单独渲染 36 个方位，每 10° 一帧，开灯与关灯各一组。共 504 张透明 WebP，随车机目录和离线包交付。
- 车机默认使用低机位、95 mm 镜头。六个额外俯仰高度每层采样 12 个方位，为七色、双灯态提供 1,008 张补充渲染。所有机位均以 1120 × 510 渲染。打包时只裁掉透明边缘，保留灯带、玻璃和轮圈的原始像素。俯视车头或车尾时，相机自动拉开，以容纳车身全长。
- 兼容模式的白色十字轮毂使用实际轮组和车身的遮挡关系，单独渲染 180 个水平方位及 72 个俯仰机位。七色与两种灯态复用同一组轮毂画面。轮圈、轮胎、刹车盘和卡钳在各机位一起参与遮挡。
- 在兼容模式，WebGL 1 把相邻方位和高度的最多四张照片投影到当前轮组对应的网格上。原款为 21,261 个三角面，白色十字为 21,134 个三角面。关闭 WebGL 后，平视用间隔 2° 的原尺寸图逐帧绘制，附近角度在内存中提前解码。俯仰使用相同网格和原尺寸照片，由 Canvas 2D 显示。支持 Web Worker 的多核设备可分行并行绘制。
- 「liner」在本版按 Linear 处理。石墨色底、细边框和淡紫色用于层级和选中态。示例电量为 82%，续航数字由 820 km 乘以示例电量并取整，行程与能耗为演示数据。
- 车身曲面依据公开照片重建，座椅、仪表台和屏幕支架为简化结构。实车安装、车机系统权限、车辆信号和控制接口均需在目标设备上对接验证。

## 本机验证

- 在 Blender 5.3 重开工程后，按几何顶点测得不含后视镜的外包络为 5019.9 × 1970.0 × 1427.0 mm，尾灯回折件的最外点比参考车长多 2.9 mm。前后轮胎网格给出的轴距为 3008.0 mm。
- 在 904 × 508 的官图上以轮圈标定机位。前挡近侧边缘在第 236 像素行的误差由 18.3 像素降至 1.0 像素。后窗近侧下角误差为 3.2 像素，横灯近侧端点由约 11 像素降至 4.1 像素，向下折的角灯下端仍有 6.6 像素偏差。
- 两个 GLB 重新导入空场景后，原款得到 463 个网格节点，白色十字得到 459 个。每个 GLB 都有七色车漆及相同像素的中控屏。Blender 内嵌屏幕贴图与网页截图的 SHA-256 一致，两个斜视角官图、侧照与棚拍环境均已打包。
- 在 Edge 中从本地文件逐帧解码 504 张车身图。核对了切色、切灯、键盘、窄屏布局、旧设置升级和刷新保留，再通过公网入口实测触控与选色。横屏尺寸及既有车机控制的验收口径见[版本计划](00-docs/00-PRD/02-当前版本计划.md)。
- [实时车辆回归](tests/vehicle-realtime.cjs)屏蔽整套环视图集，检查实际三角面数、物理像素、持续拖动、前后灯与两个可见车轮。覆盖 28 种外观、刷新、显卡上下文丢失和恢复。
- 兼容模式的[触控回归测试](tests/orbit-drag.cjs)在模拟 150 ms 资源延迟时读取拖动画面像素，覆盖水平、垂直、斜向手势和跨零度反向。核对松手、换色和关灯后保留双轴角度，检查俯仰上下限、键盘和预设复位。WebGL 路径还将四个平视预设与原始 Cycles 轮廓比较。测试同时覆盖 Canvas 2D 模式。
- 兼容模式的[拖动清晰度回归](tests/orbit-clarity.cjs)在接近 2000 × 1610 的显示尺寸延迟后续机位资源，全程按住鼠标，对照原图检查车身内部细节。另以两张独立 Blender 渲染核对 324° 方位的平视和 16° 俯视，覆盖两个采样角度之间的画面。
- 兼容模式的[轮毂回归](tests/wheel-picker.cjs)检查换轮前后的实际像素、快速换回、水平与俯仰保留、换色、灯态和刷新记忆。[Blender 可见性检查](tests/wheel-styles.py)分别检查四个车轮的分叉辐条与十字叶片。

## 重新生成

使用 Blender 5.3 与 Python 3。图集打包需要 Pillow。生成软件绘制图集和运行触控回归时使用 Node.js、Playwright Core 和 Chromium。可通过 `P7_PLAYWRIGHT`、`P7_CHROMIUM` 指定本机已有的模块与浏览器路径。以下命令从项目根目录执行。

```text
blender -b --factory-startup --python-exit-code 1 -P model/build.py
blender -b model/P7-E29.blend --python-exit-code 1 -P tests/e29-photo-fit.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/pack_live_vehicle.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/pack_live_studio.py
npm --prefix model/web install
npm --prefix model/web run build
node tests/vehicle-realtime.cjs
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --orbit --all-paints
python model/pack_frames.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/pack_orbit_mesh.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/pack_orbit_mesh.py -- --wheels cross
python model/pack_orbit_native.py
blender -b model/P7-E29.blend --python-exit-code 1 -P model/render_elevations.py -- --output Codex-Temp/elevations
python model/pack_orbit_native.py --elevations Codex-Temp/elevations
node model/pack_orbit_fallback.cjs
blender -b model/P7-E29.blend --python-exit-code 1 -P model/render_wheel_overlays.py -- --output Codex-Temp/wheel-overlays
python model/pack_wheel_overlays.py --source Codex-Temp/wheel-overlays
blender -b model/P7-E29.blend --python-exit-code 1 -P tests/wheel-styles.py
node tests/wheel-picker.cjs
node tests/orbit-drag.cjs
node tests/orbit-clarity.cjs
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --pack-display
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --export
blender -b model/P7-E29.blend --python-exit-code 1 -P model/studio.py -- --export --wheels cross
```

着色器与几何读取逻辑位于 [vehicle.mjs](model/web/vehicle.mjs)，使用 Three.js 0.187.0。构建依赖只用于开发，离线包自带引擎。更新屏幕贴图前，把新界面截图保存为 `cockpit/preview.png`。运行 `--pack-display` 后再运行 `pack_live_studio.py`，使车内的小屏幕与当前界面一致。渲染中间文件默认位于 `Codex-Temp/paint-turntable/<车漆>/<on 或 off>/`。可用 `studio.py --output` 和 `pack_frames.py --source` 指定本次模型独立的中间目录。

## 资料来源

| 用途 | 来源 |
| --- | --- |
| E29 身份与设计师发布的外观图 | [小鹏全球新闻中心](https://www.xpeng.com/pressroom/blog/1) |
| 外形、车身比例与座舱 | [小鹏 P7 中国官网](https://www.xiaopeng.com/p7n.html) |
| 整车尺寸、轴距、续航和 15.6 英寸三轴灵动屏 | [官方参数配置表](https://www.xiaopeng.com/p7n/configuration.html) |
| 侧窗、肩线、轮圈与两轮中心 | [官方右侧照片原图](https://xps01.xiaopeng.com/cms/material/pic/2025/08-23/pic_20250823215330_16201.jpg) |
| 前侧相机标定、风挡上沿与灯组端点 | [小鹏全球新闻中心公开的前侧图](https://s-cdn.xpeng.com/commoncms/prod/2025-06-02/1986369a45c24055a31359da6f68f38b.png) |
| 机盖分缝、折角灯组、矩阵灯与下格栅 | [官方前脸近照](https://xps01.xiaopeng.com/cms/material/pic/2025/08-23/pic_20250823215330_31267.jpg) |
| 后风挡、尾灯与后肩 | [官方后侧照片](https://s-cdn.xpeng.com/commoncms/prod/2025-06-02/29638e042b114d92aab9c6b6f0cf1d70.png) |
| 收翼蓝车、角灯、后杠及白色十字轮毂 | [新出行实拍图集](https://www.xchuxing.com/article/155584)与[同机位后侧原片](https://s3.xchuxing.com/xchuxing/article/2025/07/29/fbbc0202507291528375501.jpg)。 |
| 活动尾翼、灯带边界与牌照座 | [小鹏官方尾部近照](https://xps01.xiaopeng.com/cms/material/pic/2026/03-12/pic_20260312093325_55882.jpg)及[新出行多角度实拍](https://www.xchuxing.com/article/156110) |
| 七种首发车漆及正式名称 | [小鹏上市公告](https://www.xiaopeng.com/news/company_news/5494.html) |
| 820 车型前侧构图参照 | [小鹏配置器公开图片](https://xps001.x-peng.com/2026-03-13/xp/0de4e602941e46228b68e9fb2b8b95ed.png) |
| 棚拍环境光 | [Poly Haven · Studio Small 09](https://polyhaven.com/a/studio_small_09)，CC0。 |
| 西文字体 | [Vercel Geist](https://github.com/vercel/geist-font)，授权随附于 [字体许可](cockpit/assets/Geist-LICENSE.txt)。 |

官方图片保存在 `reference`，用于车型研究、对照和 Blender 辅助定位。车机里的全部车身环视帧均由本项目的几何模型渲染。
