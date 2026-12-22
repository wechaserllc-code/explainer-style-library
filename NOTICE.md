# NOTICE · 第三方素材和声明

本仓库自己写的说明书、代码和自制素材按 MIT 许可发布（见 [`LICENSE`](LICENSE)）。下面这些不在 MIT 的范围里，或者需要另外说明。每条的加工方式和更细的出处，见对应试样的 `SOURCES.md`。

The manuals, code and self-made assets in this repo are released under the MIT licence (see [`LICENSE`](LICENSE)). The items below are not covered by it, or need a separate note. Each sample's `SOURCES.md` has the details.

## 1. 随仓库分发的第三方图片 · Third-party images in this repo

### `finance/test/assets/broll/` — Wikimedia Commons

四张照片都裁成了 16:9，并调暖、降了饱和度（`finance/test/tools/grade_broll.py`）。
All four photos were cropped to 16:9, warmed and desaturated.

| 文件 File | 原图 Original | 作者 Author | 许可 Licence |
|---|---|---|---|
| `b1_exterior.jpg` | [Costco Exterior](https://commons.wikimedia.org/wiki/File:Costco_Exterior.jpg) | Ambrosia LaFluer | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| `b2_pallets.jpg` | [Check out line](https://commons.wikimedia.org/wiki/File:Check_out_line.jpg) | Kurt Kaiser | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `b3_checkout.jpg` | [Self Checkout at Costco](https://commons.wikimedia.org/wiki/File:Self_Checkout_at_Costco.jpg) | thekirbster | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| `b4_aisles.jpg` | [Inside Costco Wholesale Sun Prairie - panoramio (1)](https://commons.wikimedia.org/wiki/File:Inside_Costco_Wholesale_Sun_Prairie_-_panoramio_(1).jpg) | Corey Coyle | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |

这些照片里有一家真实的商店、它的招牌和顾客。商标归各自的权利人；试样只在讲这家公司时短暂引用。
The photos show a real shop, its signage and shoppers. Trademarks belong to their owners; the sample shows them briefly while discussing that company.

### `collage/test/assets/` — 美国国会图书馆和联邦法规 · Library of Congress and US statutes

| 文件 File | 来源 Source | 状态 Status |
|---|---|---|
| `img/photo_sue.jpg`、`img/pin_sue.png` | Esther Bubley, *Washington, D.C. Sue, a waitress at the Sea Grill serving beer*, 1943. Library of Congress, FSA/OWI Collection, LC-USW3-021051-E, <https://www.loc.gov/item/2017848699/> | No known restrictions on publication |
| `img/doc830.jpg`、`img/clip_header.png`、`img/clip_act.png` | United States Statutes at Large, 80 Stat. 830 (Public Law 89-601), from govinfo.gov | 美国联邦政府作品，公有领域 · US government work, public domain |
| `map/t0.jpg`–`t3.jpg` 和 `_b` 模糊版 | J. H. Colton, *Colton's rail-road and military map of the United States, Mexico, the West Indies, &c.*, 1862. Library of Congress, gm71000834 | 公有领域 · Public domain |

### `crime3d/test/assets/` — Wikimedia Commons 和公有领域地图数据 · and public-domain map data

| 文件 File | 来源 Source | 状态 Status |
|---|---|---|
| `img/gc10.jpg` | [1928 United States ten dollar gold certificate PMG graded 55 EPQ](https://commons.wikimedia.org/wiki/File:1928_United_States_ten_dollar_gold_certificate_PMG_graded_55_EPQ.jpg)，裁掉了评级标签和塑封边 · cropped | 公有领域 · Public domain |
| `img/eo6102.jpg` | [Executive Order 6102](https://commons.wikimedia.org/wiki/File:Executive_Order_6102.jpg), U.S. Government Printing Office | 公有领域 · Public domain |
| `map/*.png` | 用 [Natural Earth](https://www.naturalearthdata.com/) 和美国人口普查局（cartographic boundary files、TIGER/Line 2023）的数据画的 · drawn from Natural Earth and US Census Bureau data | 公有领域 · Public domain |

金券是同版式的一张样券，不是案件里的原券；地图上的点位和红线是示意。
The gold certificate is a specimen of the same series, not a note from the case; the points and the red line on the map are illustrative.

## 2. AI 生成的素材 · AI-generated assets

下面这些图是用文生图模型（Seedream）生成后加工的，不是照片，也不是历史档案：
These images were made with a text-to-image model (Seedream) and then processed. They are not photographs or archive items:

- `science/test/assets/img/`：`bg_graded.png`、`hill.png`、`fg_flower.png`、`fg_leaf.png`
- `brand3d/test/assets/img/`：`par_l0.jpg`、`par_l1.png`、`par_l2.png`
- `crime3d/test/assets/img/`：`aerial.jpg`、`garage.jpg`；`crime3d/test/assets/tex/` 里的软木板贴图 · the cork-board textures

试样的口播是 AI 合成的克隆声，音频没有随仓库发布。
The sample narration is an AI-synthesised cloned voice; the audio is not included.

## 3. 没有随仓库分发、渲染时才用到的东西 · Used at render time, not bundled

| 名称 Name | 怎么用 How it is used | 许可 Licence |
|---|---|---|
| [HyperFrames](https://github.com/heygen-com/hyperframes) | 用 `npx hyperframes` 调起 · run through `npx` | Apache-2.0 |
| [GSAP](https://gsap.com/) 3.15.0 | 合成代码从 jsDelivr 加载 · loaded from jsDelivr | [GSAP Standard License](https://gsap.com/standard-license) |
| [three.js](https://threejs.org/) 0.184.0 | `brand3d`、`crime3d` 从 jsDelivr 加载 · loaded from jsDelivr | MIT |
| 字体 Fonts | 试样引用了 macOS 自带字体，仓库里没有字体文件 · the samples refer to fonts that ship with macOS; no font files are included | 各自的许可 · their own licences |

## 4. 参考视频 · Reference videos

每份说明书第 0 节列出了它量过的公开视频。本仓库不含这些视频的任何画面、声音、标志或素材；说明书里的数字是我们自己量的。本项目与这些视频的作者、与 Anthropic、与 HeyGen 都没有关联，也没有得到他们的认可。文中提到的产品名和商标归各自的权利人。

Section 0 of each manual lists the public videos that were measured. This repo contains none of their footage, audio, logos or assets; the numbers in the manuals are our own measurements. This project is not affiliated with or endorsed by the creators of those videos, Anthropic or HeyGen. Product names and trademarks mentioned here belong to their owners.
