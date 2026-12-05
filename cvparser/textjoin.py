"""跨行拼接：把一条记录的多行文字拼成一段，并处理行尾连字符。

规则（按确认过的保守策略）：

1. 行尾是 ASCII 连字符 `-`，且下一行以字母开头 —— 先用全文词表判断：
   a. 带连字符的形式在词表里出现过 → 判定为**复合词**，保留连字符
      （`light-based`、`multi-robot` 这类，连字符是单词自带的，不能删）
   b. 拼接后的整词在词表里出现过  → 判定为**断词**，去掉连字符
      （`intel-` + `ligence` → `intelligence`）
   c. 两者都查不到 → **保留原文**，并记一条复核记录
      （用户明确要求：不确定就保留，不擅自删）
2. 行尾是 en dash / em dash（`–` `—`）—— 页码或日期跨行，直接拼上，不加空格
   （`pp. 223–` + `228.` → `pp. 223–228.`）
3. 其他情况 —— 用一个空格连接

为什么不用"默认去连字符"：
    英文里 `com-pliant`（断词）和 `light-based`（复合词）在文本上完全同形，
    纯文本无法区分。默认去连字符会把 `light-based` 变成 `lightbased`。
    所以保守保留，把不确定的交给人工，而不是悄悄改错。

原始文本不受影响：调用方保留 `text_raw`，这里只产出规范化文本。
"""

import re

# 行尾的 ASCII 连字符，且前面是完整单词
_TAIL_HYPHEN = re.compile(r"([A-Za-z][A-Za-z\-']*)-$")
# 下一行开头的单词
_HEAD_WORD = re.compile(r"([A-Za-z][A-Za-z\-']*)")
# 行尾的 en dash / em dash
_TAIL_DASH = re.compile(r"[–—]$")


def build_vocabulary(texts) -> set[str]:
    """从全文文本构造词表（小写）。

    输入：可迭代的字符串（一般是所有行文本）
    输出：set[str]，只含字母/连字符/撇号组成的词

    用途：判断 `intel-` + `ligence` 拼起来是不是真的词。
    词表来自文档自身，不需要外部词典（这台机器离线也能跑）。
    """
    vocab: set[str] = set()
    for text in texts:
        for word in re.findall(r"[A-Za-z][A-Za-z\-']*", text):
            vocab.add(word.lower().strip("-'"))
    return vocab


def join_lines(lines: list[str], vocab: set[str], review: list | None = None,
               decisions: dict | None = None, applied: list | None = None) -> str:
    """把一条记录的多行拼成一段。

    输入：
        lines     —— 原始行文本（顺序即阅读顺序）
        vocab     —— build_vocabulary() 的结果
        review    —— 可选，收集"无法判断"的连字符，供人工复核
        decisions —— 可选，已人工确认的判定 {(左半, 右半): "merge"|"keep"}，优先级最高
        applied   —— 可选，收集本次实际用到的判定（用于生成审核记录）
    输出：拼接后的字符串
    """
    if not lines:
        return ""

    result = lines[0]
    for nxt in lines[1:]:
        result = _merge_two(result, nxt, vocab, review, decisions, applied)
    return result


def _merge_two(current: str, nxt: str, vocab: set[str], review: list | None,
               decisions: dict | None = None, applied: list | None = None) -> str:
    """把下一行接到当前文本末尾，处理好连字符。"""
    match = _TAIL_HYPHEN.search(current)
    head = _HEAD_WORD.match(nxt)

    if match and head:
        left = match.group(1)
        right = head.group(1)

        # 1) 已人工确认的判定优先
        if decisions and (left, right) in decisions:
            decision = decisions[(left, right)]
            if applied is not None:
                applied.append({
                    "left": left, "right": right, "decision": decision,
                    "from": f"{left}-{right}",
                    "to": f"{left}{right}" if decision == "merge" else f"{left}-{right}",
                })
            if decision == "merge":
                return current[:-1] + nxt
            return current + nxt

        joined = (left + right).lower()
        hyphenated = f"{left}-{right}".lower()

        if hyphenated in vocab:
            # 复合词：连字符是单词自带的，保留（不留空格）
            return current + nxt
        if joined in vocab:
            # 断词：去掉连字符，直接接上
            return current[:-1] + nxt

        # 判断不了：保留连字符（用户要求"不确定保留原文"），记一条复核
        if review is not None:
            review.append({"left": left, "right": right, "decision": "keep",
                           "reason": "word_not_in_vocabulary"})
        return current + nxt

    if _TAIL_DASH.search(current):
        # 页码/日期跨行，直接拼
        return current + nxt

    return f"{current} {nxt}"
