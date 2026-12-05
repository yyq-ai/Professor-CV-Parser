"""text_norm 的单元测试。

测试原则：
    每个清洗规则都要有"正例"（该改的要改）和"反例"（不该动的别动）。
    只测正例的话，很容易写出"过度清洗"的规则 —— 把连字符也删了、
    把双空格也合并了，短期看不出问题，Phase 3 拼标题时才发现坏了。

运行：python -m unittest tests.test_text_norm -v
"""

import unittest

from cvparser.text_norm import normalize


class TestLigatures(unittest.TestCase):
    def test_fi_fl_expanded(self):
        # 连字是一个字形对应两个字母，展开后才能被搜索到
        self.assertEqual(normalize("\ufb01le \ufb02ow"), "file flow")

    def test_ffi_ffl(self):
        self.assertEqual(normalize("\ufb03 \ufb04"), "ffi ffl")

    def test_normal_text_untouched(self):
        self.assertEqual(normalize("Publications"), "Publications")


class TestSpaces(unittest.TestCase):
    def test_nbsp_becomes_space(self):
        self.assertEqual(normalize("a\u00a0b"), "a b")

    def test_fullwidth_space(self):
        self.assertEqual(normalize("a\u3000b"), "a b")

    def test_thin_space(self):
        self.assertEqual(normalize("a\u2009b"), "a b")

    def test_double_space_kept(self):
        # 反例：不能顺手把连续空格压成一个。
        # 双空格在排版里可能是有意义的（对齐、缩进），
        # 压掉之后原文就还原不回来了。
        self.assertEqual(normalize("a  b"), "a  b")


class TestZeroWidthAndControl(unittest.TestCase):
    def test_zero_width_removed_not_spaced(self):
        # 零宽字符不是空格，是"不存在"，所以直接删，不能变空格
        self.assertEqual(normalize("a\u200bb"), "ab")

    def test_control_chars_removed(self):
        self.assertEqual(normalize("a\x00\x01\x1fb"), "ab")

    def test_del_removed(self):
        self.assertEqual(normalize("a\x7fb"), "ab")


class TestMustNotChange(unittest.TestCase):
    def test_hyphen_preserved(self):
        # 反例：行尾连字符是 Phase 3 的活，Phase 1 绝不能动
        self.assertEqual(normalize("Opti-"), "Opti-")

    def test_real_hyphenated_word_preserved(self):
        self.assertEqual(
            normalize("state-of-the-art"), "state-of-the-art"
        )

    def test_symbols_preserved(self):
        # ⋆ (U+22C6) 是条目符号，必须原样保留，不能变成 *
        self.assertEqual(normalize("⋆ item"), "⋆ item")
        self.assertEqual(normalize("“quote”"), "“quote”")

    def test_nfc_composition(self):
        # "e" + 组合重音 → 单个 "é"
        self.assertEqual(normalize("e\u0301"), "é")


class TestEdgeCases(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(normalize(""), "")

    def test_idempotent(self):
        # 清洗两次和清洗一次结果必须一样，否则数据不稳定
        sample = "a\u00a0\ufb01\x00 ™ Opti-"
        once = normalize(sample)
        self.assertEqual(normalize(once), once)


if __name__ == "__main__":
    unittest.main()
