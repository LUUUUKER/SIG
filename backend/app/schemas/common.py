"""
概览 / Overview
---------------
响应模型基类：Python 里用 snake_case，JSON 输出自动转成前端习惯的 camelCase；可以直接从 ORM 对象读取字段。
Base response model: snake_case in Python, camelCase in JSON for the frontend; reads ORM objects directly.

包含 / Contents
- CamelModel：所有接口模型的基类（输入也接受 camelCase）。/ base class for every API model (input too).
- Name、ShortText、LongText、Mark：去掉首尾空白并限制长度的字符串类型。/ trimmed, length-limited strings.
- OrderUpdate：批量重排请求 {ids: [...]}。/ bulk reorder request.
"""

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Mark = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class CamelModel(BaseModel):
    """
    camelCase 模型 / camelCase model.
    - alias_generator=to_camel：输出 JSON 字段名为 camelCase（FastAPI 默认按别名输出）。
    - populate_by_name=True：Python 代码里仍可用 snake_case 构造。
    - from_attributes=True：可用 model_validate(orm_object) 直接读取 ORM 属性。
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class OrderUpdate(CamelModel):
    """批量重排 / Bulk reorder: ids in the desired order (no duplicates)."""

    ids: list[uuid.UUID] = Field(min_length=1)
