"""Add role enum column to User

Revision ID: 2b7c4d8e9f1a
Revises: fe56fa70289e
Create Date: 2026-11-30 12:15:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2b7c4d8e9f1a'
down_revision = 'fe56fa70289e'
branch_labels = None
depends_on = None


def upgrade():
    # Add role column with default 'USER'
    op.add_column(
        'user',
        sa.Column('role', sa.String(length=20), server_default='USER', nullable=False)
    )
    # Automatically backfill existing superusers to ADMIN
    op.execute("UPDATE \"user\" SET role = 'ADMIN' WHERE is_superuser = true")


def downgrade():
    op.drop_column('user', 'role')
