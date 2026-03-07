"""add_published_year_and_page_count_to_book

Revision ID: f0609e22014a
Revises: 75389e620baf
Create Date: 2026-03-07 10:14:35.554338

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f0609e22014a'
down_revision: Union[str, Sequence[str], None] = '75389e620baf'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("book", sa.Column("published_year", sa.Integer(), nullable=True))
    op.add_column("book", sa.Column("page_count", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("book", "page_count")
    op.drop_column("book", "published_year")
