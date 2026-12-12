"""Static links from an Austrian organization profile to explicitly related education records."""
import html
import re
from collections import defaultdict

from global_profile_schema import public_http_url
from profile_evidence import austria_canonical

PRIVATE = {"candidate", "unverified", "needs-review", "needs_review"}


def education_by_organization(rows):
    """Use only intentional provider relations, never matching names or websites."""
    links = defaultdict(list)
    seen = set()
    for row in rows:
        ident = row.get("id")
        operator = row.get("operatorId") or row.get("parentOrganizationId")
        if (
            not isinstance(operator, str) or not operator
            or not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", ident)
            or not isinstance(row.get("name"), str) or not row["name"].strip()
            or row.get("status") in PRIVATE or not public_http_url(row.get("sourceUrl"))
            or (operator, ident) in seen
        ):
            continue
        seen.add((operator, ident))
        links[operator].append(row)
    for records in links.values():
        records.sort(key=lambda row: (row["name"].casefold(), row["id"]))
    return links


def profile_education_section(rows):
    if not rows:
        return ""
    def esc(value):
        return html.escape(str(value), quote=True)

    entries = []
    for row in rows:
        url = austria_canonical("education", row)
        city = row.get("city")
        entries.append(
            f'<li><a href="{esc(url)}">{esc(row["name"])}</a>'
            f'{(" · " + esc(city)) if city else ""}</li>'
        )
    return (
        '<section class="section" id="oktatas"><div class="wrap trust-grid">'
        '<div><h2>Oktatás és képzések</h2></div><div><ul class="source-list">'
        + "".join(entries)
        + '</ul></div></div></section>'
    )
