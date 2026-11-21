"""Kroky 7A–7D: dotazy klientů na podporu, fronta, návrh od AI, odpověď a kvalita.

Oprávnění (Jakub, 21. 11. 2026): klient posílá dotazy a vidí jen své
(cizí 404); frontu vidí pracovník podpory a administrátor (ten jen
prohlíží); likvidace frontu nevidí (404). Stránku Podpora má jen klient.
Pracovník podpory najde v asistentovi jen pojistné podmínky.

7B: návrh od AI jen z dokumentů toho klienta, klient ho nevidí; bez
citace, při výpadku AI nebo limitu dotaz čeká na člověka a neztratí se.
Dotaz čerpá limit asistenta.

7C: odpovídá jen pracovník podpory (administrátor, likvidace i klient
404), jen jednou; klient vidí jen odeslanou verzi se značkou „Nová odpověď“.

7D: přehled kvality (beze změny / upraveno / od nuly) vidí podpora
a administrátor, likvidace a klient 404.
"""

import re

import pytest
from playwright.sync_api import Page, Playwright, expect

from conftest import bez_vodorovneho_posuvu, csrf, napodobenina, odesli_formular, pripona
from test_asistent import zbyva
from test_klient import NA_PETRU, NA_TOMASE, PETRA, TOMAS, nazev_dokumentu, over_jen_povolene, zeptej_se


def posli_dotaz(page: Page, text: str) -> int:
    """Pošle dotaz tlačítkem a vrátí jeho číslo z adresy detailu."""
    page.goto("/podpora")
    page.get_by_label("Váš dotaz", exact=True).fill(text)
    page.get_by_role("button", name="Odeslat dotaz").click()
    expect(page.get_by_role("status")).to_contain_text("Dotaz je odeslaný")
    return int(page.url.rsplit("/", 1)[1].split("?")[0])


@pytest.fixture
def telefon(playwright: Playwright) -> dict:
    zarizeni = dict(playwright.devices["Pixel 7"])
    zarizeni.pop("default_browser_type", None)
    return zarizeni


def test_klient_posle_dotaz_a_podpora_ho_vidi(prihlas):
    text = f"Jak nahlásím škodu na autě v zahraničí? {pripona()}"
    klient = prihlas("klient")
    klient.get_by_role("link", name="Podpora", exact=True).click()
    expect(klient.get_by_role("heading", name="Podpora", level=1)).to_be_visible()
    cislo = posli_dotaz(klient, text)
    expect(klient.locator("#text-dotazu")).to_have_text(text)
    expect(klient.locator("#stav-dotazu")).to_have_text("Čeká na odpověď")
    # V seznamu vlastních dotazů je taky.
    klient.goto("/podpora")
    expect(klient.locator("#moje-dotazy")).to_contain_text(text)

    podpora = prihlas("podpora")
    podpora.get_by_role("link", name="Fronta dotazů", exact=True).click()
    radek = podpora.locator("#fronta tbody tr", has_text=text)
    expect(radek).to_contain_text("Test Klient Jedna")
    expect(radek).to_contain_text("Nový")
    # Filtr podle stavu: nový dotaz je mezi novými, mezi odpovězenými ne.
    podpora.get_by_role("link", name="Nový (").click()
    expect(podpora.locator("#fronta tbody tr", has_text=text)).to_have_count(1)
    podpora.goto("/fronta?stav=ODPOVEZENO")
    expect(podpora.locator("#fronta tbody tr", has_text=text)).to_have_count(0)
    # Nesmyslný filtr stránku neshodí.
    odpoved = podpora.goto("/fronta?stav=nesmysl")
    assert odpoved is not None and odpoved.status == 200
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#text-dotazu")).to_have_text(text)
    expect(podpora.locator("#klient-dotazu")).to_have_text("Test Klient Jedna")
    expect(podpora.locator("#stav-dotazu")).to_have_text("Nový")


