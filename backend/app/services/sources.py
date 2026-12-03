"""
概览 / Overview
---------------
信息源的增删改查。规则：信息源必须是 general 或至少带一个领域标签；标签只能是启用中的领域；url 不可重复。
Source CRUD. Rules: a source is general or has at least one domain tag; tags must be active domains;
URLs are unique.

包含 / Contents
- list_sources / get_source / create_source / update_source / delete_source。
- resolve_domains(session, domain_ids)：把 ID 换成领域对象，并检查存在且启用。/ ids → active domains.
- ensure_tagged(is_general, domains)：检查"general 或至少一个标签"。/ the tagging rule.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.models import Domain, Source
from app.repositories import domains as domains_repo
from app.repositories import sources as sources_repo
from app.schemas.source import SourceCreate
from app.services.common import commit_or_conflict

DUPLICATE_URL_MESSAGE = "已有使用该 url 的信息源"


def list_sources(session: Session) -> list[Source]:
    """全部信息源 / All sources."""
    return sources_repo.list_all(session)


def get_source(session: Session, source_id: uuid.UUID) -> Source:
    """取信息源，不存在抛 NotFoundError / Get a source or raise NotFoundError."""
    source = sources_repo.get(session, source_id)
    if source is None:
        raise NotFoundError(f"找不到信息源：{source_id}")
    return source


def resolve_domains(session: Session, domain_ids: list[uuid.UUID]) -> list[Domain]:
    """
    解析领域标签 / Resolve domain tags.
    输出 / Output: 去重后的领域列表（保持请求中的顺序）。/ de-duplicated, request order kept.
    异常 / Raises: InvalidInputError —— 有不存在或已归档的领域。/ missing or archived domains.
    """
    unique_ids = list(dict.fromkeys(domain_ids))
    domains_by_id = {domain.id: domain for domain in domains_repo.list_by_ids(session, unique_ids)}
    missing = [str(domain_id) for domain_id in unique_ids if domain_id not in domains_by_id]
    if missing:
        raise InvalidInputError(f"领域不存在：{', '.join(missing)}")
    archived = [domains_by_id[domain_id].name for domain_id in unique_ids if domains_by_id[domain_id].archived_at]
    if archived:
        raise InvalidInputError(f"不能使用已归档的领域：{', '.join(archived)}")
    return [domains_by_id[domain_id] for domain_id in unique_ids]


def ensure_tagged(is_general: bool, domains: list[Domain]) -> None:
    """规则：general 或至少一个领域标签 / Rule: general or at least one domain tag."""
    if not is_general and not domains:
        raise InvalidInputError("信息源需要标为 general，或至少带一个领域标签")


def create_source(session: Session, payload: SourceCreate) -> Source:
    """
    新建信息源 / Create a source.
    步骤 / Steps: 1. url 重复 → 409。2. 解析标签并检查标签规则。3. 写入并提交。
    """
    url = str(payload.url)
    if sources_repo.url_taken(session, url):  # 步骤 1 / Step 1
        raise ConflictError(DUPLICATE_URL_MESSAGE)
    domains = resolve_domains(session, payload.domain_ids)  # 步骤 2 / Step 2
    ensure_tagged(payload.is_general, domains)
    source = Source(  # 步骤 3 / Step 3
        name=payload.name,
        url=url,
        kind=payload.kind,
        is_general=payload.is_general,
        enabled=payload.enabled,
        notes=payload.notes,
        domains=domains,
    )
    session.add(source)
    commit_or_conflict(session, DUPLICATE_URL_MESSAGE)
    return get_source(session, source.id)


def update_source(session: Session, source_id: uuid.UUID, changes: dict[str, Any]) -> Source:
    """
    修改信息源 / Update a source.
    输入 / Input: changes —— 只包含请求中出现的字段；domain_ids 出现时整体替换标签。
    步骤 / Steps
    1. 取信息源。2. 改 url 且被占用 → 409。3. 计算修改后的标签与 general，检查标签规则。4. 写入并提交。
    """
    source = get_source(session, source_id)  # 步骤 1 / Step 1
    if "url" in changes:  # 步骤 2 / Step 2
        changes["url"] = str(changes["url"])
        if sources_repo.url_taken(session, changes["url"], exclude_id=source.id):
            raise ConflictError(DUPLICATE_URL_MESSAGE)
    domains = resolve_domains(session, changes.pop("domain_ids")) if "domain_ids" in changes else source.domains  # 步骤 3
    ensure_tagged(changes.get("is_general", source.is_general), domains)
    source.domains = domains  # 步骤 4 / Step 4
    for field, value in changes.items():
        setattr(source, field, value)
    commit_or_conflict(session, DUPLICATE_URL_MESSAGE)
    return get_source(session, source.id)


def delete_source(session: Session, source_id: uuid.UUID) -> None:
    """
    删除信息源 / Delete a source.
    说明 / Note: 标签随之删除；已有文章的原文链接保留，source_id 由数据库置空。
                 Tags go too; existing article links stay with source_id set to NULL by the database.
    """
    session.delete(get_source(session, source_id))
    session.commit()
