"""Phase 1：把 PDF 读成"页 → 块 → 行 → span"四层结构，写成 JSON。

这一层只负责"忠实读取"，不做任何理解：
    - 不知道什么是章节、什么是条目；
    - 不改写文字（只做 text_norm 里的无损规范化）；
    - 不丢任何行，哪怕是空的。

为什么用 page.get_text("dict") 而不是 get_text("text")：
    "text" 只给一串字符串，字号、颜色、坐标全丢了；
    而 Phase 2 判断"这行是不是标题"恰恰要靠字号(17.2pt)、
    颜色(#701112)、加粗位(flags & 16)，Phase 3 判断"是不是续行"
    要靠左侧缩进坐标。这些信息只在 "dict" 里。

坐标约定：
    PyMuPDF 输出的是**左上角原点**坐标 —— y 从页面顶部往下增大。
    所以"页面越往下"= y 越大：标题 y≈49，页脚 y≈813（页面高 841.89）。
    注意这和原生 PDF 坐标系（左下角原点）正好相反，PyMuPDF 已经帮你翻转过了。

文本重建（v1.1 修复）：
    这份 PDF 有一部分行**没有空格字形**，词距靠字距调整（kerning）实现，
    PyMuPDF 会把整行输出成一串粘在一起的字符（如 "UnitedStatesPatent"）。
    所以这里改用 rawdict 拿字符级坐标，按"相邻字符间隙 > 1.0pt 就补空格"重建文本。
    实测：全文字符间隙呈双峰（词距 1.33–1.49pt，⋆ 与正文 4.98pt），
    1.0pt 落在空档正中；数学字体（CMMI/CMSY 等）的间隙是数学间距，必须排除。
    详见 docs/PHASE3.md §1。
"""

import hashlib
import time
from datetime import datetime
from pathlib import Path

import pymupdf

from . import text_norm
from .config import NORMALIZER_VERSION, PROJECT_ROOT

# get_text("dict") 里 block["type"] 的取值
_TEXT_BLOCK = 0
_IMAGE_BLOCK = 1

# ---- 文本重建（spaces 修复）----
# 相邻字符横向间隙超过这个值，判定为"排版上的空格"。
# 依据：全文字符间隙分布呈双峰 —— 词距 1.33–1.49pt，⋆ 与正文 4.98pt，
# 0.79pt 以下都是字距微调。1.0 落在双峰之间的空档里。
_SPACE_GAP_PT = 1.0

# 数学字体的字符间隙是数学间距（如 CMMI10 里 "P I" 的 1.37pt），不能补空格。
_MATH_FONT_PREFIXES = ("CMMI", "CMSY", "CMR", "CMEX")


class PdfOpenError(Exception):
    """PDF 打不开、有密码、或者没有页面时抛出。

    为什么自定义异常：
        把"文件不存在 / 不是 PDF / 加密 / 空文档"四种原因统一成一种类型，
        CLI 只需要捕获一次就能给出友好提示，不用满屏 traceback。
    """


def sha256_of(path: Path | str, chunk_size: int = 1 << 20) -> str:
    """计算文件 sha256。

    输入：文件路径
    输出：64 位十六进制字符串
    用途：记进 meta，判定"源 PDF 换没换过"；快照测试也用它。
    分块读取（默认 1MB）是为了不把 300MB 的 PDF 一次读进内存。
    """
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def open_pdf(path: Path | str) -> pymupdf.Document:
    """打开 PDF 并做四项基本校验。

    输入：路径（str 或 Path）
    输出：pymupdf.Document（调用方负责 close）
    异常：PdfOpenError（带具体原因和文件名）
    """
    path = Path(path)

    if not path.exists():
        raise PdfOpenError(f"文件不存在：{path}")
    if not path.is_file():
        raise PdfOpenError(f"不是一个文件：{path}")

    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:  # pymupdf 对不同损坏情况抛不同异常，统一收口
        raise PdfOpenError(f"无法作为 PDF 打开：{path}（{exc}）") from exc

    if doc.needs_pass:
        doc.close()
        raise PdfOpenError(f"PDF 有密码保护，无法读取：{path}")
    if doc.page_count == 0:
        doc.close()
        raise PdfOpenError(f"PDF 里没有页面：{path}")

    return doc