def test_administrator_frontu_jen_prohlizi(prihlas):
    text = f"Dotaz pro administrátora {pripona()}"
    posli_dotaz(prihlas("klient"), text)
    admin = prihlas("admin")
    admin.get_by_role("link", name="Fronta dotazů", exact=True).click()
    expect(admin.get_by_role("main")).to_contain_text("jen prohlížíte")
    admin.locator("#fronta tbody tr", has_text=text).get_by_role("link").click()
    expect(admin.locator("#text-dotazu")).to_have_text(text)


def test_cizi_dotaz_klient_nevidi(prihlas):
    text = f"Soukromý dotaz {pripona()}"
    cislo = posli_dotaz(prihlas("klient"), text)
    cizi = prihlas("klient2")
    odpoved = cizi.goto(f"/podpora/{cislo}")
    assert odpoved is not None and odpoved.status == 404
    expect(cizi.get_by_role("heading", name="Stránka nenalezena")).to_be_visible()
    cizi.goto("/podpora")
    expect(cizi.get_by_role("main")).not_to_contain_text(text)
    # Klient frontu nevidí ani adresou.
    odpoved = cizi.goto(f"/fronta/{cislo}")
    assert odpoved is not None and odpoved.status == 404


@pytest.mark.parametrize("ucet", ["likvidace", "klient"])
def test_fronta_jen_podpora_a_administrator(prihlas, ucet):
    page = prihlas(ucet)
    expect(page.get_by_role("link", name="Fronta dotazů")).to_have_count(0)
    for adresa in ("/fronta", "/fronta/1"):
        odpoved = page.goto(adresa)
        assert odpoved is not None and odpoved.status == 404


@pytest.mark.parametrize("ucet", ["admin", "podpora", "likvidace"])
def test_stranka_podpora_jen_pro_klienta(prihlas, ucet):
    page = prihlas(ucet)
    expect(page.get_by_role("link", name="Podpora", exact=True)).to_have_count(0)
    token = csrf(page)  # platný token vlastního sezení, z přehledu
    odpoved = page.goto("/podpora")
    assert odpoved is not None and odpoved.status == 404
    # Ani přímé odeslání formuláře mimo tlačítka.
    odeslani = odesli_formular(page, "/podpora", data={"csrf": token, "text": "Podvržený dotaz"})
    assert odeslani.status == 404


def test_neprihlaseny_jde_na_prihlaseni(novy_kontext):
    page = novy_kontext().new_page()
    for adresa in ("/podpora", "/podpora/1", "/fronta", "/fronta/1"):
        page.goto(adresa)
        expect(page).to_have_url("/prihlaseni")
    odpoved = odesli_formular(page, "/podpora", data={"csrf": "x", "text": "Dotaz"})
    assert odpoved.status == 303
    assert odpoved.headers["location"].endswith("/prihlaseni")
    odpoved = odesli_formular(page, "/fronta/1/odpovedet", data={"csrf": "x", "odpoved": "Odpověď"})
    assert odpoved.status == 303
    assert odpoved.headers["location"].endswith("/prihlaseni")


def test_spatny_dotaz_se_neulozi(prihlas):
    page = prihlas("klient")
    page.goto("/podpora")
    token = csrf(page)
    assert odesli_formular(page, "/podpora", data={"csrf": token, "text": "   "}).status == 400
    assert odesli_formular(page, "/podpora", data={"csrf": token, "text": "x" * 2001}).status == 400
    # Bez platného tokenu se dotaz neuloží.
    text = f"Dotaz bez tokenu {pripona()}"
    odpoved = odesli_formular(page, "/podpora", data={"csrf": "spatny", "text": text})
    assert odpoved.status == 200
    page.goto("/podpora")
    expect(page.locator("main")).not_to_contain_text(text)


def test_podpora_v_asistentovi_jen_podminky(prihlas):
    # Smlouvy klienta dostane podpora až u jeho dotazu (krok 7B), obecně ne.
    page = prihlas("podpora")
    poslane = zeptej_se(page, NA_PETRU)
    over_jen_povolene(prihlas, poslane, "nikdo takový")


# --- Krok 7B: návrh odpovědi od AI -------------------------------------------


