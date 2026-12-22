# 风格库 · Explainer Style Library

**一个 Claude Code skill：5 种讲解视频风格的说明书 + 试样代码。**
对 Claude 说一句「做个讲 XX 的视频」，它先看这一集要回答什么问题，自己挑风格，再照着说明书用 [HyperFrames](https://github.com/heygen-com/hyperframes) 把片子做出来。

**A Claude Code skill: five measured style manuals for explainer videos, each with a sample project.**
Say "make an explainer video about X". Claude works out which question the episode answers, picks the style that fits, and builds the video with [HyperFrames](https://github.com/heygen-com/hyperframes) by following the manual.

![五种风格的试样画面 / Frames from the five sample clips](docs/img/hero.jpg)

<sub>上图五格都截自本仓库的试样：同一个 AI，照着五份说明书做的。<br>All five strips are frames from the sample clips in this repo, made by one AI following the five manuals.</sub>

**[中文](#中文) · [English](#english)**

---

## 中文

### 这是什么

讲解视频有几种很成熟的样子：对着镜头拆一笔账的财经讲解，圆滚滚的动画科普，把档案贴在纸上的拼贴讲解，在暗色 3D 世界里拆一件商品，或者重现一桩旧案。每一种都有自己的节奏、配色、版式和动效。

风格库把这五种样子写成了 AI 能照着做的规格：

| 内容 | 是什么 |
|---|---|
| 5 份说明书 `*/STYLE.md` | 共 1,583 行。每份 12 节：适合什么题、140 秒怎么分段、解说怎么写、配色字号版式、剪辑和动效的秒数、素材怎么配、声音、禁忌，外加测量记录和试样记录 |
| 5 个试样工程 `*/test/` | 每种风格一段 21–25 秒的试样（HyperFrames 工程，2560×1440）：合成代码、离线出素材的脚本、事实和素材的出处表 |
| 测量脚本 `*/tools/`、`*/test/tools/` | 量切点、取色、量字号、量运动、拼并排图用的 Python 脚本 |
| [`SKILL.md`](SKILL.md) | 告诉 Claude 什么题用哪种风格，以及开工的 10 步 |

说明书里的数字是量出来的，不是凭印象写的。每份说明书先量公开的参考视频（镜头长度、切速、配色占比、字高、动效时长），再照着做一段试样，和参考片的同类时刻并排逐项对照，对不上的地方回头改说明书。每个数怎么量的写在第 10 节，改过哪些数写在第 11 节。

### 五种风格

![五种风格的片头卡](docs/img/covers.jpg)

#### 01 财经讲解 · `finance`

![财经讲解试样](docs/img/finance.jpg)

- **回答的问题**：这笔账怎么算。一个制度、一家公司、一种商品背后的钱。
- **样子**：深色舞台上，主持人、主持人加图表、空镜三种镜头轮换；斜放的白底图表卡；3D 概念卡关系图；每个大数字都换算成观众身边的东西。
- **量出来的数**：参考片镜头中位 1.63 秒，每分钟约 19 刀；140 秒版的目标是约 45 刀。
- **试样**：《Costco 靠什么赚钱》，24 秒。版式对照 35 项过 31 项，3D 概念卡树对照 19 项过 16 项。主持人位是占位剪影。
- 说明书：[`finance/STYLE.md`](finance/STYLE.md)　试样：[`finance/test/`](finance/test)

#### 02 动画科普 · `science`

![动画科普试样](docs/img/science.jpg)

- **回答的问题**：这东西怎么运作、有多大多少。自然、身体、科技原理、大数字。
- **样子**：纯色底上圆滚滚、不描边、三色平涂的矢量小世界；用“我们”的口吻冷静解说；画面每 1–3 秒有一个新动作。
- **量出来的数**：参考片镜头中位 5.2 秒，每分钟 7.6 次换场；弹出动效 0.20–0.25 秒，冲过头约 11% 再回弹。
- **试样**：《地球上的蚂蚁》，21.3 秒。对照表 24 项，修补后只剩 1 项不过（第一场的配色）。
- 说明书：[`science/STYLE.md`](science/STYLE.md)　试样：[`science/test/`](science/test)

#### 03 拼贴讲解 · `collage`

![拼贴讲解试样](docs/img/collage.jpg)

- **回答的问题**：今天这条规矩是怎么来的。有年份链、有档案。
- **样子**：米白纸面（`#F7F7EC`）上贴档案照片、古地图、剪报和法条原文；手绘圈、箭头和荧光笔（`#F6FC22`）；镜头在一张大纸上平移；所有动画一拍二，每 2 帧动一次。
- **试样**：《小费为什么越给越多》，24.6 秒。对照 29 项过 25 项。照片、地图和法条页全是真实的公有领域档案，没有一张 AI 图。
- 说明书：[`collage/STYLE.md`](collage/STYLE.md)　试样：[`collage/test/`](collage/test)

#### 04 3D 品牌拆解 · `brand3d`

![3D 品牌拆解试样](docs/img/brand3d.jpg)

- **回答的问题**：这件东西为什么这么设计、这么卖。主角是一件能拆开的实物。
- **样子**：暗色统一的 3D 展厅，主角物件是画面里唯一的彩色；镜头几乎一直在慢推；拆开那一刻给爆炸图和引线标签。
- **量出来的数**：参考片每分钟 26.7 刀，镜头中位 0.92 秒；81% 的镜头在动。
- **试样**：《热狗套餐为什么几十年不涨价》，21.8 秒，Three.js 实时 3D。对照 23 项，修补后过 20 项、半过 3 项。
- 说明书：[`brand3d/STYLE.md`](brand3d/STYLE.md)　试样：[`brand3d/test/`](brand3d/test)

#### 05 3D 罪案重现 · `crime3d`

![3D 罪案重现试样](docs/img/crime3d.jpg)

- **回答的问题**：一桩已经判了的案子是怎么破的。
- **样子**：暗色起雾的 3D 世界；地图从全国一路俯冲到街区；软木证据板；冷静的第三人称现在时解说；红色只给危险和关键线索。
- **量出来的数**：参考片高饱和像素只占 5.2%，91% 的镜头在动。
- **试样**：《林白案：赎金金券怎么追到人》，22.3 秒。对照 28 项，修补后过 24 项。
- 说明书：[`crime3d/STYLE.md`](crime3d/STYLE.md)　试样：[`crime3d/test/`](crime3d/test)

### 它怎么挑风格

![说一句话，它自己挑风格](docs/img/pick.jpg)

同一个题常有几种讲法。拿信用分来说：五块各占多少是财经讲解，分数怎么一步步算出来是动画科普，1989 年怎么来的是拼贴讲解。所以它不按题目选，按这一集主要回答的问题选：

1. 先排除不归这五种管的片子：自己拍的 vlog 和口播、软件教程、剧情片、当天的突发新闻。
2. 看这一集主要回答哪种问题，对上五种里的一种。
3. 拿素材复核：拼贴讲解要找得到真实的公有领域档案，3D 罪案要有判决，财经讲解要有查得到的硬数字。过不了就换第二合适的。

你点名风格，它就照你点的做。完整规则在 [`SKILL.md`](SKILL.md)。

### 每份说明书里有什么

| 节 | 内容 |
|---|---|
| 0 | 一句话定位，量过的参考片 |
| 1 | 适合和不适合的题材 |
| 2 | 140 秒的结构：每段多少秒、多少字 |
| 3 | 解说：人称、句式、怎么开头和转段 |
| 4 | 画面：配色（带色值）、字体字号、版式位置 |
| 5 | 剪辑与动效：切速、镜头运动、每种动效的时长和缓动 |
| 6 | 素材：什么句子配什么画面，从哪找 |
| 7 | 声音：配乐、音效、响度关系 |
| 8 | 用工具怎么做：组件清单、合成写法、出图提示词示例 |
| 9 | 禁忌 |
| 10 | 测量记录：每个数怎么量的，实测还是推测 |
| 11 | 试样记录：对照结果、还不像的地方、改过的数 |

说明书是中文写的，字数上限按中文口播定（成片约每秒 4.8 字）。做别的语言的片子，按语速换算。

### 安装和使用

需要：

- [Claude Code](https://claude.com/claude-code)
- Node.js 22.19 以上（HyperFrames 用 `npx hyperframes` 调起，不用另装）和 ffmpeg
- 一个配音来源：TTS、克隆声，或者自己录
- 可选：一个文生图模型（动画科普、3D 品牌拆解、3D 罪案重现的底图会用到）；Python 3 加 Pillow、numpy、OpenCV、fontTools（跑试样里的离线脚本）

```bash
git clone --depth 1 https://github.com/wechaserllc-code/explainer-style-library ~/.claude/skills/explainer-style-library
```

仓库约 126 MB，主要是罪案试样的地图瓦片，所以加了 `--depth 1`。

然后在 Claude Code 里直接说：

```text
做个讲信用分的视频
用拼贴讲解做一集：小费为什么越给越多
用风格库做一集，讲 Costco 靠什么赚钱
```

### 仓库里有什么

```text
SKILL.md              Claude 读的入口：怎么选风格、开工 10 步、工具名对照
finance/              财经讲解
  STYLE.md            说明书
  tools/              测量脚本
  test/               试样工程（HyperFrames）
    index.html  compositions/  tools/  assets/  SOURCES.md
science/  collage/  brand3d/  crime3d/      结构相同
docs/img/             本页的截图
NOTICE.md             第三方素材的出处和许可
```

### 没带什么，为什么

| 没带的 | 原因 | 怎么补 |
|---|---|---|
| 字体文件 | 试样用的是 macOS 自带字体，不能再分发 | 换成思源黑体、思源宋体这类开放授权的字体，放到 `assets/fonts/` 下的同名路径，或者改 `@font-face` |
| 口播 wav | 是作者本人的克隆声 | 文本在 `test/work/lines.json`，每句时长在 `test/assets/vo/vo.json`，用你的声音重新配 |
| 参考片的截图、片段、并排对照图 | 那是别人的作品，只在作者本机用来测量 | 说明书第 0 节有参考片的标题和链接 |
| 几张 AI 底图的原图、下载的原始数据 | 原图带生成服务的内容凭证，原始数据太大 | 派生图都在 `assets/`，提示词和数据来源在各试样的 `SOURCES.md` |

所以试样是参考实现，不是一键出片的模板。读代码、拿组件、看参数没问题；想原样渲染，要先补字体和配音。说明书里出现的 `ref/`、`compare/`、`renders/` 就是上面第三行说的本机文件。

### 用它做片要守的规矩

- 成片、标题、简介、话题里不出现参考片作者的名字、脸、声音、画面、素材、标志和节目名。风格库记的是做法，不是内容。
- 历史照片和文件只用真实的档案，不拿 AI 图冒充。每条事实都要有出处。
- AI 生成的画面和配音，按发布平台的要求标注。
- 没有判决的案子不做。

### 致谢和声明

- 每份说明书第 0 节列出了它量过的公开视频（标题和链接）。本项目与这些视频的作者没有关联，也没有得到他们的认可；仓库里不含他们的任何画面、声音、标志或素材。
- 本项目是非官方的，与 Anthropic（Claude Code）和 HeyGen（HyperFrames）没有关联。
- 试样里用到的第三方照片、档案和地图数据，出处和许可见 [`NOTICE.md`](NOTICE.md) 和各试样的 `SOURCES.md`。
- 试样有 AI 参与：配音是 AI 合成的克隆声，部分底图由文生图模型生成，出处表里逐项标了。

### 许可

本仓库自己写的说明书、代码和自制素材按 [MIT](LICENSE) 发布。第三方素材按各自的许可，见 [`NOTICE.md`](NOTICE.md)。

---

## English

### What this is

Explainer videos come in a few well-established looks: a host breaking down the money behind something, a rounded flat-colour science animation, archive material pasted on paper, a product taken apart in a dark 3D world, or a closed criminal case rebuilt in 3D. Each has its own pacing, palette, layout and motion.

This library writes those five looks down as specifications an AI can follow:

| Part | What it is |
|---|---|
| 5 manuals, `*/STYLE.md` | 1,583 lines in total. Twelve sections each: which topics fit, how to split 140 seconds, how to write the narration, palette, type sizes and layout, cut rate and motion timings, what footage goes with what sentence, sound, things to avoid, plus a measurement log and a sample log |
| 5 sample projects, `*/test/` | One 21–25 second sample per style (a HyperFrames project at 2560×1440): composition code, scripts that build the assets offline, and a source table for every fact and asset |
| Measurement scripts, `*/tools/` and `*/test/tools/` | Python scripts that detect cuts, sample colours, measure type sizes and motion, and build side-by-side comparison sheets |
| [`SKILL.md`](SKILL.md) | Tells Claude which style fits which topic, and the ten steps for making an episode |

The numbers in the manuals were measured, not written from memory. For each style we measured public reference videos (shot length, cut rate, colour coverage, cap height, motion timings), built a sample from the resulting manual, compared it item by item against matching moments in the references, and went back to correct the manual where the two disagreed. Section 10 records how each number was measured; section 11 records which numbers changed.

The manuals are written in Chinese. Claude reads them as they are and can write the narration in any language; the word budgets assume Mandarin narration at about 4.8 characters per second, so convert them for other languages.

### The five styles

![Title cards for the five styles](docs/img/covers.jpg)

#### 01 Finance explainer · `finance` · 财经讲解

![Finance explainer sample](docs/img/finance.jpg)

- **Question it answers**: how does the money work? The economics behind a system, a company or a product.
- **Look**: a dark stage that rotates between three shot types (host, host with chart, b-roll); white chart cards set at an angle; a 3D map of concept cards; every large number converted into something the viewer already knows.
- **Measured**: median shot of 1.63 seconds and about 19 cuts per minute in the references; the 140-second target is about 45 cuts.
- **Sample**: "How Costco makes its money", 24 seconds. The layout check passed 31 of 35 items and the 3D concept-card tree passed 16 of 19. The host is a placeholder silhouette.
- Manual: [`finance/STYLE.md`](finance/STYLE.md) · Sample: [`finance/test/`](finance/test)

#### 02 Animated science · `science` · 动画科普

![Animated science sample](docs/img/science.jpg)

- **Question it answers**: how does this work, and how big is it? Nature, the body, how a technology works, very large numbers.
- **Look**: a small vector world on a plain background, with rounded shapes, no outlines and three flat tones per object; calm narration in the first person plural; something new moves every 1–3 seconds.
- **Measured**: median shot of 5.2 seconds and 7.6 scene changes per minute in the references; pop-ins take 0.20–0.25 seconds, overshoot by about 11%, then settle.
- **Sample**: "The ants on Earth", 21.3 seconds. Of 24 checked items, one still fails after the fix pass (the palette of the first scene).
- Manual: [`science/STYLE.md`](science/STYLE.md) · Sample: [`science/test/`](science/test)

#### 03 Collage explainer · `collage` · 拼贴讲解

![Collage explainer sample](docs/img/collage.jpg)

- **Question it answers**: where did this rule come from? A chain of dates, backed by archives.
- **Look**: archive photos, old maps, clippings and the text of the statute pasted on off-white paper (`#F7F7EC`); hand-drawn circles, arrows and a highlighter (`#F6FC22`); the camera pans across one large sheet; all motion is animated on twos.
- **Sample**: "Why tips keep growing", 24.6 seconds. It passed 25 of 29 items. Every photo, map and statute page is a real public-domain archive item; none of the images is AI-generated.
- Manual: [`collage/STYLE.md`](collage/STYLE.md) · Sample: [`collage/test/`](collage/test)

#### 04 3D brand breakdown · `brand3d` · 3D 品牌拆解

![3D brand breakdown sample](docs/img/brand3d.jpg)

- **Question it answers**: why is this thing designed and sold the way it is? The subject is a physical object that can be taken apart.
- **Look**: one consistent dark 3D showroom where the hero object is the only colour in frame; the camera is almost always pushing in slowly; an exploded view with leader-line labels at the moment of the breakdown.
- **Measured**: 26.7 cuts per minute and a median shot of 0.92 seconds in the references; 81% of shots have camera movement.
- **Sample**: "Why the hot dog combo has not gone up in decades", 21.8 seconds, real-time 3D in Three.js. Of 23 checked items, 20 pass and 3 partly pass after the fix pass.
- Manual: [`brand3d/STYLE.md`](brand3d/STYLE.md) · Sample: [`brand3d/test/`](brand3d/test)

#### 05 3D true crime · `crime3d` · 3D 罪案重现

![3D true crime sample](docs/img/crime3d.jpg)

- **Question it answers**: how was a case that has already been decided in court solved?
- **Look**: a dark, foggy 3D world; a map that dives from the whole country down to a street; a cork evidence board; calm third-person narration in the present tense; red is used only for danger and for the key clue.
- **Measured**: highly saturated pixels make up only 5.2% of the frame in the references, and 91% of shots have camera movement.
- **Sample**: "The Lindbergh case: how a gold certificate led to the arrest", 22.3 seconds. It passes 24 of 28 items after the fix pass.
- Manual: [`crime3d/STYLE.md`](crime3d/STYLE.md) · Sample: [`crime3d/test/`](crime3d/test)

### How it picks a style

![One sentence in, and it picks the style](docs/img/pick.jpg)

<sub>The screenshot reads: "Make a video about credit scores." It first looks at which question the episode answers, then picks the style: "How much does each of the five parts count?" → finance explainer; "How is the score worked out step by step?" → animated science; "How did it start in 1989?" → collage explainer.</sub>

One topic can usually be told several ways, so the choice follows the main question of the episode, not the topic:

1. Rule out videos these five styles do not cover: your own vlog or talking-head footage, software tutorials, fiction, same-day breaking news.
2. Find which kind of question the episode mainly answers, and match it to one of the five.
3. Check the material. A collage explainer needs real public-domain archives, a true-crime episode needs a verdict, a finance explainer needs hard numbers that can be looked up. If the check fails, take the next best style.

If you name a style, it uses that one. The full rules are in [`SKILL.md`](SKILL.md).

### What each manual contains

| Section | Contents |
|---|---|
| 0 | One-line positioning and the reference videos that were measured |
| 1 | Topics that fit and topics that do not |
| 2 | The 140-second structure: seconds and word count for each part |
| 3 | Narration: person, sentence patterns, how to open and how to change section |
| 4 | Picture: palette with colour values, typefaces and sizes, layout positions |
| 5 | Editing and motion: cut rate, camera moves, duration and easing of each move |
| 6 | Material: what footage goes with what kind of sentence, and where to find it |
| 7 | Sound: music, effects, loudness relationships |
| 8 | How to build it: component list, composition patterns, example image prompts |
| 9 | Things to avoid |
| 10 | Measurement log: how each number was measured, and whether it is measured or estimated |
| 11 | Sample log: comparison results, what still looks off, which numbers changed |

### Install and use

You need:

- [Claude Code](https://claude.com/claude-code)
- Node.js 22.19 or later (HyperFrames runs through `npx hyperframes`, with no separate install) and ffmpeg
- A voice: text-to-speech, a cloned voice, or your own recording
- Optional: a text-to-image model (for the backgrounds in the animated science, 3D brand and 3D true crime styles); Python 3 with Pillow, numpy, OpenCV and fontTools (for the offline scripts in the samples)

```bash
git clone --depth 1 https://github.com/wechaserllc-code/explainer-style-library ~/.claude/skills/explainer-style-library
```

The repo is about 126 MB, mostly map tiles for the true-crime sample, which is why the command uses `--depth 1`.

Then, in Claude Code:

```text
Make an explainer video about credit scores
Use the collage explainer style: why tips keep growing
Use the style library to make an episode on how Costco makes its money
```

### What is in the repo

```text
SKILL.md              Entry point for Claude: choosing a style, the ten steps, tool-name glossary
finance/              Finance explainer
  STYLE.md            The manual
  tools/              Measurement scripts
  test/               Sample project (HyperFrames)
    index.html  compositions/  tools/  assets/  SOURCES.md
science/  collage/  brand3d/  crime3d/      Same layout
docs/img/             Screenshots on this page
NOTICE.md             Sources and licences of third-party material
```

### What is left out, and why

| Left out | Why | What to do |
|---|---|---|
| Font files | The samples use fonts that ship with macOS, which cannot be redistributed | Use openly licensed fonts such as Noto Sans SC and Noto Serif SC: put them at the same paths under `assets/fonts/`, or edit the `@font-face` rules |
| Narration audio | It is the author's own cloned voice | The text is in `test/work/lines.json` and the duration of each line is in `test/assets/vo/vo.json`; record it again with your voice |
| Screenshots, clips and side-by-side sheets of the reference videos | They are other people's work and were used only on the author's machine for measuring | Section 0 of each manual has the titles and links |
| The original files of a few AI-generated backgrounds, and raw downloaded data | The originals carry the generating service's content credentials; the raw data is large | The derived images are in `assets/`; prompts and data sources are in each sample's `SOURCES.md` |

So the samples are reference implementations, not one-click templates. Reading the code, reusing components and checking parameters all work as they are. Rendering a sample unchanged needs fonts and narration first. The `ref/`, `compare/` and `renders/` paths mentioned in the manuals are the local files from the third row.

### Rules for videos made with it

- No name, face, voice, footage, asset, logo or show name of a reference creator appears in a finished video, its title, its description or its tags. The library records how a style is made, not anyone's content.
- Historical photos and documents come from real archives; an AI image is never passed off as one. Every fact has a source.
- Label AI-generated picture and narration as each platform requires.
- No episodes on cases without a verdict.

### Credits and disclaimer

- Section 0 of each manual lists the public videos that were measured, with titles and links. This project is not affiliated with or endorsed by their creators, and the repo contains none of their footage, audio, logos or assets.
- This is an unofficial project. It is not affiliated with Anthropic (Claude Code) or HeyGen (HyperFrames).
- Sources and licences for the third-party photos, archive items and map data used in the samples are in [`NOTICE.md`](NOTICE.md) and in each sample's `SOURCES.md`.
- AI was used in the samples: the narration is an AI-synthesised cloned voice, and some backgrounds were made with a text-to-image model. The source tables mark each one.

### Licence

The manuals, code and self-made assets in this repo are released under the [MIT licence](LICENSE). Third-party material keeps its own licence; see [`NOTICE.md`](NOTICE.md).
