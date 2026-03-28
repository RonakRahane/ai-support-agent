"""Moves users to three roles: super_admin, admin and user.

Revision ID: f4a5b6c7d8e9
Revises: e1f2a3b4c5d7
Create Date: 2026-09-08
"""

from alembic import op
import sqlalchemy as sa

revision = "f4a5b6c7d8e9"
down_revision = "e1f2a3b4c5d7"
branch_labels = None
depends_on = None

RENAME = {"platform_admin": "super_admin", "owner": "admin"}


def upgrade() -> None:
    bind = op.get_bind()

    op.drop_constraint("ck_users_role", "users", type_="check")

    for old, new in RENAME.items():
        bind.execute(
            sa.text("UPDATE users SET role = :new WHERE role = :old"),
            {"new": new, "old": old},
        )

    bind.execute(
        sa.text(
            "UPDATE users SET role = 'user' "
            "WHERE role NOT IN ('user', 'admin', 'super_admin')"
        )
    )

    op.create_check_constraint(
        "ck_users_role", "users", "role IN ('user', 'admin', 'super_admin')"
    )
    op.alter_column("users", "role", server_default="admin")


def downgrade() -> None:
    bind = op.get_bind()
    op.drop_constraint("ck_users_role", "users", type_="check")
    bind.execute(sa.text("UPDATE users SET role = 'platform_admin' WHERE role = 'super_admin'"))
    bind.execute(sa.text("UPDATE users SET role = 'owner' WHERE role IN ('admin', 'user')"))
    op.create_check_constraint(
        "ck_users_role", "users", "role IN ('owner', 'platform_admin')"
    )
    op.alter_column("users", "role", server_default="owner")
