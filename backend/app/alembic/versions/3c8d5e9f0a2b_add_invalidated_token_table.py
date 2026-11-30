"""Add invalidated token table for JWT blacklist revocation (Solution 3 / Devteria)

Revision ID: 3c8d5e9f0a2b
Revises: 2b7c4d8e9f1a
Create Date: 2026-11-30 13:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3c8d5e9f0a2b'
down_revision = '2b7c4d8e9f1a'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'invalidatedtoken',
        sa.Column('id', sa.String(length=64), primary_key=True, nullable=False),
        sa.Column('expiry_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table('invalidatedtoken')
