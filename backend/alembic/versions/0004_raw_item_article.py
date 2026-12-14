"""raw item article link

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-14

概览 / Overview
---------------
阶段 4b-1：raw_items 新增 article_id（指向这条变成或并入的文章；文章被删时置空）。
Phase 4b-1: add raw_items.article_id, the article an item became or was merged into (SET NULL on delete).

包含 / Contents
- upgrade()：加列与外键。/ add the column and foreign key.
- downgrade()：删外键与列。/ drop the foreign key and column.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('raw_items', sa.Column('article_id', sa.String(length=128), nullable=True))
    op.create_foreign_key(
        op.f('fk_raw_items_article_id_articles'), 'raw_items', 'articles', ['article_id'], ['id'], ondelete='SET NULL'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f('fk_raw_items_article_id_articles'), 'raw_items', type_='foreignkey')
    op.drop_column('raw_items', 'article_id')
