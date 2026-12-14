# DÖR belső adatminőségi és kiadási szabályzat

A szervezet felvétele, egy mező ellenőrzése és egy forrás technikai elérése három külön állapot. A nyilvános rekordban sem az ismert név, sem egy működő link, sem a korábbi ellenőrzés dátuma nem igazolja automatikusan a többi állítást.

## 1. Kézi adatellenőrzés és bizonyíték

| Állapot | Jelentés | Teendő |
|---|---|---|
| Igazolt | A hivatkozott, azonosított forrás a konkrét állítást közli, az ellenőrzés dátuma rögzítve. | Csak azt publikáljuk, amit a forrás valóban alátámaszt. |
| Felülvizsgálandó | Van adat vagy általános profilszintű forrás, de a konkrét mező bizonyítéka hiányzik, régi vagy ellentmondásos. | Első kézből ellenőrizni; az eredeti adatot nem felülírni sejtés alapján. |
| Nem dokumentált | Nincs közölhető, igazolt adat. | Hagyjuk üresen; nem következtetünk személyre, címre, jelenlétre, jogi státuszra, évre vagy nyelvre. |
| Technikai akadály | A forrás nem töltődött be, korlátozott, tiltott vagy nem értelmezhető. | Naplózni; nem állítani, hogy a szervezet megszűnt vagy nincs programja. |

Elsődleges bizonyíték: maga a szervezet, szervező vagy fenntartó; jogi állításnál a megfelelő nyilvántartás, földrajzi vagy intézményi állításnál illetékes intézményi forrás. Megbízható, független közlés segíthet az alapítás, működés, esemény vagy névváltozat ellenőrzésében. Wikipédia és Wikidata hasznos kiindulópont és azonosító; nem igazol automatikusan címet, aktív működést vagy szervezeti kapcsolatot. Két forrás ütközésekor ne válasszunk magabiztosan: jegyezzük fel, melyik állítást kell tisztázni.

- Legyen stabil rekordazonosító, ország és érthető megnevezés. Régió, város és koordináta csak az igazolt pontossággal, az adott országhoz tartozóan; országos ernyőnél ne tételezzünk fel helyi irodát.
- A történet, alapítás, tevékenység, nyelv, célcsoport, tagság, cím, honlap és közösségi fiók önálló állítás. Több állítást tartalmazó szöveghez több forrás is kellhet. A forrás szerinti pontos névalakot és dátumot őrizzük meg.
- Telefonszám, e-mail, címpont és személynév csak a kiadó vagy szervezet által nyilvánosan megadott, az adott szerephez szükséges adatként közölhető. Magáncím, név- és e-mailmintából következtetett elérhetőség, zárt csoport vagy tagsági lista nem kerülhet a naplóba vagy a publikációba.
- A hiányzó adat nem hiba, ha nincs igazolható érték. A régi rekord általános forrása **nem** mezőszintű igazolás és nem alap új állítás publikálására.
- A módosított mező bizonyítéka legyen ellenőrzött, az adott állításhoz kötött és dátumozott. A szerkesztő feladata az egyezés igazolása, az automatika csak a bizonyíték struktúráját ellenőrzi. Példa:
  ```json
  {
    "fieldEvidence": {
      "city": {"url":"https://example.org/contact","checkedAt":"2026-12-04"},
      "intro": [
        {"url":"https://example.org/about","checkedAt":"2026-12-04"},
        {"url":"https://example.org/programs","checkedAt":"2026-12-04"}
      ]
    }
  }
  ```
- Bizonyítékhiány esetén a régi rekordot a javítási sorba tesszük; nem állítjuk ellenőrzöttnek és nem töröljük csendben. Az új vagy érdemben módosított szervezeti és oktatási állításhoz konkrét bizonyíték kell; a szerkesztési PR a közzétételt megelőző ellenőrzés. A napi automatikus szervezetkutatás jelölteket készít elő, de új szervezetet nem emel át ellenőrzés nélkül a nyilvános törzsbe.

## 2. Beolvasás és naptár

