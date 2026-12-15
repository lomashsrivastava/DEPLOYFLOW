"""phase7b_infra_action_destroy_check

Revision ID: 0ffa73333e94
Revises: 55a7a8cdad1f
Create Date: 2026-12-15 04:07:21.714067

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0ffa73333e94'
down_revision: Union[str, None] = '55a7a8cdad1f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
