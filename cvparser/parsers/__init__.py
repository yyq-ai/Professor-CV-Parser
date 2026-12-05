"""解析器注册表。

按 section_type 找到对应解析器；没注册的类型返回 None（说明该章节暂时只透传）。
这样 items.py / build_cv.py 不需要知道具体有哪些解析器，新增章节只要在这里注册。
"""

from . import education_parser, publication_parser, work_parser

PARSERS = {
    "publications": publication_parser.parse,
    "work": work_parser.parse,
    "education": education_parser.parse,
}


def get_parser(section_type: str):
    """返回该章节类型的解析函数，没有则 None。"""
    return PARSERS.get(section_type)