def extract_document(pdf_path: Path | str) -> dict:
    """读取整份 PDF，返回可以直接 json.dump 的 dict。

    输入：PDF 路径
    输出：{"meta": {...}, "pages": [...]}
    """
    path = Path(pdf_path)
    started = time.perf_counter()

    doc = open_pdf(path)
    try:
        pages = [_extract_page(page, index) for index, page in enumerate(doc, start=1)]
        page_size = [round(doc[0].rect.width, 2), round(doc[0].rect.height, 2)]
        # MuPDF 是 PyMuPDF 底层的 C 库，版本号挂在模块上而不是 Document 上。
        # 记下来很有用：同一份 PDF 在不同 MuPDF 版本下，断行/空格可能略有差异。
        pdf_version = getattr(pymupdf, "mupdf_version", "unknown")
    finally:
        # 无论上面是否出错，都要释放文件句柄，否则 Windows 上文件会一直被占用
        doc.close()

    # 汇总统计：这些数字直接变成测试里的基线
    stats = {"blocks": 0, "lines": 0, "spans": 0, "chars": 0}
    image_blocks = 0
    pages_without_text = []
    for page in pages:
        stats["blocks"] += len(page["blocks"])
        for block in page["blocks"]:
            stats["lines"] += len(block["lines"])
            for line in block["lines"]:
                for span in line["spans"]:
                    stats["spans"] += 1
                    stats["chars"] += len(span["text"])
        if page["blank"]:
            pages_without_text.append(page["page"])
        image_blocks += page.pop("_image_blocks")

    return {
        "meta": {
            "source": _display_path(path),
            "source_sha256": sha256_of(path),
            "page_count": len(pages),
            "page_size": page_size,
            "extractor": {
                "library": "pymupdf",
                "version": pymupdf.__version__,
                "mupdf": pdf_version,
            },
            "normalizer_version": NORMALIZER_VERSION,
            "extracted_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "stats": stats,
            "warnings": {
                "pages_without_text": pages_without_text,
                "image_blocks_skipped": image_blocks,
            },
        },
        "pages": pages,
    }


def _extract_page(page: pymupdf.Page, page_no: int) -> dict:
    """抽取一页。

    输入：pymupdf.Page 对象、1 起始的页码
    输出：{"page", "width", "height", "rotation", "blank", "blocks", "_image_blocks"}
          （_image_blocks 是内部计数，外层统计完会 pop 掉）
    """
    # sort=True：按阅读顺序输出块。本 CV 是单栏，但换一份双栏简历时
    # 这个参数能省掉大量重排逻辑。
    # rawdict：比 dict 多带每个字符的坐标（chars），用于重建丢失的词间空格。
    raw = page.get_text("rawdict", sort=True)

    blocks = []
    image_blocks = 0
    for index, block in enumerate(raw["blocks"]):
        if block.get("type", _TEXT_BLOCK) == _IMAGE_BLOCK:
            image_blocks += 1  # 纯图片块：这份 CV 里为 0，只计数不保存
            continue
        blocks.append(_extract_block(block, index))

    has_text = any(
        span["text"].strip()
        for block in blocks
        for line in block["lines"]
        for span in line["spans"]
    )

    return {
        "page": page_no,
        "width": round(page.rect.width, 2),
        "height": round(page.rect.height, 2),
        "rotation": page.rotation,
        "blank": not has_text,  # 无文字层（疑似扫描页）时标记出来
        "blocks": blocks,
        "_image_blocks": image_blocks,
    }


def _extract_block(block: dict, index: int) -> dict:
    """抽取一个文本块。

    输入：get_text("dict") 的 block 字典
    输出：{"block", "bbox", "lines"}
    """
    return {
        "block": index,
        "bbox": _bbox(block.get("bbox", (0, 0, 0, 0))),
        "lines": [_extract_line(line, i) for i, line in enumerate(block.get("lines", []))],
    }


def _extract_line(line: dict, index: int) -> dict:
    """抽取一行。

    输入：block 里的 line 字典
    输出：{"line", "bbox", "dir", "wmode", "empty", "spans"}

    dir / wmode 保留下来是给"竖排或旋转文本"留后路：
        dir=[1,0] 表示正常横排；wmode=1 表示竖排。
    """
    raw_spans = line.get("spans", [])
    rebuilt = _rebuild_span_texts(raw_spans)
    spans = [_extract_span(span, i, rebuilt[i]) for i, span in enumerate(raw_spans)]
    return {
        "line": index,
        "bbox": _bbox(line.get("bbox", (0, 0, 0, 0))),
        "dir": [round(v, 2) for v in line.get("dir", (1, 0))],
        "wmode": line.get("wmode", 0),
        "empty": not any(span["text"].strip() for span in spans),
        "spans": spans,
    }


