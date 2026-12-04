# DÖR technikai javító prompt és elfogadási feltételek

Az 880rzz/DORAPP aktuális főágából indulj; tartsd érintetlenül a más célú PR-eket.
1. Az esemény helyi, forráson feltüntetett órája legyen elsődleges. Ismeretlen időzónát ne találj ki. Közös lejárat a fő- és országos naptárban, a keresőben és a buildben, beleértve a végidő nélküli és egész napos eseteket.
2. A lejárat ne törölje a már publikált linkeket. A lejárt részletoldalak kapjanak archív jelölést. A szándékosan korrigált, törölt jövőbeli tartalmakat ne állítsd vissza.
3. Javítsd a Lola leírását a színház hivatalos műsora alapján; tartsd meg a BMI jegyoldalát. Egy későbbi automatikus import ne írja vissza a félbeszakadt szöveget.
4. A térképen ne adj hamis határt vagy koordinátát. Mind a 249 ország és terület legyen elérhető a térkép mellől; mondd ki, ha egy ország csak a listában választható. A kereső billentyűzetes kiválasztását a képernyőolvasó is kapja meg.
5. Mutasd külön a forráscímek elérhetőségét, a beolvasás naplóját és a létrehozott naptárállományt; egyikből se következtess a másik sikerére. A sikertelen, forrás nélküli és nem feldolgozott esetek ne jelenjenek meg sikerként.
6. Futtasd a Python- és JS-regressziót, a linkellenőrzést és a változatlan CI-kapukat. Csak sikeres CI és PR után élesíts; ellenőrizd a tényleges oldalt Bécs és New York időzónájával, a Lola és az archív adatlapokat, a billentyűzetes keresést és a térképlistát.

Hatókör: a jelenlévő eseményadatok archiválása, nem a korábban már eltávolított rekordok tömeges visszaállítása. A 70 geometria nélküli területhez közvetlen listás választás tartozik, nem önkényes térképi ábrázolás. A forráslefedettségi hiányok láthatók maradnak; azokat külön forráskutatás zárja le.
