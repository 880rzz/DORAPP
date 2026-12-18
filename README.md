# DORAPP — Magyar Programok Ausztriában

A DÖR (Diaszpóra Ökoszisztéma Rendszer) a világ magyar közösségeinek forrásalapú [térképe, címtára és programnaptára](https://www.diaszporaterkep.hu/). Ausztria az első, részletes országos példa.

A DÖR az alapítás alatt álló [Ungarischer Kunst und Kultur Verein • Wien (UKKV Wien)](https://www.ukkv.at/) projektje. A Bécsi Magyar Iskola Be Smart Kids Club csapata indította. Szerkesztőségi kapcsolat: [dor@ukkv.at](mailto:dor@ukkv.at); [adatbeküldés](https://www.diaszporaterkep.hu/bekuldes/), [impresszum és adatvédelem](https://www.diaszporaterkep.hu/impresszum.html#adatvedelem).

## Cél

Egyetlen kereshető felületre hozza az Ausztriában működő magyar egyesületeket, civileket, oktatási és kulturális szervezőket, közösségeket és nyilvános eseményeiket.

## Az ausztriai kiinduló változat

- 9 osztrák tartomány
- 162 szervezet, civil közösség, kulturális intézmény, médiafelület, néptánc-/népzenei csoport és programgazda
- 108 oktatási intézmény/helyszín és rendszeres magyar képzési program a bölcsődétől a felsőoktatásig
- tartományi térképes kezdőlap
- kereshető szervezeti adatbázis
- szervezeti bemutatkozó profilok
- országos eseménynaptár
- Google Maps és Apple Maps útvonaltervezés igazolt cím esetén
- napi automatikus eseményforrás-ellenőrzés, forrásonkénti állapotnaplóval
- AI trust policy (`ai.txt`) és LLM útmutató (`llms.txt`)

## Architektúra

A projekt három korábbi rendszer legerősebb elemeit egyesíti:

- **okoszisztema** → forrásbizonyíték, authority, GEO/LLM/AI Trust
- **BMIPROGRAM** → programkereső, helyszín, esemény- és útvonallogika
- **BMITANAROK** → kereshető bemutatkozó/profilmodell

A DORAPP saját, országos adatmodellre épül, BMI-specifikus függés nélkül.

## Adatok

- `data/organizations.json` — szervezetek, város, tartomány, bemutatkozás, web/social és eseményforrások
- `data/events.json` — forrásból igazolt események
- `data/source-health.json` — napi forrásellenőrzés állapota
- `data/discovery-sources.json` — országos felderítő és háttérforrások (ORF, Rólunk.at, KCSP, Bécsi Napló)
- `data/education.json` — magyar oktatási helyek és képzések
- `data/education-site-health.json` — az oktatási weboldalak rendszeres tartalom- és elérhetőségi auditja
- `data/articles.json` — szervezeti cikk- és háttéranyag-index
- `docs/PROFILE_STEWARD.md` — forrásalapú történeti és profilbővítési szabályok

## Adatminőség és öndiagnózis

- [Belső adatellenőrzési és kiadási szabályzat](docs/DORAPP-VERIFICATION-CONTRACT.md)
- Helyi öndiagnózis: `python scripts/diagnose_dorapp.py --output /tmp/dorapp-diagnostics.json`
- A PR-ellenőrzés és a publikáló adatfrissítők külön kezelik a blokkoló szerkezeti hibát és a bizonyítékhiányt. A PR-ellenőrzés az új és módosított szervezeti és oktatási állítások mezőszintű forrását is megköveteli.
- A napi élő ellenőrzés a ténylegesen publikált GitHub Pages-verziót veszi alapul. A részletes diagnózis jelentése nem kerül a nyilvános webhelyre. Az automatikus audit a formát és az ellenőrizhetőséget vizsgálja, nem állítja, hogy a forrás minden tényt igazol.

### Keresők és civil kutatás

- [Keresőkapcsolatok és diaszpóra-kutatási rend](docs/DORAPP-SEARCH-AND-DISCOVERY-CONTRACT.md)
- Adatkapcsolati audit: `python scripts/audit_dorapp_graph.py --output /tmp/dorapp-graph.json`.
- Keresőmezők és találati útvonalak: helyi HTTP-szerver és Playwright mellett `node scripts/audit_search_relations.mjs`, a tesztesetek és a teszteletlen határok külön jelentésben maradnak.
- A hivatalos és civil jelöltek felderítési sora: `python scripts/discover_civic_initiatives.py --country at --output /tmp/dorapp-civic-research.json`. Nem írja a webhely adatfájljait, és nem publikál nem igazolt jelöltet.

## Napi curator

`.github/workflows/austria-hungarian-program-curator.yml`

Naponta:
1. bejárja a rögzített eseményforrásokat;
2. Schema.org Event JSON-LD-t keres;
3. azonos domainen esemény/program linkeket követ;
4. ICS / VEVENT forrásokat feldolgoz;
5. megőrzi a forrás URL-t és ellenőrzési időt;
6. validálja az adatkapcsolatokat;
7. csak forrásalapú változást commitol.

A rendszer nem talál ki hiányzó dátumot, helyszínt vagy szervezői kapcsolatot.

## Strukturált profilbővítés

A DORAPP két külön frissítési réteget használ:

- **napi automatika:** események, forrásállapotok és sajtó-/háttéranyag-index;
- **profil steward:** forrás alapján ellenőrzött történet, alapítás, mérföldkövek, tevékenységek, célcsoportok, nyelvek és kapcsolati adatok.

A profilok opcionálisan kezelik a `founded`, `history`, `activities`, `targetGroups`, `languages`, `email`, `phone` és `profileVerifiedAt` mezőket. A generált szervezeti oldalak ezeket külön „Történet”, „Mit csinálnak?”, „Kiknek szól?” és „Kapcsolat és profiladatok” blokkokban jelenítik meg.

A napi automatika ezeket a szerkesztett profilmezőket nem írja felül.

## Production

Statikus frontend. GitHub Pages deployment a `.github/workflows/deploy-pages.yml` workflow-val.

Production domain: `https://www.diaszporaterkep.hu`.

A canonical URL-ek, sitemap, robots és GitHub Pages CNAME ezt a domaint használják.


## Regionális együttműködési hálók

A DORAPP külön kezeli a formális ernyőszervezeti tagságot és a dokumentált regionális együttműködést.

- **Ernyőszervezeti tagság**: csak név szerint igazolt tagság kerül be.
- **Regionális háló**: együttműködő szervezetek kapcsolata, amely nem jelent automatikusan tagsági vagy jogi alárendeltséget.

Első ilyen háló: **Burgenlandi magyar együttműködési háló**, a Burgenlandi Magyar Kultúregyesület (BMKE) körül.


## Oktatási webaudit

`.github/workflows/education-site-audit.yml`

Az oktatási réteg külön futó ellenőrzést kapott. Az audit:
1. megnyitja a rögzített intézményi weboldalt;
2. releváns belső oldalakat is bejár;
3. magyar, kétnyelvű, elsőnyelvi és népcsoporti tartalmat keres;
4. külön jelzi, ha az oldal elérhető, de a magyar program csak külső hiteles forrásból igazolható;
5. nem következtet egy intézményre pusztán a település alapján.

A statikus oktatási profilokat a `scripts/generate_education_profiles.py` generálja.


## Néptánc és népzene

A közösségi adatmodell külön `neptanc` és `nepzene` kategóriát kezel. Az önállóan azonosítható csoportok külön profilt kaphatnak, miközben a `parentOrganizationId` megőrzi a kapcsolatot a fenntartó vagy szülőegyesülettel.


## Taxonómia

A DORAPP négy külön réteget kezel, hogy a szervezetek és a foglalkozások ne keveredjenek:

1. **Közösségek / szervezetek** — egyesület, intézmény, média, társulat, zenekar, cserkészcsapat, tartósan működő csoport.
2. **Oktatás** — valódi oktatási intézmény, hétvégi iskola/óvoda vagy igazolt oktatási helyszín.
3. **Foglalkozások** — visszatérő kurzus, magyaróra, Ringató, drámafoglalkozás, kreatív műhely stb.
4. **Programok** — dátumhoz kötött események.

A `scripts/audit_taxonomy.py` forrásoldalak alapján naponta ellenőrzi a besorolások konzisztenciáját.


## Current system audit

The current first-principles frontend/backend and SEO/GEO/Schema/GDPR/E-E-A-T/LLM/AI Trust review is documented in [docs/AUDIT-2026-10-15-MUSK-LENS.md](docs/AUDIT-2026-10-15-MUSK-LENS.md). The canonical global architecture is documented in [docs/REFERENCE_ARCHITECTURE.md](docs/REFERENCE_ARCHITECTURE.md).

## Nyíltadat-pilot

Az ausztriai pilot a [nyílt adatok oldalán](https://www.diaszporaterkep.hu/open-data/) érhető el. Az export saját jogú adataira a külön [adatlicenc](open-data/LICENSE-DATA.md), az új `open-data/build.py` exportálóra külön [MIT-licenc](open-data/LICENSE-CODE.txt) vonatkozik. Ezek nem terjednek ki automatikusan a repó többi fájljára. A csomag helyi újraépítése: `python3 open-data/build.py`, ellenőrzése: `python3 open-data/build.py --check`.
