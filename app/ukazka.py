"""Živá ukázka pro zájemce (krok 6A, rozhodnutí Jakuba 8. 11. 2026).

Zapíná se proměnnou `UKAZKA=1` (nastavuje Jakub na Railway). Bez ní se
aplikace chová přesně jako dřív — doma, v testech i jinde.

- **Čtyři ukázkové účty se známým heslem** (jeden za každou roli), vypsané
  na přihlašovací stránce. Heslo je veřejné **schválně** — vědomá výjimka
  z pravidla o tajemstvích: bez `UKAZKA=1` účty nevzniknou (zakládá je jen
  `obnov()`, která jinde odmítne běžet) a data ukázky jsou vymyšlená.
- **Jen prohlížení dokumentů:** nahrávání, mazání, „Přečíst znovu“
  a „Vytěžit znovu“ se odmítnou na serveru (`BLOKOVANO`) — stálo by to
  peníze za AI a jeden návštěvník by ukázku změnil ostatním. Opravy
  vytěžených údajů (likvidace) zůstávají, noc je vrátí.
- **Limit asistenta na návštěvníka** (10 otázek denně z jedné adresy,
  celkem 100), ne na sdílený účet. Ukládá se jen otisk adresy s dnem.
- **Obnova nejvýš jednou za pražský den:** při startu serveru
  (`python -m app.prikazy obnov-ukazku` ve `start.sh`) a při prvním
  požadavku nového dne (middleware v `app/main.py`). Služba se uspává,
  takže zvláštní plánovač na Railway není potřeba. Vrátí opravy
  vytěžených údajů do stavu návrhu AI, smaže historii, dotazy na AI,
  neúspěšná přihlášení a všechna sezení a nastaví heslo ukázkových účtů.
  Dokumenty a jejich přečtený text zůstávají — OCR se znovu neplatí.
- **Ukázková fronta podpory (krok 7E, Jakub 21. 11. 2026):** obnova
  založí pár dotazů klientů (`UKAZKOVE_DOTAZY`) a na pozadí k nim
  **opravdu AI** připraví návrhy (`dopln_navrhy()`; kolem pěti otázek na
  Claude za noc). Některé dotazy rovnou „odpoví“ ukázkový pracovník
  podpory, ať přehled kvality není prázdný. Návštěvník v roli podpory
  smí odpovídat a návštěvník v roli klienta posílat dotazy — ostatní je
  uvidí do noci, noc je smaže.
"""

import hashlib
import logging
import threading
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select, text, update

from app.bezpecnost import otisk_hesla, over_heslo, sjednot_email
from app.db import nove_sezeni
from app.modely import (
    Audit,
    Dokument,
    DotazAi,
    DotazPodpory,
    NeuspesnePrihlaseni,
    Role,
    Sezeni,
    StavDotazu,
    UkazkaStav,
    Uzivatel,
    Vytezeni,
)
from app.nastaveni import nastaveni

log = logging.getLogger(__name__)

PRAHA = ZoneInfo("Europe/Prague")
ZAMEK_OBNOVY = 6_011_001  # pg_advisory_xact_lock — obnova jen jednou naráz

# Veřejné heslo ukázkových účtů (viz výš, proč smí být v kódu).
HESLO = "ukazka-JK-2026"

BLOKOVANO = (
    "V ukázce se dokumenty nenahrávají, nemažou ani znovu nečtou a nevytěžují — "
    "stálo by to peníze za AI a ukázku by to změnilo ostatním návštěvníkům."
)


@dataclass(frozen=True)
class UkazkovyUcet:
    email: str
    jmeno: str
    role: Role
    popis: str  # co si v roli vyzkoušet (na přihlašovací stránce)


