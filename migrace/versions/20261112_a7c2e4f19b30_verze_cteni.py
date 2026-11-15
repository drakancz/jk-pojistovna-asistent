"""verze čtení u dokumentu: po opravě čtení se běžná PDF přečtou znovu

Revize: a7c2e4f19b30
Předchozí: ddf780676821
Vytvořeno: 2026-11-12

Sloupec dokumenty.verze_cteni. Dokumenty přečtené do teď dostanou 1
(stará verze), start aplikace je pak přečte znovu (app/cteni.py,
precti_zastarale). Jen přidává, nic nemaže.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'a7c2e4f19b30'
down_revision: str | Sequence[str] | None = 'ddf780676821'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        'dokumenty',
        sa.Column('verze_cteni', sa.Integer(), server_default='1', nullable=False),
    )


def downgrade() -> None:
    op.drop_column('dokumenty', 'verze_cteni')