def _extract_span(span: dict, index: int, rebuilt_text: str) -> dict:
    """抽取一个 span（同一行内样式相同的一串字符）。

    输入：
        span        —— rawdict 里的 span（含 chars）
        index       —— 行内序号
        rebuilt_text —— 由 _rebuild_span_texts 重建好的文本（已补上丢失的词间空格）
    输出：{"span", "text", "text_raw"?, "size", "font", "flags", "color", "bbox"}

    关于 text_raw：
        重建/清洗后与 PDF 原始字符不一致时，额外保存原始字符，
        保证"规范化不覆盖原文"（可回溯）。
    """
    # PDF 里该 span 的原始字符（不含补出来的空格）
    raw_text = "".join(ch.get("c", "") for ch in span.get("chars", []))
    if not raw_text:
        raw_text = span.get("text", "")

    clean_text = text_norm.normalize(rebuilt_text)

    item = {
        "span": index,
        "text": clean_text,
        "size": round(float(span.get("size", 0.0)), 2),
        "font": span.get("font", ""),
        "flags": int(span.get("flags", 0)),
        "color": _color_hex(int(span.get("color", 0))),
        "bbox": _bbox(span.get("bbox", (0, 0, 0, 0))),
    }
    if clean_text != raw_text:
        item["text_raw"] = raw_text
    return item


def _rebuild_span_texts(spans: list[dict]) -> list[str]:
    """按字符坐标重建每个 span 的文本，补回丢失的词间空格。

    输入：一行里的 span 列表（rawdict 结构，每个 span 带 chars）
    输出：与 spans 等长的文本列表

    为什么在整个"行"上做、而不是每个 span 各做各的：
        词间空格可能正好落在两个 span 的边界上（样式切换处）。
        只有把 prev_x1（上一个字符的右边界）跨 span 传下去，
        边界处的空格才不会漏。补出来的空格记在"右侧字符"所在的 span 里。

    为什么排除数学字体：
        CMMI10 等数学字体里，斜体字母之间的间隙（如 "P" 和 "I" 相距 1.37pt）
        是数学排版间距，不是词间空格，补空格会得到 "P In"。
    """
    texts: list[str] = []
    prev_x1 = None      # 上一个字符的右边界
    prev_math = False   # 上一个字符是否属于数学字体
    last_char = ""      # 行内已输出的最后一个字符（用于避免连续空格）

    for span in spans:
        math = str(span.get("font", "")).startswith(_MATH_FONT_PREFIXES)
        buf: list[str] = []

        for ch in span.get("chars", []):
            char = ch.get("c", "")
            x0 = ch["bbox"][0]

            if (prev_x1 is not None
                    and x0 - prev_x1 > _SPACE_GAP_PT
                    and not math and not prev_math
                    and last_char and last_char != " "):
                buf.append(" ")
                last_char = " "

            buf.append(char)
            last_char = char
            prev_x1 = ch["bbox"][2]
            prev_math = math

        texts.append("".join(buf))

        # span 没有 chars 时（理论上 rawdict 不会），退回原始 text
        if not span.get("chars") and span.get("text"):
            texts[-1] = span["text"]

    return texts


def _bbox(values) -> list[float]:
    """把 (x0, y0, x1, y1) 转成保留两位小数的 list。

    保留两位小数：坐标精度到 0.01pt 对判断缩进/分栏完全够用，
    但能让 JSON 文件小一大截，diff 时也更稳定。
    """
    return [round(float(v), 2) for v in values]


def _color_hex(value: int) -> str:
    """"0xRRGGBB 整数" → "#RRGGBB" 字符串。

    PyMuPDF 用整数表示颜色（r<<16 | g<<8 | b），
    但整数没法一眼看出是什么颜色，转成 hex 便于人工核对。
    """
    return f"#{value & 0xFFFFFF:06X}"


def _display_path(path: Path) -> str:
    """路径转成"相对项目根的 posix 风格"，写进 JSON 更通用。"""
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()  # 不在项目内，就用绝对路径
