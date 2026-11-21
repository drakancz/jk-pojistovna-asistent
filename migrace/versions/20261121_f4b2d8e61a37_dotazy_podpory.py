"""dotazy podpory: role Pracovník podpory a tabulka dotazů klientů (krok 7A)

Revize: f4b2d8e61a37
Předchozí: c3e8a5d27f14
Vytvořeno: 2026-11-21

Zákaznická podpora (fáze 7, plán schválen Jakubem 21. 11. 2026): klient
pošle dotaz, pracovník podpory ho vyřídí. Nic nemaže.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = 'f4b2d8e61a37'
down_revision: str | Sequence[str] | None = 'c3e8a5d27f14'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Novou hodnotu výčtu nejde v téže transakci použít — tady se jen přidá.
    op.execute("ALTER TYPE role ADD VALUE IF NOT EXISTS 'PODPORA'")
    stav = postgresql.ENUM('NOVY', 'POTREBUJE_CLOVEKA', 'ODPOVEZENO', name='stav_dotazu')
    stav.create(op.get_bind())
    op.create_table('dotazy_podpory',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('klient_id', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('stav', postgresql.ENUM(name='stav_dotazu', create_type=False), server_default='NOVY', nullable=False),
    sa.Column('vytvoreno', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['klient_id'], ['uzivatele.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_dotazy_podpory_klient_id'), 'dotazy_podpory', ['klient_id'], unique=False)
    op.create_index('ix_dotazy_podpory_stav_vytvoreno', 'dotazy_podpory', ['stav', 'vytvoreno'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_dotazy_podpory_stav_vytvoreno', table_name='dotazy_podpory')
    op.drop_index(op.f('ix_dotazy_podpory_klient_id'), table_name='dotazy_podpory')
    op.drop_table('dotazy_podpory')
    op.execute("DROP TYPE stav_dotazu")
    # Hodnotu PODPORA z výčtu role Postgres odebrat neumí; nevadí.