1. Csak nyilvános, erre kijelölt, az adott szervezethez tartozó forrást dolgozzunk fel. Ellenőrizzük a tényleges szervezőt, dokumentált hatókört és az eseményoldalt. Zárt tartalmat, bejelentkezést és korlátozást ne kerüljünk meg. Egy keresési találat vagy egy kattintható link nem forrásbizonyíték.
2. Elsődleges a gördülő élő naptár; fix év/hó csak dokumentált történeti lekérdezéshez, automatikus frissítéshez külön felülvizsgálati jelzéssel. Program, közzététel és elérhetőség külön mérőszám. Kódhibától és korlátozástól megkülönböztetendő az igazolt üres forrás.
3. Relatív linket a dokumentum érvényes báziscíméhez oldunk fel. Azonos tényleges link, önhivatkozás, CSS és kép nem önálló esemény. Tartsuk be az oldallátogatási keretet és az ideiglenes kiszolgálói korlátozást; a kimaradt tételek miatt az import részleges, ne üresként jelenjen meg.
4. Állandó azonosító és kanonikus URL. Ismétlődést csak az egyező szervező, dátum, helyszín és forrás bizonyítékával vonjunk össze. A régi cím egyértelműen a kanonikus oldalra vezessen. A több külön időpont külön esemény; nincs automatikus „egész napos” vagy látogatói időzóna szerinti időpont-átírás. Lejárt program maradjon visszakereshető archívumban, az aktív listában ne jelenjen meg.
5. Újraépítés előtt az új főági állapottal egyeztetünk. Bizonyítottan független adatok újrafelhasználhatók; érintkező tartalomnál teljes újraellenőrzés következik. A sikeres futás vagy összevonás önmagában nem élesítés.

## 3. Öndiagnózis és rendszeres ellenőrzés

- Helyben és CI-ben: determinisztikus adat- és útvonalaudit, minden elérhető ország- és profildataset ellenőrzése, hibáknál rekordazonosító és ok. A jelentés ne tartalmazza a privát mezők értékét. Forráshiány és nem igazolt mező külön teendő, nem sikeres ellenőrzés.
- A kiadási ellenőrzés blokkoló hibái: hibás JSON, ismételt vagy feloldhatatlan azonosító, hibás ország/publikált útvonal, hibás belső link, elveszett archív útvonal és az új, bizonyíték nélkül módosított szervezeti vagy oktatási állítás. A fennálló hiány nem írható át zöld státuszra az audit kedvéért.
- Minden kiadásnál reszponzív és interakciós teszt: fejléc, nyelvkeresztlink, térkép és listás alternatíva, keresés és billentyűzet, országszűrő, kategóriák, üres/hibaállapot, aktuális és archív program, lapozás és kapcsolat. Keskeny mobil, tablet, nagy monitor; automatán futtatott böngésző és valódi készülék tesztje ne szerepeljen azonosként.
- Élő ellenőrzés: az adott Pages kiadást azonosítjuk. HTTP 200 önmagában nem elég; a látott út és adat egyezzen a kiadással. A statikus audit minden útvonalat ellenőrizhet, a vizuális/interaktív próba az egyes sablonok reprezentatív példányain fut. Nem állítunk minden aloldalra külön kézi ellenőrzést.
- Javítási sorrend: publikációt/adatot veszélyeztető hiba → rossz identitás vagy forrás → hiányzó bizonyíték → felületi és szöveges finomhangolás. A javítási napló írja le a tünetet, forrást, hatókört, pontos okot, regressziós tesztet és az éles ellenőrzést.

A dokumentum és a gépi jelentés nem adatvédelmi vagy szervezeti jogi megfelelőségi igazolás.

## Szervezet által visszaigazolt adatlap

A szervezeti adatlap címénél látható pipa nem következik az ország kutatási
állapotából, a saját honlap meglétéből vagy egy korábbi forrásellenőrzésből.
A szerkesztő csak a már nyilvános forrásokkal alátámasztott adatlap szervezeti
visszaigazolása után rögzít bejegyzést, miután a szervezet hivatalos csatornáját
és a nyilatkozat hatókörét ellenőrizte. A beérkező levél önmagában nem jóváhagyás.

Az országkód és a stabil szervezeti azonosító alatt a
`data/organization-confirmations.json` kizárólag négy közzétehető mezőt
tartalmazhat: `status: "editor-approved"`, `channel: "verified-official-channel"`,
`confirmedOn` (ISO dátum) és `profileSha256`. Az utóbbit az adott forrásrekordra
a `scripts/organization_confirmation.py` `profile_digest` függvénye adja;
Ausztriánál a kanonikus rekord a `data/organizations.json` fájlból származik.
A szervezeti levél, feladó személyes adata és melléklete nem kerül a nyilvános
tárolóba. A pipa a visszaigazolt szervezeti adatlap ilyen változatára vonatkozik,
nem az utólag szinkronizált eseményekre vagy minden külső hivatkozásra. A
forrásrekord változása, a bejegyzés visszavonása vagy hiánya esetén a jelzés eltűnik.
