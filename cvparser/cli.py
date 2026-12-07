"""命令行入口。

用法：
    python -m cvparser.cli extract            # Phase 1：PDF → 01_raw.json
    python -m cvparser.cli extract --txt      # 顺便导出人工核对版 txt
    python -m cvparser.cli sections           # Phase 2：01_raw.json → 02_sections.json
    python -m cvparser.cli sections --txt     # 顺便导出章节可读版

    python -m cvparser.cli extract input/cv_20261031.pdf -o output/01_raw.json
    python -m cvparser.cli extract --no-overwrite

设计说明：
    参数全部给默认值，所以不填任何参数也能跑（默认读配置里的那份 PDF）。
    这样你第一次运行不用记路径，减少"还没理解就先被参数劝退"的情况。
"""

import argparse
import json
import sys
from pathlib import Path

# --profile 必须在导入 config 之前生效：config 在导入时就确定了 PDF 路径与输出目录。
# 所以这里先扫一遍 argv，把它写进环境变量，再让下面的 import 去读。
import os as _os


def _preset_profile_from_argv() -> None:
    for _i, _arg in enumerate(sys.argv):
        if _arg == "--profile" and _i + 1 < len(sys.argv):
            _os.environ["CV_PROFILE"] = sys.argv[_i + 1]
        elif _arg.startswith("--profile="):
            _os.environ["CV_PROFILE"] = _arg.split("=", 1)[1]


_preset_profile_from_argv()

from . import items as items_builder
from . import (
    additions as additions_mod,
    bulk as bulk_mod,
    build_cv,
    ids as cv_ids,
    jsonio,
    layout,
    overrides,
    parse_report,
    pdf_reader,
    review_needed,
    sections,
    validate_cv,
    verify,
)
from .config import (
    PROJECT_ROOT,
    SELF_NAME,
    CV_JSON,
    CV_REPORT,
    ITEMS_TXT,
    PARSE_REPORT,
    REVIEW_NEEDED,
    SECTIONS_TXT,
    RAW_TXT,
    HYPHEN_DECISIONS_CSV,
    HYPHEN_REVIEW_CSV,
    ID_REGISTRY,
    INPUT_PDF,
    ITEMS_JSON,
    ITEMS_TXT,
    ADDITIONS_JSON,
    EDITS_JSON,
    OVERRIDES_JSON,
    RAW_JSON,
    RAW_TXT,
    SECTIONS_JSON,
    SECTIONS_TXT,
    VERIFY_CSV,
)


