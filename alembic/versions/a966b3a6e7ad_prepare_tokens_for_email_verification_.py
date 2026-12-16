"""prepare tokens for email verification codes

Revision ID: a966b3a6e7ad
Revises: 84ceab46f0d5
Create Date: 2026-12-16 15:46:29.930428

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a966b3a6e7ad'
down_revision: Union[str, Sequence[str], None] = '84ceab46f0d5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "auth_action_tokens",
        sa.Column(
            "failed_attempts",
            sa.Integer(),
            nullable = False,
            server_default="0",

        ),
    )
    op.drop_constraint(
        "auth_action_tokens_token_hash_key",
        "auth_action_tokens",
        type_="unique",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.create_unique_constraint(
        "auth_action_tokens_token_hash_key",
        "auth_action_tokens",
        ["token_hash"],
    )
    op.drop_column(
        "auth_action_tokens", 
        "failed_attempts"
    )
    
