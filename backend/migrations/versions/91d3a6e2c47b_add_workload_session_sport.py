"""Associate workload sessions with sports.

Revision ID: 91d3a6e2c47b
Revises: 4f7a9c2e1b63
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = '91d3a6e2c47b'
down_revision = '4f7a9c2e1b63'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('workload_sessions') as batch_op:
        batch_op.add_column(sa.Column('sport_id', sa.String(length=50), nullable=True))
        batch_op.create_foreign_key(
            'fk_workload_sessions_sport_id_sports',
            'sports',
            ['sport_id'],
            ['id'],
        )


def downgrade():
    with op.batch_alter_table('workload_sessions') as batch_op:
        batch_op.drop_constraint('fk_workload_sessions_sport_id_sports', type_='foreignkey')
        batch_op.drop_column('sport_id')
