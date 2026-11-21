"""Zákaznická podpora (fáze 7, kroky 7A–7C): dotazy klientů, fronta a odpovědi.

Oprávnění (Jakub, 21. 11. 2026):
- **Klient** pošle dotaz a vidí **jen své** dotazy (`/podpora`). Cizí dotaz
  = 404 — podmínka je v dotazu do databáze, ne v zobrazení.
- **Pracovník podpory** vidí frontu všech dotazů (`/fronta`) i návrh
  odpovědi od AI (krok 7B, `app/podpora.py`) a odpovídá: návrh upraví
  a odešle (krok 7C, jen jednou). Klient návrh nevidí nikdy, odpověď až
  po odeslání.
- **Administrátor** frontu jen prohlíží, neodpovídá (odeslání 404).
- **Pracovník likvidace** frontu ani stránku Podpora nevidí (404),
  administrátor ani podpora stránku klienta také ne.
- Nepřihlášený je přesměrovaný na přihlášení.

Text dotazu se ukládá (podpora na něj odpovídá později), do historie
(`audit`) jde jen číslo dotazu, nikdy text.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import podpora as navrh_ai
from app import ukazka
from app.bezpecnost import adresa_klienta, csrf_sedi
from app.db import db
from app.modely import (
    DUVODY_BEZ_NAVRHU,
    NAZVY_STAVU_DOTAZU,
    NAZVY_STAVU_DOTAZU_KLIENT,
    Audit,
    DotazPodpory,
    StavDotazu,
)
from app.opravneni import FrontaPodpory, Klient, PracovnikPodpory
from app.sablony import stranka

router = APIRouter()

MAX_DOTAZ = 2000
ZPRAVY = {"odeslano": "Dotaz je odeslaný. Odpověď uvidíte tady, jakmile ji podpora připraví."}
ZPRAVY_FRONTA = {"odeslano": "Odpověď je odeslaná, klient ji teď vidí."}
MAX_ODPOVED = 4000


# --- Klient ------------------------------------------------------------------


def _stranka_klienta(request, sezeni, sezeni_db, status_code: int = 200, **kontext):
    dotazy = sezeni_db.scalars(
        select(DotazPodpory)
        .where(DotazPodpory.klient_id == sezeni.uzivatel_id)
        .order_by(DotazPodpory.vytvoreno.desc(), DotazPodpory.id.desc())
    ).all()
    return stranka(
        request,
        "podpora.html",
        sezeni,
        status_code=status_code,
        dotazy=dotazy,
        max_delka=MAX_DOTAZ,
        NAZVY_STAVU=NAZVY_STAVU_DOTAZU_KLIENT,
        **kontext,
    )


@router.get("/podpora")
def podpora(request: Request, sezeni: Klient, sezeni_db: Annotated[Session, Depends(db)]):
    return _stranka_klienta(request, sezeni, sezeni_db)


@router.post("/podpora")
def posli_dotaz(
    request: Request,
    sezeni: Klient,
    sezeni_db: Annotated[Session, Depends(db)],
    csrf: Annotated[str, Form()] = "",
    text: Annotated[str, Form()] = "",
):
    text = text.strip()
    if not csrf_sedi(sezeni, csrf):
        return _stranka_klienta(request, sezeni, sezeni_db, text=text[:MAX_DOTAZ])
    if not text:
        return _stranka_klienta(request, sezeni, sezeni_db, 400, text="", chyba="Napište, s čím potřebujete pomoct.")
    if len(text) > MAX_DOTAZ:
        return _stranka_klienta(
            request, sezeni, sezeni_db, 400, text=text[:MAX_DOTAZ],
            chyba=f"Dotaz je moc dlouhý — nejvýš {MAX_DOTAZ} znaků.",
        )
    dotaz = DotazPodpory(klient_id=sezeni.uzivatel_id, text=text)
    sezeni_db.add(dotaz)
    sezeni_db.flush()
    sezeni_db.add(Audit(uzivatel_id=sezeni.uzivatel_id, akce="podpora_dotaz", podrobnosti={"dotaz_id": dotaz.id}))
    sezeni_db.commit()
    # Krok 7B: dotaz je uložený, teď návrh od AI (jen z dokumentů klienta).
    # V ukázce se limit počítá na návštěvníka, jako u asistenta.
    navstevnik = ukazka.otisk_navstevnika(adresa_klienta(request)) if ukazka.je_ukazka() else None
    navrh_ai.navrhni(sezeni_db, dotaz, sezeni.uzivatel, navstevnik)
    sezeni_db.commit()
    return RedirectResponse(f"/podpora/{dotaz.id}?zprava=odeslano", status_code=303)


@router.get("/podpora/{dotaz_id}")
def dotaz_klienta(
    request: Request, dotaz_id: int, sezeni: Klient, sezeni_db: Annotated[Session, Depends(db)]
):
    # Jen vlastní dotaz — cizí se z databáze vůbec nenačte.
    dotaz = sezeni_db.scalar(
        select(DotazPodpory).where(DotazPodpory.id == dotaz_id, DotazPodpory.klient_id == sezeni.uzivatel_id)
    )
    if dotaz is None:
        raise HTTPException(status_code=404)
    # Krok 7C: otevřením odpovědi zmizí značka „Nová odpověď“.
    if dotaz.stav == StavDotazu.ODPOVEZENO and not dotaz.precteno:
        dotaz.precteno = True
        sezeni_db.commit()
    return stranka(
        request,
        "podpora_detail.html",
        sezeni,
        dotaz=dotaz,
        NAZVY_STAVU=NAZVY_STAVU_DOTAZU_KLIENT,
        zprava=ZPRAVY.get(request.query_params.get("zprava", "")),
    )


# --- Fronta pro podporu a administrátora ---------------------------------------


@router.get("/fronta")
def fronta(request: Request, sezeni: FrontaPodpory, sezeni_db: Annotated[Session, Depends(db)]):
    # Nesmyslný filtr v adrese stránku neshodí — ukáže se celá fronta.
    try:
        filtr = StavDotazu(request.query_params.get("stav", ""))
    except ValueError:
        filtr = None
    pocty = dict(
        sezeni_db.execute(select(DotazPodpory.stav, func.count()).group_by(DotazPodpory.stav)).all()
    )
    dotaz = select(DotazPodpory).order_by(DotazPodpory.vytvoreno.desc(), DotazPodpory.id.desc()).limit(200)
    if filtr is not None:
        dotaz = dotaz.where(DotazPodpory.stav == filtr)
    return stranka(
        request,
        "fronta.html",
        sezeni,
        dotazy=sezeni_db.scalars(dotaz).all(),
        filtr=filtr,
        pocty={s: pocty.get(s, 0) for s in StavDotazu},
        celkem=sum(pocty.values()),
        NAZVY_STAVU=NAZVY_STAVU_DOTAZU,
        DUVODY=DUVODY_BEZ_NAVRHU,
    )


@router.get("/fronta/kvalita")
def kvalita(request: Request, sezeni: FrontaPodpory, sezeni_db: Annotated[Session, Depends(db)]):
    """Krok 7D: přehled kvality — jak pracovníci naložili s návrhy AI
    a jak rychle odpovídají. Vidí podpora a administrátor jako frontu
    (Jakub, 21. 11. 2026: administrátor přehled jen prohlíží); likvidace
    a klient 404. Jen souhrnná čísla, nic o klientech."""
    return stranka(
        request,
        "kvalita.html",
        sezeni,
        p=navrh_ai.prehled_kvality(sezeni_db),
        NAZVY_ZPUSOBU=navrh_ai.NAZVY_ZPUSOBU,
        DUVODY=DUVODY_BEZ_NAVRHU,
    )


def _detail_ve_fronte(request, sezeni, dotaz: DotazPodpory, status_code: int = 200, **kontext):
    kontext.setdefault("odpoved", navrh_ai.text_navrhu(dotaz.navrh))
    return stranka(
        request,
        "fronta_detail.html",
        sezeni,
        status_code=status_code,
        dotaz=dotaz,
        max_odpoved=MAX_ODPOVED,
        zpusob=navrh_ai.zpusob_odpovedi(dotaz),
        NAZVY_ZPUSOBU=navrh_ai.NAZVY_ZPUSOBU,
        NAZVY_STAVU=NAZVY_STAVU_DOTAZU,
        DUVODY=DUVODY_BEZ_NAVRHU,
        **kontext,
    )


@router.get("/fronta/{dotaz_id}")
def dotaz_ve_fronte(
    request: Request, dotaz_id: int, sezeni: FrontaPodpory, sezeni_db: Annotated[Session, Depends(db)]
):
    dotaz = sezeni_db.get(DotazPodpory, dotaz_id)
    if dotaz is None:
        raise HTTPException(status_code=404)
    return _detail_ve_fronte(
        request, sezeni, dotaz, zprava=ZPRAVY_FRONTA.get(request.query_params.get("zprava", ""))
    )


@router.post("/fronta/{dotaz_id}/odpovedet")
def odpovedet(
    request: Request,
    dotaz_id: int,
    sezeni: PracovnikPodpory,
    sezeni_db: Annotated[Session, Depends(db)],
    csrf: Annotated[str, Form()] = "",
    odpoved: Annotated[str, Form()] = "",
):
    """Krok 7C: pracovník podpory upravený návrh schválí a odešle klientovi.
    Administrátor ani nikdo jiný (404). Odpovědět jde jen jednou."""
    dotaz = sezeni_db.get(DotazPodpory, dotaz_id)
    if dotaz is None:
        raise HTTPException(status_code=404)
    odpoved = odpoved.strip()
    if not csrf_sedi(sezeni, csrf):
        return _detail_ve_fronte(request, sezeni, dotaz, odpoved=odpoved[:MAX_ODPOVED])
    if not odpoved:
        return _detail_ve_fronte(request, sezeni, dotaz, 400, odpoved="", chyba="Napište odpověď pro klienta.")
    if len(odpoved) > MAX_ODPOVED:
        return _detail_ve_fronte(
            request, sezeni, dotaz, 400, odpoved=odpoved[:MAX_ODPOVED],
            chyba=f"Odpověď je moc dlouhá — nejvýš {MAX_ODPOVED} znaků.",
        )
    # Podmíněný zápis: dva pracovníci najednou neodešlou dvě odpovědi.
    zapsano = sezeni_db.execute(
        update(DotazPodpory)
        .where(DotazPodpory.id == dotaz_id, DotazPodpory.stav != StavDotazu.ODPOVEZENO)
        .values(
            odpoved=odpoved,
            odpovedel_id=sezeni.uzivatel_id,
            odpovezeno=func.now(),
            stav=StavDotazu.ODPOVEZENO,
            precteno=False,
        )
    ).rowcount
    if not zapsano:
        sezeni_db.rollback()
        return _detail_ve_fronte(
            request, sezeni, dotaz, 409, chyba="Na dotaz už odpověď odešla, podruhé ji poslat nejde."
        )
    sezeni_db.add(Audit(uzivatel_id=sezeni.uzivatel_id, akce="podpora_odpoved", podrobnosti={"dotaz_id": dotaz_id}))
    sezeni_db.commit()
    return RedirectResponse(f"/fronta/{dotaz_id}?zprava=odeslano", status_code=303)
