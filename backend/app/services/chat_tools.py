"""
概览 / Overview
---------------
sig 对话可用的管理工具（阶段 3c-1）。模型调用这些工具只是"提出修改"，后端校验后生成确认卡，用户点"确认执行"
才真正生效。参数用严格模式的 JSON Schema：所有属性必填、不允许额外属性，可省略的字段用 null 表示"不改 / 不填"。
领域和信息源一律用清单里的短编号（D1、S1…）指代，不用数据库 ID。
Management tools for sig chat. Calling one only proposes a change; the backend validates it into a
confirmation card and nothing happens until the user confirms. Parameters are strict JSON Schema; null
means "leave unchanged / not given". Domains and sources are referred to by snapshot refs (D1, S1…).

包含 / Contents
- 工具名常量 / Tool names: CREATE_DOMAIN、UPDATE_DOMAIN、ARCHIVE_DOMAIN、RESTORE_DOMAIN、CREATE_SOURCE、
  UPDATE_SOURCE、DELETE_SOURCE。
- MANAGEMENT_TOOLS：7 个 LLMTool。/ the seven tools.
- 内部 / Internal: object_schema(properties)、nullable(schema)。
"""

from typing import Any

from app.llm.provider import LLMTool

CREATE_DOMAIN = "create_domain"
UPDATE_DOMAIN = "update_domain"
ARCHIVE_DOMAIN = "archive_domain"
RESTORE_DOMAIN = "restore_domain"
CREATE_SOURCE = "create_source"
UPDATE_SOURCE = "update_source"
DELETE_SOURCE = "delete_source"

SOURCE_KINDS = ["rss", "github", "web", "other"]


def nullable(schema: dict[str, Any]) -> dict[str, Any]:
    """允许 null / Allow null in addition to the given type."""
    return {**schema, "type": [schema["type"], "null"]}


def object_schema(properties: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """严格模式的对象 / A strict object: every property required, no extra properties."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


DOMAIN_REF = {"type": "string", "description": "清单中的领域编号，如 D3"}
SOURCE_REF = {"type": "string", "description": "清单中的信息源编号，如 S2"}
DOMAIN_NAME = {"type": "string", "description": "领域名称，1–64 字"}
DOMAIN_DESCRIPTION = {"type": "string", "description": "领域说明（供 AI 分类参考），最多 500 字"}
DOMAIN_MARK = {"type": "string", "description": "领域标记，一个符号或表情，最多 8 个字符"}
SOURCE_NAME = {"type": "string", "description": "信息源名称，1–64 字"}
SOURCE_NOTES = {"type": "string", "description": "备注，最多 2000 字"}
DOMAIN_REFS = {"type": "array", "items": DOMAIN_REF, "description": "领域标签的编号列表"}

MANAGEMENT_TOOLS: list[LLMTool] = [
    LLMTool(
        name=CREATE_DOMAIN,
        description="提出新建一个领域。说明与标记不确定时填 null。",
        parameters=object_schema(
            {"name": DOMAIN_NAME, "description": nullable(DOMAIN_DESCRIPTION), "mark": nullable(DOMAIN_MARK)}
        ),
    ),
    LLMTool(
        name=UPDATE_DOMAIN,
        description="提出修改一个领域的名称、说明或标记；不改的字段填 null。",
        parameters=object_schema(
            {
                "domain": DOMAIN_REF,
                "name": nullable(DOMAIN_NAME),
                "description": nullable(DOMAIN_DESCRIPTION),
                "mark": nullable(DOMAIN_MARK),
            }
        ),
    ),
    LLMTool(
        name=ARCHIVE_DOMAIN,
        description="提出归档一个领域（隐藏领域及其文章，可恢复；信息源上的该标签会被解除）。",
        parameters=object_schema({"domain": DOMAIN_REF}),
    ),
    LLMTool(
        name=RESTORE_DOMAIN,
        description="提出恢复一个已归档的领域（不会自动加回信息源标签）。",
        parameters=object_schema({"domain": DOMAIN_REF}),
    ),
    LLMTool(
        name=CREATE_SOURCE,
        description=(
            "提出新建一个信息源。url 必须是用户在对话中亲自给出的完整网址，不要自己猜或补全。"
            "is_general 为 true 表示不限领域；否则 domains 至少一个。"
        ),
        parameters=object_schema(
            {
                "name": SOURCE_NAME,
                "url": {"type": "string", "description": "用户给出的 http(s) 网址"},
                "kind": {"type": "string", "enum": SOURCE_KINDS, "description": "rss / github / web / other"},
                "is_general": {"type": "boolean"},
                "domains": DOMAIN_REFS,
                "notes": nullable(SOURCE_NOTES),
            }
        ),
    ),
    LLMTool(
        name=UPDATE_SOURCE,
        description="提出修改一个信息源：名称、启用 / 停用、是否 general、领域标签（整体替换）、备注；不改的字段填 null。",
        parameters=object_schema(
            {
                "source": SOURCE_REF,
                "name": nullable(SOURCE_NAME),
                "enabled": nullable({"type": "boolean"}),
                "is_general": nullable({"type": "boolean"}),
                "domains": nullable(DOMAIN_REFS),
                "notes": nullable(SOURCE_NOTES),
            }
        ),
    ),
    LLMTool(
        name=DELETE_SOURCE,
        description="提出删除一个信息源（不可恢复；已有文章保留）。只在用户明确要求删除时使用，停用请用 update_source。",
        parameters=object_schema({"source": SOURCE_REF}),
    ),
]
