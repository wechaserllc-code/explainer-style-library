# 试样里的数字和事实出处

题目：地球上有多少只蚂蚁（试样约 21 秒，三场：分层插画冷开场 → 跷跷板 → 圆柱柱状图）。上屏和口播的每个数字都能在下面这篇论文里查到；论文里查不到的数，片子里没用。

论文：Schultheiss P, Nooten SS, Wang R, Wong MKL, Brassard F, Guénard B. *The abundance, biomass, and distribution of ants on Earth.* PNAS 119(40): e2201550119，2022-09-19 在线发表。DOI 10.1073/pnas.2201550119。PNAS 官网对自动抓取返回 403，原文按 PubMed Central 全文核对：https://pmc.ncbi.nlm.nih.gov/articles/PMC9546634/

| 上屏 / 口播 | 数值 | 原文 | 在论文哪里 |
|---|---|---|---|
| 口播“地球上，有两亿亿只蚂蚁” | 2 × 10^16 只（两亿亿） | “estimate the number of all ants on Earth to be almost 20 × 10^15 individuals”；正文给的是 19.8 × 10^15（±5 × 10^15） | 摘要；正文 Results |
| 口播“我们把它们全部晒干、只称碳，大约1200万吨”；跷跷板标签“1200 万吨”；圆柱图“1200”（单位万吨） | 约 12 Mt C ＝ 1200 万吨干重碳 | “The latter corresponds to a biomass of ∼12 megatons of dry carbon”；正文 12.3（±3.1）Mt C | 摘要；正文 Results |
| 口播“比全世界的野生鸟类和哺乳动物加起来还重”；跷跷板蚂蚁这头更低、名字“野生鸟类 + 哺乳动物” | 定性比较，没有上屏数字 | “exceeds the combined biomass of wild birds and mammals” | 摘要 |
| 口播“可放到人类旁边，它们只有五分之一”；圆柱图“6000”（人类，单位万吨）和人类柱上的 4 条五等分线 | 蚂蚁 ≈ 人类的 20%；人类约 60 Mt C ＝ 6000 万吨；1200 ÷ 6000 ＝ 20% | “is equivalent to ∼20% of human biomass”；“global human dry biomass, which is estimated at ∼60 Mt C” | 摘要；Discussion（人类 60 Mt C 是论文引的 Bar-On 等 2018 的数） |
| 口播“而一只蚂蚁晒干，才一毫克出头”；上屏“1.24 毫克” | 一只工蚁平均干重 1.24 mg | “an average worker ant was considered to have a dry weight of 1.24 mg”（同一句接着说这个值来自 534 个物种的体重测量） | Materials and Methods（Global Abundance and Biomass Estimation） |
| 圆柱图标题“全球干重碳（万吨）”、副标题“2022 年估算”、角标“PNAS 2022” | 论文 2022 年发表、估算的是干重碳 | 同上 | — |

口径说明：
- “晒干、只称碳”＝论文的干重碳（dry carbon，Mt C），不是活体重量。论文按干重的一半算碳：“a single ant has an average dry carbon (C) weight of 0.62 mg”。
- “1.24 毫克”是干重，不是碳重（碳重 0.62 mg）。口播只说“晒干”，没说“碳”，和上屏一致。
- “两亿亿”是把 19.8 × 10^15 四舍五入到 2 × 10^16；摘要原话是 almost（将近）。“大约 1200 万吨”对应 12.3 ± 3.1 Mt C。
- 论文没有给野生鸟类、野生哺乳动物各自的绝对生物量，所以跷跷板只做定性比较（蚂蚁那头更低），不上鸟兽的数字。
- 人类 6000 万吨是论文讨论部分引用的数，不是这篇论文自己算的。
- “谁更重？”“它们赢了”“这么小的东西，怎么会这么多？”是标题和观点句，不是数据。

画面素材：背景、蚁丘、前景叶子和花是 Seedream（`ark.py`）出的图，前景在纯绿底上出再抠（`tools/key_green.py`）；角色、跷跷板、圆柱、标签全是手写 SVG；蚁堆是 `tools/bake_pile.py` 离线烤的 PNG。原作的截图和片段只用在 `compare/` 的并排图里，没进成片。
