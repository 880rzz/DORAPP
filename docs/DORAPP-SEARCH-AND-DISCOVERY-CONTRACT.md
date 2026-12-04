# DÖR: keresőkapcsolatok és diaszpóra-kutatási rend

Ez a szerződés a keresés, az adatlapok közötti hivatkozások, valamint a hivatalos és informális szereplők feltárásának közös szabálya. A találat, a jelölt, a hiteles adatlap és a ténylegesen éles rekord nem ugyanaz.

## 1. Keresőmezők közötti szerződés

Minden oldaltípusnál a HTML-ben és a generált JS-felületen ténylegesen megjelenő kezelők a leltár alapjai; teszt hiányában az állapot „nem tesztelt”, nem „átment”. Ellenőrizni kell a kezdőlapot, országoldalt, országlistát, térképes és listás útvonalakat, a Wikipédia-alapú személy- és szervezetkeresőt, valamint ahol alkalmazható az oktatási, esemény- és archív nézetet. A globális gyorskereső találata nem automatikusan országoldali rekord.

| Csoport | Adat vagy kapcsolat | Elvárt viselkedés |
|---|---|---|
| Szabad szöveg | Név, igazolt névalak vagy kereshető leírás; ország, város és kategória csak a felület deklarált mezői szerint. | Ékezet és kis-/nagybetű ne akadályozza a magyar keresést; az eredeti írásmód maradjon a találatban. Szóköz, üres érték, kötőjel, több szó, nem létező érték, ENTER és törlés külön próba. |
| Földrajz | ISO-kód → esetleges régió → tényleges város → pontos cím. | Ország és város ne legyen felcserélhető. Az országos ernyőnél a város hiánya nem hiba. Város és cím egyidejű szűrése metszet, a meg nem adott mező nem szűr. Hibás vagy üres geometriánál a listás útvonal maradjon elérhető. |
| Típus és kategória | Szervezet, civil kezdeményezés, oktatás, esemény, tevékenység, személy; típus és címke külön. | Egy típuson belül több választás az ott dokumentált logikát követi; külön dimenziók együttesen szűkítenek. Azonos név különböző típus vagy ország esetén nem automatikus összevonás. |
| Eseményidő | Kezdés, zárás, helyi időzóna, érvényességi/archív állapot. | Ugyanaz az esemény ugyanazon az alkalmazási napon azonos feltétel szerint legyen aktív az előnézetben, a teljes listában és a szervezeti adatlapon. Dátumszűrés és lejárat előzze meg a limitet, lapozást és számlálást. |
| Forrás és Wikipédia | Ellenőrzött Wikipédia/Wikidata kapcsolat, nem automatikus relevancia. | Élő/elhunyt és szervezet külön szűrhető, az ismeretlen személyállapot nem lesz automatikusan élő. A Wikipédiára mutató belső jelölő és külső URL ugyanarra az entitásra tartozzon. |
| Állapot | Találat, nincs találat, nem publikált adatkészlet, részleges beolvasás, technikai hiba. | Az egyes állapotok külön üzenetet kapnak. Töltés nem jelenhet meg „nincs találatként”; várt üres ország nem hálózati hiba. |
| Útvonal és felület | Keresőmező → URL-paraméter → előnézet → találatszám → rekord → adatlap → vissza. | A megosztott link azonos szűréssel nyílik; reset törli a kezelt paramétereket; a találat kanonikus célra visz. Mobilon és asztalon az adatlogika azonos. Billentyűzetes fókusz, aktív választás, státuszjelzés, görgetés és elérhető visszalépés tesztelendő. |

Az audit nem egyezik meg azzal, hogy a kódból visszaolvassuk a tesztelt szabályt. Lehetőség szerint kis, ismert fixture-adatokból előre számítjuk az elvárt eredményt, tesztelünk pozitív és negatív esetet, és az alkalmazás ténylegesen megjelenített számát, kártyáját és célútját hasonlítjuk hozzá. A tisztán szerkezeti (HTML/JSON) és a működési (böngésző) tesztek külön állapotot kapnak. A már dokumentált hiány nem új regresszió, de jobb mérési eredményként sem számolható.

## 2. Adatkapcsolati és névegyeztetési modell

- **Ország/terület → entitás.** Az ISO-kulcs a technikai egyezés alapja. Székhely, rendezvényhely és működési terület nem cserélhető fel; több működési ország esetén külön forrással jelölt kapcsolat szükséges.
- **Szervezet/kezdeményezés → program.** Szervező, társszervező, helyszín és támogató külön szerep. Egy helyszín említése nem szervezői vagy tagsági bizonyíték. Csak azonosított belső azonosítóra épülhet gépi kapcsolat; külső szereplő maradhat forrásolt szöveg/lánc, neki nem hozunk létre hamis belső ID-t.
- **Oktatás → intézmény/helyszín.** Lehet foglalkozás, nem önálló szervezet. A tanoda, iskola és fogadóhely egymásra hivatkozhat, de nem duplikálható egyetlen keresési rekordként vagy automatikusan egyesületként.
- **Névváltozat → meglévő azonosító.** Stabil URL, eredeti névalak, lokalizált alias. Gépi egyezésnél előbb ország, nyilvános szervezői URL/azonosító és lokalitás, utána név, végül szerkesztői döntés. Azonos közösségi nyelv vagy rövidítés nem elegendő.
- **Kapcsolat → bizonyíték.** Tagság, ernyő, képviselet, fenntartó, önkéntes közreműködés és korábbi történeti kapcsolat külön típus. Ha időhöz kötött, kezdő/záró állapotot adunk; nyílt státuszt nem állítunk elavult forrásból.
- **Profil és keresőindex.** Egyedi kulcs típus + ország + ID. Az útvonal, aktív/archív állapot és elérhető adatok egyezzenek az elsődleges rekorddal. A kompatibilitási címek nem második találatok. Közzé nem tett országkategória vagy függő jelölt nem számít találatnak.
- **Dallasi eset.** Havi URL-t nem használunk általános automatikus naptárként. A gördülő útvonal megléte és a program sikeres beolvasása eltérő bizonyíték; saját formátumhoz dokumentált forrásadapter szükséges.

