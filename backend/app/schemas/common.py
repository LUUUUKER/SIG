"""
概览 / Overview
---------------
响应模型基类：Python 里用 snake_case，JSON 输出自动转成前端习惯的 camelCase；可以直接从 ORM 对象读取字段。
Base response model: snake_case in Python, camelCase in JSON for the frontend; reads ORM objects directly.

包含 / Contents
- CamelModel：所有接口模型的基类。/ base class for every API model.
"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """
    camelCase 模型 / camelCase model.
    - alias_generator=to_camel：输出 JSON 字段名为 camelCase（FastAPI 默认按别名输出）。
    - populate_by_name=True：Python 代码里仍可用 snake_case 构造。
    - from_attributes=True：可用 model_validate(orm_object) 直接读取 ORM 属性。
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)
