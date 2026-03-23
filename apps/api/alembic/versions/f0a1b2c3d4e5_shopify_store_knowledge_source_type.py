"""Adds 'shopify' as a knowledge source type."""

from alembic import op

revision = "f0a1b2c3d4e5"
down_revision = "e9f0a1b2c3d4"
branch_labels = None
depends_on = None


_OLD_TYPES = "('pdf', 'text', 'url', 'qa')"
_NEW_TYPES = "('pdf', 'text', 'url', 'qa', 'shopify')"


def _swap(table: str, constraint: str, types: str) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {constraint}")
    op.execute(
        f"ALTER TABLE {table} ADD CONSTRAINT {constraint} "
        f"CHECK (source_type IN {types})"
    )


def upgrade() -> None:
    _swap("knowledge_sources", "chk_knowledge_sources_type", _NEW_TYPES)
    _swap("documents", "chk_documents_source_type", _NEW_TYPES)


def downgrade() -> None:
    op.execute("DELETE FROM documents WHERE source_type = 'shopify'")
    op.execute("DELETE FROM knowledge_sources WHERE source_type = 'shopify'")
    _swap("knowledge_sources", "chk_knowledge_sources_type", _OLD_TYPES)
    _swap("documents", "chk_documents_source_type", _OLD_TYPES)
