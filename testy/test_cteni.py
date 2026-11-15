"""Čtení dokumentů (krok 2A): text z PDF, přepis skenu Claudem (v testech
napodobenina, nic neodchází ven), úryvky s číslem stránky, opakované čtení."""

import re

from playwright.sync_api import Page, expect

from conftest import ADRESA, DOKUMENTY, PDF, PNG, SKEN_PDF, UCTY, napodobenina, pripona
from test_dokumenty import nahraj

CEKANI = 30_000  # čtení běží na pozadí, stránka se sama obnovuje


def otevri_detail(page: Page, nazev: str) -> None:
    page.get_by_role("link", name=nazev).click()
    expect(page.get_by_role("heading", level=1)).to_have_text(nazev)


def stav(page: Page):
    return page.locator("#stav-cteni")


def uryvek(page: Page, *texty: str):
    radky = page.locator("table.uryvky tbody tr")
    for text in texty:
        radky = radky.filter(has_text=text)
    return radky


def test_pdf_se_precte_po_strankach(prihlas):
    page = prihlas("admin")
    pred = napodobenina("/_posledni")["pocet"]
    nazev = f"Podmínky auto {pripona()}"
    obsah = (DOKUMENTY / "01-pojistne-podminky-auto.pdf").read_bytes()
    nahraj(page, nazev, "Pojistné podmínky", "Havarijní pojištění auta",
           {"name": "podminky-auto.pdf", "mimeType": "application/pdf", "buffer": obsah})
    otevri_detail(page, nazev)

    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    expect(page.locator(".udaje")).to_contain_text("3 strany")

    # Spoluúčast je na straně 2 a úryvek nese nadpis článku.
    spoluucast = uryvek(page, "Článek 5 – Spoluúčast", "5 % ze škody, nejméně 5 000 Kč").first
    expect(spoluucast).to_be_visible()
    expect(spoluucast.locator("td").nth(1)).to_have_text("2")
    # Bonus je na straně 3.
    expect(uryvek(page, "Článek 9 – Bonus za jízdu bez škod").first.locator("td").nth(1)).to_have_text("3")
    # Záhlaví a zápatí v úryvcích nejsou.
    expect(page.locator("table.uryvky")).not_to_contain_text("Vymyšlený dokument pro ukázku")
    expect(page.locator("table.uryvky")).not_to_contain_text("Strana 2 z 3")

    # Text stránky jde rozbalit.
    page.get_by_text("Strana 3", exact=True).click()
    expect(page.locator("details.strana").nth(2)).to_contain_text("Článek 10")

    # Běžné PDF se čte zdarma — ke Claudovi nic neodešlo.
    assert napodobenina("/_posledni")["pocet"] == pred


def test_radek_tabulky_zustane_pohromade(prihlas):
    """Řádek tabulky se čte jako jeden řádek se sloupci „ | “ (12. 11. 2026).
    Rozlámaný po buňkách („zubní ošetření“ / „10 000 Kč“ / „10 000 Kč“)
    asistent částku k řádku nepřiřadil."""
    page = prihlas("admin")
    nazev = f"Podmínky cestovní {pripona()}"
    obsah = (DOKUMENTY / "03-pojistne-podminky-cestovni.pdf").read_bytes()
    nahraj(page, nazev, "Pojistné podmínky", "Cestovní pojištění",
           {"name": "podminky-cestovni.pdf", "mimeType": "application/pdf", "buffer": obsah})
    otevri_detail(page, nazev)

    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    zuby = uryvek(page, "z toho akutní zubní ošetření | 10 000 Kč | 10 000 Kč").first
    expect(zuby).to_be_visible()
    expect(zuby.locator("td").nth(1)).to_have_text("1")
    # Běžná věta oddělovač nedostane.
    expect(uryvek(page, "Roční pojištění kryje libovolný počet cest, každou nejvýše 90").first).to_be_visible()
    expect(page.locator("table.uryvky")).not_to_contain_text("Vymyšlený dokument pro ukázku")


def test_obrazek_prepise_claude(prihlas):
    page = prihlas("admin")
    nazev = f"Hlášení škody sken {pripona()}"
    nahraj(page, nazev, "Hlášení škody", "Cestovní pojištění",
           {"name": "hlaseni.png", "mimeType": "image/png", "buffer": PNG},
           klient=UCTY["klient2"]["jmeno"])
    otevri_detail(page, nazev)

    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    expect(page.locator(".udaje")).to_contain_text("1 strana")
    expect(page.get_by_text("Strana 1 · přepis skenu (OCR)")).to_be_visible()
    expect(uryvek(page, "Datum škody: 12. 10. 2026")).to_have_count(1)

    posledni = napodobenina("/_posledni")["posledni"]
    assert posledni["model"] == "claude-haiku-5-5"
    assert posledni["klic"] is True
    assert posledni["bloky"][0] == {"type": "image", "media_type": "image/png"}


def test_pdf_bez_textu_jde_na_ocr(prihlas):
    page = prihlas("admin")
    nazev = f"Naskenované PDF {pripona()}"
    nahraj(page, nazev, "Hlášení škody", "Havarijní pojištění auta",
           {"name": "sken.pdf", "mimeType": "application/pdf", "buffer": SKEN_PDF},
           klient=UCTY["klient"]["jmeno"])
    otevri_detail(page, nazev)

    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    expect(page.get_by_text("Strana 1 · přepis skenu (OCR)")).to_be_visible()
    # Claudovi odešla jen ta jedna stránka jako PDF.
    blok = napodobenina("/_posledni")["posledni"]["bloky"][0]
    assert blok == {"type": "document", "media_type": "application/pdf"}