def test_navrh_s_citaci_vidi_jen_podpora(prihlas):
    petra = prihlas("petra")
    cislo = posli_dotaz(petra, f"{NA_PETRU} {pripona()}")
    posledni = napodobenina("/_posledni")["posledni"]
    poslane = posledni["uryvky"]
    # K AI šly jen podmínky a Petřiny smlouvy, bez e-mailů a telefonů.
    assert any(n.startswith(PETRA[0]) for n in poslane), poslane
    assert posledni["osobni_udaje"] is False
    over_jen_povolene(prihlas, poslane, "Petra Malá")
    # Klient neschválený návrh nevidí.
    expect(petra.locator("#stav-dotazu")).to_have_text("Čeká na odpověď")
    expect(petra.locator("#navrh")).to_have_count(0)
    expect(petra.get_by_role("main")).not_to_contain_text("odpověď napodobeniny")

    podpora = prihlas("podpora")
    podpora.goto("/fronta")
    radek = podpora.locator("#fronta tbody tr").filter(has=podpora.locator(f'a[href="/fronta/{cislo}"]'))
    expect(radek).to_contain_text("Připraven (1 citace)")
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#stav-dotazu")).to_have_text("Nový")
    navrh = podpora.locator("#navrh")
    expect(navrh).to_contain_text("odpověď napodobeniny z prvního úryvku")
    expect(navrh).not_to_contain_text("**")
    expect(podpora.locator("#zdroj-1")).to_contain_text(nazev_dokumentu(poslane[0]))
    # Podpora detail dokumentu nemá, takže ani odkaz na něj; administrátor ano.
    expect(podpora.locator("#zdroj-1 a")).to_have_count(0)
    admin = prihlas("admin")
    admin.goto(f"/fronta/{cislo}")
    expect(admin.locator("#zdroj-1 a")).to_have_count(1)


def test_cizi_smlouva_do_navrhu_neodejde(prihlas):
    # Petra se ptá na Tomášovu smlouvu: k AI nesmí jít nic z jeho dokumentů.
    posli_dotaz(prihlas("petra"), f"{NA_TOMASE} {pripona()}")
    poslane = napodobenina("/_posledni")["posledni"]["uryvky"]
    assert not any(n.startswith(TOMAS) for n in poslane), poslane
    over_jen_povolene(prihlas, poslane, "Petra Malá")


def test_navrh_dostane_celou_smlouvu_klienta(prihlas):
    """Skutečný návrh 21. 11. 2026 nevěděl, jakou variantu klient má — dotaz
    bez „své“ smlouvy přinesl jen podmínky. Návrh podpory dostane vždy celé
    smlouvy klienta k danému pojištění (Petra: 1001 má 6 úryvků), cizí ne."""
    posli_dotaz(prihlas("petra"), f"Vběhla mi na silnici srna a narazila jsem do stromu. Zaplatíte opravu? {pripona()}")
    poslane = napodobenina("/_posledni")["posledni"]["uryvky"]
    assert sum(n.startswith(PETRA[0]) for n in poslane) >= 6, poslane
    assert not any(n.startswith(TOMAS) for n in poslane), poslane
    over_jen_povolene(prihlas, poslane, "Petra Malá")


def test_poznamka_pro_pracovnika_klientovi_neodejde(prihlas):
    """Skutečný model připsal pod návrh „Poznámka pro pracovníka“ a nahoru
    nadpis (snímek 21. 11. 2026). Pracovník je v návrhu vidí, do textu
    odpovědi se nepředvyplní — ani odesláním beze změny je klient nedostane."""
    petra = prihlas("petra")
    cislo = posli_dotaz(petra, f"Zkouška poznámky: jakou spoluúčast mám u havarijního pojištění? {pripona()}")
    podpora = prihlas("podpora")
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#navrh")).to_contain_text("Poznámka pro pracovníka")
    pole = podpora.get_by_label("Text odpovědi", exact=True)
    expect(pole).to_have_value(re.compile("odpověď napodobeniny z prvního úryvku"))
    hodnota = pole.input_value()
    for zakazane in ("Poznámka", "interní", "Návrh odpovědi", "S pozdravem"):
        assert zakazane not in hodnota, hodnota
    assert not hodnota.rstrip().endswith("---"), hodnota
    podpora.get_by_role("button", name="Odeslat klientovi").click()
    expect(podpora.get_by_role("status")).to_contain_text("Odpověď je odeslaná")
    expect(podpora.locator("#zpusob-odpovedi")).to_have_text("Beze změny")
    petra.goto(f"/podpora/{cislo}")
    expect(petra.locator("#odpoved-podpory")).to_contain_text("odpověď napodobeniny")
    expect(petra.get_by_role("main")).not_to_contain_text("interní text napodobeniny")
    expect(petra.get_by_role("main")).not_to_contain_text("Návrh odpovědi")


