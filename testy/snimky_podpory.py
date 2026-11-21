"""Snímky zákaznické podpory pro README a případovou studii (krok 7E).

Jako snimek_odpovedi.py potřebuje ukázku se SKUTEČNÝM klíčem k Anthropicu
(místní web-ukazka s klíčem z .env, nebo živá ukázka) — návrhy odpovědí
připraví AI při obnově ukázky (kolem pěti otázek na Haiku, zlomek centu).
Proti testovacímu serveru s napodobeninou by na snímcích byl její text.

    docker compose --profile test run --rm -v ./docs/snimky:/out e2e python testy/snimky_podpory.py
"""

import os
import random

from playwright.sync_api import Page, expect, sync_playwright

ADRESA = os.environ.get("ZAKLADNI_ADRESA_UKAZKY", "http://web-ukazka:8300")
OUT = "/out"
ROLE = {"klient": "Klient", "podpora": "Pracovník podpory"}
SRNA = "v sobotu večer mi na silnici vběhla srna"
SKLO = "prasklo mi čelní sklo na Octavii"


def ip() -> str:
    return "10." + ".".join(str(random.randint(1, 250)) for _ in range(3))


def snimek(page: Page, nazev: str, cela: bool = False) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    page.screenshot(path=f"{OUT}/{nazev}.png", full_page=cela)
    print("ok", nazev)


with sync_playwright() as p:
    prohlizec = p.chromium.launch()

    def stranka(role: str, telefon: bool = False, vyska: int = 900) -> Page:
        volby = p.devices["Pixel 7"] if telefon else {"viewport": {"width": 1440, "height": vyska}}
        k = prohlizec.new_context(
            **volby,
            base_url=ADRESA,
            color_scheme="dark",
            locale="cs-CZ",
            timezone_id="Europe/Prague",
            extra_http_headers={"X-Forwarded-For": ip()},
        )
        page = k.new_page()
        page.goto("/prihlaseni")
        page.get_by_role("button", name=f"Vyzkoušet jako {ROLE[role]}").click()
        expect(page.get_by_role("heading", level=1)).to_contain_text("Dobrý den")
        return page

    podpora = stranka("podpora")
    podpora.goto("/fronta")
    # Návrhy AI vznikají na pozadí po obnově — počkat, až jsou všechny.
    for _ in range(60):
        if podpora.get_by_role("link", name="Odpovězeno (3)").count():
            break
        podpora.wait_for_timeout(1000)
        podpora.reload()
    expect(podpora.locator("#fronta tbody tr", has_text=SRNA)).to_contain_text("Připraven")
    snimek(podpora, "podpora-fronta")

    podpora.locator("#fronta tbody tr", has_text=SRNA).get_by_role("link").click()
    expect(podpora.locator("#navrh")).to_be_visible()
    snimek(podpora, "podpora-navrh", cela=True)

    podpora.goto("/fronta/kvalita")
    snimek(podpora, "podpora-kvalita")

    klient = stranka("klient", telefon=True)
    klient.goto("/podpora")
    klient.locator("#moje-dotazy li", has_text=SKLO).get_by_role("link").click()
    expect(klient.locator("#odpoved-podpory")).to_be_visible()
    snimek(klient, "podpora-klient-telefon", cela=True)

    prohlizec.close()
