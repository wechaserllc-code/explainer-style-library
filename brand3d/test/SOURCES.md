# 试样里的事实和素材出处

题目：美国仓储超市的 1.5 美元热狗套餐为什么几十年不涨价（说明书第 1 节第 1 题）。试样 21.8 秒，口播 6 句 102 字（不算标点），1 个"你"。上屏和口播的每一条都对过下面的来源，以原文为准；没查到原文的话没用（比如"一直亏钱卖"各家说法不一，没用）。片子里不出现这家公司的名字、标志和字样，口播、字幕都说"美国仓储超市"。

## 事实

| 上屏 / 口播 | 原文 | 出处 |
|---|---|---|
| "1985年，它卖1.5美元"；图表"1985 年 $1.50" | "has remained the same price since 1985"；"Costco hasn't hiked the price of its hot dog since 1985" | CNBC 2022-09-26：https://www.cnbc.com/make-it/2022/09/26/costco-cfo-says-hot-dog-and-soda-combo-price-is-forever.html ；CBS News 2024-05-31：https://www.cbsnews.com/news/costco-hot-dog-combo-price/ |
| "四十多年后，还是1.5美元"；"可你付的，还是1.5" | 公司官网会员页："our famous $1.50 all-beef hot dog with soda combo!"；CFO 在 2025 财年第四季度电话会上提到这个套餐满 40 年 | https://www.costco.com/membership-information.html ；CFO Dive 2025-09-26：https://www.cfodive.com/news/costco-cfo-calls-hot-dog-combo-important-amid-economic-uncertainty/761297/ |
| "一根略超四分之一磅的全牛肉热狗"；标签"全牛肉热狗 · 略超¼磅" | 公司会员杂志 Costco Connection 2009 年 3 月第 24 页："Kirkland Signature ¼ Pound Plus hot dogs are about 10 percent heavier and longer than the old quarter-pound hot dogs and are made from 100 percent beef"；创始人 Jim Sinegal："It's actually 4.4 ounces, so it's slightly bigger than a quarter pound now." | 杂志扫描件（第三方网站转存）：https://www.hotdogchicagostyle.com/uploads/cotsco200903us-4e732ced34-pp.pdf ；Seattle Times 2009-11-15 访谈全文：https://www.seattletimes.com/business/complete-qa-with-costco-founder-ceo-jim-sinegal/ ；官网会员页"all-beef hot dog"（同上） |
| "一杯20盎司汽水"；标签"汽水杯 · 20 盎司" | "traditional 20-ounce refillable fountain soda" | FOX 4（KDFW）2026-04-29：https://www.fox4news.com/news/costco-hot-dog-combo-water-bottle-update |
| "按官方物价指数，当年的1.5美元，放到今天值4.68美元"；图表"2026 年 11 月（按物价指数折算）$4.68"；出处小字 | 美国劳工统计局 CPI-U（全美城市、全部项目、未季调，序列 CUUR0000SA0，1982–84=100）：1985 年年均 107.6；2026 年 11 月 336.040（做片时最新一期） | BLS 数据接口 https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0 （网页版 https://data.bls.gov/timeseries/CUUR0000SA0 ）；我自己用接口取数核过 |

口径说明：
- 折算方法：1.50 × 336.040 ÷ 107.6 = 4.6846，四舍五入 4.68 美元。"今天"指 2026 年 11 月指数。用 2025 年年均 321.943 算是 4.49 美元（2025 年 10 月因政府停摆缺一期，年均按 BLS 公布值）。
- 起始年份：CNBC、CBS 和 CFO 的"满 40 年"都指 1985 年；也有说 1984 年的（Seattle Times 2026-04-28 经 spokesman.com 转载、Costco Connection 2009 年那篇、NPR"around 1984"）。片子说"1985年"跟公司 CFO 和两家媒体；"四十多年"两种说法都成立。
- 20 盎司：官网只写"soda"、没写容量，这个数来自 FOX 4 的报道，不是公司原文。
- 汽水杯在片子里是白杯加一圈红带，没有任何字和标志；红带宽度是为了让主角色占到画面 4–6%（见对照表第 9 项），不是照着真杯子画的。

## 素材

