"""lock_public_api_roles

PostgreSQL (Supabase) only; does nothing on SQLite. Changes permissions, never data:
- Row Level Security switched on for every application table in the public schema (users and user_avatars
  already had it since 0004). No policies are added, so Supabase's public API roles see nothing.
- Every privilege of Supabase's public API roles `anon` and `authenticated` on public tables is revoked.
  Before this they held TRUNCATE, REFERENCES, TRIGGER and MAINTAIN; TRUNCATE is not covered by RLS.
- The default privileges of `postgres` in schema public no longer give those roles anything on tables
  created later.

The backend connects as `postgres` (table owner, BYPASSRLS), so it is unaffected. SANKETIKA never uses the
Supabase client libraries, the anon key or PostgREST; if that ever changes, add explicit grants and RLS
policies for the tables that need them. New tables added by later migrations must also ENABLE ROW LEVEL SECURITY.

Revision ID: 0005_lock_public_roles
Revises: 0004_user_profile
Create Date: 2026-12-19 11:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_lock_public_roles"
down_revision: Union[str, None] = "0004_user_profile"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ["alembic_version", "conversation_history", "learning_progress", "lessons", "password_reset_tokens",
          "practice_attempts", "quiz_answers", "quiz_results", "user_avatars", "users"]
PUBLIC_ROLES = ("anon", "authenticated")


def _existing_roles(bind):
    rows = bind.execute(sa.text("select rolname from pg_roles where rolname in ('anon', 'authenticated')")).fetchall()
    return [r[0] for r in rows]


def _existing_tables(bind):
    return set(sa.inspect(bind).get_table_names(schema="public"))


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    present = _existing_tables(bind)
    for t in TABLES:
        if t in present:
            op.execute(f'ALTER TABLE public."{t}" ENABLE ROW LEVEL SECURITY')
    roles = _existing_roles(bind)
    if roles:
        who = ", ".join(roles)
        op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {who}")
        op.execute(f"ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public REVOKE ALL ON TABLES FROM {who}")


def downgrade() -> None:
    """Restores the earlier state: the four privileges back, and RLS off except on users / user_avatars (0004)."""
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    present = _existing_tables(bind)
    for t in TABLES:
        if t in present and t not in ("users", "user_avatars"):
            op.execute(f'ALTER TABLE public."{t}" DISABLE ROW LEVEL SECURITY')
    roles = _existing_roles(bind)
    if roles:
        who = ", ".join(roles)
        privs = "TRUNCATE, REFERENCES, TRIGGER"
        if int(bind.execute(sa.text("show server_version_num")).scalar()) >= 170000:
            privs += ", MAINTAIN"
        op.execute(f"GRANT {privs} ON ALL TABLES IN SCHEMA public TO {who}")
        op.execute(f"ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT {privs} ON TABLES TO {who}")
