"""JSON / 文本的读写小工具。

为什么单独成文件：
    读写在后面每个阶段都要用（01/02/03/cv.json），集中一处便于统一
    "编码、缩进、原子写入"这三件事，避免各写各的。

原子写入（先写 .tmp 再替换）的意义：
    如果写到一半程序崩了（磁盘满、断电、被 Ctrl+C），
    你得到的是"旧的完整文件"，而不是"半个损坏的 JSON"。
"""

import json
import os
from pathlib import Path


def save_json(obj: dict, path: Path | str, *, indent: int = 2) -> Path:
    """把 dict 写成 UTF-8 JSON 文件。

    输入：obj 任意可序列化对象；path 输出路径（父目录不存在会自动创建）
    输出：实际写入的 Path
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        # ensure_ascii=False：中文/特殊符号按原样存，不转成 \uXXXX，
        # 否则 JSON 文件人眼没法审核。
        json.dump(obj, fh, ensure_ascii=False, indent=indent)
        fh.write("\n")

    os.replace(tmp, path)  # 同盘内的 rename 是原子的
    return path


def load_json(path: Path | str) -> dict:
    """读回 JSON 文件。输入路径，输出 dict。"""
    with open(Path(path), "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_text(text: str, path: Path | str) -> Path:
    """把多行文本写成 UTF-8 文件（用于人工核对版）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path
