# DÖR diagnosztikai alapmérés, 2026. december 4.

A kiinduló kiadás azonosítója: `1782c7197aae644da734b362e406c7cba10b9239`. A számok azt írják le, ami ebben az állományban szerepelt. Nem azt, hogy hány szervezet működik egy országban, vagy hány állítást igazolt függetlenül ember.

## Ország- és adatlaplefedettség

- 249 nyilvántartott ország/terület, 249 országoldal és hozzájuk rendelt adatkészletjegyzék. 19 területen van legalább egy szervezeti rekord, 230 területen nincs szervezeti rekord. Az adathiány nem bizonyított nulla.
- 393 szervezethez és 156 oktatási rekordhoz önálló világméretű adatlap készült. A 12 külön ausztriai foglalkozásrekord nem önálló szervezet. A kompatibilitási és archív útvonalakat nem szabad második szervezetként számolni.
- A korábbi HTML-ellenőrzés 935 profiloldalt és 306 kompatibilitási útvonalat talált. A teljes vizsgálat 1 217 HTML-fájlon 13 926 belső hivatkozást ellenőrzött, jelzett belső linkhiba nélkül.
- Az aktuális forrásellenőrzésben 288 egyedi cím közül 257 volt technikailag elérhető. 135 szervezethez nincs rögzített eseményforrás. A technikai elérhetőség nem mezőszintű igazolás és nem publikált eseményszám.

## Egyenkénti rekordellenőrzés: mit lehet és mit nem lehet igazolni?

A 393 szervezeti rekordhoz van profilszintű forráslista és ellenőrzési dátum. Az ellenőrzött 918 forrásbejegyzés a forrás címkéjét, címét és típusát adja meg; a név, cím, szerep és többi állítás hozzárendelése, valamint a forrásonkénti ellenőrzési idő ettől még nincs rögzítve. Ennek hiányában az állításokat nem szabad mezőnként hitelesítettnek mutatni.

A 156 oktatási rekordhoz van forrás-URL vagy forráslista, de 112 ausztriai rekordnál nincs egyedi ellenőrzési dátum. A szervezeti rekordok közül 94 nem közöl honlapot; ez nem jelenti azt, hogy nincs honlapjuk vagy nem működnek. A kilenc város nélküli szervezet országos hatókörű, ezért a város hiánya itt önmagában nem technikai hiba.

## Reprodukált hibák

- Azonos napra dátumozott esemény eltűnhetett a szervezeti adatlapról, miközben a globális naptárban még helyesen megjelent. Az adatlap eltérő lejárati szabályt használt.
- Az általános profilszöveg elsődlegesnek nevezett minden forrást akkor is, amikor a rekordhoz csak független vagy másodlagos közlés volt rendelve.
- Az országoldal keresési előnézete a címet nem szűrte, ezért üres eseménylista mellett is mutathatott oda nem tartozó eseményt.
- A dallasi automatikus forrás rögzített októberi útvonal. Látható a gördülő naptár, de a mintában nem igazolható új hónapra feldolgozható, strukturált esemény. A hivatkozás átállt a hónaptól független, közvetlen kiadói naptárra. Ezzel nem igazolt új program vagy a helyi HTML-formátum teljes automatikus feldolgozása.

## Elvégzett reszponzív ellenőrzés

- 1 214 normál böngészőoldal egyenként 320 és 1 440 px-en; a két átirányító eset és a Google ellenőrző dokumentuma külön vizsgálva.
- 169 reprezentatív Chromium méret–oldal kombináció (320–3 840 px); 45 meglévő interakciós és négy célzott cím-/esemény-előnézeti próba.
- Mind a 249 országoldal dinamikus, 320 px-es próbája és 794 megjelenő belső adatlaplink ellenőrzése. 244 ország legalább egy kategóriájában várt üres állapot jelent meg. Ez nem vizuális hiba, hanem az adatlefedettség korlátja.
- A képernyőméret-söprés Chromiumban futott; önálló Safari/Firefox készülékpróbát nem igazol.

## Felülvizsgálati sorrend

1. A már publikus, nagy súlyú állítások: identitás, szerep, működési hely, nyilvános elérhetőség és szervezeti kapcsolat. Előnyben a konkrét elsődleges forrás.
2. Változó adatok: aktuális forrás, nyitott esemény, oktatási időpont, regisztráció és kapcsolattartás. A dátumozott forrást és az esemény publikálását külön jelöljük.
3. Mélységi állítások: történeti bekezdések, mérföldkövek, tagság, tevékenység és nyelv. Mezőnkénti vagy szükség szerint több forrás. Nem automatikus minősítés egy működő link alapján.
4. Adat nélküli országok: név szerinti, országonkénti kutatás; formális és informális nyilvános szervezők. Forrás nélkül marad a „nem dokumentált” állapot.

A full offline diagnosztika aktuális jelentéséből kell az azonosítók szerinti javítási sort képezni. A jogi/tartalmi bizonyíték kézi olvasása nem helyettesíthető a weboldal válaszkódjával.
