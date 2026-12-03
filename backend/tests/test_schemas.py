"""
概览 / Overview
---------------
接口模型测试 SC1：输出 camelCase，可直接从普通对象（如 ORM 对象）读取属性，代码里仍可用 snake_case 构造。
Schema test SC1: camelCase output, reads attributes from plain/ORM objects, still built with snake_case.
"""

from types import SimpleNamespace

from app.schemas.domain import DomainRef
from app.schemas.feed import FeedOut


def test_camel_case_output_and_attribute_reading() -> None:
    """SC1"""
    domain = DomainRef.model_validate(SimpleNamespace(slug="ai", name="AI", mark="✳"))
    feed = FeedOut(last_run_at=None, articles=[], headlines=[])

    assert domain.model_dump(by_alias=True) == {"slug": "ai", "name": "AI", "mark": "✳"}
    assert feed.model_dump(by_alias=True) == {"lastRunAt": None, "articles": [], "headlines": []}
