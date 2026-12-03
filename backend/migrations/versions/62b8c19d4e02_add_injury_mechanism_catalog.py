"""Add an admin-managed injury mechanism catalog.

Revision ID: 62b8c19d4e02
Revises: 91d3a6e2c47b
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = '62b8c19d4e02'
down_revision = '91d3a6e2c47b'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'injury_mechanisms',
        sa.Column('id', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name'),
    )


def downgrade():
    op.drop_table('injury_mechanisms')