def test_bez_citace_ceka_na_cloveka(prihlas):
    klient = prihlas("klient")
    cislo = posli_dotaz(klient, f"Jaký je dnes kurz eura? {pripona()}")
    expect(klient.locator("#stav-dotazu")).to_have_text("Čeká na odpověď")
    podpora = prihlas("podpora")
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#stav-dotazu")).to_have_text("Čeká na člověka")
    expect(podpora.locator("#bez-navrhu")).to_contain_text("AI v dokumentech klienta odpověď nenašla.")
    expect(podpora.locator("#navrh")).to_have_count(0)


def test_chyba_ai_dotaz_neztrati(prihlas):
    klient = prihlas("klient")
    text = f"Dotaz při výpadku AI {pripona()}"
    napodobenina("/_rezim", {"chyba": True})
    try:
        cislo = posli_dotaz(klient, text)
    finally:
        napodobenina("/_rezim", {"chyba": False})
    expect(klient.locator("#text-dotazu")).to_have_text(text)
    podpora = prihlas("podpora")
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#stav-dotazu")).to_have_text("Čeká na člověka")
    expect(podpora.locator("#bez-navrhu")).to_contain_text("Služba AI neodpověděla.")


def test_dotaz_cerpa_limit_asistenta(prihlas):
    page = prihlas("klient2")
    page.goto("/asistent")
    pred = zbyva(page)
    posli_dotaz(page, f"Co kryje havarijní pojištění? {pripona()}")
    page.goto("/asistent")
    assert zbyva(page) == pred - 1


# --- Krok 7C: schválení a odeslání odpovědi ------------------------------------


def odpovez(podpora: Page, cislo: int, text: str) -> None:
    podpora.goto(f"/fronta/{cislo}")
    podpora.get_by_label("Text odpovědi", exact=True).fill(text)
    podpora.get_by_role("button", name="Odeslat klientovi").click()
    expect(podpora.get_by_role("status")).to_contain_text("Odpověď je odeslaná")


def test_podpora_odpovi_a_klient_vidi(prihlas):
    petra = prihlas("petra")
    cislo = posli_dotaz(petra, f"{NA_PETRU} {pripona()}")
    # Před schválením klient žádnou odpověď nevidí.
    expect(petra.locator("#odpoved-podpory")).to_have_count(0)

    podpora = prihlas("podpora")
    podpora.goto(f"/fronta/{cislo}")
    pole = podpora.get_by_label("Text odpovědi", exact=True)
    # Předvyplněno návrhem AI, bez čísel citací a markdownu.
    expect(pole).to_have_value(re.compile("odpověď napodobeniny z prvního úryvku"))
    hodnota = pole.input_value()
    assert "[1]" not in hodnota and "**" not in hodnota
    upravena = f"Dobrý den, spoluúčast je podle smlouvy 1001 uvedená v článku o havárii. {pripona()}"
    odpovez(podpora, cislo, upravena)
    expect(podpora.locator("#stav-dotazu")).to_have_text("Odpovězeno")
    expect(podpora.locator("#odeslana-odpoved")).to_have_text(upravena)
    expect(podpora.locator("#kdo-odpovedel")).to_contain_text("Test Podpora")
    # Návrh AI zůstává vidět vedle odeslané verze, formulář už ne.
    expect(podpora.locator("#navrh")).to_contain_text("odpověď napodobeniny")
    expect(podpora.get_by_role("button", name="Odeslat klientovi")).to_have_count(0)

    # Klient: značka „Nová odpověď“, po otevření zmizí.
    petra.goto("/podpora")
    polozka = petra.locator("#moje-dotazy li").filter(has=petra.locator(f'a[href="/podpora/{cislo}"]'))
    expect(polozka).to_contain_text("Nová odpověď")
    expect(polozka).to_contain_text("Odpovězeno")
    polozka.get_by_role("link").click()
    expect(petra.locator("#odpoved-podpory")).to_have_text(upravena)
    expect(petra.get_by_role("main")).not_to_contain_text("odpověď napodobeniny")
    expect(petra.get_by_role("main")).not_to_contain_text("Test Podpora")
    petra.goto("/podpora")
    expect(polozka).not_to_contain_text("Nová odpověď")
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#kdo-odpovedel")).to_contain_text("klient ji už otevřel")


