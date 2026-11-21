"""navrh podpory: návrh odpovědi od AI u dotazu klienta (krok 7B)

Revize: b6d1e9a40c52
Předchozí: f4b2d8e61a37
Vytvořeno: 2026-11-21

Tři nové sloupce, všechny prázdné u starých dotazů. Nic nemaže.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'b6d1e9a40c52'
down_revision: str | Sequence[str] | None = 'f4b2d8e61a37'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('dotazy_podpory', sa.Column('navrh', sa.JSON(), nullable=True))
    op.add_column('dotazy_podpory', sa.Column('navrh_vytvoren', sa.DateTime(timezone=True), nullable=True))
    op.add_column('dotazy_podpory', sa.Column('duvod', sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column('dotazy_podpory', 'duvod')
    op.drop_column('dotazy_podpory', 'navrh_vytvoren')
    op.drop_column('dotazy_podpory', 'navrh')
