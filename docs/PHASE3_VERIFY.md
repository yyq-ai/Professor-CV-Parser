# Phase 3 核验报告：Publications 320 条

> 目的：用**独立于解析器的口径**重算论文数量，再和解析结果逐项对账。
> 结论：**PDF 320 条 = 解析 320 条，差异 0**；遗漏、重复、错误合并、错误拆分为 0。
> 产物：[03_items.json](output/03_items.json)、[03_verification.csv](output/03_verification.csv)、[03_hyphen_review.csv](output/03_hyphen_review.csv)。

---

## 1. 核对方法（两套独立口径）

**口径 A：PDF 原始编号连续性**
不经过 itemizer，直接扫描 Publications 每个子类的文本行，抓"行首编号"，按"必须等于上一条+1"的规则重建真编号序列。

**口径 B：解析结果**
`03_items.json` 里每条记录的 `number` 字段。

两套口径互相独立：A 只看 PDF 文本，B 是切条 + 解析的产物。两者相等才能证明"没漏、没多"。

---

## 2. 总账

| 子类 | PDF 真编号数（口径 A） | 解析条数（口径 B） | 差异 |
|---|---|---|---|
| S11.1 Edited Book | 2 | 2 | 0 |
| S11.2 Book Chapter | 1 | 1 | 0 |
| S11.3 Editorial | 6 | 6 | 0 |
| S11.4 Referred Journal Papers | 188 | 188 | 0 |
| S11.5 International Conference Papers | 116 | 116 | 0 |
| S11.6 Papers in Chinese Journals | 7 | 7 | 0 |
| **合计** | **320** | **320** | **0** |

### 异常编号行（唯一 1 处）

```
p27 / block 15 / line 2
   75. Chenguang Yang, ... robots with uncertainties,”
   Proceedings ..., July 6–8, 2016, pp. 223–
   228. (Best Paper Award)          ← 这不是第 228 条
```

`228` 是上一条页码 `pp. 223–228` 被行内断开后的续行。口径 A 把它判为"异常编号行"（因为 75 之后应该是 76），口径 B 把它并入第 75 条 —— 两边一致，最终计数 116 而不是 117。

> 交叉验证：全文"行首是数字+点"的行共 **321** 行，减去这 1 处假编号 = **320**，与上表一致。

---

## 3. 四类问题检查

| 检查 | 方法 | 结果 |
|---|---|---|
| **遗漏** | 每个真编号（320 个）必须对应一条 item 的起始行；反向：每条 item 的起始行必须是真编号行 | **0 遗漏** |
| **重复** | 同一子类内 `number` 是否重复；行是否被两条记录共用 | **0 重复**（编号唯一、829 行各有归属且只归一条） |
| **错误合并** | 一条记录里出现 ≥2 个**连续**编号行 | **0**（唯一含 2 个编号行的是 #75/#228，228 不是真编号） |
| **错误拆分** | 编号 n 的文本结尾不是句末符号，且紧跟 n+1 | **0** |
| 行覆盖 | 条目行 + 子标题行 vs 章节总行 | 829 + 6 = **835 / 835** |
| 越界引用 | item 的行是否都在章节内 | **0** |

附加的启发式扫描（防"看不出来的并条/断条"）：

| 扫描 | 命中 |
|---|---|
| 一条记录含 ≥2 个开引号 `“`（疑似两条并一条） | 0 |
| 记录结尾不是 `.` `)` `”` `’` | 0 |
| 记录长度 > 600 字符 | 0 |
| 记录长度 < 40 字符 | 0 |

---

## 4. 解析状态统计

| 状态 | 数量 | 含义 |
|---|---|---|
| 完全成功 | **318** | `parse_status=ok` 且 `review.required=false` |
| 部分成功 | **2** | 编著书：标题由 `(Eds)` 推断（`parse_status=partial`） |
| 待人工确认 | **2** | 只剩这 2 条编著书（13 条连字符已按审核结论固化） |
| 解析失败 | **0** | — |

> 三条口径的关系：`parse_status` 表示"字段解析到什么程度"，
> `review` 表示"是否需要人看"。编著书两者都命中（partial + 待确认）。

`review.reasons` 现在只剩一种：

| reason | 数量 | 含义 |
|---|---|---|
| `title_inferred_from_eds` | 2 | 编著书无引号，标题由 `(Eds)` 之后推断 |
| ~~`hyphen_uncertain`~~ | ~~13~~ | 已按 2026-12-04 的审核结论固化（7 合并 / 6 保留） |

按子类：

