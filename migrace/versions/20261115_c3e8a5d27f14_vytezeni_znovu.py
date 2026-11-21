"""vytěžení znovu: hlášení, kterým AI vrátila chybu před opravou z 10. 11.

Revize: c3e8a5d27f14
Předchozí: a7c2e4f19b30
Vytvořeno: 2026-11-15

Na serveru spadlo vytěžení všech hlášení na chybě 400 (příliš složité
schéma odpovědi, opraveno 10. 11.). Start aplikace dokončuje jen čekající
vytěžení, chybná ne — proto na nich zůstala stará chyba. Migrace je jednou
vrátí do „čeká“ a start je vytěží znovu (app/vytezeni.py,
naplanuj_cekajici). Jen hlášení s chybou od služby AI, na která člověk
nesáhl; nic nemaže.
"""

from collections.abc import Sequence

from alembic import op


revision: str = 'c3e8a5d27f14'
down_revision: str | Sequence[str] | None = 'a7c2e4f19b30'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "UPDATE vytezeni SET stav = 'CEKA', chyba = NULL "
        "WHERE stav = 'CHYBA' AND udaje IS NULL "
        "AND chyba LIKE 'Služba AI vrátila chybu%'"
    )


def downgrade() -> None:
    # Návrat nemá smysl — chybu by šlo jen vymyslet.
    pass
