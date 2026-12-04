"""Small shared rules for evidence-backed publication of DORAPP profile data."""
from urllib.parse import quote, urlsplit

BASE = "https://www.diaszporaterkep.hu"


def verified_public_roles(rows):
    """Only publish explicitly verified professional relationships with a public source."""
    def verified(row):
        if not isinstance(row, dict):
            return False
        if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("name", "role", "sourceUrl")):
            return False
        try:
            target = urlsplit(row["sourceUrl"])
            return row.get("status") == "publicly-verified" and target.scheme == "https" and bool(target.hostname) and not target.username
        except ValueError:
            return False

    return [row for row in (rows or []) if verified(row)]


def austria_canonical(kind, item):
    """Prefer the worldwide leaf for an exact Austrian mirror, retaining the old URL."""
    old = {"organizations":"szervezetek", "education":"oktatas", "events":"esemenyek"}
    if kind not in old:
        raise ValueError(f"Unknown profile kind: {kind}")
    ident = quote(str(item["id"]), safe="")
    excluded = {"candidate", "unverified", "needs-review", "needs_review"}
    if kind == "organizations" and (item.get("entityClass") == "activity" or item.get("status") in excluded):
        return f"{BASE}/{old[kind]}/{ident}.html"
    # Austria's organization, education and event datasets are exact compatibility
    # mirrors built by generate_global_compat.py, not inferred matches by name.
    return f"{BASE}/countries/at/{kind}/{ident}.html"


def primary_entity_id(canonical, legacy_fragment):
    return canonical + ("#entity" if ("/countries/at/organizations/" in canonical or "/countries/at/education/" in canonical) else legacy_fragment)


def canonical_mirror_graph(root, canonical, fallback):
    """Reuse the generated worldwide graph for an Austrian HTML compatibility page."""
    import json
    from pathlib import Path
    import re
    from urllib.parse import unquote
    if not canonical.startswith(BASE + "/countries/at/"):
        return fallback
    generated_path = Path(root) / unquote(urlsplit(canonical).path).lstrip("/")
    try:
        text = generated_path.read_text(encoding="utf-8")
        match = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', text)
        result = json.loads(match.group(1))
        nodes = result["@graph"]
        if any(n.get("@id") == BASE + "/#publisher" for n in nodes) and any(n.get("@id") == canonical + "#page" for n in nodes):
            return result
    except (OSError, AttributeError, KeyError, TypeError, json.JSONDecodeError):
        pass
    return fallback
