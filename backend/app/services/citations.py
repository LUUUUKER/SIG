"""
概览 / Overview
---------------
从模型回答中解析引用（阶段 3b）：模型在句末写 [n]，n 是材料编号。只保留回答中真正出现、且编号存在的引用，
按第一次出现的顺序返回；不存在的编号（如 [99]）从正文中删除，避免出现点不开的引用。
Parses [n] citation markers from the model's answer. Only numbers that exist in the materials are kept,
in order of first appearance; unknown numbers are removed from the text.

包含 / Contents
- CITATION_PATTERN：匹配 [n]（1–3 位数字）。/ matches [n].
- Citation：编号、文章 ID、标题、原文链接。/ one citation.
- extract_citations(text, materials)：返回（清理后的正文, 引用列表）。/ returns (clean text, citations).
"""

import re
from dataclasses import dataclass

from app.services.chat_context import ChatMaterial

CITATION_PATTERN = re.compile(r"\[(\d{1,3})\]")


@dataclass(frozen=True)
class Citation:
    """一条引用 / One citation."""

    index: int
    article_id: str
    title: str
    url: str | None


def extract_citations(text: str, materials: list[ChatMaterial]) -> tuple[str, list[Citation]]:
    """
    解析引用 / Extract citations.
    输入 / Input: text（模型回答）、materials（本次给模型的材料）。
    输出 / Output: (正文, 引用)——正文删去不存在的编号并去掉首尾空白；引用按首次出现排序、不重复。
    步骤 / Steps
    1. 按编号建立材料索引。/ Index materials by number.
    2. 逐个替换 [n]：编号存在 → 保留并记录（首次出现时）；不存在 → 删除。/ Keep known, drop unknown.
    3. 返回清理后的正文与引用列表。/ Return both.
    """
    materials_by_index = {material.index: material for material in materials}  # 步骤 1 / Step 1
    citations: list[Citation] = []
    cited_indexes: set[int] = set()

    def replace(match: re.Match[str]) -> str:
        index = int(match.group(1))  # 步骤 2 / Step 2
        material = materials_by_index.get(index)
        if material is None:
            return ""
        if index not in cited_indexes:
            cited_indexes.add(index)
            citations.append(Citation(index=index, article_id=material.article_id, title=material.title, url=material.url))
        return match.group(0)

    clean_text = CITATION_PATTERN.sub(replace, text).strip()
    return clean_text, citations  # 步骤 3 / Step 3
