"""文本清洗：只做"无损"的规范化，绝不做任何理解或改写。

原则（很重要，Phase 1 的唯一标准是保真）：
    1. 不删任何可见字符，不改大小写，不动连字符；
       "Opti-" 这种行尾连字符留给 Phase 3 处理，因为要不要拼回去
       取决于下一行是什么，属于"理解"，不属于"读取"。
    2. 只处理"同一个字符的多种写法"：Unicode 组合形式、连字、非常规空格。
    3. 控制字符必须删掉 —— 它们在 PDF 里是排版残留，肉眼看不到，
       但会让后续正则匹配莫名失败。

输入：单行文本（一个 span 的全部字符）
输出：清洗后的文本（长度可能变长，例如 "ﬁ" → "fi"）
"""

import unicodedata

# 连字（ligature）展开。PDF 排版软件常把 fi/fl/ffi 合成一个字形，
# 提取出来就是这些"长得像一个字母"的特殊字符，搜索时永远匹配不到。
_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}

# 各种"看不见的空格"统一成普通空格，保证 `text.split(" ")` 的行为一致。
_SPACES = {
    "\u00a0",  # 不换行空格 NBSP
    "\u2002",  # en space
    "\u2003",  # em space
    "\u2007",  # figure space
    "\u2009",  # thin space
    "\u202f",  # narrow NBSP
    "\u3000",  # 全角空格
}

# 零宽字符：不是空格，是"不存在"，直接删除。
_ZERO_WIDTH = {"\u200b", "\u200c", "\u200d", "\ufeff"}


def normalize(text: str) -> str:
    """清洗一段文本。

    输入：str（可以为空）
    输出：str；只保证"更干净"，不保证"更短"
    """
    if not text:
        return text

    # 1) NFC：把 "e" + 组合重音（两个码位）合成 "é"（一个码位）。
    #    不合并的话，字符串比较和正则都会失效。
    text = unicodedata.normalize("NFC", text)

    # 2) 连字展开：只在真的含有连字时才重构，避免无谓的字符串复制
    if any(ch in text for ch in _LIGATURES):
        text = "".join(_LIGATURES.get(ch, ch) for ch in text)

    # 3) 空格归一 + 去零宽 + 去控制字符
    out = []
    for ch in text:
        if ch in _SPACES:
            out.append(" ")
        elif ch in _ZERO_WIDTH:
            continue
        elif _is_control(ch):
            continue
        else:
            out.append(ch)

    return "".join(out)


def _is_control(ch: str) -> bool:
    """判断是否是不可见控制字符。

    覆盖 ASCII 控制符（\x00-\x1f）与 DEL（\x7f）。
    span 里理论上不该出现换行/制表符，出现了也说明是排版残留，一并清掉。
    """
    code = ord(ch)
    return code < 0x20 or code == 0x7F
