"""structured open dates

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


# Plain ADD COLUMN, not batch mode: on SQLite, batch mode drops and rebuilds the table, which fails
# while show requests point at it. The defaults fill in dates posted before this change.
def upgrade() -> None:
    op.add_column('open_dates', sa.Column('genres', sa.String(300), nullable=False, server_default=''))
    op.add_column('open_dates', sa.Column('pay_type', sa.String(20), nullable=False, server_default=''))
    op.add_column('open_dates', sa.Column('pay_amount', sa.Integer(), nullable=True))
    op.add_column('open_dates', sa.Column('set_minutes', sa.Integer(), nullable=True))
    op.add_column('open_dates', sa.Column('start_time', sa.Time(), nullable=True))
    op.add_column('open_dates', sa.Column('ages', sa.String(20), nullable=False, server_default=''))


def downgrade() -> None:
    for name in ('ages', 'start_time', 'set_minutes', 'pay_amount', 'pay_type', 'genres'):
        op.drop_column('open_dates', name)
