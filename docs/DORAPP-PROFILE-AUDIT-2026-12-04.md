# DÖR-adatlapok: kereső-, forrás- és adatvédelmi audit

Dátum: 2026-12-04. Az audit szervezeti, oktatási és eseményadatlapokra vonatkozik. A 933 statikusan előállított oldalban benne vannak az ugyanarra a rekordra mutató ausztriai kompatibilitási címek is; ez nem 933 külön entitás.

| Réteg | Világszerte | Ausztriai kompatibilitási URL-ek |
| --- | ---: | ---: |
| Szervezeti és intézményi adatlap | 393 | 163 |
| Oktatási adatlap | 156 | 112 |
| Eseményadatlap | 68 | 41 |

## Javítás

- A 304 igazolt ausztriai tükrözött párnál az országon belüli levéloldal az elsődleges. A korábbi URL-ek tartalma és hozzáférhetősége megmarad. Egyazon rekord nem kap két sitemap-bejegyzést vagy két külön nyilvános séma-azonosítót. Az olyan csak kompatibilitási adatútvonalon létező tevékenység, amelynek nincs globális párja, önálló marad.
- A profil külön kezeli az ismert települést, a valódi helyszínt és az igazolt országos vagy regionális szolgáltatási területet; a kapcsolat nem automatikusan azonosság. Az online esemény virtuális helyszínt csak közzétett, egyértelmű online helyszín alapján kap. A pusztán településsel jelölt esemény nem kap kitalált helyszínt vagy eseményjelölést.
- Megjelennek a már forrással rendelkező oktatási rekordok korábban figyelmen kívül hagyott hivatkozásai. A tanfolyam, a helyszín és az intézmény eltérő kategória. A teljes állomány frissítési dátuma nem egyedi profil-ellenőrzés.
- A Központi Szövetség a kiadó és fenntartó, a Bécsi Magyar Iskola Be Smart Kids Club csapata a készítő. Ugyanezt mondja az impresszum, a géppel olvasható belépő és az entitásgráf.
- A Wikipédia-jel dekoráció: az üres `alt` helyes, ha a link felirata a képernyőolvasónak is közli a rendeltetést. Az áttekintett profilok valódi fejlécfotó helyett a DÖR közös megosztóképét használják, a megosztókép leírása nem állítja, hogy az adott eseményt ábrázolná.
- Név szerinti szakmai szerephez külön nyilvános forrás és igazolt státusz kell. A három, e feltételnek nem megfelelő szerepet kivettük a jelenlegi nyilvános katalógusból; a vonatkozó szervezeti rekordok megmaradnak. Három ellenőrzött honlapnál HTTPS-re vagy igazolt aktuális HTTPS-oldalra frissült a hivatkozás. Az intézményi elérhetőségek nem lettek tömegesen törölve pusztán a szolgáltató vagy cím alakja miatt.

## Ellenőrzési kapu

A `scripts/audit_profile_surfaces.py` az összes előállított adatlap címét, főcímét, nyelvét, canonical célját és sitemap-szerepét, strukturált kiadói azonosítóját, az impresszum/adatvédelem linket, a közvetlenül külső beágyazásokat és a képek alt attribútumát ellenőrzi. Ez forráskód- és kimeneti ellenőrzés, nem jogi tanúsítás, nem Google-indexelési és nem AI-ajánlási ígéret.

Nem állítunk minden külső forrásnapló naprakészségét, linkenkénti hatósági vagy jogi felülvizsgálatot, illetve minden szolgáltatói adatkezelési feltétel ellenőrzését. Az egyedi rekordok igazolási dátumait, a nyilvánosságra hozatal jogalapját és a formális adatkezelői, megőrzési, illetve adattovábbítási feltételeket külön kell kezelni.

Hivatkozás: [Google canonical útmutató](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) · [Google eseményjelölés](https://developers.google.com/search/docs/appearance/structured-data/event) · [Schema.org sameAs](https://schema.org/sameAs) · [EU GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj) · [WCAG 2.2: alternatív szöveg](https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html).