UCTY = (
    UkazkovyUcet(
        "ukazka-admin@jk-pojistovna.test",
        "Host (administrátor)",
        Role.ADMIN,
        "dokumenty, přečtený text a přesnost AI u hlášení",
    ),
    UkazkovyUcet(
        "ukazka-likvidace@jk-pojistovna.test",
        "Host (likvidace)",
        Role.LIKVIDACE,
        "hlášení škody: kontrola a oprava údajů vytěžených AI",
    ),
    # Klientka z ukázkových dokumentů — smlouvy 1001–1003 jsou její.
    UkazkovyUcet(
        "petra.mala@jk-pojistovna.test",
        "Petra Malá",
        Role.KLIENT,
        "asistent odpovídá jen z podmínek a vlastních smluv; dotaz na podporu",
    ),
    UkazkovyUcet(
        "ukazka-podpora@jk-pojistovna.test",
        "Host (podpora)",
        Role.PODPORA,
        "fronta dotazů klientů: návrh odpovědi od AI zkontrolovat, upravit a odeslat",
    ),
)
EMAIL_PODPORY = UCTY[3].email
TOMAS = "tomas.benes@jk-pojistovna.test"  # druhý klient z dokumentů (smlouvy 1004, 1005)


@dataclass(frozen=True)
class UkazkovyDotaz:
    """Dotaz klienta, který noční obnova vrátí do fronty podpory (krok 7E).

    `zpusob`: `ceka` = čeká na pracovníka podpory, `upraveno` = ukázkový
    pracovník odeslal návrh AI s pozdravem, podpisem a případným dovětkem
    `odpoved` (až když návrh od AI je), `od_nuly` = odpověď napsal člověk
    sám (`odpoved`). „Beze změny“ ukázka schválně nemá: návrh, který nikdo
    nečetl, se klientovi neposílá ani v ukázce (Jakub, 21. 11. 2026);
    beze změny si odešle návštěvník sám."""

    email: str
    text: str
    pred_hodinami: float
    zpusob: str = "ceka"
    odpoved: str = ""
    za_minut: int = 0
    precteno: bool = True


UKAZKOVE_DOTAZY = (
    UkazkovyDotaz(
        TOMAS,
        "Dobrý den, v sobotu večer mi na silnici vběhla srna. Strhl jsem volant, srnu jsem netrefil, "
        "ale narazil jsem do stromu. Zaplatíte mi opravu auta?",
        1.5,
    ),
    UkazkovyDotaz(
        "petra.mala@jk-pojistovna.test",
        "Soused nad námi nechal puštěnou pračku a v kuchyni nám teče voda ze stropu. "
        "Kryje to moje pojištění domácnosti a co mám teď udělat?",
        3,
    ),
    UkazkovyDotaz(
        TOMAS,
        "Do kdy nejpozději můžu vypovědět pojištění auta, aby skončilo na konci pojistného roku?",
        5,
    ),
    UkazkovyDotaz(
        "petra.mala@jk-pojistovna.test",
        "Dobrý den, prasklo mi čelní sklo na Octavii od kamínku. Kolik zaplatím ze svého?",
        26,
        zpusob="upraveno",
        za_minut=18,
        precteno=False,  # Petra uvidí značku „Nová odpověď“
    ),
    UkazkovyDotaz(
        "petra.mala@jk-pojistovna.test",
        "V prosinci jedu lyžovat do Rakouska. Platí moje cestovní pojištění i na sjezdovce?",
        30,
        zpusob="upraveno",
        odpoved="Přejeme Vám krásnou a bezpečnou dovolenou na horách.",
        za_minut=42,
    ),
    UkazkovyDotaz(
        TOMAS,
        "Dobrý den, můžu se na pobočce zastavit i v sobotu dopoledne?",
        49,
        zpusob="od_nuly",
        odpoved="Dobrý den, v sobotu jsou otevřené jen vybrané pobočky. Napište nám prosím, "
        "kterou pobočku máte nejblíž, a my Vám pošleme otevírací dobu a domluvíme termín.",
        za_minut=65,
    ),
)
_VZORY = {d.text: d for d in UKAZKOVE_DOTAZY}
_zamek_navrhu = threading.Lock()

_overeno_dne: date | None = None


def je_ukazka() -> bool:
    return nastaveni().ukazka


