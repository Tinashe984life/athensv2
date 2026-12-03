"""Expand imported performance norm dimensions.

Revision ID: a6729c4e6f31
Revises: 62b8c19d4e02
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = 'a6729c4e6f31'
down_revision = '62b8c19d4e02'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('normative_benchmarks', sa.Column('age_min', sa.Integer(), nullable=True))
    op.add_column('normative_benchmarks', sa.Column('age_max', sa.Integer(), nullable=True))
    op.add_column('normative_benchmarks', sa.Column('gender', sa.String(length=20), nullable=True))
    op.add_column('normative_benchmarks', sa.Column('sport', sa.String(length=100), nullable=True))
    op.add_column('normative_benchmarks', sa.Column('direction', sa.String(length=10), nullable=True))


def downgrade():
    op.drop_column('normative_benchmarks', 'direction')
    op.drop_column('normative_benchmarks', 'sport')
    op.drop_column('normative_benchmarks', 'gender')
    op.drop_column('normative_benchmarks', 'age_max')
    op.drop_column('normative_benchmarks', 'age_min')
