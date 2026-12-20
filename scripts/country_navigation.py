"""One local navigation for DÖR country landings and canonical detail pages."""
from html import escape

# Cache key shared by the DÖR navigation JavaScript and editorial CSS.
COUNTRY_MENU_VERSION = "atlas-20261205-1-mobile-opening-20261217"
LOCAL_LINKS = (
    ("terkep", "Térkép", '<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15"/>'),
    ("kereso", "Kereső", '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>'),
    ("kozossegek", "Szervezetek", '<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a6 6 0 0 1 12 0v2M16 5a3 3 0 0 1 0 6m2 3a5 5 0 0 1 3 4v2"/>'),
    ("oktatas", "Oktatás", '<path d="m2 9 10-5 10 5-10 5zm4 2v5c3 3 9 3 12 0v-5m4-2v6"/>'),
    ("programok", "Programok", '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18m-14 5h3m4 0h3"/>'),
)


def icon(paths):
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + paths + '</svg>'


def country_navigation(country_name, *, country_url="", world_url="../../#vilag"):
    links = [
        f'<a href="{escape(country_url + "#" + section)}">{icon(paths)}<span>{label}</span></a>'
        for section, label, paths in LOCAL_LINKS
    ]
    back = icon('<path d="M20 12H4m7-7-7 7 7 7"/>')
    links.append(f'<a class="country-nav-return" href="{escape(world_url)}">{back}<span>Vissza a világtérképhez</span></a>')
    return f'<nav class="country-nav" aria-label="{escape(country_name)}: országmenü">{"".join(links)}</nav>'
