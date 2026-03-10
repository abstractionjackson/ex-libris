"""add_tag_table_and_category_fk_to_book

Revision ID: eaf5be2feb81
Revises: fdf213f8bfb6
Create Date: 2026-03-09 12:43:28.937974

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'eaf5be2feb81'
down_revision: Union[str, Sequence[str], None] = 'fdf213f8bfb6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create tag table
    op.create_table(
        'tag',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tag_name', 'tag', ['name'], unique=True)

    # Create booktag link table
    op.create_table(
        'booktag',
        sa.Column('book_id', sa.Integer(), nullable=False),
        sa.Column('tag_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['book_id'], ['book.id']),
        sa.ForeignKeyConstraint(['tag_id'], ['tag.id']),
        sa.PrimaryKeyConstraint('book_id', 'tag_id'),
    )

    # Migrate existing comma-separated tags to tag/booktag rows
    conn = op.get_bind()
    books = conn.execute(sa.text("SELECT id, tags FROM book WHERE tags IS NOT NULL AND tags != ''")).fetchall()
    for book_id, tags_str in books:
        for raw in tags_str.split(','):
            name = raw.strip()
            if not name:
                continue
            existing = conn.execute(sa.text("SELECT id FROM tag WHERE name = :n"), {"n": name}).fetchone()
            if existing:
                tag_id = existing[0]
            else:
                result = conn.execute(sa.text("INSERT INTO tag (name) VALUES (:n)"), {"n": name})
                tag_id = result.lastrowid
            conn.execute(
                sa.text("INSERT OR IGNORE INTO booktag (book_id, tag_id) VALUES (:b, :t)"),
                {"b": book_id, "t": tag_id},
            )

    # Add category_id FK to book and drop old tags text column
    conn.execute(sa.text("PRAGMA foreign_keys = OFF"))
    with op.batch_alter_table('book') as batch_op:
        batch_op.add_column(sa.Column('category_id', sa.Integer(), nullable=True))
        batch_op.create_index('ix_book_category_id', ['category_id'], unique=False)
        batch_op.drop_column('tags')
    conn.execute(sa.text("PRAGMA foreign_keys = ON"))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('book') as batch_op:
        batch_op.drop_constraint('fk_book_category', type_='foreignkey')
        batch_op.drop_index('ix_book_category_id')
        batch_op.drop_column('category_id')
        batch_op.add_column(sa.Column('tags', sa.String(), nullable=True))

    op.drop_table('booktag')
    op.drop_index('ix_tag_name', table_name='tag')
    op.drop_table('tag')