def build_parser() -> argparse.ArgumentParser:
    """构造参数解析器。

    输出：argparse.ArgumentParser
    为什么单独成函数：测试里可以直接 import 它来检查参数定义，
    不必真的执行命令。
    """
    # 公共参数：--profile 决定读哪份 profile（真正的解析在模块导入时已完成，
    # 这里只是为了 argparse 认可这个参数，取到的值仅用于显示）
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--profile",
        default=None,
        help="使用 profiles/<id>.json（也可用环境变量 CV_PROFILE，默认 long-cheng）",
    )

    parser = argparse.ArgumentParser(
        prog="cvparser",
        description="学术 CV 解析器 —— 阶段 1 文本提取 / 阶段 2 章节识别",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    extract = sub.add_parser("extract", help="读取 PDF，输出 01_raw.json", parents=[common])
    extract.add_argument(
        "pdf",
        nargs="?",
        default=str(INPUT_PDF),
        help=f"输入 PDF 路径（默认 {INPUT_PDF.name}）",
    )
    extract.add_argument(
        "-o", "--out",
        default=str(RAW_JSON),
        help="输出 JSON 路径（默认 output/01_raw.json）",
    )
    extract.add_argument(
        "--txt",
        nargs="?",          # 可选带值：--txt 或 --txt 路径
        const=str(RAW_TXT), # 只写 --txt 时用默认路径
        default=None,
        help="额外导出人工核对用的平铺文本（默认 output/01_raw.txt）",
    )
    extract.add_argument(
        "--no-overwrite",
        action="store_true",
        help="输出文件已存在时报错退出，不覆盖",
    )

    # ---- Phase 2：章节识别 ----
    sec = sub.add_parser("sections", help="读 01_raw.json，输出 02_sections.json", parents=[common])
    sec.add_argument(
        "--raw",
        default=str(RAW_JSON),
        help="输入（Phase 1 产物）路径，默认 output/01_raw.json",
    )
    sec.add_argument(
        "-o", "--out",
        default=str(SECTIONS_JSON),
        help="输出 JSON 路径（默认 output/02_sections.json）",
    )
    sec.add_argument(
        "--txt",
        nargs="?",
        const=str(SECTIONS_TXT),
        default=None,
        help="额外导出人工核对用的章节文本（默认 output/02_sections.txt）",
    )
    sec.add_argument(
        "--no-overwrite",
        action="store_true",
        help="输出文件已存在时报错退出，不覆盖",
    )

    # ---- Phase 3：条目切分与解析 ----
    itm = sub.add_parser("items", help="读 02_sections.json，输出 03_items.json", parents=[common])
    itm.add_argument("--sections", default=str(SECTIONS_JSON),
                     help="输入（Phase 2 产物）路径，默认 output/02_sections.json")
    itm.add_argument("--raw", default=str(RAW_JSON),
                     help="Phase 1 产物路径（用于词表与加粗判断），默认 output/01_raw.json")
    itm.add_argument("-o", "--out", default=str(ITEMS_JSON),
                     help="输出 JSON 路径（默认 output/03_items.json）")
    itm.add_argument("--csv", default=str(HYPHEN_REVIEW_CSV),
                     help="连字符复核清单路径（默认 output/03_hyphen_review.csv）")
    itm.add_argument("--txt", nargs="?", const=str(ITEMS_TXT), default=None,
                     help="额外导出人工核对用的条目文本（默认 output/03_items.txt）")
    itm.add_argument("--no-overwrite", action="store_true",
                     help="输出文件已存在时报错退出，不覆盖")

    # ---- Phase 3 验算 ----
    ver = sub.add_parser("verify", help="独立重算条目数并与 03_items.json 对账", parents=[common])
    ver.add_argument("--sections", default=str(SECTIONS_JSON),
                     help="02_sections.json 路径")
    ver.add_argument("--items", default=str(ITEMS_JSON),
                     help="03_items.json 路径")
    ver.add_argument("--csv", default=str(VERIFY_CSV),
                     help="逐条核验表输出路径（默认 output/03_verification.csv）")

    # ---- Phase 4：生成面向网页的 cv.json ----
    cv = sub.add_parser("cv", help="读 02/03，生成 cv.json（profile + collections）", parents=[common])
    cv.add_argument("--sections", default=str(SECTIONS_JSON), help="02_sections.json 路径")
    cv.add_argument("--items", default=str(ITEMS_JSON), help="03_items.json 路径")
    cv.add_argument("-o", "--out", default=str(CV_JSON), help="输出 cv.json 路径")
    cv.add_argument("--report", default=str(CV_REPORT), help="校验报告输出路径")
    cv.add_argument("--registry", default=str(ID_REGISTRY), help="ID 注册表路径")
    cv.add_argument("--overrides", default=str(OVERRIDES_JSON), help="人工覆盖表路径")

    # ---- 一键构建（Phase 4 收尾）----
    build = sub.add_parser("build", help="一条命令跑完 extract → sections → items → cv", parents=[common])
    build.add_argument("pdf", nargs="?", default=str(INPUT_PDF), help="输入 PDF 路径")

    # ---- 批量导入 ----
    ppt = sub.add_parser("parse-pdf-table",
                         help="把一份清单型 PDF 转成可编辑的 CSV 草稿", parents=[common])
    ppt.add_argument("pdf", help="要解析的 PDF（例如新论文清单）")
    ppt.add_argument("-o", "--out", default=str(PROJECT_ROOT / "output" / "new-entries.csv"),
                     help="输出的 CSV 路径")

    imp = sub.add_parser("import-csv",
                         help="把 CSV 合并进 cms/additions.json（默认标记为 draft）",
                         parents=[common])
    imp.add_argument("csv", help="CSV 路径")
    imp.add_argument("--approve", action="store_true",
                     help="跳过审核，直接标记为已审核（不建议）")
    imp.add_argument("--additions", default=str(ADDITIONS_JSON), help="additions.json 路径")
    imp.add_argument("--cv", default=str(CV_JSON), help="用于去重的 cv.json 路径")

    appr = sub.add_parser("approve-additions",
                          help="把 additions 里的 draft 全部标记为已审核", parents=[common])
    appr.add_argument("--additions", default=str(ADDITIONS_JSON), help="additions.json 路径")

    return parser


def main(argv: list[str] | None = None) -> int:
    """程序主入口。

    输入：argv（None 表示读 sys.argv[1:]）
    输出：退出码，0 = 成功，1 = 出错，2 = 参数用错
    为什么返回 int：方便测试断言，也符合命令行程序惯例。
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "extract":
        return _cmd_extract(args)
    if args.command == "sections":
        return _cmd_sections(args)
    if args.command == "items":
        return _cmd_items(args)
    if args.command == "verify":
        return _cmd_verify(args)
    if args.command == "cv":
        return _cmd_cv(args)
    if args.command == "build":
        return _cmd_build(args)
    if args.command == "parse-pdf-table":
        return _cmd_parse_pdf_table(args)
    if args.command == "import-csv":
        return _cmd_import_csv(args)
    if args.command == "approve-additions":
        return _cmd_approve_additions(args)

    parser.print_help()
    return 2


def _cmd_extract(args: argparse.Namespace) -> int:
    """执行 extract 子命令：读 PDF → 写 JSON（→ 可选写 txt）。"""
    pdf_path = Path(args.pdf)
    out_path = Path(args.out)

    if args.no_overwrite and out_path.exists():
        print(f"[错误] 输出已存在，按 --no-overwrite 要求停止：{out_path}", file=sys.stderr)
        return 1

    print(f"[1/2] 读取 PDF：{pdf_path}")

    # 只捕获"我们自己定义的"异常：真正的 bug（比如字段名写错）仍要抛出完整栈，
    # 否则会被误当作"文件问题"，掩盖代码缺陷。
    try:
        data = pdf_reader.extract_document(pdf_path)
    except pdf_reader.PdfOpenError as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return 1

    meta = data["meta"]
    stats = meta["stats"]
    print(
        f"      {meta['page_count']} 页 / {stats['blocks']} 块 / {stats['lines']} 行"
        f" / {stats['spans']} 个 span / {stats['chars']} 字符"
        f" / {meta['elapsed_seconds']}s"
    )
    print(f"      sha256 {meta['source_sha256'][:12]}…  pymupdf {meta['extractor']['version']}")

    print(f"[2/2] 写出 JSON：{out_path}")
    try:
        saved = jsonio.save_json(data, out_path)
    except OSError as exc:
        print(f"[错误] 写入失败：{exc}", file=sys.stderr)
        return 1
    print(f"      完成：{saved}（{saved.stat().st_size / 1024:.1f} KB）")

    if args.txt:
        txt_path = jsonio.save_text(_flat_text(data), args.txt)
        print(f"      人工核对版：{txt_path}")

    _print_warnings(meta["warnings"])
    return 0


def _print_warnings(warnings: dict) -> None:
    """把提取过程中的异常情况打印出来。

    这里不报警就退出，而是"提示但继续"：
    漏字、空页属于数据质量问题，不是程序错误，需要人来看。
    """
    blank_pages = warnings.get("pages_without_text") or []
    if blank_pages:
        print(f"[警告] 这些页没有文字层（可能是扫描页）：{blank_pages}")
    if warnings.get("image_blocks_skipped"):
        print(f"[提示] 跳过 {warnings['image_blocks_skipped']} 个图片块（本阶段不处理图片）")


def _cmd_sections(args: argparse.Namespace) -> int:
    """执行 sections 子命令：读 01_raw.json → 识别章节 → 写 02_sections.json。"""
    raw_path = Path(args.raw)
    out_path = Path(args.out)

    # 先检查输入：没跑过 Phase 1 时给出明确指引，而不是抛 FileNotFoundError
    if not raw_path.exists():
        print(f"[错误] 找不到 {raw_path}，请先运行：python -m cvparser.cli extract",
              file=sys.stderr)
        return 1
    if args.no_overwrite and out_path.exists():
        print(f"[错误] 输出已存在，按 --no-overwrite 要求停止：{out_path}", file=sys.stderr)
        return 1

    print(f"[1/2] 读取 {raw_path}")
    try:
        raw = jsonio.load_json(raw_path)
    except (OSError, ValueError) as exc:
        print(f"[错误] 读取失败：{exc}", file=sys.stderr)
        return 1

    result = sections.build_sections(raw)
    meta = result["meta"]
    print(f"      共 {meta['source_pages']} 页，{meta['stats']['lines_total']} 行")

    print("[2/2] 识别结果：")
    for line in sections.summarize(result):
        print(f"      {line}")

    try:
        saved = jsonio.save_json(result, out_path)
    except OSError as exc:
        print(f"[错误] 写入失败：{exc}", file=sys.stderr)
        return 1
    print(f"      写出：{saved}（{saved.stat().st_size / 1024:.1f} KB）")

    if args.txt:
        txt_path = jsonio.save_text(_sections_text(result), args.txt)
        print(f"      人工核对版：{txt_path}")

    _print_section_warnings(meta["diagnostics"])
    return 0


def _cmd_items(args: argparse.Namespace) -> int:
    """执行 items 子命令：读 02 → 切条 + 解析 → 写 03_items.json。"""
    sections_path = Path(args.sections)
    raw_path = Path(args.raw)
    out_path = Path(args.out)

    if not sections_path.exists():
        print(f"[错误] 找不到 {sections_path}，请先运行：python -m cvparser.cli sections",
              file=sys.stderr)
        return 1
    if args.no_overwrite and out_path.exists():
        print(f"[错误] 输出已存在，按 --no-overwrite 要求停止：{out_path}", file=sys.stderr)
        return 1

    print(f"[1/3] 读取 {sections_path}")
    sections_doc = jsonio.load_json(sections_path)

    raw = None
    if raw_path.exists():
        raw = jsonio.load_json(raw_path)
        print(f"      附带 {raw_path}（用于词表与加粗判断）")
    else:
        print("[提示] 没有 01_raw.json，词表和加粗判断会退化")

    print("[2/3] 切条 + 解析")
    result = items_builder.build_items(sections_doc, raw)
    stats = result["meta"]["stats"]
    print(f"      条目总数：{stats['items']}")
    for subsection_id, count in stats["by_subsection"].items():
        print(f"        {subsection_id}: {count}")
    print("      解析状态：" + "、".join(f"{k} {v}" for k, v in stats["parse_status"].items() if v))
    review = stats["review"]
    if review["required"]:
        detail = "、".join(f"{k} {v}" for k, v in review["by_reason"].items())
        print(f"      待人工确认：{review['required']} 条（{detail}）")
    if stats["sections_skipped"]:
        skipped = [s["title"] for s in result["meta"]["skipped_sections"]]
        print(f"      本阶段未解析的章节 {stats['sections_skipped']} 个：{skipped}")

    print(f"[3/3] 写出 {out_path}")
    try:
        saved = jsonio.save_json(result, out_path)
        csv_text = items_builder.to_csv(result["hyphen_review"])
        csv_path = jsonio.save_text(csv_text, args.csv)
    except OSError as exc:
        print(f"[错误] 写入失败：{exc}", file=sys.stderr)
        return 1
    print(f"      {saved}（{saved.stat().st_size / 1024:.1f} KB）")
    print(f"      连字符复核清单：{csv_path}（{len(result['hyphen_review'])} 条待复核）")

    # 已确认判定的执行记录（谁被合并、谁被保留），便于回溯
    if result["hyphen_decisions"]:
        decisions_path = jsonio.save_text(
            items_builder.to_csv(result["hyphen_decisions"]), HYPHEN_DECISIONS_CSV)
        print(f"      已确认判定：{decisions_path}（{len(result['hyphen_decisions'])} 条）")

    if args.txt:
        txt_path = jsonio.save_text(_items_text(result), args.txt)
        print(f"      人工核对版：{txt_path}")

    warnings = [w for s in result["sections"] for w in s["warnings"]]
    if warnings:
        print(f"[提示] 切条警告 {len(warnings)} 条（编号跳号等），详见 JSON 的 sections[].warnings")
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    """一条命令跑完整条流水线。

    每一步都先落盘再进入下一步：中途失败时，已经完成的阶段产物仍然可用，
    报错会指明"卡在哪一步"。
    """
    pdf_path = Path(args.pdf)
    stages = [
        ("1/5 提取 PDF", _stage_extract),
        ("2/5 识别章节", _stage_sections),
        ("3/5 切条与解析", _stage_items),
        ("4/5 生成 cv.json", _stage_cv),
        ("5/5 校验与报告", _stage_validate),
    ]

    state: dict = {"pdf": pdf_path}
    for label, func in stages:
        print(f"[{label}]")
        try:
            func(state)
        except pdf_reader.PdfOpenError as exc:
            print(f"[失败] {label}：{exc}", file=sys.stderr)
            return 1
        except Exception as exc:                      # 其它异常保留栈，便于定位
            print(f"[失败] {label}：{type(exc).__name__}: {exc}", file=sys.stderr)
            raise

    report = state["report"]
    stats = state["cv"]["stats"]
    print()
    print(f"完成：{stats['collections']} 个栏目 {stats['items']} 条 + "
          f"{stats['raw_sections']} 个未解析栏目 {stats['raw_blocks']} 块")
    print(f"  cv.json        {state['cv_path']}（{state['cv_path'].stat().st_size / 1024:.1f} KB）")
    print(f"  校验报告       {state['report_path']}")
    print(f"  解析报告       {state['parse_report_path']}")
    print(f"  待人工确认     {state['review_path']}（{state['review_count']} 条）")

    if report["errors"]:
        for item in report["errors"][:10]:
            print(f"[错误] {item['code']}: {item['detail']}", file=sys.stderr)
        return 1
    for item in report["warnings"]:
        print(f"[提示] {item['code']}: {item['detail']}")
    return 0


def _stage_extract(state: dict) -> None:
    data = pdf_reader.extract_document(state["pdf"])
    state["raw"] = data
    jsonio.save_json(data, RAW_JSON)
    jsonio.save_text(_flat_text(data), RAW_TXT)
    meta = data["meta"]
    print(f"      {meta['page_count']} 页 / {meta['stats']['spans']} span / "
          f"{meta['stats']['chars']} 字符 → {RAW_JSON.name}")


def _stage_sections(state: dict) -> None:
    doc = sections.build_sections(state["raw"])
    state["sections"] = doc
    jsonio.save_json(doc, SECTIONS_JSON)
    jsonio.save_text(_sections_text(doc), SECTIONS_TXT)
    print(f"      {doc['meta']['stats']['sections']} 个章节 → {SECTIONS_JSON.name}")


def _stage_items(state: dict) -> None:
    doc = items_builder.build_items(state["sections"], state["raw"])
    state["items"] = doc
    jsonio.save_json(doc, ITEMS_JSON)
    # 审计 CSV 也一并重写，保证"一条命令"产出完整、不残留旧文件
    jsonio.save_text(_items_text(doc), ITEMS_TXT)
    jsonio.save_text(items_builder.to_csv(doc["hyphen_review"]), HYPHEN_REVIEW_CSV)
    if doc["hyphen_decisions"]:
        jsonio.save_text(items_builder.to_csv(doc["hyphen_decisions"]), HYPHEN_DECISIONS_CSV)
    print(f"      {doc['meta']['stats']['items']} 条 → {ITEMS_JSON.name}")


def _load_override_table(overrides_path) -> dict:
    """覆盖表 = cms/overrides.json + cms/edits.json（Pages CMS 产物）。

    两份都保留是有意的：
        overrides.json —— 手工/脚本维护，键是 id 或 uid
        edits.json     —— 后台表单维护，列表结构
    合并时 edits 优先，但同一 uid 的字段会合并而不是整条替换。
    """
    table = overrides.load(overrides.ensure_file(overrides_path))

    if EDITS_JSON.exists():
        try:
            edits_doc = json.loads(EDITS_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"[警告] cms/edits.json 读不了，已跳过：{exc}")
        else:
            table = overrides.merge(table, overrides.from_edits(edits_doc))

    return table

def _stage_cv(state: dict) -> None:
    registry = cv_ids.IdRegistry.load(ID_REGISTRY)
    table = _load_override_table(OVERRIDES_JSON)
    cv, build_report = build_cv.build(state["sections"], state["items"], registry, table)
    state["cv"], state["build_report"], state["registry"] = cv, build_report, registry
    state["cv_path"] = jsonio.save_json(cv, CV_JSON)
    registry.save(ID_REGISTRY)


def _stage_validate(state: dict) -> None:
    report = validate_cv.validate(state["cv"], state["build_report"])
    report["generated_at"] = state["cv"]["generated_at"]
    report["source_sha256"] = state["cv"]["source"]["pdf"]["sha256"]
    state["report"] = report
    state["report_path"] = jsonio.save_json(report, CV_REPORT)

    parse = parse_report.build(state["cv"])
    state["parse_report_path"] = jsonio.save_json(parse, PARSE_REPORT)

    review = review_needed.build(state["cv"])
    state["review_path"] = jsonio.save_json(review, REVIEW_NEEDED)
    state["review_count"] = review["counts"]["total"]


def _cmd_verify(args: argparse.Namespace) -> int:
    """执行 verify：独立重算条目数，和解析结果逐项对账。"""
    sections_path, items_path = Path(args.sections), Path(args.items)
    for path in (sections_path, items_path):
        if not path.exists():
            print(f"[错误] 找不到 {path}，请先跑 sections / items", file=sys.stderr)
            return 1

    sections_doc = jsonio.load_json(sections_path)
    items_doc = jsonio.load_json(items_path)
    summary, rows = verify.verify(sections_doc, items_doc)

    print(f"{'子类':<8}{'PDF真编号':>10}{'解析':>6}{'差异':>6}")
    for row in summary["by_subsection"]:
        print(f"{row['subsection_id']:<8}{row['truth']:>10}{row['parsed']:>6}{row['diff']:>6}")
    print(f"{'合计':<8}{summary['truth_total']:>10}{summary['parsed_total']:>6}"
          f"{summary['parsed_total'] - summary['truth_total']:>6}")

    if summary["anomalies"]:
        print("\n异常编号行（按连续性判定为非编号）：")
        for item in summary["anomalies"]:
            print(f"  编号 {item['number']} @ page {item['page']} / block {item['block']} / line {item['line']}")

    checks = [
        ("遗漏", summary["missing"]),
        ("重复", summary["duplicates"]),
        ("错误合并", summary["merged"]),
        ("错误拆分", summary["split"]),
    ]
    print()
    for name, problems in checks:
        print(f"{name}: {len(problems)}" + (f"  {problems[:3]}" if problems else ""))

    print(f"\n待人工确认: {summary['review_required']} 条")

    csv_path = jsonio.save_text(verify.to_csv(rows), args.csv)
    print(f"逐条核验表：{csv_path}（{len(rows)} 行）")

    ok = not any(problems for _, problems in checks)
    return 0 if ok else 1


def _cmd_cv(args: argparse.Namespace) -> int:
    """执行 cv 子命令：02 + 03 → cv.json（含校验报告）。"""
    sections_path, items_path = Path(args.sections), Path(args.items)
    for path in (sections_path, items_path):
        if not path.exists():
            print(f"[错误] 找不到 {path}，请先跑 sections / items", file=sys.stderr)
            return 1

    print(f"[1/4] 读取 {sections_path.name}、{items_path.name}")
    sections_doc = jsonio.load_json(sections_path)
    items_doc = jsonio.load_json(items_path)

    print("[2/4] 构建 profile 与 collections")
    registry = cv_ids.IdRegistry.load(args.registry)
    overrides_path = overrides.ensure_file(args.overrides)
    table = _load_override_table(overrides_path)
    cv, build_report = build_cv.build(sections_doc, items_doc, registry, table)

    print("[3/4] 校验")
    report = validate_cv.validate(cv, build_report)
    report["generated_at"] = cv["generated_at"]
    report["source_sha256"] = cv["source"]["pdf"]["sha256"]

    print(f"[4/4] 写出")
    saved = jsonio.save_json(cv, args.out)
    report_path = jsonio.save_json(report, args.report)
    parse = parse_report.build(cv)
    parse_path = jsonio.save_json(parse, PARSE_REPORT)
    review = review_needed.build(cv)
    review_path = jsonio.save_json(review, REVIEW_NEEDED)
    registry.save(args.registry)

    stats = cv["stats"]
    print(f"      已解析栏目 {stats['collections']} 个，条目 {stats['items']} 条")
    for key, count in stats["by_collection"].items():
        print(f"        {key}: {count}")
    print(f"      未解析栏目 {stats['raw_sections']} 个，文本块 {stats['raw_blocks']} 个（raw_sections）")
    print(f"      审核状态：" + "、".join(f"{k} {v}" for k, v in stats["review"].items() if v))
    print(f"      cv.json：{saved}（{saved.stat().st_size / 1024:.1f} KB）")
    print(f"      校验报告：{report_path}")
    print(f"      解析报告：{parse_path}")
    print(f"      待人工确认：{review_path}（{review['counts']['total']} 条）")
    print(f"      ID 注册表：{args.registry}（{len(registry)} 条）")

    if report["errors"]:
        for item in report["errors"][:10]:
            print(f"[错误] {item['code']}: {item['detail']}", file=sys.stderr)
        print(f"[失败] 校验未通过（{len(report['errors'])} 个错误）", file=sys.stderr)
        return 1

    if report["warnings"]:
        for item in report["warnings"]:
            print(f"[提示] {item['code']}: {item['detail']}")
    else:
        print("      校验通过，无警告")
    return 0


def _items_text(result: dict) -> str:
    """把 03_items.json 导出成可读文本，逐条附带来源位置与字段。

    03 里现在有三种条目（publications / work / education），字段不同，
    所以按类型分别渲染；找不到已知类型时退回"键: 值"的通用格式。
    """
    out = []
    for section in result["sections"]:
        out.append("")
        out.append("=" * 78)
        out.append(f"{section['section_id']}  {section['title']}  "
                   f"（{len(section['items'])} 条）")
        for item in section["items"]:
            fields = item["fields"]
            start, end = item["refs"]["start"], item["refs"]["end"]
            head = f"  [{item['item_id']}]"
            if item.get("number") is not None:
                head += f" #{item['number']}"
            out.append("")
            out.append(head + f" [{item['parse_status']}]")
            out.append(f"    refs: page {start['page']} / block {start['block']} / "
                       f"line {start['line']}  →  page {end['page']} / block {end['block']} / line {end['line']}")
            out.extend(_detail_lines(fields))
            if item.get("warnings"):
                out.append(f"    warnings: {', '.join(item['warnings'])}")
            out.append(f"    raw:  {item['text_raw'].replace(chr(10), ' ⏎ ')}")
            normalized = item.get("text_normalized") or ""
            if normalized and normalized != item["text_raw"].replace("\n", " "):
                out.append(f"    norm: {normalized}")
    return "\n".join(out) + "\n"


def _detail_lines(fields: dict) -> list[str]:
    """按条目类型渲染字段明细。"""
    if "authors" in fields:                       # publications
        authors = ", ".join(
            ("**" + a["name"] + "**") if a.get("is_self") else a["name"]
            for a in fields["authors"]
        )
        return [
            f"    authors: {authors}",
            f"    title:   {fields.get('title')}",
            f"    venue:   {fields.get('venue')}  ({fields.get('venue_type')})",
            f"    vol/no/pp: {fields.get('volume')} / {fields.get('issue')} / {fields.get('pages')}"
            f"   year: {fields.get('year')}   doi: {fields.get('doi')}   note: {fields.get('note')}",
        ]

    if "position" in fields:                      # work
        return [
            f"    position:     {fields.get('position')}",
            f"    organization: {fields.get('organization')}",
            f"    department:   {fields.get('department')}",
            f"    location:     {fields.get('location')}",
            f"    dates:        {fields.get('dates_raw')}  "
            f"(status={fields.get('dates_status')}, current={fields.get('current')})",
            f"    confidence:   {fields.get('confidence')}",
        ]

    if "degree" in fields:                        # education
        return [
            f"    degree:     {fields.get('degree')} ({fields.get('degree_level')})",
            f"    major:      {fields.get('major')}",
            f"    institution:{fields.get('institution')}",
            f"    department: {fields.get('department')}",
            f"    location:   {fields.get('location')}",
            f"    dates:      {fields.get('dates_raw')}  "
            f"(status={fields.get('dates_status')})",
            f"    advisors:   {', '.join(fields.get('advisors') or [])}",
            f"    honors:     {', '.join(fields.get('honors') or [])}",
        ]

    return [f"    {key}: {value}" for key, value in fields.items()
            if not isinstance(value, (dict, list))]


def _print_section_warnings(diagnostics: dict) -> None:
    """把章节识别的诊断信息打印出来（不中断流程）。"""
    if diagnostics.get("whitelist_missing"):
        print(f"[警告] 白名单里这些章节没找到：{diagnostics['whitelist_missing']}")
    if diagnostics.get("unknown_headings"):
        print(f"[警告] 有未识别的大字号标题：{diagnostics['unknown_headings']}")
    if diagnostics.get("style_warnings"):
        print(f"[提示] 标题颜色与预期不同：{diagnostics['style_warnings']}")
    if diagnostics.get("empty_sections"):
        print(f"[提示] 这些章节没有内容：{diagnostics['empty_sections']}")
    if diagnostics.get("duplicate_headings"):
        print(f"[警告] 章节标题重复出现：{diagnostics['duplicate_headings']}")


def _sections_text(result: dict) -> str:
    """把 02_sections.json 导出成可读文本，便于和 PDF 逐段对照。

    格式约定（JSON 才是正式数据源，这里只为人工审核）：
        ══ 章节标题 ══ pages / lines / fragments / status
          heading: page X / block Y / line Z
          subsection: ...
          ── page X / block Y / lines a-b ──
          原文...
    每段正文前都显式标出 Page 与 Block，方便直接在 PDF 阅读器里定位。
    """
    out = []
    for section in result["sections"]:
        pages = (f"page {section['start_page']}" if section["start_page"] == section["end_page"]
                 else f"pages {section['start_page']}-{section['end_page']}")
        out.append("")
        out.append("=" * 78)
        out.append(f"{section['section_id']}  {section['title']}")
        out.append(f"  {pages} / {section['line_count']} lines / "
                   f"{section['fragment_count']} fragments / status: {section['recognition_status']}")
        head = section["heading"]
        out.append(f"  heading: page {head['page']} / block {head['block']} / line {head['line']}")

        for sub in section["subsections"]:
            ranges = "、".join(
                f"fragments {r['fragment_start']}-{r['fragment_end']}" for r in sub["fragment_ranges"]
            ) or "无"
            out.append(f"  subsection: {sub['subsection_id']} {sub['title']} "
                       f"(page {sub['start']['page']} / block {sub['start']['block']} / "
                       f"line {sub['start']['line']}; {ranges})")

        for frag in section["content"]:
            out.append("")
            out.append(f"  -- page {frag['page']} / block {frag['block']} / "
                       f"lines {frag['line_start']}-{frag['line_end']} --")
            for line in frag["text"].splitlines():
                out.append(f"  {line}")

    if result["unassigned"]:
        out.append("")
        out.append("=" * 78)
        out.append("未归属内容（UNASSIGNED）")
        for item in result["unassigned"]:
            out.append(f"  -- page {item['page']} / block {item['block']} / "
                       f"line {item['line_start']} ({item['reason']}) --")
            out.append(f"  {item['text']}")
    return "\n".join(out) + "\n"


def _flat_text(data: dict) -> str:
    """把 01_raw.json 拍平成"每行一条"的文本，用于人眼核对。

    输出格式：y 坐标、字号、B(加粗) 标记、该行文字。
    有了 y 和字号，对照 PDF 页面截图就能一眼看出有没有错行、错位。

    注意：span 之间按"位置间隙"决定要不要补空格。
    同一行被拆成多个 span 通常是因为样式变了（如 `⋆` 是独立字形），
    这时排版上本来就有空隙，不补空格会输出 "⋆Distinguished" 这种
    只有机器看得懂的串；但固定补空格又会造出 "Pub lic" 假空格，
    所以只在两个 span 的横坐标确实隔开时才补。
    """
    out = []
    for page in data["pages"]:
        out.append(f"===== PAGE {page['page']} ({page['width']} x {page['height']}) =====")
        for block in page["blocks"]:
            for line in block["lines"]:
                if line["empty"]:
                    continue
                text = layout.line_text(line)
                size = max((span["size"] for span in line["spans"]), default=0.0)
                bold = any(span["flags"] & 16 for span in line["spans"])
                out.append(
                    f"y={line['bbox'][1]:7.2f} sz={size:5.2f} {'B' if bold else ' '} | {text}"
                )
    return "\n".join(out) + "\n"


# ---------------- 批量导入 ----------------

def _cmd_parse_pdf_table(args: argparse.Namespace) -> int:
    """PDF → CSV 草稿。解析器先出表，人只需要审核和补全。"""
    rows = bulk_mod.pdf_to_rows(args.pdf, self_name=SELF_NAME)
    path = bulk_mod.write_csv(rows, args.out)
    missing = sum(1 for r in rows if r["_warnings"])
    print(f"[ok] {len(rows)} 条 → {path}")
    if missing:
        print(f"  其中 {missing} 条缺关键字段（标题/期刊/年份），请在 CSV 里补全或删掉")
    print("  下一步：在 Excel 里核对这张表，然后 import-csv")
    return 0


def _cmd_import_csv(args: argparse.Namespace) -> int:
    """CSV → additions.json。默认标记为 draft，构建时不会上线。"""
    rows = bulk_mod.read_csv(args.csv)
    doc = additions_mod.load(args.additions)
    skip = bulk_mod.existing_keys(args.cv)

    new_doc, report = bulk_mod.merge_rows(
        rows, doc, skip_keys=skip, approve=args.approve
    )

    path = Path(args.additions)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(new_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[ok] 新增 {report['added']} 条｜已存在跳过 {report['duplicate']} 条｜有问题 {len(report['invalid'])} 条")
    for bad in report["invalid"][:10]:
        print(f"   第 {bad['row']} 行：{bad['reason']}")
    if not args.approve and report["added"]:
        print("  这些条目是 draft，审核后运行 approve-additions 才会出现在网站上")
    return 0


def _cmd_approve_additions(args: argparse.Namespace) -> int:
    """人工审核通过：把 draft 改成 approved。"""
    doc = additions_mod.load(args.additions)
    count = 0
    for row in doc.get("publications") or []:
        if row.get("status") == "draft":
            row["status"] = "approved"
            count += 1

    path = Path(args.additions)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[ok] {count} 条已标记为已审核")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
