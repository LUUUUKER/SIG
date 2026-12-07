"""
概览 / Overview
---------------
对话管理（阶段 3c-1）：把模型的工具调用变成"确认卡"。
1. 清单：当前全部领域与信息源，编号为 D1…、S1…（顺序与管理页一致），连同名称、状态、标签发给模型。
   短编号比数据库 ID 省 token，也让模型无法编造 ID。
2. 确认卡：逐个工具调用校验——编号换成真实 ID，检查状态与规则（已归档不能再归档、网址必须由用户给出、
   general 或至少一个标签等），通过的生成"中文说明 + 与现有接口一致的请求内容"，不通过的附原因。
   这里不写数据库：真正执行由前端在用户确认后调用现有接口完成（3c-2）。
Turns the model's tool calls into a confirmation card. A snapshot numbers every domain (D1…) and
source (S1…) for the model; each tool call is validated, refs are resolved to real ids, and accepted
actions carry a Chinese summary plus a payload matching the existing REST bodies. Nothing is written
here: the frontend executes confirmed actions through the existing endpoints (3c-2).

包含 / Contents
- MAX_PROPOSED_ACTIONS：一张确认卡最多 10 项。/ at most 10 actions per card.
- DomainEntry、SourceEntry、ManagementSnapshot：清单。/ the snapshot.
- build_management_snapshot(session)、render_snapshot(snapshot)：生成清单与给模型的文本。/ build and render.
- ProposedAction、RejectedAction、Proposal：确认卡。/ the confirmation card.
- build_proposal(tool_calls, snapshot, user_texts)：入口，没有工具调用时返回 None。/ entry point.
- 内部 / Internal: ProposalRejected、clean_text()、required_text()、resolve_domain()、resolve_source()、resolve_tag_ids()、
  normalized_url()、各工具的处理函数 propose_*()、PROPOSAL_HANDLERS。
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.llm.provider import LLMToolCall
from app.repositories import domains as domains_repo
from app.repositories import sources as sources_repo
from app.services.chat_tools import (
    ARCHIVE_DOMAIN,
    CREATE_DOMAIN,
    CREATE_SOURCE,
    DELETE_SOURCE,
    RESTORE_DOMAIN,
    SOURCE_KINDS,
    UPDATE_DOMAIN,
    UPDATE_SOURCE,
)

MAX_PROPOSED_ACTIONS = 10
DEFAULT_DOMAIN_MARK = "◇"
NAME_MAX_CHARS = 64
MARK_MAX_CHARS = 8
DESCRIPTION_MAX_CHARS = 500
NOTES_MAX_CHARS = 2000
URL_MAX_CHARS = 2000
SNAPSHOT_DESCRIPTION_MAX_CHARS = 80
SUMMARY_TEXT_MAX_CHARS = 30


@dataclass(frozen=True)
class DomainEntry:
    """清单中的领域 / A domain in the snapshot."""

    ref: str
    id: uuid.UUID
    name: str
    mark: str
    description: str
    archived: bool


@dataclass(frozen=True)
class SourceEntry:
    """清单中的信息源 / A source in the snapshot."""

    ref: str
    id: uuid.UUID
    name: str
    url: str
    kind: str
    enabled: bool
    is_general: bool
    notes: str
    domain_ids: tuple[uuid.UUID, ...]
    domain_names: tuple[str, ...]


@dataclass(frozen=True)
class ManagementSnapshot:
    """领域与信息源清单 / The numbered snapshot of domains and sources."""

    domains: list[DomainEntry]
    sources: list[SourceEntry]

    def domain(self, ref: str) -> DomainEntry | None:
        """按编号找领域 / Domain by ref (case and spaces ignored)."""
        wanted = ref.strip().upper()
        return next((entry for entry in self.domains if entry.ref == wanted), None)

    def source(self, ref: str) -> SourceEntry | None:
        """按编号找信息源 / Source by ref (case and spaces ignored)."""
        wanted = ref.strip().upper()
        return next((entry for entry in self.sources if entry.ref == wanted), None)


@dataclass(frozen=True)
class ProposedAction:
    """
    确认卡中的一项 / One action on the card.
    - kind：工具名（create_domain…）。/ the tool name.
    - target_id：修改 / 归档 / 恢复 / 删除的对象 ID；新建为 None。/ target id, None for creates.
    - payload：与现有接口请求体一致（camelCase）；归档、恢复、删除为 None。/ REST body or None.
    - irreversible：执行后无法恢复（删除信息源）。/ cannot be undone.
    """

    kind: str
    summary: str
    target_id: str | None
    payload: dict[str, Any] | None
    irreversible: bool = False


@dataclass(frozen=True)
class RejectedAction:
    """被拦下的一项 / An action the backend refused, with the reason."""

    summary: str
    reason: str


@dataclass(frozen=True)
class Proposal:
    """确认卡 / The confirmation card."""

    actions: list[ProposedAction]
    rejected: list[RejectedAction]


class ProposalRejected(Exception):
    """处理函数用它表示"这一项不通过" / Raised by handlers to reject one action."""

    def __init__(self, summary: str, reason: str) -> None:
        super().__init__(reason)
        self.summary = summary
        self.reason = reason


def build_management_snapshot(session: Session) -> ManagementSnapshot:
    """
    生成清单 / Build the snapshot.
    步骤 / Steps: 1. 领域：启用的按排序在前、已归档的在后，编号 D1…。2. 信息源：按名称，编号 S1…。
    """
    domains = [  # 步骤 1 / Step 1
        DomainEntry(
            ref=f"D{position}",
            id=domain.id,
            name=domain.name,
            mark=domain.mark,
            description=domain.description,
            archived=domain.archived_at is not None,
        )
        for position, domain in enumerate(domains_repo.list_all(session, include_archived=True), 1)
    ]
    sources = [  # 步骤 2 / Step 2
        SourceEntry(
            ref=f"S{position}",
            id=source.id,
            name=source.name,
            url=source.url,
            kind=source.kind,
            enabled=source.enabled,
            is_general=source.is_general,
            notes=source.notes,
            domain_ids=tuple(domain.id for domain in source.domains),
            domain_names=tuple(domain.name for domain in source.domains),
        )
        for position, source in enumerate(sources_repo.list_all(session), 1)
    ]
    return ManagementSnapshot(domains=domains, sources=sources)


def shorten(text: str, max_chars: int) -> str:
    """截断 / Cut to max_chars, adding "…"."""
    return text if len(text) <= max_chars else f"{text[:max_chars]}…"


def render_snapshot(snapshot: ManagementSnapshot) -> str:
    """
    清单文本 / Snapshot text for the model.
    格式 / Format: 每个领域一行（编号、标记、名称、启用 / 已归档、说明前 80 字）；每个信息源一行（编号、名称、类型、
    网址、启用 / 已停用、general 或标签）。/ one line per domain and per source.
    """
    lines = ["管理清单（提出修改时只能用下面的编号）：", "领域："]
    for domain in snapshot.domains:
        status = "已归档" if domain.archived else "启用"
        description = f" · 说明：{shorten(domain.description, SNAPSHOT_DESCRIPTION_MAX_CHARS)}" if domain.description else ""
        lines.append(f"{domain.ref} {domain.mark} {domain.name} · {status}{description}")
    if not snapshot.domains:
        lines.append("（还没有领域）")
    lines.append("信息源：")
    for source in snapshot.sources:
        status = "启用" if source.enabled else "已停用"
        tags = ["general"] if source.is_general else []
        tags += list(source.domain_names)
        tag_text = f"标签：{'、'.join(tags)}" if tags else "无标签"
        lines.append(f"{source.ref} {source.name} · {source.kind} · {source.url} · {status} · {tag_text}")
    if not snapshot.sources:
        lines.append("（还没有信息源）")
    return "\n".join(lines)


def clean_text(value: Any, field_label: str, max_chars: int, summary: str, *, required: bool) -> str | None:
    """
    校验文字参数 / Validate a text argument.
    输出 / Output: 去首尾空白后的文字；null（且非必填）→ None。/ trimmed text, or None for null.
    异常 / Raises: ProposalRejected——类型不对、必填却为空、超长。/ wrong type, empty when required, too long.
    """
    if value is None:
        if required:
            raise ProposalRejected(summary, f"{field_label}不能为空")
        return None
    if not isinstance(value, str):
        raise ProposalRejected(summary, f"{field_label}格式不对")
    text = value.strip()
    if required and text == "":
        raise ProposalRejected(summary, f"{field_label}不能为空")
    if len(text) > max_chars:
        raise ProposalRejected(summary, f"{field_label}最多 {max_chars} 字")
    return text


def required_text(value: Any, field_label: str, max_chars: int, summary: str) -> str:
    """必填文字 / A required text argument (see clean_text); never returns None."""
    text = clean_text(value, field_label, max_chars, summary, required=True)
    if text is None:
        raise ProposalRejected(summary, f"{field_label}不能为空")
    return text


def resolve_domain(snapshot: ManagementSnapshot, ref: Any, summary: str) -> DomainEntry:
    """编号 → 领域；找不到则拒绝 / Resolve a domain ref or reject."""
    entry = snapshot.domain(ref) if isinstance(ref, str) else None
    if entry is None:
        raise ProposalRejected(summary, f"清单里没有领域 {ref}")
    return entry


def resolve_source(snapshot: ManagementSnapshot, ref: Any, summary: str) -> SourceEntry:
    """编号 → 信息源；找不到则拒绝 / Resolve a source ref or reject."""
    entry = snapshot.source(ref) if isinstance(ref, str) else None
    if entry is None:
        raise ProposalRejected(summary, f"清单里没有信息源 {ref}")
    return entry


def resolve_tag_ids(snapshot: ManagementSnapshot, refs: Any, summary: str) -> list[DomainEntry]:
    """
    标签编号 → 领域（去重、保持顺序）/ Resolve tag refs (deduplicated, in order).
    异常 / Raises: 不是列表、编号不存在、领域已归档。/ not a list, unknown ref, archived domain.
    """
    if not isinstance(refs, list):
        raise ProposalRejected(summary, "领域标签格式不对")
    entries: list[DomainEntry] = []
    for ref in refs:
        entry = resolve_domain(snapshot, ref, summary)
        if entry.archived:
            raise ProposalRejected(summary, f"领域「{entry.name}」已归档，不能作为标签")
        if entry not in entries:
            entries.append(entry)
    return entries


def normalized_url(url: str) -> str:
    """比较用的网址（去掉末尾的 /）/ URL for comparison, without trailing slashes."""
    return url.strip().rstrip("/")


def active_name_taken(snapshot: ManagementSnapshot, name: str, exclude: DomainEntry | None = None) -> bool:
    """其他启用领域是否已叫这个名字 / Whether another active domain already uses the name."""
    return any(entry.name == name and not entry.archived and entry is not exclude for entry in snapshot.domains)


def propose_create_domain(arguments: dict[str, Any], snapshot: ManagementSnapshot, _user_texts: list[str]) -> ProposedAction:
    """新建领域 / Create a domain: name required, no clash with an active domain; mark defaults to ◇."""
    raw_name = arguments.get("name")
    summary = f"新建领域「{raw_name}」" if isinstance(raw_name, str) else "新建领域"
    name = required_text(raw_name, "名称", NAME_MAX_CHARS, summary)
    summary = f"新建领域「{name}」"
    description = clean_text(arguments.get("description"), "说明", DESCRIPTION_MAX_CHARS, summary, required=False)
    mark = clean_text(arguments.get("mark"), "标记", MARK_MAX_CHARS, summary, required=False) or DEFAULT_DOMAIN_MARK
    if active_name_taken(snapshot, name):
        raise ProposalRejected(summary, "已有同名的启用领域")
    return ProposedAction(
        kind=CREATE_DOMAIN,
        summary=f"新建领域「{mark} {name}」",
        target_id=None,
        payload={"name": name, "description": description or "", "mark": mark},
    )


def propose_update_domain(arguments: dict[str, Any], snapshot: ManagementSnapshot, _user_texts: list[str]) -> ProposedAction:
    """修改领域 / Update a domain: only fields that differ from now; renaming must not clash."""
    entry = resolve_domain(snapshot, arguments.get("domain"), f"修改领域 {arguments.get('domain')}")
    summary = f"修改领域「{entry.name}」"
    name = clean_text(arguments.get("name"), "名称", NAME_MAX_CHARS, summary, required=False)
    description = clean_text(arguments.get("description"), "说明", DESCRIPTION_MAX_CHARS, summary, required=False)
    mark = clean_text(arguments.get("mark"), "标记", MARK_MAX_CHARS, summary, required=False)
    changes: dict[str, Any] = {}
    details: list[str] = []
    if name and name != entry.name:
        if active_name_taken(snapshot, name, exclude=entry):
            raise ProposalRejected(summary, f"已有同名的启用领域「{name}」")
        changes["name"] = name
        details.append(f"名称改为「{name}」")
    if description is not None and description != entry.description:
        changes["description"] = description
        details.append(f"说明改为「{shorten(description, SUMMARY_TEXT_MAX_CHARS)}」" if description else "清空说明")
    if mark and mark != entry.mark:
        changes["mark"] = mark
        details.append(f"标记改为 {mark}")
    if not changes:
        raise ProposalRejected(summary, "没有要修改的内容")
    return ProposedAction(
        kind=UPDATE_DOMAIN, summary=f"{summary}：{'；'.join(details)}", target_id=str(entry.id), payload=changes
    )


def propose_archive_domain(arguments: dict[str, Any], snapshot: ManagementSnapshot, _user_texts: list[str]) -> ProposedAction:
    """归档领域 / Archive a domain (must be active)."""
    entry = resolve_domain(snapshot, arguments.get("domain"), f"归档领域 {arguments.get('domain')}")
    summary = f"归档领域「{entry.name}」（可恢复）"
    if entry.archived:
        raise ProposalRejected(summary, f"「{entry.name}」已经归档")
    return ProposedAction(kind=ARCHIVE_DOMAIN, summary=summary, target_id=str(entry.id), payload=None)


def propose_restore_domain(arguments: dict[str, Any], snapshot: ManagementSnapshot, _user_texts: list[str]) -> ProposedAction:
    """恢复领域 / Restore a domain (must be archived; its name must be free among active domains)."""
    entry = resolve_domain(snapshot, arguments.get("domain"), f"恢复领域 {arguments.get('domain')}")
    summary = f"恢复领域「{entry.name}」"
    if not entry.archived:
        raise ProposalRejected(summary, f"「{entry.name}」没有归档")
    if active_name_taken(snapshot, entry.name, exclude=entry):
        raise ProposalRejected(summary, "已有同名的启用领域，恢复会冲突")
    return ProposedAction(kind=RESTORE_DOMAIN, summary=summary, target_id=str(entry.id), payload=None)


def propose_create_source(arguments: dict[str, Any], snapshot: ManagementSnapshot, user_texts: list[str]) -> ProposedAction:
    """
    新建信息源 / Create a source.
    规则 / Rules: 名称必填；网址是 http(s)、出现在用户自己的消息里、不与已有信息源重复；类型合法；
    标签都是启用领域；general 或至少一个标签；默认启用。/ see the module overview.
    """
    raw_name = arguments.get("name")
    summary = f"新建信息源「{raw_name}」" if isinstance(raw_name, str) else "新建信息源"
    name = required_text(raw_name, "名称", NAME_MAX_CHARS, summary)
    url = required_text(arguments.get("url"), "网址", URL_MAX_CHARS, summary)
    summary = f"新建信息源「{name}」{url}"
    if not url.lower().startswith(("http://", "https://")):
        raise ProposalRejected(summary, "网址必须以 http:// 或 https:// 开头")
    if not any(url in text for text in user_texts):
        raise ProposalRejected(summary, "网址必须由你在对话中给出，sig 不会自己猜")
    duplicate = next((entry for entry in snapshot.sources if normalized_url(entry.url) == normalized_url(url)), None)
    if duplicate is not None:
        raise ProposalRejected(summary, f"这个网址已经是信息源「{duplicate.name}」")
    kind = arguments.get("kind")
    if kind not in SOURCE_KINDS:
        raise ProposalRejected(summary, "类型必须是 rss / github / web / other")
    is_general = arguments.get("is_general")
    if not isinstance(is_general, bool):
        raise ProposalRejected(summary, "是否 general 格式不对")
    tags = resolve_tag_ids(snapshot, arguments.get("domains"), summary)
    if not is_general and not tags:
        raise ProposalRejected(summary, "需要至少一个领域标签，或设为 general")
    notes = clean_text(arguments.get("notes"), "备注", NOTES_MAX_CHARS, summary, required=False)
    tag_text = "、".join((["general"] if is_general else []) + [tag.name for tag in tags])
    return ProposedAction(
        kind=CREATE_SOURCE,
        summary=f"{summary}（{kind}，标签：{tag_text}）",
        target_id=None,
        payload={
            "name": name,
            "url": url,
            "kind": kind,
            "isGeneral": is_general,
            "domainIds": [str(tag.id) for tag in tags],
            "enabled": True,
            "notes": notes or "",
        },
    )


def propose_update_source(arguments: dict[str, Any], snapshot: ManagementSnapshot, _user_texts: list[str]) -> ProposedAction:
    """
    修改信息源 / Update a source.
    规则 / Rules: 只收与现状不同的字段；标签整体替换且必须是启用领域；修改后仍需 general 或至少一个标签。
    """
    entry = resolve_source(snapshot, arguments.get("source"), f"修改信息源 {arguments.get('source')}")
    summary = f"修改信息源「{entry.name}」"
    name = clean_text(arguments.get("name"), "名称", NAME_MAX_CHARS, summary, required=False)
    notes = clean_text(arguments.get("notes"), "备注", NOTES_MAX_CHARS, summary, required=False)
    enabled = arguments.get("enabled")
    is_general = arguments.get("is_general")
    if (enabled is not None and not isinstance(enabled, bool)) or (is_general is not None and not isinstance(is_general, bool)):
        raise ProposalRejected(summary, "启用状态或 general 格式不对")
    tags = resolve_tag_ids(snapshot, arguments["domains"], summary) if arguments.get("domains") is not None else None

    changes: dict[str, Any] = {}
    details: list[str] = []
    if name and name != entry.name:
        changes["name"] = name
        details.append(f"名称改为「{name}」")
    if enabled is not None and enabled != entry.enabled:
        changes["enabled"] = enabled
        details.append("启用" if enabled else "停用")
    if is_general is not None and is_general != entry.is_general:
        changes["isGeneral"] = is_general
        details.append("设为 general" if is_general else "取消 general")
    if tags is not None and {tag.id for tag in tags} != set(entry.domain_ids):
        changes["domainIds"] = [str(tag.id) for tag in tags]
        details.append(f"标签改为 {'、'.join(tag.name for tag in tags)}" if tags else "清空领域标签")
    if notes is not None and notes != entry.notes:
        changes["notes"] = notes
        details.append(f"备注改为「{shorten(notes, SUMMARY_TEXT_MAX_CHARS)}」" if notes else "清空备注")
    if not changes:
        raise ProposalRejected(summary, "没有要修改的内容")
    final_is_general = changes.get("isGeneral", entry.is_general)
    final_tag_count = len(changes["domainIds"]) if "domainIds" in changes else len(entry.domain_ids)
    if not final_is_general and final_tag_count == 0:
        raise ProposalRejected(summary, "修改后需要至少一个领域标签，或设为 general")
    return ProposedAction(
        kind=UPDATE_SOURCE, summary=f"{summary}：{'；'.join(details)}", target_id=str(entry.id), payload=changes
    )


def propose_delete_source(arguments: dict[str, Any], snapshot: ManagementSnapshot, _user_texts: list[str]) -> ProposedAction:
    """删除信息源 / Delete a source (irreversible; existing articles are kept)."""
    entry = resolve_source(snapshot, arguments.get("source"), f"删除信息源 {arguments.get('source')}")
    return ProposedAction(
        kind=DELETE_SOURCE,
        summary=f"删除信息源「{entry.name}」（不可恢复，已有文章保留）",
        target_id=str(entry.id),
        payload=None,
        irreversible=True,
    )


ProposalHandler = Callable[[dict[str, Any], ManagementSnapshot, list[str]], ProposedAction]

PROPOSAL_HANDLERS: dict[str, ProposalHandler] = {
    CREATE_DOMAIN: propose_create_domain,
    UPDATE_DOMAIN: propose_update_domain,
    ARCHIVE_DOMAIN: propose_archive_domain,
    RESTORE_DOMAIN: propose_restore_domain,
    CREATE_SOURCE: propose_create_source,
    UPDATE_SOURCE: propose_update_source,
    DELETE_SOURCE: propose_delete_source,
}


def build_proposal(tool_calls: list[LLMToolCall], snapshot: ManagementSnapshot, user_texts: list[str]) -> Proposal | None:
    """
    生成确认卡 / Build the confirmation card.
    输入 / Input: tool_calls（模型的工具调用，按顺序）、snapshot（本次发给模型的清单）、
                  user_texts（用户在本会话中亲自写的文字：历史中的用户消息 + 本条消息，用于核对网址）。
    输出 / Output: Proposal；没有工具调用时为 None。/ None when there are no tool calls.
    步骤 / Steps
    1. 逐个调用：找不到对应的处理函数 → 拦下（不支持的操作）。/ Unknown tool → rejected.
    2. 处理函数通过 → 加入 actions；ProposalRejected 或参数缺失 → 加入 rejected。/ Accept or reject.
    3. 已有 10 项时，后面通过的也改为拦下并说明。/ Beyond 10 accepted actions → rejected.
    """
    if not tool_calls:
        return None
    actions: list[ProposedAction] = []
    rejected: list[RejectedAction] = []
    for call in tool_calls:
        handler = PROPOSAL_HANDLERS.get(call.name)  # 步骤 1 / Step 1
        if handler is None:
            rejected.append(RejectedAction(summary=f"不支持的操作：{call.name}", reason="只能新建、修改、归档、恢复领域，或新建、修改、删除信息源"))
            continue
        try:
            action = handler(call.arguments, snapshot, user_texts)  # 步骤 2 / Step 2
        except ProposalRejected as rejection:
            rejected.append(RejectedAction(summary=rejection.summary, reason=rejection.reason))
            continue
        except (KeyError, TypeError, AttributeError):
            rejected.append(RejectedAction(summary=f"操作 {call.name}", reason="参数不完整或格式不对"))
            continue
        if len(actions) >= MAX_PROPOSED_ACTIONS:  # 步骤 3 / Step 3
            rejected.append(RejectedAction(summary=action.summary, reason=f"一次最多 {MAX_PROPOSED_ACTIONS} 项，这一项请确认后再说一次"))
            continue
        actions.append(action)
    return Proposal(actions=actions, rejected=rejected)
