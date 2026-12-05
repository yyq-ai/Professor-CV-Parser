"""Phase 1 的集成测试：用真实的 CV PDF 验证提取质量。

和 test_text_norm 的区别：
    那边测"规则对不对"，这边测"这份 PDF 有没有读错、读漏"。
    所以这里断言的是**基线数字**（页数、span 数、字符数、锚点字符串），
    一旦某次改动让数字变了，测试会立刻报出来 —— 这就是回归保护。

基线怎么来的：
    第一次跑通后用脚本统计出来的真实值，不是拍脑袋定的。
    换新版 CV 时，这些数字要重新统计并显式更新（见 docs/PHASE1.md）。

运行：python -m unittest tests.test_pdf_reader -v
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

# flat layout：把项目根加入 sys.path，这样 `python -m unittest` 才能 import cvparser
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import jsonio, pdf_reader  # noqa: E402
from cvparser.config import INPUT_PDF  # noqa: E402


def make_temp_dir() -> Path:
    """在项目根下建一个临时目录，用完自己删。

    为什么不用 tempfile.TemporaryDirectory：
        它建目录时用 mode=0o700，在本机的沙箱策略下，这个权限位会让
        目录对当前进程变成"不可写"（pymupdf 安装时 pip 报的那次
        Permission denied 也是同一个原因）。用默认权限就没问题。
    """
    path = PROJECT_ROOT / f"_tmp_test_{os.urandom(4).hex()}"
    path.mkdir()
    return path


def drop_temp_dir(path: Path) -> None:
    """删除临时目录；ignore_errors 是因为 Windows 上文件句柄偶尔没及时释放。"""
    shutil.rmtree(path, ignore_errors=True)

# ---- 实测基线（PyMuPDF 2.2 / MuPDF 1.28.6）----
EXPECTED_PAGES = 30
EXPECTED_BLOCKS = 812
EXPECTED_LINES = 1379
EXPECTED_SPANS = 5292
EXPECTED_CHARS = 120461     # v1.1：字符级重建补回 385 个词间空格后（修复前 120076）
EXPECTED_PAGE_SIZE = [595.28, 841.89]
EXPECTED_SHA256 = "253574db89aeb882c2d363dd9ab676325df04b068306c6fedcb8aceef2060622"

# 12 个一级章节，按文档顺序
EXPECTED_SECTIONS = [
    "Basic Information",
    "Work Experience",
    "Educational Background",
    "Research Interests",
    "Professional Activities",
    "Funding & Project",
    "Teaching",
    "Honors and Awards",
    "Students",
    "Patents",
    "Publications",
    "References",
]

# 必须存在、且只出现一次的关键信息（少一条就说明漏字）
ANCHORS_ONCE = [
    "0000-0001-7565-8788",              # ORCID
    "chenglong@ucas.ac.cn",             # 邮箱
    "DOI: 10.1016/j.fmre.2026.03.014",  # 论文 DOI
    "Fellow of the IEEE",               # 学术头衔
    "86-10-82544741",                   # 电话（连字符保留的证明）
]


def _iter_spans(data: dict):
    """遍历所有 span，省得每处都写三层 for。"""
    for page in data["pages"]:
        for block in page["blocks"]:
            for line in block["lines"]:
                yield page, block, line, page  # 最后一个占位，保持解包数量一致


class TestExtractionBaseline(unittest.TestCase):
    """结构层面的基线：页、块、行、span、字符的数量和尺寸。"""

    @classmethod
    def setUpClass(cls):
        # 只抽一次（约 0.5 秒），所有测试共享，避免每个用例都重读 PDF
        cls.data = pdf_reader.extract_document(INPUT_PDF)
        cls.meta = cls.data["meta"]
        cls.pages = cls.data["pages"]
        cls.spans = [
            span
            for page in cls.pages
            for block in page["blocks"]
            for line in block["lines"]
            for span in line["spans"]
        ]
        cls.text = "".join(span["text"] for span in cls.spans)

    def test_page_count(self):
        self.assertEqual(self.meta["page_count"], EXPECTED_PAGES)
        self.assertEqual(len(self.pages), EXPECTED_PAGES)

    def test_stats(self):
        stats = self.meta["stats"]
        self.assertEqual(stats["blocks"], EXPECTED_BLOCKS)
        self.assertEqual(stats["lines"], EXPECTED_LINES)
        self.assertEqual(stats["spans"], EXPECTED_SPANS)
        self.assertEqual(stats["chars"], EXPECTED_CHARS)

    def test_page_size(self):
        self.assertEqual(self.meta["page_size"], EXPECTED_PAGE_SIZE)
        for page in self.pages:
            self.assertEqual([page["width"], page["height"]], EXPECTED_PAGE_SIZE)

    def test_source_hash(self):
        # 源文件变了，基线就该重新统计；这个断言是"提醒"，不是"失败原因"
        self.assertEqual(self.meta["source_sha256"], EXPECTED_SHA256)

    def test_page_numbers_are_one_based_and_contiguous(self):
        self.assertEqual([p["page"] for p in self.pages], list(range(1, 31)))

    def test_no_blank_pages(self):
        self.assertEqual(self.meta["warnings"]["pages_without_text"], [])

    def test_no_image_blocks(self):
        # 这份 CV 是纯文字，出现图片块说明换文件了，需要重新评估
        self.assertEqual(self.meta["warnings"]["image_blocks_skipped"], 0)


class TestTextIntegrity(unittest.TestCase):
    """文本质量：乱码、漏字、异常字符。"""

    @classmethod
    def setUpClass(cls):
        cls.data = pdf_reader.extract_document(INPUT_PDF)
        cls.spans = [
            span
            for page in cls.data["pages"]
            for block in page["blocks"]
            for line in block["lines"]
            for span in line["spans"]
        ]
        cls.text = "".join(span["text"] for span in cls.spans)

    def test_no_replacement_char(self):
        # U+FFFD 是"解码失败"的标志，出现就说明有字没读出来
        self.assertEqual(self.text.count("\ufffd"), 0)

    def test_no_private_use_chars(self):
        # 私用区字符 = 字体没有正确映射的图标/符号，人眼看不到，机器也认不出
        bad = [ch for ch in self.text if "\ue000" <= ch <= "\uf8ff"]
        self.assertEqual(bad, [])

    def test_no_cjk(self):
        # 实测全文无中文；如果这里出现 CJK，说明 PDF 换了版本
        cjk = [ch for ch in self.text if "\u4e00" <= ch <= "\u9fff"]
        self.assertEqual(cjk, [])

    def test_anchors_present_once(self):
        for anchor in ANCHORS_ONCE:
            with self.subTest(anchor=anchor):
                self.assertEqual(self.text.count(anchor), 1)

    def test_every_page_has_footer(self):
        # 页脚是"每页必有"，漏了就是漏页
        self.assertEqual(self.text.count("Last update: September 28, 2026"), EXPECTED_PAGES)

    def test_bullet_symbol_survived(self):
        # ⋆ 是条目符号，数量掉下来就意味着条目被漏读
        self.assertEqual(self.text.count("\u22c6"), 301)

    def test_hyphen_wraps_preserved(self):
        # Phase 1 不允许擅自拼合连字符断行，所以这些 "-" 应原样保留
        hyphen_lines = [
            line
            for page in self.data["pages"]
            for block in page["blocks"]
            for line in block["lines"]
            if "".join(s["text"] for s in line["spans"]).rstrip().endswith("-")
        ]
        self.assertEqual(len(hyphen_lines), 139)

    def test_text_raw_keeps_original(self):
        """规范化不能覆盖原文：被重建过的 span 必须留下 text_raw。

        v1.1 的空格修复会给 69 个 span 补空格（+385 个），
        这些 span 的 text_raw 就是 PDF 里的原始字符（不含补出来的空格）。
        """
        changed = [s for s in self.spans if "text_raw" in s]
        self.assertEqual(len(changed), 69)

        for span in changed:
            with self.subTest(font=span["font"], text=span["text"][:30]):
                # 原始串去掉空格后，应与修复后文本去掉空格一致（只多了空格，没改字）
                self.assertEqual(span["text_raw"].replace(" ", ""),
                                 span["text"].replace(" ", ""))

    def test_space_repair(self):
        """验证"词间空格丢失"的修复。

        这份 PDF 有些行没有空格字形（词距靠 kerning），PyMuPDF 会把整行粘成一串。
        Phase 1 用字符级坐标重建文本后，这些行应该恢复成可读的词。
        """
        # 修复前是 "UnitedStatesPatent(10722416B2)"
        self.assertIn("United States Patent (10722416B2)", self.text)
        self.assertNotIn("UnitedStatesPatent", self.text)

        # 作者列表：修复前 "ZixinHuang, JunjieLu"
        self.assertIn("Zixin Huang, Junjie Lu", self.text)
        self.assertNotIn("ZixinHuang", self.text)

        # 数学字体的 "P In" 不能被插成两个词（排除数学字体的证据）
        self.assertIn("PIn-type", self.text)
        self.assertNotIn("P In-type", self.text)


class TestLayoutSignals(unittest.TestCase):
    """验证 Phase 2 会依赖的排版信号是否都在、且可区分。"""

    @classmethod
    def setUpClass(cls):
        data = pdf_reader.extract_document(INPUT_PDF)
        cls.spans = [
            span
            for page in data["pages"]
            for block in page["blocks"]
            for line in block["lines"]
            for span in line["spans"]
        ]

    def test_twelve_headers_detected(self):
        # 标题判定规则（Phase 2 将正式使用）：
        #   字号 >= 15pt 且 加粗位(flags & 16) 且 深红 #701112
        # 之所以要三个条件叠加：封面上的 "Curriculum Vitae" 也是 24.79pt 深红，
        # 但它是常规体（flags=4），不能算章节标题。
        headers = [
            s for s in self.spans
            if s["size"] >= 15 and s["flags"] & 16 and s["color"] == "#701112"
        ]
        self.assertEqual([h["text"] for h in headers], EXPECTED_SECTIONS)

    def test_colors_are_limited(self):
        # 只有三种颜色：正文深灰、标题深红、超链接蓝。
        # 颜色种类突然变多，说明提取方式或源文件变了。
        colors = {s["color"] for s in self.spans}
        self.assertEqual(colors, {"#2B2B2B", "#701112", "#001499"})

    def test_body_size_vs_header_size(self):
        sizes = sorted({s["size"] for s in self.spans})
        self.assertIn(9.96, sizes)   # 正文字号
        self.assertIn(17.22, sizes)  # 章节标题字号
        # 两者差距足够大，阈值取 15 是安全的
        self.assertGreater(17.22 - 9.96, 5)

    def test_per_page_char_range(self):
        counts = []
        for page in pdf_reader.extract_document(INPUT_PDF)["pages"]:
            n = sum(
                len(s["text"])
                for b in page["blocks"]
                for line in b["lines"]
                for s in line["spans"]
            )
            counts.append((page["page"], n))
        lowest = min(counts, key=lambda item: item[1])
        highest = max(counts, key=lambda item: item[1])

        # 实测区间 844 ~ 5239。p14 只有 844 是正常的：
        # LaTeX 为了不让长条目跨页，把整条挪到了下一页，留下大片空白。
        self.assertEqual(lowest[0], 14)
        self.assertGreaterEqual(lowest[1], 800)
        self.assertLessEqual(highest[1], 5500)


class TestErrorHandling(unittest.TestCase):
    """异常路径：文件不存在、不是 PDF。"""

    def test_missing_file(self):
        with self.assertRaises(pdf_reader.PdfOpenError):
            pdf_reader.open_pdf(INPUT_PDF.parent / "不存在的文件.pdf")

    def test_not_a_pdf(self):
        # 造一个假 PDF：内容随便写，pymupdf 打不开就应转成 PdfOpenError
        with tempfile.NamedTemporaryFile(
            mode="wb", suffix=".pdf", delete=False, dir=PROJECT_ROOT
        ) as fh:
            fh.write(b"this is definitely not a pdf")
            fake = Path(fh.name)
        try:
            with self.assertRaises(pdf_reader.PdfOpenError):
                pdf_reader.open_pdf(fake)
        finally:
            fake.unlink(missing_ok=True)

    def test_directory_instead_of_file(self):
        with self.assertRaises(pdf_reader.PdfOpenError):
            pdf_reader.open_pdf(PROJECT_ROOT)


class TestJsonRoundTrip(unittest.TestCase):
    """JSON 写入/读回：编码、缩进、内容不丢。"""

    def test_roundtrip(self):
        data = pdf_reader.extract_document(INPUT_PDF)
        tmp = make_temp_dir()
        try:
            path = tmp / "sub" / "01_raw.json"  # 顺带测"父目录不存在会自动创建"
            jsonio.save_json(data, path)
            self.assertTrue(path.exists())
            loaded = jsonio.load_json(path)
        finally:
            drop_temp_dir(tmp)
        self.assertEqual(loaded["meta"]["page_count"], data["meta"]["page_count"])
        self.assertEqual(len(loaded["pages"]), len(data["pages"]))

    def test_special_chars_not_escaped(self):
        # ensure_ascii=False：⋆ 和中文都按原样存，便于人工审核
        data = pdf_reader.extract_document(INPUT_PDF)
        tmp = make_temp_dir()
        try:
            path = tmp / "x.json"
            jsonio.save_json(data, path)
            raw = path.read_text(encoding="utf-8")
        finally:
            drop_temp_dir(tmp)
        self.assertIn("⋆", raw)
        self.assertNotIn("\\u22c6", raw)


if __name__ == "__main__":
    unittest.main()