| 子类 | 条数 | 完全成功 | 部分成功 | 待人工确认 |
|---|---|---|---|---|
| S11.1 | 2 | 0 | 2（编著书） | 2 |
| S11.2 | 1 | 1 | 0 | 0 |
| S11.3 | 6 | 6 | 0 | 0 |
| S11.4 | 188 | 188 | 0 | 0 |
| S11.5 | 116 | 116 | 0 | 0 |
| S11.6 | 7 | 7 | 0 | 0 |

字段完整率：

| 字段 | 有值 | 占比 |
|---|---|---|
| title / venue / year | 320 | 100% |
| authors（1498 位，含本人 320 条） | 320 | 100% |
| pages | 261 | 82% |
| volume | 209 | 65% |
| doi | 11 | 3.4%（CV 本身少） |

---

## 4.1 按你的审核意见做的三处调整

| 意见 | 处理 | 验证 |
|---|---|---|
| 编著书标题是推断的，不能算完全成功 | `parse_status="partial"` + `title_source="eds_inferred"` + `review.reasons` + `review.evidence`（`(Eds)` 之后原文） | `test_edited_book_without_quotes` 断言四项都在 |
| 句末括号里的 DOI 要提到 doi 字段，同时保留完整 note | 新增 `note_raw`（括号原文完整保留）；`doi` 单独抽出；`note` 为括号内剩余内容 | `test_doi_in_parentheses` + 3 个单元测试 |
| 会议 venue 里的年份先不动 | 不改：年份可能属于会议名（`Proceeding of The 2024 IEEE ...`） | 抽样 10 条里 S11-0208、S11-0272 都保留原样 |

DOI 修复前后：

```
修复前：doi = "10.1109/MFI.2014.6997721)"     note = "DOI: 10.1109/MFI.2014.6997721"
修复后：doi = "10.1109/MFI.2014.6997721"      note = None
        note_raw = "DOI: 10.1109/MFI.2014.6997721"   ← 括号原文完整保留
```

> 如果括号里是 `(Best Paper Award, DOI: 10.1109/xxx)`，则 `note="Best Paper Award"`、
> `note_raw` 保留整段、`doi` 照常抽出 —— 三者都不丢。

---

## 5. 13 条连字符（**已按审核结论固化**：7 合并 / 6 保留）

下表保留审核时的原文与理由；结论已写入 `cvparser/config.py` 的 `HYPHEN_DECISIONS`，
重跑后标题已按判定更新，**原始文本仍在 `text_raw`**（跨行形式 `xxx-\nyyy`）。
逐条记录见 [HYPHEN_REVIEW.md](HYPHEN_REVIEW.md)，执行记录见 `output/03_hyphen_decisions.csv`。

| # | 位置 | PDF 原文（断行处） | 当前保留 | 若判定为断词 | 建议 | 理由 |
|---|---|---|---|---|---|---|
| 1 | p15 b12 | `multi-stage optical am- ⏎ plification` | `am-plification` | `amplification` | **合并** | 常见词 amplification，句中无独立 "am" |
| 2 | p16 b6 | `performance analysis of series- ⏎ parallel` | `series-parallel` | `seriesparallel` | **保留** | series-parallel 是并列复合术语 |
| 3 | p17 b3 | `lifting tasks in industrial meta- ⏎ verse` | `meta-verse` | `metaverse` | **合并** | metaverse 是单个词（工业元宇宙） |
| 4 | p17 b7 | `movable binocular structured light- ⏎ based` | `light-based` | `lightbased` | **保留** | structured light-based 复合形容词 |
| 5 | p17 b13 | `based on an adversarial au- ⏎ toencoder` | `au-toencoder` | `autoencoder` | **合并** | autoencoder 是单个词 |
| 6 | p17 b19 | `autonomous skill learning of wa- ⏎ ter` | `wa-ter` | `water` | **合并** | water 是单个词 |
| 7 | p19 b4 | `control of a dactylopteridae- ⏎ inspired` | `dactylopteridae-inspired` | `dactylopteridaeinspired` | **保留** | 术语 + inspired 的复合形容词 |
| 8 | p22 b10 | `Adaptive tracking control of hybrid ma- ⏎ chines` | `ma-chines` | `machines` | **合并** | machines 是单个词 |
| 9 | p23 b13 | `fusion network for adjacent- ⏎ frame guided` | `adjacent-frame` | `adjacentframe` | **保留** | adjacent-frame guided 复合修饰 |
| 10 | p23 b17 | `occlusion reasoning and de- ⏎ occlusion` | `de-occlusion` | `deocclusion` | **保留** | de-occlusion 是任务名（去遮挡） |
| 11 | p23 b18 | `via ODE-driven diffeomor- ⏎ phic mappings` | `diffeomor-phic` | `diffeomorphic` | **合并** | diffeomorphic 是单个词 |
| 12 | p24 b16 | `based on empirical mode de- ⏎ composition` | `de-composition` | `decomposition` | **合并** | decomposition 是单个词（EMD 术语） |
| 13 | p27 b10 | `Amoeba-like robot's turning- ⏎ mechanism` | `turning-mechanism` | `turningmechanism` | **保留** | turning-mechanism 复合名词 |

