# 素材来源和许可

## 空镜照片（Wikimedia Commons，离线裁成 16:9、偏暖、降饱和，见 `tools/grade_broll.py`）

| 文件 | 原图 | 作者 | 许可 |
|---|---|---|---|
| assets/broll/b1_exterior.jpg | https://commons.wikimedia.org/wiki/File:Costco_Exterior.jpg | Ambrosia LaFluer | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| assets/broll/b2_pallets.jpg | https://commons.wikimedia.org/wiki/File:Check_out_line.jpg | Kurt Kaiser | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| assets/broll/b3_checkout.jpg | https://commons.wikimedia.org/wiki/File:Self_Checkout_at_Costco.jpg | thekirbster | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| assets/broll/b4_aisles.jpg | https://commons.wikimedia.org/wiki/File:Inside_Costco_Wholesale_Sun_Prairie_-_panoramio_(1).jpg | Corey Coyle | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |

CC BY 要署名：发布时把上面三位作者写进简介（Ambrosia LaFluer、thekirbster、Corey Coyle）。画面里有 Costco 的招牌和标志，只在讲这家公司时短暂出现（说明书第 6 节）。

## 自己做的

- `assets/tex/stage.png`、`assets/tex/set.png`：深色舞台和主持人占位棚景，`tools/make_textures.py` 离线生成。
- `assets/tex/tree_floor.jpg`、`tree_disc.png`、`tree_ring.png`、`tree_spark.png`：概念卡树的暗纹地面（细菱格、回纹带、同心细圆）、环中间的暗红烟雾圆盘、发光环的能量丝、环外小亮点，`tools/make_tree_tex.py` 离线生成（固定随机种子）。
- 概念卡树的卡片、彩带、连线、小签、注释：HTML/SVG + CSS 3D 手写，几何由 `tools/build_tree.py` 算好写进 `compositions/tree.html`。
- 主持人剪影、会员卡图标、图表、数字卡：HTML/SVG 手写。
- 数字滚动和柱子生长的写法借自 HyperFrames 组件库的 `apple-money-count`、`data-chart`（装进来看过代码后删了，样子全部重写）。

## 声音

- `assets/vo/v1–v7.wav`：作者本人的克隆声（ElevenLabs，eleven_v4），`video-toolkit` 的 `voice.py lines` 生成（v6、v7 是概念卡树那两句）。片头烧了“AI 生成配音”标识。
- 试样没有配乐、没有音效。

## 没用的

- 原作（ref/）的画面、声音、字体、logo 一律没进试样；`compare/` 里的并排图只用来对照。
