"""password_reset_and_token_version

Revision ID: 0002_password_reset
Revises: 0001_sanketika_foundation
Create Date: 2026-12-11 10:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0002_password_reset"
down_revision: Union[str, None] = "0001_sanketika_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    user_cols = {col["name"] for col in inspector.get_columns("users")}
    if "token_version" not in user_cols:
        op.add_column(
            "users",
            sa.Column("token_version", sa.Integer(), nullable=False, server_default="1"),
        )

    existing_tables = set(inspector.get_table_names())
    if "password_reset_tokens" not in existing_tables:
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("used_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("request_ip", sa.String(length=64), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_password_reset_tokens_id"), "password_reset_tokens", ["id"], unique=False)
        op.create_index(op.f("ix_password_reset_tokens_user_id"), "password_reset_tokens", ["user_id"], unique=False)
        op.create_index(op.f("ix_password_reset_tokens_token_hash"), "password_reset_tokens", ["token_hash"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "password_reset_tokens" in inspector.get_table_names():
        op.drop_index(op.f("ix_password_reset_tokens_token_hash"), table_name="password_reset_tokens")
        op.drop_index(op.f("ix_password_reset_tokens_user_id"), table_name="password_reset_tokens")
        op.drop_index(op.f("ix_password_reset_tokens_id"), table_name="password_reset_tokens")
        op.drop_table("password_reset_tokens")

    user_cols = {col["name"] for col in inspector.get_columns("users")}
    if "token_version" in user_cols:
        op.drop_column("users", "token_version")
