"""Add daily wellness check-in fields and one-entry-per-day constraint.

Revision ID: 4f7a9c2e1b63
Revises: a1b2c3d4e5f6
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = '4f7a9c2e1b63'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('wellness_entries') as batch_op:
        batch_op.add_column(sa.Column('menstrual_cycle', sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column('upper_body_soreness', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('lower_body_soreness', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('non_training_stress', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('fatigue', sa.Integer(), nullable=True))
        batch_op.create_unique_constraint(
            'uq_wellness_athlete_date',
            ['athlete_id', 'date'],
        )


def downgrade():
    with op.batch_alter_table('wellness_entries') as batch_op:
        batch_op.drop_constraint('uq_wellness_athlete_date', type_='unique')
        batch_op.drop_column('fatigue')
        batch_op.drop_column('non_training_stress')
        batch_op.drop_column('lower_body_soreness')
        batch_op.drop_column('upper_body_soreness')
        batch_op.drop_column('menstrual_cycle')
