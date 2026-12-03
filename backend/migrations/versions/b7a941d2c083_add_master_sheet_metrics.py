"""Add raw master-sheet performance metrics.

Revision ID: b7a941d2c083
Revises: a6729c4e6f31
Create Date: 2026-09-15
"""
from alembic import op
import sqlalchemy as sa


revision = 'b7a941d2c083'
down_revision = 'a6729c4e6f31'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'performance_tests',
        sa.Column('master_sheet_metrics', sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_column('performance_tests', 'master_sheet_metrics')
