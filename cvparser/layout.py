"""排版工具：把一行里的多个 span 拼回"人看到的文本"。

为什么单独一个模块：
    Phase 1 的 01_raw.txt（人工核对）和 Phase 2 的章节文本都要做同一件事 ——
    把一行拆成多段的 span 拼回去。两处各写一遍必然会走样，
    所以统一放这里，谁需要谁 import。

核心问题：
    同一行被拆成多个 span，通常是因为样式变了（`⋆` 来自数学字体、
    粗体段落中断等）。直接 `"".join()` 会得到 `⋆Distinguished`；
    但无脑补空格又会造出 `Pub lic ations` 这种假空格。

解决：
    看两个 span 的横坐标间隙。间隙 > 阈值说明排版上确实有空白，
    才补一个空格。0.8pt 在 10pt 字号下约等于"肉眼刚好能分辨"，
    比它更小的间隙是字距微调，不是空格。
"""

# 判定"确实是空格"的横向间隙阈值（单位 pt）
SPACE_GAP_PT = 0.8


def join_spans(spans: list[dict], gap: float = SPACE_GAP_PT) -> str:
    """把同一行的 span 拼成一个字符串，按位置间隙补空格。

    输入：span 列表，每个 span 需要 text 和 bbox（[x0, y0, x1, y1]）
    输出：拼接后的字符串（不含首尾空白）
    """
    parts: list[str] = []
    prev_x1 = None

    for span in spans:
        text = span.get("text", "")
        if not text:
            continue
        x0 = span["bbox"][0]
        if (prev_x1 is not None and parts
                and x0 - prev_x1 > gap
                and not parts[-1].endswith(" ")):
            parts.append(" ")
        parts.append(text)
        prev_x1 = span["bbox"][2]

    return "".join(parts).strip()


def line_text(line: dict, gap: float = SPACE_GAP_PT) -> str:
    """取一行的文本。

    输入：line dict（含 spans）
    输出：拼接后的字符串，已去首尾空白
    """
    return join_spans(line.get("spans", []), gap=gap)
