"""add_open_library_url_to_book

Revision ID: 75389e620baf
Revises: c213aedc6089
Create Date: 2026-03-07 09:42:58.287781

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '75389e620baf'
down_revision: Union[str, Sequence[str], None] = 'c213aedc6089'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("book", sa.Column("open_library_url", sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("book", "open_library_url")
