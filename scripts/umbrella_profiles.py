"""Render sourced Austrian umbrella relationships identically on both profile routes."""
from html import escape
from urllib.parse import urlsplit


def esc(value):
    return escape(str(value or ""), quote=True)


def public_url(value):
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and not parsed.username and not parsed.password


def confirmed_relationships(row, umbrellas):
    for relationship in row.get("memberships") or []:
        target = umbrellas.get(relationship.get("umbrellaId"))
        if target and public_url(relationship.get("sourceUrl")):
            yield relationship, target


def umbrella_sections(row, rows, umbrellas, *, profile_prefix=""):
    """Do not show a membership heading or a placeholder when none is sourced."""
    links = []
    church_links = []
    for rel, target in confirmed_relationships(row, umbrellas):
        name = target.get("fullName") or target["name"]
        target_id = target["id"]
        label = {
            "listed": "Szerepel a nyilvános taglistán",
            "observer-listed": "A taglistán szerepel; korábban megfigyelőként dokumentálták",
            "jurisdiction": "Egyházi szervezeti kapcsolat",
        }.get(rel.get("kind"), "Igazolt ernyőszervezeti tagság")
        heading = (f'<a href="{esc(profile_prefix + target_id)}.html#tagszervezetek">{esc(name)}</a>'
                   if target_id in rows else esc(name))
        if target_id in {"kmcssz-europa", "kmcssz"}:
            net_url="/countries/at/#cserkeszhalozat"
            heading=f'<a href="{net_url}">{esc(name)}</a>'
        cards = church_links if rel.get("kind") == "jurisdiction" else links
        cards.append(f'<li><strong>{heading}</strong><br><span>{esc(label)}</span> · '
                     f'<a href="{esc(rel["sourceUrl"])}" target="_blank" rel="noopener external">Forrás ↗</a></li>')
    section = (f'<section id="ernyoszervezet" class="section"><div class="wrap trust-grid">'
               f'<div><h2>Ernyőszervezeti kapcsolódás</h2></div><div><ul>{"".join(links)}</ul></div></div></section>'
               if links else "")
    if church_links:
        section += ('<section id="egyhazi-kapcsolat" class="section"><div class="wrap trust-grid">'
                    f'<div><h2>Egyházi szervezeti kapcsolat</h2></div><div><ul>{"".join(church_links)}</ul></div></div></section>')
    target = umbrellas.get(row.get("id"))
    if not target:
        return section
    members = []
    ordered = sorted(rows.values(), key=lambda item: (item.get("name") or "").casefold())
    for item in ordered:
        for rel, umbrella in confirmed_relationships(item, umbrellas):
            if umbrella["id"] == target["id"] and rel.get("kind") != "jurisdiction" and item["id"] != row["id"]:
                qualifier = " (korábban megfigyelőként dokumentált)" if rel.get("kind") == "observer-listed" else ""
                members.append(f'<li><a href="{esc(profile_prefix + item["id"])}.html">{esc(item["name"])}</a>{qualifier}</li>')
    if not members:
        return section
    source = target.get("membersUrl")
    source_link = (f'<p><a href="{esc(source)}" target="_blank" rel="noopener external">Hivatalos taglista ↗</a></p>'
                   if public_url(source) else "")
    scope_note = target.get("membersDisplayNote")
    note = f'<p>{esc(scope_note)}</p>' if scope_note else ""
    return (section + '<section id="tagszervezetek" class="section muted"><div class="wrap trust-grid">'
            f'<div><h2>Tagszervezetek a címtárban</h2></div><div>{note}{source_link}'
            f'<ul>{"".join(members)}</ul></div></div></section>')


def schema_member_of(row, umbrellas):
    return [
        {"@type": "Organization", "name": target.get("fullName") or target["name"],
         "url": target.get("url") or rel["sourceUrl"]}
        for rel, target in confirmed_relationships(row, umbrellas)
        if rel.get("kind", "member") == "member"
    ]


def austria_scout_roster(org_doc):
    """Show the two proven levels without creating a fictitious Austrian entity."""
    umbrellas={x["id"]: x for x in org_doc.get("umbrellaOrganizations", [])}
    rows=sorted(org_doc.get("organizations", []), key=lambda x: x["name"].casefold())
    lists=[]
    for uid, label in (
        ("kmcssz-europa", "Az európai kerület osztrák körzetének nyilvános csapatlistáján"),
        ("kmcssz", "Szövetségi tagság igazolt; a kerületi besorolás nincs igazolva"),
    ):
        entries=[]
        for row in rows:
            for rel, target in confirmed_relationships(row, umbrellas):
                if target["id"] == uid:
                    entries.append(f'<li><a href="organizations/{esc(row["id"])}.html">{esc(row["name"])}</a>'
                                   f' · <a href="{esc(rel["sourceUrl"])}" target="_blank" rel="noopener external">Forrás ↗</a></li>')
        if entries:
            lists.append(f'<h3>{esc(label)}</h3><ul>{"".join(entries)}</ul>')
    if not lists:
        return ""
    return ('<section id="cserkeszhalozat" class="section"><div class="wrap trust-grid">'
            '<div><h2>Külföldi Magyar Cserkészszövetség</h2></div><div>'
            + "".join(lists) + '</div></div></section>')
