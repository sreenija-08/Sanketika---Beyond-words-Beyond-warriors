"""user_profile

Adds editable profile fields, without changing or deleting existing rows:
- users.phone / preferred_language / updated_at / avatar_updated_at  (all nullable; existing users keep NULL = "Not provided")
- new table user_avatars (one profile picture per user, deleted with the user)
- PostgreSQL only: CHECK constraint on preferred_language, and Row Level Security switched on for users and
  user_avatars. The backend connects as the table owner with BYPASSRLS, so it is unaffected; with no policies,
  Supabase's public API roles (anon, authenticated) can never read or change any profile row.

Every step checks whether it already happened, so running it twice is harmless.

Revision ID: 0004_user_profile
Revises: 0003_isl_academy
Create Date: 2026-12-19 00:10:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_user_profile"
down_revision: Union[str, None] = "0003_isl_academy"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LANG_CHECK = "ck_users_preferred_language"


def _cols(insp, table):
    return {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = _cols(insp, "users")
    for name, col in (("phone", sa.String(length=20)), ("preferred_language", sa.String(length=5)),
                      ("updated_at", sa.DateTime()), ("avatar_updated_at", sa.DateTime())):
        if name not in cols:
            op.add_column("users", sa.Column(name, col, nullable=True))

    if "user_avatars" not in insp.get_table_names():
        op.create_table(
            "user_avatars",
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("content_type", sa.String(length=30), nullable=False),
            sa.Column("data", sa.LargeBinary(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("user_id"),
        )

    if bind.dialect.name == "postgresql":
        checks = {c["name"] for c in insp.get_check_constraints("users")}
        if LANG_CHECK not in checks:
            op.execute(f"ALTER TABLE users ADD CONSTRAINT {LANG_CHECK} "
                       "CHECK (preferred_language IS NULL OR preferred_language IN ('en', 'te', 'hi'))")
        op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE user_avatars ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE users DROP CONSTRAINT IF EXISTS {LANG_CHECK}")
    if "user_avatars" in insp.get_table_names():
        op.drop_table("user_avatars")
    cols = _cols(insp, "users")
    for name in ("avatar_updated_at", "updated_at", "preferred_language", "phone"):
        if name in cols:
            op.drop_column("users", name)
