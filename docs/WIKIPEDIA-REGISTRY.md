# Wikipédia-hivatkozások szerkesztése

A nyilvános kereső a `/wikipedia/` címen érhető el. A honlap keresőjében a személyek neve és az ellenőrzött szervezetek neve, rövidítése és szócikkcíme is kereshető.

Szerkesztési forrás: `data/encyclopedia.json`. Csak önálló, a konkrét személyről vagy szervezetről szóló szócikk kerülhet be. Egy névazonosság, entitás-említés vagy puszta Wikidata-rekord önmagában nem Wikipédia-egyezés. A szervezeti rekord kulcsa az ISO-országkód és a létező DÖR-azonosító. Az ország a DÖR-rekord besorolását jelöli, nem feltétlenül székhely vagy a szervezet teljes működési köre.

Minden rekordhoz legalább egy, nem Wikipédia-forrást és ellenőrzési napot tárolunk. Élő személyről csak dokumentált nyilvános szerepet, nevet és országkapcsolatot rögzítünk; lakcím, kapcsolati vagy egyéb nem szükséges adat nem kerül a katalógusba. Elhunytként csak igazoltan elhunyt személy jelölhető. A történeti országkapcsolat nem jelenlegi lakóhely-állítás. Szervezeti személykapcsolatot csak külön igazolt, nyilvános kapcsolatnál adjunk meg. Új gyűjtésnél a hiányzó találat ne váljon nemlétezési állítássá; a jelöltek addig nem kerülnek az éles listába, amíg az egyezést nem ellenőriztük.

A `/assets/wikipedia-w.svg` a [Wikimedia Commons hivatalos Wikipédia W jelvénye](https://commons.wikimedia.org/wiki/File:Wikipedia%27s_W.svg). A jelzés külső szócikkre vezet, nem utal támogatásra vagy partnerségre. Az oldal használatához nincs szükség Wikipédia-beágyazásra vagy harmadik féltől érkező kérésre.

A profilokat, a világkeresőt, a statikus Wikipédia-keresőt és a sitemapet a meglévő DORAPP-generátorokból kell újraépíteni.