def test_odpoved_jde_poslat_jen_jednou(prihlas):
    cislo = posli_dotaz(prihlas("klient"), f"Dotaz na jednu odpověď {pripona()}")
    podpora = prihlas("podpora")
    prvni = f"První odpověď {pripona()}"
    odpovez(podpora, cislo, prvni)
    token = csrf(podpora)
    druha = odesli_formular(podpora, f"/fronta/{cislo}/odpovedet", data={"csrf": token, "odpoved": "Druhá odpověď"})
    assert druha.status == 409
    assert "podruhé ji poslat nejde" in druha.text()
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#odeslana-odpoved")).to_have_text(prvni)


@pytest.mark.parametrize("ucet", ["admin", "likvidace", "klient"])
def test_odpovedet_smi_jen_podpora(prihlas, ucet):
    cislo = posli_dotaz(prihlas("klient"), f"Dotaz bez cizí odpovědi {pripona()}")
    page = prihlas(ucet)
    token = csrf(page)
    if ucet == "admin":
        page.goto(f"/fronta/{cislo}")
        expect(page.get_by_role("button", name="Odeslat klientovi")).to_have_count(0)
        expect(page.get_by_role("main")).to_contain_text("Odpovídá pracovník podpory.")
    odpoved = odesli_formular(page, f"/fronta/{cislo}/odpovedet", data={"csrf": token, "odpoved": "Podvržená odpověď"})
    assert odpoved.status == 404
    podpora = prihlas("podpora")
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#stav-dotazu")).not_to_have_text("Odpovězeno")


def test_spatna_odpoved_se_neodesle(prihlas):
    cislo = posli_dotaz(prihlas("klient"), f"Dotaz na špatnou odpověď {pripona()}")
    podpora = prihlas("podpora")
    podpora.goto(f"/fronta/{cislo}")
    token = csrf(podpora)
    adresa = f"/fronta/{cislo}/odpovedet"
    assert odesli_formular(podpora, adresa, data={"csrf": token, "odpoved": "   "}).status == 400
    assert odesli_formular(podpora, adresa, data={"csrf": token, "odpoved": "x" * 4001}).status == 400
    # Bez platného tokenu se nic neodešle.
    assert odesli_formular(podpora, adresa, data={"csrf": "spatny", "odpoved": "Odpověď"}).status == 200
    podpora.goto(f"/fronta/{cislo}")
    expect(podpora.locator("#stav-dotazu")).not_to_have_text("Odpovězeno")
    expect(podpora.get_by_role("button", name="Odeslat klientovi")).to_be_visible()


# --- Krok 7D: přehled kvality ----------------------------------------------------


def pocty_kvality(page: Page) -> dict[str, int]:
    page.goto("/fronta/kvalita")
    return {
        klic: int(page.locator(f"#pocet-{klic}").inner_text())
        for klic in ("odpovezeno", "beze_zmeny", "upraveno", "od_nuly")
    }


