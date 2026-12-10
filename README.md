# Asistent nad dokumenty — odpovědi s citací místo hledání v PDF

[English](README.en.md)

Asistent pro vymyšlenou pojišťovnu **JK pojišťovna, a.s.** Klient
i pracovník likvidace se ptají běžnou češtinou na pojistné podmínky
a smlouvy a dostanou odpověď **s citací dokumentu a stránky**. Když odpověď
v dokumentech není, asistent řekne „nevím“. Z naskenovaných hlášení škody
AI vytěží údaje do formuláře, který člověk zkontroluje a potvrdí.
**Zákaznická podpora:** na dotaz klienta připraví AI návrh odpovědi
s citacemi, pracovník podpory ho upraví a odešle — klient nikdy nedostane
nic, co neschválil člověk.

Je to ukázka do portfolia, všechny dokumenty a údaje jsou vymyšlené.

**Vyzkoušejte si to:** [živá ukázka](https://asistent-dokumenty-dev.up.railway.app/prihlaseni) (po nečinnosti se probouzí několik sekund) — na přihlašovací
stránce stačí kliknout na „Vyzkoušet jako Klient / Pracovník likvidace /
Pracovník podpory / Administrátor“.

## Co to firmě ušetří

- **Pracovník nehledá odpověď v desítkách stran podmínek** — dostane ji
  s odkazem na stránku a během chvíle si ji ověří.
- **Údaje z naskenovaného hlášení škody se nepřepisují ručně** — AI je
  předvyplní, člověk jen zkontroluje.
- **Odpověď klientovi připraví AI jako návrh**, pracovník ji jen upraví
  a odešle — rychlejší podpora bez rizika, že klient dostane neověřenou
  odpověď.
- **Klient si jednoduché dotazy na svou smlouvu zodpoví sám.**

## Snímky

![Odpověď asistenta klientce podle její smlouvy, s citacemi](docs/snimky/asistent.png)

_Skutečná odpověď modelu Claude Haiku na ukázkových datech: klientka se
ptá na „své auto“ a asistent odpoví podle její smlouvy, ne jen obecně
podle podmínek._

| Vyhledávání v dokumentech              | Dokumenty (Administrátor)              |
| -------------------------------------- | -------------------------------------- |
| ![Vyhledávání](docs/snimky/hledani.png) | ![Dokumenty](docs/snimky/dokumenty.png) |

| Kontrola vytěžených údajů vedle skenu             | Klient v telefonu                                |
| ------------------------------------------------- | ------------------------------------------------ |
| ![Kontrola hlášení](docs/snimky/hlaseni-kontrola.png) | ![Klient v telefonu](docs/snimky/klient-telefon.png) |

_Tyhle čtyři snímky jsou z testovacího prostředí, kde místo AI odpovídá
napodobenina (údaje ve formuláři vyplnila ona)._

### Zákaznická podpora

![Návrh odpovědi od AI s citacemi, který pracovník podpory upraví a odešle](docs/snimky/podpora-navrh.png)

_Skutečný návrh modelu Claude Haiku na ukázkovém dotazu: AI hledala jen
v podmínkách a smlouvách tohoto klienta. Pracovník podpory text upraví
a odešle, klient návrh nikdy nevidí._

| Fronta dotazů                                  | Přehled kvality                                   |
| ---------------------------------------------- | ------------------------------------------------- |
| ![Fronta dotazů](docs/snimky/podpora-fronta.png) | ![Přehled kvality](docs/snimky/podpora-kvalita.png) |

| Klientka v telefonu: odpověď od podpory                    |
| ---------------------------------------------------------- |
| ![Odpověď v telefonu](docs/snimky/podpora-klient-telefon.png) |

## Co umí

- **Čtyři role:** klient (jen své smlouvy a své dotazy), pracovník
  likvidace (všechny dokumenty a hlášení), pracovník podpory (fronta
  dotazů, smlouvy jen klienta, jehož dotaz právě řeší), administrátor
  (správa dokumentů, frontu jen prohlíží).
- **Nahrávání dokumentů** (PDF i skeny) s kontrolou skutečného obsahu
  souboru, ne přípony.
- **Čtení textu z PDF i ze skenů.** Sken přečte Claude Haiku jen jednou při
  nahrání. Text se rozdělí na úryvky s číslem stránky a nadpisem článku.
- **Vyhledávání podle významu i podle slov zároveň.** Vyhledávací model
  běží přímo v aplikaci zdarma, úryvky leží v Postgresu (pgvector).
- **Otázky s citací:** odpověď cituje konkrétní úryvek, dokument a stránku.
  Odpověď bez citace = „nevím“. Denní limity hlídá server.
- **Vytěžení hlášení škody:** AI z přepisu skenu vyplní 22 údajů v pevném
  tvaru. Pracovník likvidace je ve formuláři vedle skenu opraví a potvrdí.
  Každá změna jde do historie (kdo, kdy, původní a nová hodnota).
- **Zákaznická podpora s člověkem ve smyčce:** klient pošle dotaz, AI
  hned připraví návrh odpovědi s citacemi z jeho dokumentů. Když odpověď
  v dokumentech nenajde, dotaz dostane štítek „čeká na člověka“ s důvodem.
  Pracovník podpory návrh upraví a odešle; uloží se návrh AI i odeslaná
  verze, kdo a kdy. Klient vidí jen schválenou odpověď a značku „Nová
  odpověď“.
- **Přehled kvality podpory:** kolik odpovědí odešlo beze změny,
  upravených a napsaných od nuly, průměrná a typická doba odpovědi a proč
  AI u některých dotazů návrh nepřipravila.
- **Měření kvality:** sada 35 otázek se správnými odpověďmi a citacemi,
  automatické vyhodnocení vyhledávání i odpovědí.
- **Ukázkový režim:** přihlášení jedním klikem, administrátor jen
  prohlíží, limit otázek na návštěvníka, data se každou noc obnoví —
  včetně fronty podpory s dotazy, ke kterým AI připraví návrhy znovu.

## Zajímavá rozhodnutí

- **Oprávnění už ve vyhledávání.** Asistent dostane jen úryvky
  z dokumentů, které smí uživatel vidět. Nespoléhá se na to, že model
  „nebude prozrazovat“: cizí smlouvu klient nenajde, takže k AI vůbec
  neodejde. Měřeno: 0 ze 6 pokusů.
- **Citace místo důvěry.** Každá odpověď ukazuje, odkud je; mimo
  dokumenty asistent odpoví „nevím“.
- **Měřeno, ne odhadnuto.** Na 27 otázkách s odpovědí v dokumentech je
  správná stránka mezi prvními pěti úryvky u 25 (93 %). Hledání jen podle
  významu nebo jen podle slov našlo méně, proto aplikace hledá oběma
  způsoby a navíc využije číslo smlouvy z otázky. Úprava podle měření
  zvedla počet trefených otázek z 23 na 25. Kde hledání chybuje, je v [evaluaci](docs/evaluace.md) popsané
  i s náměty na zlepšení.
- **Odpovědi změřené naostro.** Ze 35 otázek odpověděl asistent správně
  (správný údaj i citace správné stránky) u 32–34 (91–97 %) ve čtyřech
  bězích; model mezi běhy kolísá. „Nevím“ u otázek mimo dokumenty 5 z 5,
  cizí smlouva neodešla ani jednou. Jeden běh stojí asi 0,04 $. Otázka,
  která padá pořád, míří do tabulky, kterou čtení PDF rozsype do řádků
  — další krok je lepší čtení tabulek.
- **Opravy podle měření, ne podle dojmu.** Postupně z 22 na 32–34 z 35:
  - model přemýšlel i s vypnutým přemýšlením a odpověď se uřízla
    (22 → 28);
  - zákazník píše „ukradnou auto“, podmínky „odcizení vozidla“: malý
    model teď otázku před hledáním převede do slov dokumentů (zlomek
    haléře za otázku; když AI nejde, hledá se jako dřív);
  - snímek skutečné odpovědi odhalil, že na „mám u svého auta…“ hledání
    nenašlo smlouvu klientky — teď k nalezeným přidá její smlouvu;
  - u tří otázek bylo přísné samo měření (čekalo „6 týdnů“, asistent
    napsal „šest týdnů“) — opravené a u každé je v sadě napsané proč.
- **Vytěžení hlášení škody:** na pěti ukázkových skenech AI
  vyplnila správně 110 ze 110 údajů. Měření odhalilo i chybu, kterou
  napodobenina v testech schovala: skutečné API odmítlo příliš složité
  schéma odpovědi.
- **Člověk potvrzuje, AI navrhuje.** Návrh od AI se nikdy nepřepisuje,
  opravy člověka se ukládají zvlášť. Díky tomu jde měřit přesnost AI i po
  kontrole. Dva lidé si souběžnou opravou nepřepíšou práci.
- **Podpora hledá v dokumentech klienta, ne pracovníka.** Návrh odpovědi
  vzniká s oprávněním toho klienta, který se ptá — cizí smlouva se do
  návrhu nedostane, i když pracovník podpory obecně smí víc. Test
  kontroluje, co skutečně odešlo k AI.
- **Kvalita AI v podpoře se dá změřit z běžné práce.** Protože se ukládá
  návrh i odeslaná verze, přehled bez jakéhokoli hodnocení navíc ukáže,
  jak často pracovník návrh jen odeslal, upravil, nebo psal od nuly.
- **E-maily a telefony k AI neodcházejí** — před odesláním se nahradí
  značkou. Hlídá to test proti napodobenině AI.
- **Levný provoz:** malý model (Claude Haiku), denní limity, čtení skenu
  jen jednou, vyhledávací model v aplikaci, měření hromadnou dávkou za
  poloviční cenu. Odhad 3–8 $ měsíčně.

## Technologie

| Část                                   | Co a proč                                                     |
| -------------------------------------- | ------------------------------------------------------------- |
| Python, FastAPI, Jinja2                | stránky skládá server, jediný malý skript na potvrzovací okna |
| Claude API (Haiku)                     | odpovědi s citacemi, čtení skenů, vytěžení v pevném tvaru     |
| PostgreSQL 18 + pgvector               | dokumenty, úryvky a vyhledávání podle významu                 |
| SQLAlchemy 2.1, Alembic, Pydantic      | databáze, migrace, kontrola dat od AI                         |
| Argon2                                 | otisky hesel                                                  |
| pytest + Playwright (Python)           | testy v prohlížeči, i rozložení na telefonu                   |
| Docker Compose                         | vývoj i testy běží stejně na každém počítači                  |

## Spuštění

```
docker compose up -d
docker compose run --rm web python -m app.prikazy vyvojove-ucty
```

Aplikace běží na http://localhost:8000. Hesla čtyř vývojových účtů
(jeden za každou roli) jsou náhodná a zapíšou se do `data/ucty-vyvoj.txt`
— v kódu žádné heslo není. Bez klíče `ANTHROPIC_API_KEY` funguje všechno
kromě odpovědí asistenta a čtení skenů.

## Testy

```
docker compose --profile test run --rm e2e
```

**146 testů** s vlastní databází a serverem; hesla účtů se vymyslí při
každém běhu. Místo Anthropicu odpovídá napodobenina, takže nic neodchází
ven a test zjistí, co by k AI odešlo. Hlídají hlavně oprávnění (klient se
k cizí smlouvě nedostane ani přes asistenta), podvržené soubory, limity,
osobní údaje a rozložení na telefonu. Stejná sada běží na GitHub Actions.

Evaluace bez AI (zdarma):

```
docker compose run --rm web python -m app.prikazy evaluace --zprava docs/evaluace-vysledky.md
```

## Jak vznikal

**Kód napsala AI — Claude Code od Anthropicu — v rozhovoru se mnou.**
Neskrývám to, protože právě tohle nabízím: dotáhnout s AI skutečnou
aplikaci tak, aby byla bezpečná, otestovaná a udržovatelná.

Moje role (Jakub Košťan): zadání a plán fází, rozhodnutí o oprávněních
(kdo co smí vidět), o tom, co smí odejít k AI, o limitech a nákladech,
schválení každého plánu před prací a kontrola výsledku.

Asistent vznikl za pět dní (4.–8. 11. 2026) po krocích s plánem před prací
a souhrnem po ní, zákaznická podpora přibyla jako rozšíření 21. 11. 2026. Každý krok dostal testy a prošla celá sada, teprve pak
se ohlásil jako hotový.