def dnes() -> date:
    return datetime.now(PRAHA).date()


def otisk_navstevnika(adresa: str) -> str:
    """Otisk adresy pro limit na návštěvníka — se dnem, aby se adresa nedala
    vyčíst ani spojit přes více dní. Adresa sama se neukládá."""
    return hashlib.sha256(f"{dnes().isoformat()}|{adresa}".encode()).hexdigest()


def _ucty(db) -> None:
    """Založí ukázkové účty, nebo jim vrátí jméno, roli a známé heslo."""
    for ucet in UCTY:
        uzivatel = db.scalar(select(Uzivatel).where(Uzivatel.email == sjednot_email(ucet.email)))
        if uzivatel is None:
            uzivatel = Uzivatel(email=sjednot_email(ucet.email), jmeno=ucet.jmeno, role=ucet.role, otisk_hesla="")
            db.add(uzivatel)
        uzivatel.jmeno = ucet.jmeno
        uzivatel.role = ucet.role
        if not over_heslo(uzivatel, HESLO):
            uzivatel.otisk_hesla = otisk_hesla(HESLO)
    db.flush()


def obnov(vynutit: bool = False) -> bool:
    """Vrátí ukázku do výchozího stavu. Vrátí True, když obnova proběhla,
    False, když už dnes proběhla. Mimo ukázkový režim odmítne.

    Když chybí některý ukázkový účet (nová role po nasazení — Pracovník
    podpory 21. 11. 2026), obnoví i podruhé za den: jinak by tlačítko
    „Vyzkoušet jako …“ do noci nefungovalo."""
    global _overeno_dne
    if not je_ukazka():
        raise RuntimeError("Obnova ukázky běží jen s UKAZKA=1.")
    den = dnes()
    with nove_sezeni() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(:z)"), {"z": ZAMEK_OBNOVY})
        stav = db.get(UkazkaStav, 1)
        ucty = db.scalar(
            select(func.count()).where(Uzivatel.email.in_([sjednot_email(u.email) for u in UCTY]))
        )
        if stav is not None and stav.posledni_obnova == den and not vynutit and ucty == len(UCTY):
            db.rollback()
            _overeno_dne = den
            return False
        _ucty(db)
        # Opravy a potvrzení likvidace pryč — zůstává návrh AI (OCR ani
        # vytěžení se znovu neplatí). Vyšší verze zneplatní otevřené formuláře.
        db.execute(
            update(Vytezeni)
            .where(Vytezeni.udaje.is_not(None) | Vytezeni.potvrzeno.is_not(None))
            .values(udaje=None, potvrzeno=None, potvrdil_id=None, verze=Vytezeni.verze + 1)
        )
        # Dotazy na podporu (krok 7A) posílají návštěvníci — noc je smaže.
        for tabulka in (Audit, DotazAi, DotazPodpory, NeuspesnePrihlaseni, Sezeni):
            db.execute(delete(tabulka))
        _dotazy(db)
        db.add(Audit(uzivatel_id=None, akce="ukazka_obnovena", podrobnosti={}))
        if stav is None:
            db.add(UkazkaStav(id=1, posledni_obnova=den))
        else:
            stav.posledni_obnova = den
        db.commit()
    _overeno_dne = den
    return True


def _dotazy(db) -> None:
    """Založí ukázkové dotazy na podporu (krok 7E). Odpověď „od nuly“ hned,
    ostatní čekají na návrh od AI (`dopln_navrhy()` na pozadí). Klient,
    který ještě neexistuje (první start před nahráním dokumentů), se
    přeskočí — `obnov-ukazku` pak obnovu zopakuje."""
    podpora = db.scalar(select(Uzivatel).where(Uzivatel.email == sjednot_email(EMAIL_PODPORY)))
    ted = datetime.now(UTC)
    for vzor in UKAZKOVE_DOTAZY:
        klient = db.scalar(select(Uzivatel).where(Uzivatel.email == sjednot_email(vzor.email)))
        if klient is None or klient.role != Role.KLIENT:
            continue
        dotaz = DotazPodpory(klient_id=klient.id, text=vzor.text, vytvoreno=ted - timedelta(hours=vzor.pred_hodinami))
        if vzor.zpusob == "od_nuly" and podpora is not None:
            dotaz.stav = StavDotazu.ODPOVEZENO
            dotaz.odpoved = vzor.odpoved
            dotaz.odpovedel_id = podpora.id
            dotaz.odpovezeno = dotaz.vytvoreno + timedelta(minutes=vzor.za_minut)
            dotaz.precteno = vzor.precteno
        db.add(dotaz)
    db.flush()