**统计**：建议合并 **7** 条（1/3/5/6/8/11/12），建议保留 **6** 条（2/4/7/9/10/13）。

**为什么程序不自己定**：这 13 处在文本上完全同形（都是"字母 + 换行 + 小写字母"），
唯一区别是语言学判断 —— `light-based` 和 `am-plification` 在纯文本上无法区分。
所以程序保守保留，把判断交给你。**没有为了凑准确率去改这些词。**

---

## 6. 抽样对照（10 条，覆盖各类边界）

| item_id | 位置 | 状态 | 标题（截断） | 期刊/会议 | 年 | 备注 |
|---|---|---|---|---|---|---|
| S11-0001 | p13 b2 | ok_with_notes | Neural Information Processing | Springer LNCS（vol 11301-11307） | 2018 | 编著书，无引号 |
| S11-0010 | p13 b14 | ok | Torque-sensorless ... compliant robotic joints | IEEE RA-L | 2026 | `com-pliant`→`compliant`；note=accepted |
| S11-0011 | p13 b15 | ok | H-GRACE: Human-grasp-guided ... | IEEE TII | 2026 | DOI 抽到；note=in press |
| S11-0033 | p15 b12 | ok_with_notes | A microforce measurement device ... am-plification | IEEE TIM | 2025 | 连字符 #1（保留） |
| S11-0068 | p17 b7 | ok_with_notes | Water-MBSL: ... light-based ... | IEEE TII | 2024 | 连字符 #4（保留） |
| S11-0179 | p22 b13 | ok | Application of the redundant servomotor ... | Mechanism and Machine Theory | 2011 | 收尾引号打成 `’` 仍切对 |
| S11-0198 | p23 b13 | ok_with_notes | STF-DiaNet: ... adjacent-frame guided ... | 会议（地点/日期已剥离） | 2026 | 会议 venue 干净 |
| S11-0208 | p24 b2 | ok | A light waveguide bending sensor ... | IEEE R CAR（`Real-time` 保留） | 2024 | note=Best Paper Award |
| S11-0272 | p27 b15 | ok | Neural learning enhanced teleoperation ... | 会议 | 2016 | 假编号 #228 并入，pages=223–228 |
| S11-0320 | p30 b12 | ok | Multi-robot formation control ... | Chinese High Technology Letters | 2011 | 中文期刊；`Multi-robot` 连字符保留 |

---

## 7. 复现方式

```bash
.venv/Scripts/python.exe -m cvparser.cli extract --txt
.venv/Scripts/python.exe -m cvparser.cli sections --txt
.venv/Scripts/python.exe -m cvparser.cli items --txt
.venv/Scripts/python.exe -m cvparser.cli verify      # 独立重算 + 对账，写 03_verification.csv
.venv/Scripts/python.exe -m unittest discover -s tests -t . -v
```

`verify` 子命令的输出（可重复执行）：

```
子类          PDF真编号    解析    差异
S11.1            2     2     0
...
合计             320   320     0

异常编号行（按连续性判定为非编号）：
  编号 228 @ page 27 / block 15 / line 2

遗漏: 0
重复: 0
错误合并: 0
错误拆分: 0

待人工确认: 15 条
```

核验数据：

- `output/03_verification.csv`：320 行，每条含 item_id / 编号 / 起止 page-block-line / 行数 / 状态 / 问题标记 / 年份 / 作者数 / 标题 / 期刊
- `output/03_hyphen_review.csv`：13 行，含 PDF 原文片段、保留写法、合并写法、建议、理由

---

## 8. 结论与遗留

**可以确认的**：

- PDF 320 条 = 解析 320 条，六类分布完全一致；
- 唯一编号异常（228）已正确识别为页码续行，没有造成多切一条；
- 无遗漏、无重复、无错误合并、无错误拆分；
- 305 条无需人工介入；15 条需看一眼（13 连字符 + 2 编著书标题）；
- 每一条都能通过 `page / block / line` 回到 PDF 原文。

**遗留**：

1. 13 条连字符等你确认（建议：7 合并 / 6 保留）；确认后我可以把结论固化成配置，重跑即可生效（原始文本仍保留）。
2. 2 条编著书的标题靠 `(Eds)` 推断，属于"部分成功"，如果排版允许，最好人工确认一次。
3. DOI 只 11 条：CV 本身写得少；另有 1 条 DOI 在句末括号里被收进 `note`。
4. 会议 venue 偶尔带年份（属会议名的一部分），未剥离。
