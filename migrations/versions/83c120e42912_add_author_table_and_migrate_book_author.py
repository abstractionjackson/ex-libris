"""add_author_table_and_migrate_book_author

Revision ID: 83c120e42912
Revises: f0609e22014a
Create Date: 2026-03-07 10:30:30.053194

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "83c120e42912"
down_revision: Union[str, Sequence[str], None] = "f0609e22014a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. Create the author table.
    op.create_table(
        "author",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("last_name", sa.String(), nullable=False),
        sa.Column("first_name", sa.String(), nullable=True),
        sa.Column("middle_name", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("last_name", "first_name", "middle_name", name="uq_author_name"),
    )
    op.create_index("ix_author_last_name", "author", ["last_name"])

    # 2. Add author_id column to book (nullable; no FK constraint for SQLite compat).
    op.add_column("book", sa.Column("author_id", sa.Integer(), nullable=True))

    # 3. Migrate existing author strings → author rows → book.author_id.
    conn = op.get_bind()
    from nameparser import HumanName  # noqa: PLC0415

    rows = conn.execute(
        sa.text("SELECT id, author FROM book WHERE author IS NOT NULL")
    ).fetchall()
    author_cache: dict[tuple[str, str | None, str | None], int] = {}

    for book_id, author_name in rows:
        n = HumanName(author_name)
        last: str = (n.last or author_name).strip()
        first: str | None = n.first.strip() or None
        middle: str | None = n.middle.strip() or None
        key = (last, first, middle)

        if key not in author_cache:
            conn.execute(
                sa.text(
                    "INSERT INTO author (last_name, first_name, middle_name) "
                    "VALUES (:l, :f, :m)"
                ),
                {"l": last, "f": first, "m": middle},
            )
            author_id: int = conn.execute(
                sa.text("SELECT last_insert_rowid()")
            ).scalar()
            author_cache[key] = author_id

        conn.execute(
            sa.text("UPDATE book SET author_id = :aid WHERE id = :bid"),
            {"aid": author_cache[key], "bid": book_id},
        )

    # 4. Drop the author column (drop its index first; batch mode rebuilds the SQLite table).
    with op.batch_alter_table("book") as batch_op:
        batch_op.drop_index("ix_book_author")
        batch_op.drop_column("author")


def downgrade() -> None:
    """Downgrade schema."""
    # 1. Re-add the author string column.
    with op.batch_alter_table("book") as batch_op:
        batch_op.add_column(sa.Column("author", sa.String(), nullable=True))

    # 2. Reconstruct author strings from the author table.
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT b.id, a.first_name, a.middle_name, a.last_name "
            "FROM book b JOIN author a ON b.author_id = a.id"
        )
    ).fetchall()
    for book_id, first, middle, last in rows:
        parts = [p for p in (first, middle, last) if p]
        conn.execute(
            sa.text("UPDATE book SET author = :a WHERE id = :bid"),
            {"a": " ".join(parts), "bid": book_id},
        )

    # 3. Drop author_id and the author table.
    with op.batch_alter_table("book") as batch_op:
        batch_op.drop_column("author_id")
    op.drop_index("ix_author_last_name", table_name="author")
    op.drop_table("author")

