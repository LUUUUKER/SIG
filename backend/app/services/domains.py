"""
概览 / Overview
---------------
领域的增删改查。删除即归档（同时解除信息源上的该标签）；slug 创建后不变，改名不影响已有网址。
Domain CRUD. Deleting archives (and drops the tag from sources); the slug never changes after creation,
so renaming keeps existing URLs working.

包含 / Contents
- slugify(name)：英文名 → 小写连字符；没有可用字符（如中文）→ 空字符串。/ ASCII slug or "".
- unique_slug(session, name)：生成未被使用的 slug（中文名用 d- + 6 位随机十六进制）。/ unused slug.
- list_domains / get_domain / create_domain / update_domain / archive_domain / restore_domain / reorder_domains。
"""

import re
import secrets
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Domain
from app.repositories import domains as domains_repo
from app.schemas.domain import DomainCreate
from app.services.common import SORT_ORDER_STEP, apply_order, commit_or_conflict

NON_SLUG_CHARACTERS = re.compile(r"[^a-z0-9]+")
DUPLICATE_NAME_MESSAGE = "已有同名的启用领域"


def slugify(name: str) -> str:
    """
    英文 slug / ASCII slug.
    输出 / Output: 小写，非字母数字的连续字符换成一个连字符，去掉首尾连字符；例如 "Board Games!" → "board-games"。
    """
    return NON_SLUG_CHARACTERS.sub("-", name.lower()).strip("-")


def unique_slug(session: Session, name: str) -> str:
    """
    生成唯一 slug / Generate an unused slug.
    步骤 / Steps
    1. 先试英文 slug；为空（如纯中文）则用 "d-" + 6 位随机十六进制。/ ASCII slug, else d-xxxxxx.
    2. 已被占用时依次加 -2、-3……（随机 slug 冲突则重新随机）。/ Add -2, -3… (or re-roll random ones).
    """
    base_slug = slugify(name)  # 步骤 1 / Step 1
    if base_slug == "":
        while True:
            random_slug = f"d-{secrets.token_hex(3)}"
            if not domains_repo.slug_exists(session, random_slug):
                return random_slug
    candidate, suffix = base_slug, 2  # 步骤 2 / Step 2
    while domains_repo.slug_exists(session, candidate):
        candidate, suffix = f"{base_slug}-{suffix}", suffix + 1
    return candidate


def list_domains(session: Session, include_archived: bool = False) -> list[Domain]:
    """领域列表 / Domain list (archived last when included)."""
    return domains_repo.list_all(session, include_archived)


def get_domain(session: Session, domain_id: uuid.UUID) -> Domain:
    """取领域，不存在抛 NotFoundError / Get a domain or raise NotFoundError."""
    domain = domains_repo.get(session, domain_id)
    if domain is None:
        raise NotFoundError(f"找不到领域：{domain_id}")
    return domain


def create_domain(session: Session, payload: DomainCreate) -> Domain:
    """
    新建领域 / Create a domain.
    步骤 / Steps: 1. 启用领域中重名 → 409。2. 生成 slug，排在最后。3. 写入并提交。
    """
    if domains_repo.active_name_taken(session, payload.name):  # 步骤 1 / Step 1
        raise ConflictError(DUPLICATE_NAME_MESSAGE)
    domain = Domain(  # 步骤 2 / Step 2
        slug=unique_slug(session, payload.name),
        name=payload.name,
        description=payload.description,
        mark=payload.mark,
        sort_order=domains_repo.max_sort_order(session) + SORT_ORDER_STEP,
    )
    session.add(domain)
    commit_or_conflict(session, DUPLICATE_NAME_MESSAGE)  # 步骤 3 / Step 3
    return domain


def update_domain(session: Session, domain_id: uuid.UUID, changes: dict[str, Any]) -> Domain:
    """
    修改领域 / Update a domain.
    输入 / Input: changes —— 只包含请求中出现的字段（name / description / mark / sort_order）。
    步骤 / Steps: 1. 取领域。2. 改名且与其他启用领域重名 → 409。3. 写入字段并提交（slug 不变）。
    """
    domain = get_domain(session, domain_id)  # 步骤 1 / Step 1
    new_name = changes.get("name")
    if new_name is not None and new_name != domain.name and domain.archived_at is None:  # 步骤 2
        if domains_repo.active_name_taken(session, new_name, exclude_id=domain.id):
            raise ConflictError(DUPLICATE_NAME_MESSAGE)
    for field, value in changes.items():  # 步骤 3 / Step 3
        setattr(domain, field, value)
    commit_or_conflict(session, DUPLICATE_NAME_MESSAGE)
    return domain


def archive_domain(session: Session, domain_id: uuid.UUID, now: datetime) -> None:
    """
    归档（删除）领域 / Archive (delete) a domain.
    步骤 / Steps: 1. 取领域。2. 已归档 → 直接返回（幂等）。3. 写 archived_at，解除全部信息源标签，提交。
    """
    domain = get_domain(session, domain_id)  # 步骤 1 / Step 1
    if domain.archived_at is not None:  # 步骤 2 / Step 2
        return
    domain.archived_at = now  # 步骤 3 / Step 3
    domains_repo.remove_tags(session, domain.id)
    session.commit()
    session.expire_all()  # 批量删除不会更新内存中的 Source.domains，强制下次重新读取 / refresh stale collections


def restore_domain(session: Session, domain_id: uuid.UUID) -> Domain:
    """
    恢复领域 / Restore a domain.
    步骤 / Steps: 1. 取领域。2. 名称已被其他启用领域占用 → 409。3. 清空 archived_at 并提交（标签不自动恢复）。
    """
    domain = get_domain(session, domain_id)  # 步骤 1 / Step 1
    if domain.archived_at is None:
        return domain
    if domains_repo.active_name_taken(session, domain.name, exclude_id=domain.id):  # 步骤 2 / Step 2
        raise ConflictError(f"名称「{domain.name}」已被其他启用领域使用，请先改名")
    domain.archived_at = None  # 步骤 3 / Step 3
    commit_or_conflict(session, DUPLICATE_NAME_MESSAGE)
    return domain


def reorder_domains(session: Session, ordered_ids: list[uuid.UUID]) -> list[Domain]:
    """
    重排启用领域 / Reorder active domains.
    输入 / Input: ordered_ids —— 必须恰好是全部启用领域。/ must be exactly all active domains.
    输出 / Output: 新顺序的启用领域列表。/ active domains in the new order.
    """
    active_domains = domains_repo.list_active(session)
    apply_order({domain.id: domain for domain in active_domains}, ordered_ids)
    session.commit()
    return domains_repo.list_active(session)