def test_poskozene_pdf_ukaze_chybu(prihlas):
    page = prihlas("admin")
    nazev = f"Poškozené PDF {pripona()}"
    nahraj(page, nazev, "Pojistné podmínky", "Cestovní pojištění",
           {"name": "rozbite.pdf", "mimeType": "application/pdf", "buffer": PDF})
    otevri_detail(page, nazev)
    expect(stav(page)).to_have_text("Chyba čtení", timeout=CEKANI)
    expect(page.locator(".udaje")).to_contain_text("PDF")
    expect(page.locator("table.uryvky")).to_have_count(0)


def test_chyba_ocr_a_precist_znovu(prihlas):
    page = prihlas("admin")
    nazev = f"Sken s chybou {pripona()}"
    napodobenina("/_rezim", {"chyba": True})
    try:
        nahraj(page, nazev, "Hlášení škody", "Pojištění domácnosti",
               {"name": "chyba.png", "mimeType": "image/png", "buffer": PNG},
               klient=UCTY["klient"]["jmeno"])
        otevri_detail(page, nazev)
        expect(stav(page)).to_have_text("Chyba čtení", timeout=CEKANI)
        expect(page.locator(".udaje")).to_contain_text("Anthropic stránku odmítl zpracovat.")
    finally:
        napodobenina("/_rezim", {"chyba": False})

    page.get_by_role("button", name="Přečíst znovu").click()
    expect(page.get_by_role("status")).to_have_text("Dokument se znovu čte.")
    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    expect(uryvek(page, "Přepis napodobeniny OCR")).to_have_count(1)


# --- Opakované čtení po aktualizaci (12. 11. 2026) -------------------------
# Start aplikace přečte znovu běžná PDF přečtená starší verzí čtení.
# Testovací server má adresu, která udělá totéž bez restartu
# (app/routy/testy.py, jen s TEST_CTENI_ZASTARALE=1).


def id_dokumentu(page: Page) -> int:
    return int(re.search(r"/dokumenty/(\d+)", page.url).group(1))


def po_aktualizaci(page: Page, dokument_id: int | None = None) -> list[int]:
    """Volitelně označí dokument starou verzí čtení a pustí to, co start aplikace."""
    odpoved = page.request.post(
        f"{ADRESA}/_test/cteni-zastarale",
        form={"dokument_id": str(dokument_id)} if dokument_id is not None else {},
        headers={"Origin": ADRESA},
    )
    assert odpoved.ok, odpoved.status
    return odpoved.json()["znovu"]


def test_po_aktualizaci_se_pdf_precte_znovu(prihlas):
    page = prihlas("admin")
    pred = napodobenina("/_posledni")["pocet"]
    nazev = f"Podmínky po aktualizaci {pripona()}"
    obsah = (DOKUMENTY / "01-pojistne-podminky-auto.pdf").read_bytes()
    nahraj(page, nazev, "Pojistné podmínky", "Havarijní pojištění auta",
           {"name": "podminky-auto.pdf", "mimeType": "application/pdf", "buffer": obsah})
    otevri_detail(page, nazev)
    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    dokument_id = id_dokumentu(page)

    # Nově přečtený dokument má aktuální verzi — znovu se nečte.
    assert dokument_id not in po_aktualizaci(page)
    # Přečtený starou verzí se přečte znovu…
    assert po_aktualizaci(page, dokument_id) == [dokument_id]
    page.reload()
    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    expect(page.locator(".udaje")).to_contain_text("3 strany")
    expect(uryvek(page, "Článek 5 – Spoluúčast").first).to_be_visible()
    # …a jen jednou: druhé spuštění už nic nezdvojí.
    assert dokument_id not in po_aktualizaci(page)
    # Běžné PDF se čte zdarma — ke Claudovi nic neodešlo.
    assert napodobenina("/_posledni")["pocet"] == pred


def test_po_aktualizaci_se_sken_znovu_necte(prihlas):
    page = prihlas("admin")
    nazev = f"Sken po aktualizaci {pripona()}"
    nahraj(page, nazev, "Hlášení škody", "Havarijní pojištění auta",
           {"name": "sken.pdf", "mimeType": "application/pdf", "buffer": SKEN_PDF},
           klient=UCTY["klient"]["jmeno"])
    otevri_detail(page, nazev)
    expect(stav(page)).to_have_text("Přečteno", timeout=CEKANI)
    dokument_id = id_dokumentu(page)
    pred = napodobenina("/_posledni")["pocet"]

    # Sken (OCR) se po aktualizaci nečte — přepis by se platil znovu.
    assert dokument_id not in po_aktualizaci(page, dokument_id)
    # Jen se označil novou verzí, takže ani příští start na něj nesáhne.
    assert dokument_id not in po_aktualizaci(page)
    page.reload()
    expect(stav(page)).to_have_text("Přečteno")
    expect(page.get_by_text("Strana 1 · přepis skenu (OCR)")).to_be_visible()
    assert napodobenina("/_posledni")["pocet"] == pred


def test_adresa_pro_testy_jen_pro_administratora(prihlas):
    page = prihlas("likvidace")
    odpoved = page.request.post(
        f"{ADRESA}/_test/cteni-zastarale", form={}, headers={"Origin": ADRESA}
    )
    assert odpoved.status == 404
