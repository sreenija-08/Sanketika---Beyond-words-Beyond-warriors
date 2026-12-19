"""translation_history (Universal Translator)

New table only; no existing table or row is touched. PostgreSQL: Row Level Security on (0005 already removed
Supabase public-role grants and their defaults).

Revision ID: 0007_translation_history
Revises: 0006_email_verification
Create Date: 2026-12-19 13:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_translation_history"
down_revision: Union[str, None] = "0006_email_verification"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if "translation_history" not in sa.inspect(bind).get_table_names():
        op.create_table(
            "translation_history",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("conversation_id", sa.String(64), nullable=True),
            sa.Column("mode", sa.String(20), nullable=False),
            sa.Column("speaker", sa.String(1), nullable=True),
            sa.Column("input_type", sa.String(10), nullable=False),
            sa.Column("source_lang", sa.String(5), nullable=False),
            sa.Column("target_lang", sa.String(5), nullable=False),
            sa.Column("detected", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("source_text", sa.Text(), nullable=False),
            sa.Column("translated_text", sa.Text(), nullable=False),
            sa.Column("engine", sa.String(20), nullable=False),
            sa.Column("engine_detail", sa.String(120), nullable=True),
            sa.Column("speech_confidence", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        for col in ("id", "user_id", "conversation_id", "created_at"):
            op.create_index(f"ix_translation_history_{col}", "translation_history", [col])
    if bind.dialect.name == "postgresql":
        op.execute('ALTER TABLE public."translation_history" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    if "translation_history" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("translation_history")
