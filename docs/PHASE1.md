# Phase 1 交付说明：PDF 文本提取

> 状态：**完成，等你审核**。产物 `output/01_raw.json`（2.8 MB）+ `output/01_raw.txt`（人工核对版）。
> 上游方案见 [PROJECT_PLAN.md](PROJECT_PLAN.md)。

---

## 1. 本阶段完成了什么

把 `input/cv_20261031.pdf` 读成**四层结构**并落盘：

```
pages[] → blocks[] → lines[] → spans[]
```

每一层都带 `bbox`（坐标）；每个 span 带 `size`（字号）、`font`（字体）、`flags`（加粗/斜体位）、`color`（颜色）。**不做任何理解**：不认章节、不切条目、不拼连字符。

一句话验收标准：**Phase 2 拿到的信息，足以判断"这一行是不是标题""这一行是不是续行"，而不需要回头再读 PDF。**

---

## 2. 为什么这么设计（关键取舍）

### 2.1 用 `get_text("dict")` 而不是 `get_text("text")`

| 方案 | 得到什么 | 丢掉什么 | 结论 |
|---|---|---|---|
| `"text"` | 纯字符串 | 字号、颜色、坐标、字体 | ✗ Phase 2 无法判断标题 |
| `"blocks"` | 块级 bbox + 文本 | 行级/字符级信息 | ✗ 还得自己切行 |
| `"dict"` | 页→块→行→span，各层带 bbox + 样式 | 字符级 bbox | ✓ **采用** |
| `"rawdict"` | 细到每个字符 | 数据量约 10 倍 | 备用，目前不需要 |

实测证明这个选择是对的：正文里 `Name:` 是粗体、` Long Cheng` 是常规体，PyMuPDF 把它们拆成两个 span（`flags=20` vs `flags=4`）。Phase 3 要靠这个区分"字段名"和"字段值"。

### 2.2 坐标原样保留，不做归一化

PyMuPDF 给出的是**左上角原点**坐标：y 从页面顶部往下增大（标题 `y≈49`、页脚 `y≈813`、页高 841.89）。这和原生 PDF 的"左下角原点"相反，但 PyMuPDF 已经翻转过，直接沿用即可，省掉大量换算，也避免引入"上边距是多少"这种主观参数。代价只是读 JSON 时要记住"**y 越大越靠下**"。

> 勘误：本节 v1 曾写成"原点在左下角、y 越大越靠上"，方向写反了。数据本身一直是对的（页脚在 y=813.54 处），只是描述错误，已在 v2 更正。

### 2.3 清洗只做"无损"的三件事

1. Unicode NFC 合成（`e` + 重音 → `é`）；
2. 连字展开（`ﬁ` → `fi`）；
3. 非常规空格统一成普通空格、删零宽字符和控制字符。

**明确不做**：不合并连字符断行、不压连续空格、不改大小写、不动 `⋆`。

实测结果：**5292 个 span 里 0 个需要清洗**（这份 PDF 很干净）。但规则仍然保留 —— 换一份从 Word 导出的 PDF，连字和 NBSP 就会大量出现。

### 2.4 原子写入

`save_json` 先写 `01_raw.json.tmp` 再 `os.replace`。写一半崩掉时你拿到的是"旧的完整文件"，不是"半个坏 JSON"。

---

## 3. 文件清单

| 文件 | 职责 | 行数 |
|---|---|---|
| `cvparser/__init__.py` | 包说明、版本号 | 10 |
| `cvparser/config.py` | 路径常量、清洗规则版本号 | 25 |
| `cvparser/text_norm.py` | 无损文本清洗（纯函数，可单测） | 83 |
| `cvparser/jsonio.py` | JSON/文本读写，原子写入 | 49 |
| `cvparser/pdf_reader.py` | **核心**：PDF → 四层结构 + 异常处理 | 267 |
| `cvparser/cli.py` | 命令行入口 + 平铺文本导出 | 187 |
| `tests/__init__.py` | 让 `unittest discover` 能导入 tests | 5 |
| `tests/test_text_norm.py` | 清洗规则单测（16 个用例） | 89 |
| `tests/test_pdf_reader.py` | 提取质量集成测试（24 个用例） | 313 |

