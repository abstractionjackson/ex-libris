"""add_cover_image_url_to_book

Revision ID: 040d34e0fd4c
Revises: e15144f11291
Create Date: 2026-03-08 15:40:06.443765

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '040d34e0fd4c'
down_revision: Union[str, Sequence[str], None] = 'e15144f11291'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('book', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cover_image_url', sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('book', schema=None) as batch_op:
        batch_op.drop_column('cover_image_url')
