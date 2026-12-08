"""raw items

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07

概览 / Overview
---------------
阶段 4a：新增 raw_items 表（从信息源抓到的原始条目、处理状态与原因），以及按（状态、发布时间）的索引（取待处理条目用）。
Phase 4a: add the raw_items table (fetched entries with their processing status and reason) and an index
on (status, published_at) for picking pending items.

包含 / Contents
- upgrade()：建表与索引。/ create the table and index.
- downgrade()：删除索引与表。/ drop the index and table.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('raw_items',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('source_id', sa.Uuid(), nullable=True),
    sa.Column('source_name', sa.String(length=128), nullable=False),
    sa.Column('external_id', sa.String(length=512), nullable=False),
    sa.Column('url', sa.Text(), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('content', sa.Text(), server_default='', nullable=False),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('status', sa.String(length=16), server_default='pending', nullable=False),
    sa.Column('reason', sa.Text(), nullable=True),
    sa.CheckConstraint("status IN ('pending', 'published', 'merged', 'filtered', 'failed')", name=op.f('ck_raw_items_status')),
    sa.ForeignKeyConstraint(['source_id'], ['sources.id'], name=op.f('fk_raw_items_source_id_sources'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_items')),
    sa.UniqueConstraint('source_id', 'external_id', name=op.f('uq_raw_items_source_id'))
    )
    op.create_index('ix_raw_items_status_published', 'raw_items', ['status', 'published_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_raw_items_status_published', table_name='raw_items')
    op.drop_table('raw_items')