def test_prehled_kvality_pocita_zpusoby_odpovedi(prihlas):
    podpora = prihlas("podpora")
    podpora.goto("/fronta")
    podpora.get_by_role("link", name="Přehled kvality odpovědí").click()
    expect(podpora.get_by_role("heading", name="Přehled kvality", level=1)).to_be_visible()
    # První odpovězený dotaz v sadě ještě tabulku mít nemusí — pak samé nuly.
    pred = pocty_kvality(podpora) if podpora.locator("#zpusoby").count() else dict.fromkeys(
        ("odpovezeno", "beze_zmeny", "upraveno", "od_nuly"), 0
    )

    klient = prihlas("klient")
    beze = posli_dotaz(klient, f"Co kryje havarijní pojištění? {pripona()}")
    upravit = posli_dotaz(klient, f"Jaká je spoluúčast u havarijního pojištění? {pripona()}")
    prepsat = posli_dotaz(klient, f"Co kryje pojištění domácnosti? {pripona()}")

    # Beze změny: odeslat předvyplněný návrh, jak je.
    podpora.goto(f"/fronta/{beze}")
    podpora.get_by_role("button", name="Odeslat klientovi").click()
    expect(podpora.locator("#zpusob-odpovedi")).to_have_text("Beze změny")
    # Upraveno: k návrhu jedna věta navíc.
    podpora.goto(f"/fronta/{upravit}")
    pole = podpora.get_by_label("Text odpovědi", exact=True)
    pole.fill(pole.input_value() + " Děkujeme za dotaz.")
    podpora.get_by_role("button", name="Odeslat klientovi").click()
    expect(podpora.locator("#zpusob-odpovedi")).to_have_text("Upraveno")
    # Od nuly: celý text jinak.
    odpovez(podpora, prepsat, "Dobrý den, zavolejte nám prosím, probereme to.")
    expect(podpora.locator("#zpusob-odpovedi")).to_have_text("Od nuly")

    po = pocty_kvality(podpora)
    assert po["odpovezeno"] == pred["odpovezeno"] + 3
    for klic in ("beze_zmeny", "upraveno", "od_nuly"):
        assert po[klic] == pred[klic] + 1, (klic, pred, po)
    expect(podpora.locator("#doba-prumer")).not_to_have_text("—")


def test_prehled_kvality_vidi_podpora_a_administrator(prihlas, novy_kontext):
    for ucet in ("podpora", "admin"):
        odpoved = prihlas(ucet).goto("/fronta/kvalita")
        assert odpoved is not None and odpoved.status == 200
    for ucet in ("likvidace", "klient"):
        odpoved = prihlas(ucet).goto("/fronta/kvalita")
        assert odpoved is not None and odpoved.status == 404
    page = novy_kontext().new_page()
    page.goto("/fronta/kvalita")
    expect(page).to_have_url("/prihlaseni")


@pytest.mark.telefon
def test_podpora_na_telefonu(prihlas, telefon):
    dlouhy = "Prosím o radu ohledně pojistné události " * 12 + pripona()
    klient = prihlas("klient", **telefon)
    cislo = posli_dotaz(klient, dlouhy)
    bez_vodorovneho_posuvu(klient)
    klient.goto("/podpora")
    bez_vodorovneho_posuvu(klient)
    podpora = prihlas("podpora", **telefon)
    podpora.goto("/fronta")
    expect(podpora.locator("#fronta")).to_be_visible()
    bez_vodorovneho_posuvu(podpora)
    podpora.goto(f"/fronta/{cislo}")
    bez_vodorovneho_posuvu(podpora)
    # Odeslaná odpověď u klienta (dlouhý text bez mezer nesmí přečnívat).
    podpora.get_by_label("Text odpovědi", exact=True).fill("Odpověď " + "x" * 120 + " " + dlouhy)
    podpora.get_by_role("button", name="Odeslat klientovi").click()
    expect(podpora.locator("#odeslana-odpoved")).to_be_visible()
    bez_vodorovneho_posuvu(podpora)
    klient.goto(f"/podpora/{cislo}")
    expect(klient.locator("#odpoved-podpory")).to_be_visible()
    bez_vodorovneho_posuvu(klient)
    podpora.goto("/fronta/kvalita")
    expect(podpora.locator("#zpusoby")).to_be_visible()
    bez_vodorovneho_posuvu(podpora)
