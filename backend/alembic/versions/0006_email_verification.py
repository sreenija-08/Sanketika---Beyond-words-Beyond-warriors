"""email_verification

- users.email_verified_at (nullable; set only when an emailed verification link is opened). Existing accounts stay
  unverified: nothing is marked verified by this migration.
- email_verification_tokens: hashed single-use links (user_id -> users ON DELETE CASCADE).
- PostgreSQL: Row Level Security on the new table (0005 already removed Supabase public-role grants and defaults).

Revision ID: 0006_email_verification
Revises: 0005_lock_public_roles
Create Date: 2026-12-19 12:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_email_verification"
down_revision: Union[str, None] = "0005_lock_public_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "email_verified_at" not in {c["name"] for c in insp.get_columns("users")}:
        op.add_column("users", sa.Column("email_verified_at", sa.DateTime(), nullable=True))
    if "email_verification_tokens" not in insp.get_table_names():
        op.create_table(
            "email_verification_tokens",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("token_hash", sa.String(128), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("used_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_email_verification_tokens_id", "email_verification_tokens", ["id"])
        op.create_index("ix_email_verification_tokens_user_id", "email_verification_tokens", ["user_id"])
        op.create_index("ix_email_verification_tokens_token_hash", "email_verification_tokens", ["token_hash"], unique=True)
    if bind.dialect.name == "postgresql":
        op.execute('ALTER TABLE public."email_verification_tokens" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if "email_verification_tokens" in insp.get_table_names():
        op.drop_table("email_verification_tokens")
    if "email_verified_at" in {c["name"] for c in insp.get_columns("users")}:
        with op.batch_alter_table("users") as b:
            b.drop_column("email_verified_at")
