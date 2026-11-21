"""odpoved podpory: schválená odpověď, kdo a kdy, přečtení klientem (krok 7C)

Revize: d3a7c5e18f29
Předchozí: b6d1e9a40c52
Vytvořeno: 2026-11-21

Nové sloupce, u starých dotazů prázdné (precteno = false). Nic nemaže.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'd3a7c5e18f29'
down_revision: str | Sequence[str] | None = 'b6d1e9a40c52'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('dotazy_podpory', sa.Column('odpoved', sa.Text(), nullable=True))
    op.add_column('dotazy_podpory', sa.Column('odpovedel_id', sa.Integer(), nullable=True))
    op.add_column('dotazy_podpory', sa.Column('odpovezeno', sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        'dotazy_podpory', sa.Column('precteno', sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.create_foreign_key(
        'dotazy_podpory_odpovedel_id_fkey', 'dotazy_podpory', 'uzivatele', ['odpovedel_id'], ['id'],
        ondelete='RESTRICT',
    )


def downgrade() -> None:
    op.drop_constraint('dotazy_podpory_odpovedel_id_fkey', 'dotazy_podpory', type_='foreignkey')
    op.drop_column('dotazy_podpory', 'precteno')
    op.drop_column('dotazy_podpory', 'odpovezeno')
    op.drop_column('dotazy_podpory', 'odpovedel_id')
    op.drop_column('dotazy_podpory', 'odpoved')
