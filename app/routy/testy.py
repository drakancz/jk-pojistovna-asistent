"""Jen pro testy: opakované čtení po aktualizaci bez restartu serveru.

Router se připojí jen s `TEST_CTENI_ZASTARALE=1` (testovací server v
`compose.yaml`); na Railway se nezadává, adresa tam neexistuje.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Form
from sqlalchemy import update
from sqlalchemy.orm import Session

from app import cteni
from app.db import db
from app.modely import Dokument
from app.opravneni import Administrator

router = APIRouter()


@router.post("/_test/cteni-zastarale", include_in_schema=False)
def cteni_zastarale(
    _: Administrator,
    sezeni_db: Annotated[Session, Depends(db)],
    dokument_id: Annotated[int | None, Form()] = None,
) -> dict:
    """Volitelně označí dokument jako přečtený starou verzí, pak pustí totéž,
    co start aplikace. Vrací id dokumentů předaných ke čtení."""
    if dokument_id is not None:
        sezeni_db.execute(update(Dokument).where(Dokument.id == dokument_id).values(verze_cteni=1))
        sezeni_db.commit()
    return {"znovu": cteni.precti_zastarale()}