合计 1028 行（含注释和文档字符串；实际可执行逻辑比这个少）。

依赖关系是单向的，没有循环：

```
cli.py ──► pdf_reader.py ──► text_norm.py
   └────► jsonio.py              ▲
        └───────────────────────┘（只用常量）
```

---

## 4. 核心代码解释

### 4.1 `pdf_reader.extract_document()` —— 总装

```python
doc = open_pdf(path)                      # 四项校验，失败抛 PdfOpenError
try:
    pages = [_extract_page(p, i) for i, p in enumerate(doc, start=1)]
finally:
    doc.close()                            # 无论是否出错都释放句柄
```

**为什么用 `finally`**：Windows 上文件句柄不释放，PDF 会被锁住，后面想重新生成就报"文件被占用"。这是最容易踩的坑之一。

**为什么页码从 1 开始**：和 PDF 阅读器显示的页码一致，将来你在网页上点"第 13 页"能直接对上。

返回结构（截取真实输出）：

```json
{
  "meta": {
    "source": "input/cv_20261031.pdf",
    "source_sha256": "253574db89ae…0622",
    "page_count": 30,
    "page_size": [595.28, 841.89],
    "extractor": {"library": "pymupdf", "version": "2.2", "mupdf": "1.28.6"},
    "normalizer_version": "1",
    "extracted_at": "2026-12-04T11:52:39+08:00",
    "stats": {"blocks": 812, "lines": 1379, "spans": 5292, "chars": 120076},
    "warnings": {"pages_without_text": [], "image_blocks_skipped": 0}
  },
  "pages": [ … ]
}
```

### 4.2 `_extract_span()` —— 最细的一层

```python
raw_text = span.get("text", "")
clean_text = text_norm.normalize(raw_text)
item = { "span": index, "text": clean_text, "size": …, "font": …,
         "flags": …, "color": "#RRGGBB", "bbox": […] }
if clean_text != raw_text:
    item["text_raw"] = raw_text        # 只有真的改了才存原文
```

**为什么 `text_raw` 是条件字段**：遵守"原文优先"原则，但不想让 JSON 体积翻倍。5292 个 span 里 0 个触发，说明清洗没有偷偷改字。

真实的一行（Work Experience 第一条）：

```
span 0: size=9.96 font=CMMI10              flags= 6 color=#2B2B2B  "⋆"
span 1: size=9.96 font=EBGaramond-Bold     flags=20 color=#2B2B2B  "Distinguished Professor, 2025."
span 2: size=9.96 font=EBGaramond-Bold     flags=20 color=#2B2B2B  " "
span 3: size=9.96 font=EBGaramond-Bold     flags=20 color=#2B2B2B  "10 to present"
```

注意 `⋆` 用的是数学字体 `CMMI10`（LaTeX 数学符号），不是正文字体。Phase 3 识别条目符号时，**按字符判断比按字体判断更稳**。

### 4.3 `_color_hex()` —— 颜色转换

PyMuPDF 给的是整数 `r<<16 | g<<8 | b`。转成 `#701112` 后，人眼一看就知道是深红，Phase 2 也能直接比字符串。

### 4.4 `open_pdf()` —— 异常收口

四种失败（不存在 / 不是文件 / 不是 PDF / 加密 / 0 页）全部转成 `PdfOpenError`，并带上文件名和原因。CLI 只捕获这一种，就不会甩一屏 traceback 给你。

**但只捕获这一个异常**：真正的 bug（比如我把字段名写错）必须原样抛出，否则会被误当成"文件问题"，把代码缺陷藏起来。

### 4.5 `_join_spans()` —— 只在给人看的 txt 里补空格

同一行被拆成多个 span 时，直接 `"".join()` 会输出 `⋆Distinguished`（机器看得懂，人看着别扭）；固定补空格又会造出 `Pub lic` 这种假空格。

所以按**实际间距**判断：相邻 span 横向间隙 > 0.8pt 才补一个空格。0.8pt 在 10pt 字号下大约是"肉眼勉强能分辨"的宽度。

⚠️ 这个启发式**只用于 `01_raw.txt`**，不进 JSON 数据。Phase 3 拼条目时会用更严谨的规则。

---

## 5. 怎么运行

