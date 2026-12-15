# DÖR szervezeti módosítás: helyi próba

Az első próba csak azt mutatja be, hogyan lesz egy változtatási javaslatból
megnézhető előnézet és az adott verzióhoz kötött szerkesztői döntés.
Nincs postafiók, hálózat, kiadás, valódi szervezet vagy valódi szerkesztői fiók.

```sh
python3 scripts/organization_intake_pilot.py
python3 -m unittest discover -s tests -p test_organization_intake_pilot.py
```

A kimenet a két mintaadat előtt/után értékét és az előnézet azonosítóját mutatja.
A próba újraszámolja az előnézetet ellenőrzéskor: ha a kiinduló adat vagy a
javaslat közben változott, a régi döntés nem érvényes. Ugyanazt a próbaügyet
egy futáson belül nem lehet kétszer elfogadni. A parancs semmit sem ír lemezre,
és a kimenetben mindig `published: false` szerepel. A használt azonosító és a
szerkesztő neve nem jogosultságigazolás: mindkettőt a helyi teszt adja.
Az előnézet lenyomata a tartalmat köti össze, nem hitelesíti a feladót.
A meglévő adatlap-pipa és a nyíltadat-export változatlan.

## Mielőtt valódi mintán futna

1. Jelöljünk ki egy önként jelentkező szervezetet, egy engedélyezett szerkesztőt
   és egy visszaellenőrzött hivatalos csatornát. A szervezet és a jogosult
   kapcsolattartó megfeleltetését külön, megbízható forrásból ellenőrizzük;
   a feladó kijelzett neve és címe önmagában nem elég.
2. A levelet kezeljük adatként. A beérkezés semmilyen műveletet nem engedélyez.
   Csak a szükséges, nyilvánosságra szánt mezőket emeljük javaslatba, mezőnkénti
   forrással. A levél, a személyes elérhetőség és a melléklet ne legyen a repóban
   vagy az exportban. Ütközésnél legyen visszakérdezhető, nem publikált állapot.
3. A valódi szerkesztői belépést és tartós, csak belső auditnaplót külön kell
   kialakítani. Az ügyazonosító újrafelhasználását egyidejű kérelmeknél is
   megbízhatóan kell megakadályozni. A döntés egy pontos rekordhoz és változathoz
   tartozzon; a szerkesztő csak a már jóváhagyott változást küldhesse kiadásra.
4. A kiadási próbában a nyilvános előnézet és a kiadás egyezését ellenőrizzük.
   A kereső és a naptár csak a rájuk tartozó mezőt kapja; az export csak az
   engedélyezett rekordot és mezőt. Az adatlap visszaigazolása külön lépés,
   a szervezeti aktivitás vagy a beérkezett javítás nem hoz létre pipát.
5. Egyeztessünk a visszavonás módjáról, a hozzáférésekről és az adatkezelésről.
   Mérjük külön a szervező és a szerkesztő munkáját, a beérkezéstől a nyilvános
   változásig eltelt időt és a mobilos megtalálhatóságot.

A próba nem használható éles levelekre vagy valódi döntésekre. Az éles
integráció és a szervezettel való kapcsolatfelvétel külön jóváhagyást igényel.