| 片子里的东西 | 来源 | 许可 | 加工 |
|---|---|---|---|
| 3D 展厅、转台、热狗套餐（面包上下半、香肠、芥末、杯子、杯盖、吸管）、灯具、托盘和箱子 | `compositions/stage.html`（由 `tools/build.py` 生成），Three.js 0.184.0（jsDelivr ESM）程序建模。2026-12-18 写实修补后：面包是参数超椭球（128×40）、香肠是弯曲收口的胶囊、芥末是扁管、杯子和杯盖是 128 段车床旋转体（带卷边、凸棱），全场景约 5.5 万个三角面（按几何参数估） | 自制；Three.js MIT | 3 盏灯（聚光主光 + 冷色轮廓光 + 半球光），不开实时阴影，接触阴影是一张径向渐变贴图；墙面亮度烤进贴图。物理材质（清漆、绒面、法线贴图）；开场把展厅拍一次 PMREM 当环境反射（灯管 HDR + 4 根只进环境图的竖灯条）；地面和转台面每帧镜像渲一遍做湿反光 |
| 水泥地、墙面、地面粗糙度（积水）贴图 | `tools/make_assets.py tex` 用代码生成的噪声 | 自制 | `assets/tex/floor.png`、`wall.png`、`floor_rough.png`（修补后积水图同时管地面粗糙度和倒影强弱） |
| 主角的法线和斑驳贴图（写实修补加的） | `tools/make_assets.py hero` 用代码生成的周期 FFT 噪声 | 自制 | `assets/tex/crust_n.png`、`crust_c.png`（面包皮）、`crumb_n.png`（面心）、`sausage_n.png`（香肠）、`paper_n.png`（纸杯），都不超过 1024 |
| 仓储店小吃区静帧（`assets/img/src/p1.png`） | 火山方舟 Seedream 5.0 pro（`ark.py`），2560×1440，1 张 | 自己生成 | 见下面提示词；画面里没有字和标志 |
| 视差三层和雾（`assets/img/par_l0.jpg`、`par_l1.png`、`par_l2.png`、`fog.png`） | 上面那张静帧 + Depth-Anything-V2-Small 深度图（transformers 4.57.6，`tools/depth.py`，模型 Apache-2.0） | 自制 | 深度 ≥0.40 为近层、0.19–0.40 为中层（开运算去细边、只留大块）；非主角像素饱和度 ×0.3、gamma 1.2 再 ×0.85；远层补洞（Telea）后糊 3 px |
| 颗粒、暗角（`assets/tex/grain0–5.png`、`vignette.png`） | `make_assets.py grain / vignette` | 自制 | 6 张噪声每秒换 12 次，overlay 混合 9% 不透明；暗角四角压暗 6.7% |
| 字体 | macOS 自带苹方-简 Medium、Semibold，按用到的 194 个字做子集放 `assets/fonts/` | 本机系统字体，只用于本机渲染；正式发布按说明书第 4 节换思源黑体 | fontTools 子集 |
| 口播（`assets/vo/v1–v6.wav`） | 作者本人的克隆声，video-toolkit `voice.py`（ElevenLabs eleven_v4，语速 1.15），文本在 `work/lines.json` | 本人授权 | 每句一条，约 −16 LUFS；数字按念法写（"一九八五年""一块五""四块六毛八"） |
| 动画库 | GSAP 3.15.0（jsDelivr） | GSAP 标准许可 | — |

没有配乐、没有音效（这条试样只验证画面和口播）。没用 Muse。写实修补没用任何下载的模型、贴图或 HDRI：环境反射是开场把自己的展厅拍一次，主角贴图全是代码生成的。HyperFrames 素材库里装过 `product-turntable`、`grain-overlay` 两块做参照，读完就删了，片子里没挂。

Seedream 提示词（一次过，没被拒）：
「3D 渲染风格的场景静帧：美国大型仓储超市出口旁的小吃区一角，打烊后只留几盏灯的氛围。前景近处是一张深灰色金属小吃台，台面上放着一份热狗（长面包夹一根红褐色香肠，上面一道黄色芥末）和一杯带白色杯盖和吸管的汽水杯，杯子是白色的、带一圈红色色带；热狗和杯子位于画面左下三分之一，占画面高度约 30%。中景是几张灰色圆桌和高脚凳，空无一人。远景是高耸的灰色金属货架和堆到天花板的纸箱，逐渐隐入暗色的雾里；天花板有几排长条冷白灯，大部分区域很暗。热狗和杯子是画面里唯一有颜色的东西，其余全是低饱和的深灰和水泥灰，暗部接近黑色。前景清晰、远景柔和，前中后三层层次分明。C4D 产品渲染质感，干净、写实、哑光，35mm 镜头，略俯视 10 度。画面里没有任何文字、字母、数字、标志、招牌、价格牌和商标，杯子和包装上也没有字。」


## 参考片段和没发布的文件

- 参考片的片段和关键帧只在作者本机做测量和并排对照用，没有随仓库发布，也没进成片。
- `assets/img/src/p1.png`（Seedream 原图）带生成服务的内容凭证，没有随仓库发布；片子用的是从它拆出来的 `par_l0–l2.png`。
- 口播的 wav 是作者本人的克隆声，没有发布；文本在 `work/lines.json`，时长在 `assets/vo/vo.json`。