Kötelező blokkoló: törött saját kanonikus hivatkozás, duplikált kulcs, ugyanarra az egységre két eltérő kanonikus cél, országellentmondás, hibás esemény–szervező belső kapcsolat, archív tétel igazolt aktív szűrésben. Felülvizsgálandó: ismeretlen jelentésű külső szervezőnév, konkrét szerep nélküli kapcsolat, ugyanilyen nevű jelölt, forrás nélküli állítás és hiányzó kategória. Geometria elérhetetlenségére listás tartalék kell.

## 3. Kétpályás szervezetkutatás

A jogi forma csak egy mező. Nem előfeltétel ahhoz, hogy egy közösség létezzen, és soha nem következtethető ki névből, domainből, Wikipédia-jelenlétből vagy attól, hogy valaki szervez egy eseményt.

### Hivatalos pálya

1. Nyilvános nyilvántartás, fenntartó, kormányzati/települési intézmény, nagykövetség és ernyőszervezeti jegyzék.
2. Saját honlap és hivatalos programnaptár. A szervezet azonos neve, helye és elérhetősége közvetlenül egyezzen. Jogi alak és alapítás csak az illetékes vagy kifejezett elsődleges forrásból.
3. Keresés magyarul és a fogadó ország nyelvén, majd angolul. Országról városokra és régiókra bontás; jelentős város és kis közösségi centrum is kerüljön a mintába.

### Nyilvános civil pálya

1. Nyilvános szervezői oldal, könyvtári/művelődési házas program, települési eseménynaptár, iskola, közösségi hely, néptánccsoport, klub, kör, hétvégi tanoda, helyi diaspora-kezdeményezés, asztaltársaság, nyílt programsorozat. Példa a vizsgálat típusára: egy bécsi asztaltársaság attól még lehet dokumentálható közösség, hogy nincs bejegyzett egyesületi neve.
2. Nyílt közösségi oldal vagy esemény **felderítő nyom**. A szervező által nyilvánosan megadott, stabil, belépés nélkül ellenőrizhető csatorna kiegészítő vagy első kézből származó működési bizonyíték lehet. Nem vizsgálunk vagy gyűjtünk csoporttagokat, zárt bejegyzéseket, magánelérhetőséget vagy nyilvánosan nem hirdetett találkozóhelyet.
3. Önálló informális adatlaphoz legyen saját nyilvános szervezői bizonyíték **és** független intézményi/sajtó vagy helyszíni partneri megerősítés. A két anyag ugyanazt a nevet, magyar közösségi kötődést és települést vagy működési területet támassza alá. Közös szerző, közös tartalom vagy szindikált hír nem két forrás. Eseti társasági hírből nem lesz rendszeres klub.
4. Friss működési bizonyíték nélkül a kezdeményezés státusza „felülvizsgálandó” vagy igazolt történeti, nem aktív és nem megszűnt. Hiányzó jogi státusznál nincs „bejegyzett egyesület” állítás. Megadott nyilvános kapcsolati csatorna nélkül nincs kapcsolatgombra kitalált cím.

### Forráslépcsők és felülvizsgálati döntés

| Szint | Mit állíthatunk? |
|---|---|
| Keresési találat, Wikipédia, Wikidata, RSS | Csak felderítő találat. Nem igazol címet, jogi formát, aktív működést vagy egyáltalán adatlap-jogosultságot. |
| Saját nyilvános forrás | Csak az ott ténylegesen állított név, szerep, elérhető program vagy hely, feljegyzett nap és bizonyíték alapján. |
| Független intézményi megerősítés | A megfelelő szerepben külön bizonyíték a kapcsolat és a hely ellenőrzésére. Ellentmondás esetén nem publikáljuk a bizonytalan állítást. |
| Szerkesztői jóváhagyás, PR, sikeres teszt, igazolt Pages | Az adott verzió és igazolt mezők publikációja, nem a teljes szervezet minden jövőbeli adatának garanciája. |

A kétpályás kiegészítő futás korlátozott számú nyilvános hírcsatorna-lekérdezésből is képez felderítő sort. A sor **nem** mutatkozik a nyilvános szervezeti nézetben. A talált várólistát felülvizsgálható futási jelentésben rögzíti, automatikus kanonizálás nélkül; hibás elérés önmagában nem töröl és nem zárja le az ország kutatását. A közösségi felületeken nincs automatikus, zárt csoportot bejáró folyamat. A felülvizsgálat szükségképpen több forráscsatornát használ.

Minden megkísérelt kutatásnál külön: ország, helyi névalak, nyelv, pálya, forrástípus, keresés ideje, érdekes találat vagy technikai akadály. Nem tekintjük lezártnak az országot egy query, negatív eredmény vagy állapotjelző alapján. Beszámolás: országok megkísérelve / forrás elérve / jelölt / elsődleges bizonyíték / szerkesztőileg jóváhagyva / adatlap éles / nincs adat. A szakmailag dokumentált negatív eredmény más, mint az üres eredménylista.
