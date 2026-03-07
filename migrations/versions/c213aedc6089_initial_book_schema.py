"""initial_book_schema

Revision ID: c213aedc6089
Revises: 
Create Date: 2026-03-07 09:42:58.120233

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c213aedc6089'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "book",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("author", sa.String(), nullable=False),
        sa.Column("isbn", sa.String(), nullable=True),
        sa.Column("status", sa.String(length=7), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("notes", sa.String(), nullable=True),
        sa.Column("tags", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("isbn"),
    )
    op.create_index("ix_book_author", "book", ["author"])
    op.create_index("ix_book_title", "book", ["title"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_book_title", table_name="book")
    op.drop_index("ix_book_author", table_name="book")
    op.drop_table("book")