```bash
# 最简：全部用默认路径
.venv/Scripts/python.exe -m cvparser.cli extract --txt

# 指定输入输出
.venv/Scripts/python.exe -m cvparser.cli extract input/cv_20261031.pdf -o output/01_raw.json

# 不允许覆盖已有结果
.venv/Scripts/python.exe -m cvparser.cli extract --no-overwrite
```

> Windows 命令提示符/PowerShell 里把 `.venv/Scripts/python.exe` 换成 `.venv\Scripts\python.exe` 即可；关键是**用 venv 里的 python**，系统 python 没装 pymupdf。

跑测试：

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -t . -v
```

`-t .` 不能省：它告诉 unittest"项目根是顶层目录"，`tests/` 才能当作包导入。

---

## 6. 实际测试结果

### 6.1 单元 + 集成测试：40 个全通过

```
Ran 40 tests in 3.956s

OK
```

分组覆盖：

| 测试类 | 用例数 | 测什么 |
|---|---|---|
| `TestLigatures` / `TestSpaces` / `TestZeroWidthAndControl` | 10 | 清洗规则的正例 |
| `TestMustNotChange` | 4 | **反例**：连字符、`state-of-the-art`、`⋆`、引号不许动 |
| `TestEdgeCases` | 2 | 空串、幂等性（洗两遍 = 洗一遍） |
| `TestExtractionBaseline` | 7 | 页数/块/行/span/字符/尺寸/sha256 |
| `TestTextIntegrity` | 8 | 乱码、漏字、锚点、页脚、`⋆` 数量、连字符保留 |
| `TestLayoutSignals` | 4 | 12 个标题可被规则识别、颜色种类、字号差距、每页字数区间 |
| `TestErrorHandling` | 3 | 文件不存在、不是 PDF、传了目录 |
| `TestJsonRoundTrip` | 2 | 读写往返、特殊字符不被转义 |
| **合计** | **40** | 其中 `text_norm` 16 个、`pdf_reader` 24 个 |

### 6.2 提取统计（真实数字）

| 指标 | 值 |
|---|---|
| 页数 | 30 |
| 块 / 行 / span | 812 / 1379 / 5292 |
| 字符数 | 120,076（均值 4,002/页） |
| 耗时 | 0.48–0.59 s |
| JSON 体积 | 2.85 MB（`indent=2`，便于人工审核） |
| 需要清洗的 span | **0** |
| 两次运行一致性 | 去掉 `extracted_at`/`elapsed_seconds` 后**逐字节相同**（hash `7178196e650cb7b8…`），说明提取是确定性的，不会每次跑出不同结果 |

### 6.3 质量检查（对应你给的四项测试重点）

**① 有没有乱码或漏字？**

- `U+FFFD`（解码失败标志）：0
- 私用区字符（字体映射失败的图标）：0
- CJK 字符：0（与实测一致，全文英文）
- 5 个关键锚点各出现 1 次：ORCID `0000-0001-7565-8788`、邮箱、DOI `10.1016/j.fmre.2026.03.014`、`Fellow of the IEEE`、电话
- 页脚 `Last update: September 28, 2026`：**30 次**，一页不漏

**② 有没有不合理的文本合并？**

每行独立成 `line` 对象（1379 行），行内再分 span。检查了 Publications 部分：一条论文的 3 行缩进续行仍然是 3 个独立 line，没有被粘成一行。

**③ 特殊符号是否正确保留？**

- `⋆`（U+22C6）：**301 个**，与试读阶段的条目计数一致
- 连字符断行：**139 处**，全部原样保留（`Opti-`、`In-` 都还在，等 Phase 3 处理）
- 引号 `“ ”`、`–`、`∗`：均按原字符输出

**④ 跨页内容是否被正确处理？**

Phase 1 **不合并**跨页条目（这是设计如此）。验证方式：p13 最后一条与 p14 第一条是两条不同编号的论文（1–8 号在 p13，9–11 号在 p14），数据里各自独立、页码正确。合并留给 Phase 3。

### 6.4 人工核对：p14 的"异常页"查清了

提取时发现 p14 只有 **844 字符**（其他页 4000 左右），一度怀疑漏读。渲染原页面对照后确认：**这一页确实只有 3 条论文（编号 9、10、11）**，其余大片空白。原因是 LaTeX 为避免长条目跨页，把后面的条目整体挪到了下一页。

结论：不是漏字，是源文件的排版行为。已写进测试（`test_per_page_char_range`），作为"已知例外"而不是"待修 bug"。

---

## 7. 目前还存在的问题

### 7.1 数据层面

1. **JSON 2.85 MB 偏大**：`indent=2` 是为了你能直接打开审核。如果之后要进 git，建议输出目录加 `.gitignore`，或我加一个 `--compact` 开关（`indent=None` 大约能压到 1/3）。
2. **`" "` 会独立成一个 span**：像上面那条 Work Experience，粗体串被字距拆成 3 段，中间那段是纯空格。Phase 2 拼行时必须处理，否则会出现双空格。
3. **数学字体混入正文**：`CMMI10`/`CMSY7`/`CMR7` 是 LaTeX 数学字体，`⋆` 和个别符号来自这里。Phase 3 不要按"字体是不是 EBGaramond"来过滤正文，会误删条目符号。

### 7.2 工程层面

4. **没做快照 hash 测试**：现在靠"锚点 + 数量基线"断言，够用但不是逐字节回归。等 Phase 5 数据稳定后再加速度更快的快照测试。
5. **平铺 txt 的空格是猜的**（0.8pt 阈值）。它只是给你核对用的，不进数据；但如果你发现某行看着别扭，那就是这个阈值需要调。
6. **环境有个坑已记录**：`tempfile` 用 `mode=0o700` 建目录，在本机沙箱下会变成不可写（当初 `pip install` 报 `Permission denied` 就是这个原因）。测试里改用默认权限的临时目录，详见 `tests/test_pdf_reader.py` 的 `make_temp_dir()`。
   > 遗留：验证这个坑时建过 4 个空目录（`mk_0700/`、`tmp81se9g1r/`、`tmpedqmdwvb/`、`tmpoiz0axsm/`），权限已被锁死，程序删不掉，需要你在资源管理器里手动删除（或忽略，它们是空的）。

### 7.3 明确不在本阶段范围

- 不识别章节（Phase 2）
- 不切条目、不抽字段（Phase 3）
- 不做网页数据结构（Phase 4）

---

## 8. 下一阶段准备做什么（Phase 2：章节识别）

已经用测试预演过核心规则，**12 个章节全部命中且顺序正确**：

```
字号 >= 15pt  且  flags & 16（加粗）  且  color == "#701112"
```

三个条件缺一不可：封面上的 `Curriculum Vitae` 也是 24.79pt 深红，但 `flags=4`（常规体），必须排除。

Phase 2 要解决的问题清单：

1. **标题白名单 vs 纯规则**：现在的 12 个标题写死在测试里。是保留白名单（可读、可控）还是纯靠字号（换 CV 也能用）？我倾向**规则判定 + 白名单校验**：规则负责找，白名单负责"这 12 个必须都在"，对不上就报警。
2. **6 个 Publications 子标题**：`Edited Book:` / `Book Chapter:` / `Editorial:` / `Referred Journal Papers:` / `Referred International Conference Papers:` / `Referred Papers in Chinese Journals:`。它们和正文同字号（9.96），只能靠 **加粗 + 行尾冒号 + 短（<45 字符）** 识别。
3. **页脚过滤**：`Last update: …` 在每页 y≈21，但"按 y 阈值"还是"按文本匹配"需要定；我倾向两者都记，主用文本匹配（换日期也能过滤）。
4. **同页多章节**：p2 上有 4 个标题，必须按行切分。
5. **未知内容兜底**：白名单外的大字号行、以及任何没归到章节的行，统一进 `unassigned[]`，不允许静默丢弃。

---

## 9. 等你确认的三件事

1. 交付形态：`output/01_raw.json` 直接给你审，还是我额外生成一份"每页摘要"（页号 + 行数 + 首行）方便快速扫？
2. `01_raw.txt` 的格式要不要调（现在是 `y= / sz= / B / 文本`）？
3. Phase 2 的标题识别，同意"规则判定 + 白名单校验"吗？

确认后我进入 Phase 2。