PODPIS = "S pozdravem\nZákaznická podpora JK pojišťovny"


def upravena_odpoved(navrh: str, dovetek: str = "") -> str:
    """Co by s návrhem udělal pracovník: pozdrav (když chybí), dovětek, podpis."""
    casti = [navrh if navrh.lower().startswith("dobrý den") else f"Dobrý den,\n\n{navrh}"]
    if dovetek:
        casti.append(dovetek)
    casti.append(PODPIS)
    return "\n\n".join(casti)


def dopln_navrhy() -> int:
    """Na pozadí po obnově a po startu: k ukázkovým dotazům bez návrhu
    připraví návrh od AI (stejně jako u dotazu klienta — jen z dokumentů
    toho klienta, v limitu jeho účtu) a u vybraných odešle odpověď za
    ukázkového pracovníka podpory. Vrátí počet zpracovaných dotazů.
    Jen ukázkové dotazy (podle textu) — dotaz návštěvníka si návrh
    připravuje sám při odeslání."""
    from app import podpora as navrh_ai  # podpora → asistent → … (bez cyklu při startu)

    if not je_ukazka() or not _zamek_navrhu.acquire(blocking=False):
        return 0
    hotovo = 0
    try:
        with nove_sezeni() as db:
            podpora = db.scalar(select(Uzivatel).where(Uzivatel.email == sjednot_email(EMAIL_PODPORY)))
            dotazy = db.scalars(
                select(DotazPodpory)
                .where(
                    DotazPodpory.stav == StavDotazu.NOVY,
                    DotazPodpory.navrh.is_(None),
                    DotazPodpory.duvod.is_(None),
                    DotazPodpory.text.in_(list(_VZORY)),
                )
                .order_by(DotazPodpory.id)
            ).unique().all()
            for dotaz in dotazy:
                vzor = _VZORY[dotaz.text]
                navrh_ai.navrhni(db, dotaz, dotaz.klient)
                if dotaz.navrh and podpora is not None and vzor.zpusob == "upraveno":
                    odpoved = upravena_odpoved(navrh_ai.text_navrhu(dotaz.navrh), vzor.odpoved)
                    dotaz.stav = StavDotazu.ODPOVEZENO
                    dotaz.odpoved = odpoved
                    dotaz.odpovedel_id = podpora.id
                    dotaz.odpovezeno = dotaz.vytvoreno + timedelta(minutes=vzor.za_minut)
                    dotaz.precteno = vzor.precteno
                db.commit()
                hotovo += 1
    except Exception:  # noqa: BLE001 — běží na pozadí, ukázku to shodit nesmí
        log.exception("Návrhy k ukázkovým dotazům podpory selhaly")
    finally:
        _zamek_navrhu.release()
    if hotovo:
        log.info("Ukázka: návrhy od AI k %s ukázkovým dotazům podpory.", hotovo)
    return hotovo


def obnov_pokud_je_treba(vynutit: bool = False) -> None:
    """Pro middleware: levná kontrola v paměti, databáze jen po půlnoci.
    Po obnově připraví AI návrhy k ukázkovým dotazům (na pozadí)."""
    if (vynutit or _overeno_dne != dnes()) and obnov(vynutit):
        from app import cteni

        cteni.na_pozadi(dopln_navrhy)


def ma_dokumenty() -> bool:
    with nove_sezeni() as db:
        return (db.scalar(select(func.count()).select_from(Dokument)) or 0) > 0
