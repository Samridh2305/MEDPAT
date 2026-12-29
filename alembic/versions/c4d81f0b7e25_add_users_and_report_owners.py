"""add users, sign-in sessions and report owners

Revision ID: c4d81f0b7e25
Revises: a36701d96fe4
Create Date: 2026-12-29 17:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c4d81f0b7e25'
down_revision: Union[str, Sequence[str], None] = 'a36701d96fe4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('users',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
    sa.PrimaryKeyConstraint('user_id'),
    sa.UniqueConstraint('email', name='uq_users_email')
    )
    op.create_table('user_sessions',
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], ),
    sa.PrimaryKeyConstraint('token_hash')
    )
    # Reports saved before accounts existed have no owner, so nobody can open
    # them. Batch mode, because SQLite cannot add a foreign key in place.
    with op.batch_alter_table('reports') as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.Uuid(), nullable=True))
        batch_op.create_foreign_key('fk_reports_user_id', 'users', ['user_id'], ['user_id'])
        batch_op.create_index('ix_reports_user_id', ['user_id'])


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('reports') as batch_op:
        batch_op.drop_index('ix_reports_user_id')
        batch_op.drop_constraint('fk_reports_user_id', type_='foreignkey')
        batch_op.drop_column('user_id')
    op.drop_table('user_sessions')
    op.drop_table('users')
