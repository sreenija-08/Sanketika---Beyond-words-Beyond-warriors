"""isl_academy_progress

Adds what the ISL Academy needs, without changing or deleting existing rows:
- lessons.slug                      (stable key of an Academy lesson; existing lessons keep NULL)
- learning_progress.status / started_at / completed_at / updated_at
- quiz_results.quiz_key / correct_count / attempt_uuid / started_at, unique (user_id, attempt_uuid)
- new table quiz_answers (one row per answered question)

Every step checks whether it already happened, so running it twice is harmless.

Revision ID: 0003_isl_academy
Revises: 0002_password_reset
Create Date: 2026-12-18 23:30:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_isl_academy"
down_revision: Union[str, None] = "0002_password_reset"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(inspector, table):
    return {c["name"] for c in inspector.get_columns(table)}


def _indexes(inspector, table):
    return {i["name"] for i in inspector.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if "slug" not in _cols(insp, "lessons"):
        op.add_column("lessons", sa.Column("slug", sa.String(length=120), nullable=True))
    if "ix_lessons_slug" not in _indexes(insp, "lessons"):
        op.create_index("ix_lessons_slug", "lessons", ["slug"], unique=True)

    lp = _cols(insp, "learning_progress")
    for name, col in (("status", sa.String(length=20)), ("started_at", sa.DateTime()), ("completed_at", sa.DateTime()), ("updated_at", sa.DateTime())):
        if name not in lp:
            op.add_column("learning_progress", sa.Column(name, col, nullable=True))

    qr = _cols(insp, "quiz_results")
    for name, col in (("quiz_key", sa.String(length=50)), ("correct_count", sa.Integer()), ("attempt_uuid", sa.String(length=36)), ("started_at", sa.DateTime())):
        if name not in qr:
            op.add_column("quiz_results", sa.Column(name, col, nullable=True))
    qi = _indexes(insp, "quiz_results")
    if "ix_quiz_results_quiz_key" not in qi:
        op.create_index("ix_quiz_results_quiz_key", "quiz_results", ["quiz_key"], unique=False)
    if "uq_quiz_result_user_attempt" not in qi:
        op.create_index("uq_quiz_result_user_attempt", "quiz_results", ["user_id", "attempt_uuid"], unique=True)

    if "quiz_answers" not in insp.get_table_names():
        op.create_table(
            "quiz_answers",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("quiz_result_id", sa.Integer(), nullable=False),
            sa.Column("question_index", sa.Integer(), nullable=False),
            sa.Column("module", sa.String(length=30), nullable=False),
            sa.Column("item_ref", sa.String(length=120), nullable=False),
            sa.Column("prompt", sa.String(length=300), nullable=False),
            sa.Column("selected_option", sa.String(length=200), nullable=True),
            sa.Column("correct_option", sa.String(length=200), nullable=False),
            sa.Column("is_correct", sa.Boolean(), nullable=False),
            sa.ForeignKeyConstraint(["quiz_result_id"], ["quiz_results.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_quiz_answers_id", "quiz_answers", ["id"], unique=False)
        op.create_index("ix_quiz_answers_quiz_result_id", "quiz_answers", ["quiz_result_id"], unique=False)
        op.create_index("ix_quiz_answers_module", "quiz_answers", ["module"], unique=False)


def downgrade() -> None:
    # Only removes what upgrade() added. Note: dropping columns discards Academy progress details stored in them.
    insp = sa.inspect(op.get_bind())
    if "quiz_answers" in insp.get_table_names():
        op.drop_table("quiz_answers")
    qi = _indexes(insp, "quiz_results")
    for name in ("uq_quiz_result_user_attempt", "ix_quiz_results_quiz_key"):
        if name in qi:
            op.drop_index(name, table_name="quiz_results")
    for name in ("started_at", "attempt_uuid", "correct_count", "quiz_key"):
        if name in _cols(insp, "quiz_results"):
            op.drop_column("quiz_results", name)
    for name in ("updated_at", "completed_at", "started_at", "status"):
        if name in _cols(insp, "learning_progress"):
            op.drop_column("learning_progress", name)
    if "ix_lessons_slug" in _indexes(insp, "lessons"):
        op.drop_index("ix_lessons_slug", table_name="lessons")
    if "slug" in _cols(insp, "lessons"):
        op.drop_column("lessons", "slug")
