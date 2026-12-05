"""CV 解析器 —— 把导师的 PDF 简历解析成结构化 JSON。

阶段划分（见 docs/PROJECT_PLAN.md）：
    Phase 1  pdf_reader   PDF  → 页/块/行/span（本阶段）
    Phase 2  sections     章节识别
    Phase 3  parsers      条目级字段抽取
    Phase 4  schema       网页可用的 cv.json
"""

__version__ = "0.1.0"
