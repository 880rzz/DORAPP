#!/usr/bin/env python3
import json, html, unicodedata
from encyclopedia import encyclopedia_badge, load_registry, lookup_organization, person_link, public_related_people
from umbrella_profiles import umbrella_sections, schema_member_of
from global_profile_schema import profile_title, profile_snippet, PUBLISHER, PUBLISHER_ID, SOCIAL_IMAGE, SOCIAL_IMAGE_ALT, profile_geo, same_entity_urls
from profile_evidence import verified_public_roles
from organization_confirmation import confirmation_badge, load_confirmations
from organization_education import education_by_organization, profile_education_section
from pathlib import Path
from event_time import upcoming

from country_navigation import country_navigation, COUNTRY_MENU_VERSION
from profile_emphasis import profile_emphasis

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
BASE="https://www.diaszporaterkep.hu"

def read(p,d):
    try:return json.loads(p.read_text(encoding="utf-8"))
    except Exception:return d

def esc(v):
    return html.escape(str(v or ""),quote=True)

def human_type(value):
    raw=str(value or "").strip()
    key=unicodedata.normalize("NFKD",raw).encode("ascii","ignore").decode("ascii").lower().replace("_"," ").replace("-"," ")
    rules=(
        (("egyhaz","church","parish","mission"),"Egyház"),
        (("cserkesz","scout"),"Cserkészet"),
        (("media","radio","newspaper","magazine"),"Média"),
        (("neptanc","folk dance","hagyomany"),"Hagyományőrzés"),
        (("iskola","school","education","ovoda","kindergarten","bolcsode","university"),"Oktatás"),
        (("kultura","cultural","theatre","szinhaz","music","zene","choir","enekkar"),"Kultúra"),
        (("business","professional","kamara","gazdasag"),"Szakmai / gazdasági"),
    )
    for needles,label in rules:
        if any(needle in key for needle in needles): return label
    return "Közösség" if raw else "Szervezet"

def human_source_label(value):
    label=str(value or "").strip()
    if "ingestion" in label.casefold():
        label=label.split("–",1)[0].split("-",1)[0].strip()
    return label.replace("Parent szervezet","Kapcsolódó szervezet").replace("parent szervezet","kapcsolódó szervezet")

def links(items):
    return "".join(items)

def source_list(items, empty="Nincs külön forrás rögzítve."):
    rows=[]
    for x in items or []:
        if isinstance(x,str):
            url=x; label=x; note=""
        else:
            url=x.get("url"); label=human_source_label(x.get("label") or x.get("platform") or url)
            extra=[]
            if x.get("platform"): extra.append(str(x.get("platform")))
            if x.get("ownership") in {"parent","related"}: extra.append("kapcsolódó szervezeti csatorna")
            if "ingestEvents" in x: extra.append("automatikus import" if x.get("ingestEvents") else "ellenőrzött hivatkozás")
            note=(" · "+" · ".join(extra)) if extra else ""
        if url: rows.append(f'<li><a href="{esc(url)}" target="_blank" rel="noopener external">{esc(label)}</a>{esc(note)}</li>')
    return '<ul class="source-list">'+"".join(rows)+'</ul>' if rows else f'<p>{esc(empty)}</p>'

def text_list(items):
    vals=[str(x) for x in (items or []) if x]
    return '<ul class="source-list">'+"".join(f'<li>{esc(x)}</li>' for x in vals)+'</ul>' if vals else ""

def event_future(event):
    return upcoming(event.get("startDate") or event.get("date"), event.get("endDate"))

def public_contact(record, evidence_items):
    """Use nested contact values only when tied to an authoritative public source."""
    details = {}
    nested = record.get("contact") or {}
    field_evidence = record.get("fieldEvidence") or {}
    authority_urls = {
        row.get("url") for row in evidence_items
        if isinstance(row, dict) and row.get("type") in {"official", "government", "institutional", "registry"}
        and row.get("url")
    }
    for field in ("email", "phone"):
        value = record.get(field)
        if not value and isinstance(nested, dict) and isinstance(field_evidence, dict):
            proof = field_evidence.get(field)
            proofs = proof if isinstance(proof, list) else [proof]
            if any(isinstance(row, dict) and row.get("checkedAt") and row.get("url") in authority_urls for row in proofs):
                value = nested.get(field)
        if isinstance(value, str) and value.strip():
            details[field] = value.strip()
    return details

def main():
    encyclopedia = load_registry()
    confirmations = load_confirmations(DATA / "organization-confirmations.json")
    for country_dir in (ROOT/"countries").glob("*") if (ROOT/"countries").exists() else []:
        profile_dir=country_dir/"organizations"
        if profile_dir.exists():
            for path in profile_dir.glob("*.html"):
                path.unlink()
    g=read(DATA/"global.json",{"countries":[]})
    generated=0
    for c in g.get("countries",[]):
        iso=c["iso2"]
        country_name=c.get("name",{}).get("hu") or c.get("name",{}).get("en") or iso.upper()
        base=DATA/"countries"/iso
        org_doc=read(base/"organizations.json",{"organizations":[]})
        events_doc=read(base/"events.json",{"events":[]})
        article_doc=read(base/"articles.json",{"articles":{}})
        orgs=org_doc.get("organizations",org_doc.get("items",[]))
        at_education = read(base / "education.json", {}).get("institutions", []) if iso == "at" else []
        linked_education = education_by_organization(at_education)
        umbrellas = {u["id"]: u for u in org_doc.get("umbrellaOrganizations", []) if u.get("id")}
        umbrella_rows = {r["id"]: r for r in orgs if r.get("id") and r.get("entityClass") != "activity"}
        region_labels={str(x.get("id")):str(x.get("name") or x.get("id")) for x in (org_doc.get("states") or org_doc.get("regions") or []) if x.get("id")}
        events=events_doc.get("events",events_doc.get("items",[]))
        by_id={o.get("id"):o for o in orgs if o.get("id")}

        for o in orgs:
            eid=o.get("id")
            if not eid or o.get("entityClass")=="activity" or o.get("status") in {"candidate","unverified","needs-review","needs_review"}:
                continue
            out=ROOT/"countries"/iso/"organizations"
            out.mkdir(parents=True,exist_ok=True)
            url=f"{BASE}/countries/{iso}/organizations/{eid}.html"
            intro=o.get("intro") or o.get("summary") or f"Ellenőrzött magyar diaszpóra-szervezeti profil {country_name} területén."
            desc=intro[:280]
            verified_at=o.get("profileVerifiedAt") or o.get("verifiedAt")
            evidence_items=o.get("evidenceSources") or []
            evidence_urls=[]
            for item in evidence_items:
                evidence_url=item if isinstance(item,str) else item.get("url")
                if evidence_url and evidence_url not in evidence_urls:
                    evidence_urls.append(evidence_url)

            socials=[]
            for label,key in (("Weboldal","website"),("Facebook","facebook"),("Instagram","instagram"),("YouTube","youtube"),("LinkedIn","linkedin")):
                if o.get(key): socials.append((label,o.get(key)))
            for ch in o.get("publicChannels") or []:
                if ch.get("url") and not any(u==ch.get("url") for _,u in socials):
                    socials.append((ch.get("label") or ch.get("platform") or "Közösségi oldal",ch.get("url")))

            wiki = lookup_organization(encyclopedia, iso, eid).get("wikipedia", [])
            hero_actions="".join(f'<a class="btn{" primary" if i==0 else ""}" href="{esc(u)}" target="_blank" rel="noopener external">{esc(l)}</a>' for i,(l,u) in enumerate(socials[:6])) + encyclopedia_badge(wiki)
            contact=[]
            official_contact=public_contact(o, evidence_items)
            email, phone=official_contact.get("email"), official_contact.get("phone")
            if email:contact.append(f'<a href="mailto:{esc(email)}">{esc(email)}</a>')
            if phone:contact.append(f'<a href="tel:{esc(phone)}">{esc(phone)}</a>')
            if o.get("address"):contact.append("Cím: "+esc(o.get("address")))
            if o.get("contactName"):contact.append("Kapcsolattartó: "+esc(o.get("contactName")))
            if o.get("contactUrl"):contact.append(f'<a href="{esc(o.get("contactUrl"))}" target="_blank" rel="noopener external">Kapcsolati oldal</a>')
            contact_html="<p>"+"<br>".join(contact)+"</p>" if contact else "<p>Nincs külön nyilvános kapcsolati adat rögzítve.</p>"
            people=verified_public_roles(o.get("people"))
            related_people=public_related_people(encyclopedia, iso, eid, people)
            people_html='<ul class="source-list">'+"".join(
                f'<li><strong>{esc(x.get("name"))}</strong>{(" — "+esc(x.get("role"))) if x.get("role") else ""}{(f""" <a href="{esc(x.get("sourceUrl"))}" target="_blank" rel="noopener external">Forrás</a>""" if x.get("sourceUrl") else "")}{person_link(encyclopedia, iso, eid, x.get("name"))}</li>'
                for x in people if x.get("name")
            )+'</ul>' if people else ""
            if related_people:
                references="".join(f'<li><strong>{esc(row["name"])}</strong> — {esc(row["connection"])} {encyclopedia_badge(row["wikipedia"])}</li>' for row in related_people)
                people_html=(people_html[:-5]+references+"</ul>") if people_html else ('<ul class="source-list">'+references+"</ul>")

            history=o.get("history") or {}
            history_parts=[]
            if history.get("summary"):history_parts.append(f'<p>{profile_emphasis(history.get("summary"), o, history=True, limit=1)}</p>')
            milestones=history.get("milestones") or []
            if milestones:
                history_parts.append('<ul class="source-list">'+"".join(
                    f'<li><strong>{esc(m.get("date") or m.get("year") or "")}</strong>{(" — "+esc(m.get("title"))) if m.get("title") else ""}{(": "+esc(m.get("description"))) if m.get("description") else ""}{(f""" <a href="{esc(m.get("sourceUrl"))}" target="_blank" rel="noopener external">Forrás</a>""" if m.get("sourceUrl") else "")}</li>'
                    for m in milestones
                )+'</ul>')
            if not history_parts and o.get("founded"):history_parts.append(f'<p><strong>Alapítás:</strong> {esc(o.get("founded"))}</p>')
            history_html="".join(history_parts)

            service=o.get("serviceLocations") or []
            service_html='<ul class="source-list">'+"".join(f'<li><strong>{esc(x.get("city") or x.get("label"))}</strong>{(" — "+esc(x.get("address") or x.get("label"))) if (x.get("address") or x.get("label")) else ""}</li>' for x in service)+'</ul>' if service else ""

            relationship_cards=[]
            parent=by_id.get(o.get("parentOrganizationId"))
            if parent:
                relationship_cards.append(f'<a class="membership" href="{esc(parent.get("id"))}.html"><span>Szülő / kapcsolódó szervezet</span><strong>{esc(parent.get("name"))}</strong></a>')
            for a in o.get("affiliations") or []:
                rid=a.get("organizationId")
                related=by_id.get(rid) if rid else None
                label=a.get("label") or a.get("relationship") or "Kapcsolódás"
                if related:
                    relationship_cards.append(f'<a class="membership" href="{esc(related.get("id"))}.html"><span>{esc(label)}</span><strong>{esc(related.get("name"))}</strong></a>')
                elif a.get("organization"):
                    relationship_cards.append(f'<div class="membership"><span>{esc(label)}</span><strong>{esc(a.get("organization"))}</strong></div>')
            for m in ([] if iso == "at" else o.get("memberships") or []):
                label=m.get("label") or "Ernyőszervezeti tagság"
                name=m.get("name") or m.get("umbrellaName") or m.get("umbrellaId")
                u=m.get("url") or m.get("sourceUrl")
                if u:
                    relationship_cards.append(f'<a class="membership" href="{esc(u)}" target="_blank" rel="noopener external"><span>{esc(label)}</span><strong>{esc(name)}</strong></a>')
                elif name:
                    relationship_cards.append(f'<div class="membership"><span>{esc(label)}</span><strong>{esc(name)}</strong></div>')
            for r in o.get("regionalNetworks") or []:
                name=r.get("name") or r.get("networkName") or r.get("networkId")
                label="Regionális központ" if r.get("role")=="hub" else "Regionális együttműködés"
                if r.get("sourceUrl"):
                    relationship_cards.append(f'<a class="membership" href="{esc(r.get("sourceUrl"))}" target="_blank" rel="noopener external"><span>{label}</span><strong>{esc(name)}</strong></a>')
                elif name:
                    relationship_cards.append(f'<div class="membership"><span>{label}</span><strong>{esc(name)}</strong></div>')
            relation_html='<div class="membership-list">'+"".join(relationship_cards)+'</div>' if relationship_cards else ('' if iso == 'at' else '<p>Jelenleg nincs külön igazolt szervezeti kapcsolat rögzítve.</p>')
            relation_section = (f'<section class="section"><div class="wrap trust-grid"><div><h2>Kapcsolati háló</h2></div><div>{relation_html}</div></div></section>' if relation_html else '')
            membership_section = umbrella_sections(o, umbrella_rows, umbrellas) if iso == "at" else ''

            related=[e for e in events if event_future(e) and (e.get("organizerId")==eid or e.get("organizationId")==eid)]
            related.sort(key=lambda x:str(x.get("startDate") or x.get("date") or ""))
            events_html='<div class="event-grid">'+"".join(
                f'<article class="event"><div class="date">{esc(e.get("startDate") or e.get("date") or "")}</div><h3>{esc(e.get("name") or e.get("title"))}</h3><p>{esc(" · ".join(str(x) for x in [e.get("city"),e.get("venue")] if x))}</p><div class="event-links"><a href="../events/{esc(e.get("id"))}.html">DORAPP programoldal →</a>{(f"""<a href="{esc(e.get("sourceUrl"))}" target="_blank" rel="noopener external">Forrás</a>""" if e.get("sourceUrl") else "")}</div></article>'
                for e in related
            )+'</div>' if related else '<div class="empty">Most nincs olyan közelgő program, amit biztos forrásból ehhez a szervezethez tudunk kötni.</div>'

            articles=(article_doc.get("articles") or {}).get(eid,[])
            article_html='<div class="article-grid">'+"".join(
                f'<a class="article-card" href="{esc(a.get("url"))}" target="_blank" rel="noopener external"><span>{esc(a.get("source") or "Cikk")}</span><strong>{esc(a.get("title") or a.get("url"))}</strong><i>Megnyitás</i></a>'
                for a in articles if a.get("url")
            )+'</div>' if articles else '<p>Még nincs külön sajtó- vagy háttéranyag rögzítve.</p>'

            activities=text_list(o.get("activities"))
            targets=text_list(o.get("targetGroups"))
            languages=", ".join(str(x) for x in (o.get("languages") or []) if x)
            public_channels=source_list(o.get("publicChannels"),"Nincs külön igazolt közösségi profil rögzítve.")
            calendars=source_list(o.get("calendarSources"),"Nincs külön igazolt eseménynaptár vagy social programforrás rögzítve.")
            legacy_events=source_list(o.get("eventSources"),"Nincs további programforrás rögzítve.")
            evidence=source_list(o.get("evidenceSources"),"Még nincs külön háttérforrás rögzítve.")

            raw_region=o.get("region") or o.get("state")
            region_display=region_labels.get(str(raw_region),raw_region) if raw_region else None
            geo=profile_geo(o, country_name, region_display, address_visible=True)
            title_place=geo.get("location",{}).get("name") or region_display or country_name
            title=profile_title(o['name'], title_place)
            entity={"@type":"Organization","@id":url+"#entity","name":o.get("name"),"description":intro,"url":o.get("website") or url,"mainEntityOfPage":{"@id":url+"#page"},**geo}
            same=same_entity_urls(o, wiki)
            if same:entity["sameAs"]=same
            if o.get("activities"):entity["knowsAbout"]=[str(x) for x in o.get("activities") if x]
            if o.get("founded"):entity["foundingDate"]=o.get("founded")
            if email:entity["email"]=email
            if phone:entity["telephone"]=phone
            if email or phone:
                entity["contactPoint"]={"@type":"ContactPoint","contactType":"public information and communications",**({"email":email} if email else {}),**({"telephone":phone} if phone else {})}
            if o.get("registrationId"):entity["identifier"]={"@type":"PropertyValue","propertyID":"registrationId","value":o.get("registrationId")}
            if evidence_urls:entity["subjectOf"]=[{"@type":"CreativeWork","url":x} for x in evidence_urls]
            if iso == "at":
                members = schema_member_of(o, umbrellas)
                if members:
                    entity["memberOf"] = members
            if parent:entity["parentOrganization"]={"@type":"Organization","name":parent.get("name"),"url":f"{BASE}/countries/{iso}/organizations/{parent.get('id')}.html"}

            schema={"@context":"https://schema.org","@graph":[
                {"@type":"ProfilePage","@id":url+"#page","url":url,"name":title,"description":desc,"inLanguage":"hu","mainEntity":{"@id":url+"#entity"},"isPartOf":{"@id":BASE+"/#website"},"publisher":{"@id":PUBLISHER_ID},"breadcrumb":{"@id":url+"#breadcrumb"}},
                entity,
                PUBLISHER,
                {"@type":"BreadcrumbList","@id":url+"#breadcrumb","itemListElement":[
                    {"@type":"ListItem","position":1,"name":"DORAPP","item":BASE+"/"},
                    {"@type":"ListItem","position":2,"name":country_name,"item":f"{BASE}/countries/{iso}/"},
                    {"@type":"ListItem","position":3,"name":o.get("name"),"item":url}
                ]}
            ]}

            details=[]
            if o.get("city"):details.append(f'<strong>Város:</strong> {esc(o.get("city"))}')
            if region_display:details.append(f'<strong>Régió:</strong> {esc(region_display)}')
            if geo.get("areaServed"):details.append(f'<strong>Működési terület:</strong> {esc(geo["areaServed"]["name"])}')
            if o.get("type"):details.append(f'<strong>Típus:</strong> <span title="{esc(o.get("type"))}">{esc(human_type(o.get("type")))}</span>')
            if o.get("legalForm"):details.append(f'<strong>Jogi forma:</strong> {esc(o.get("legalForm"))}')
            if o.get("registrationId"):details.append(f'<strong>Nyilvántartási azonosító:</strong> {esc(o.get("registrationId"))}')
            if languages:details.append(f'<strong>Nyelvek:</strong> {esc(languages)}')

            snippet=profile_snippet(o['name'], intro, title_place)
            body=f'''<!doctype html><html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><link rel="icon" href="../../../favicon.svg?v=dor-logo-clean-20261217" type="image/svg+xml"><title>{esc(title)}</title><meta name="description" content="{esc(snippet)}"><meta name="author" content="DÖR szerkesztősége · UKKV Wien"><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large"><link rel="canonical" href="{url}"><link rel="alternate" type="text/plain" href="../../../llms.txt" title="LLM információ"><meta property="og:type" content="profile"><meta property="og:site_name" content="DÖR – Diaszpóra Térkép"><meta property="og:title" content="{esc(o.get("name"))}"><meta property="og:description" content="{esc(snippet)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{SOCIAL_IMAGE}"><meta property="og:image:alt" content="{SOCIAL_IMAGE_ALT}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SOCIAL_IMAGE}"><meta name="twitter:image:alt" content="{SOCIAL_IMAGE_ALT}"><meta name="twitter:title" content="{esc(o.get("name"))}"><meta name="twitter:description" content="{esc(snippet)}"><link rel="stylesheet" href="../../../styles.css?v=20261015-quality-1"><link rel="stylesheet" href="/design-editorial.css?v={COUNTRY_MENU_VERSION}"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False).replace("</","<\\/")}</script></head><body><header class="topbar"><div class="wrap navrow"><a class="brand" href="../"><span class="mark">HU</span><span>DORAPP · {esc(country_name)}</span></a>{country_navigation(country_name, country_url="../", world_url="../../../#vilag")}</div></header><main><section class="hero"><div class="wrap"><div class="eyebrow">{esc(" · ".join(str(x) for x in [region_display,o.get("city"),human_type(o.get("type")) if o.get("type") else None] if x))}</div><h1>{esc(o.get("name"))}</h1>{confirmation_badge(confirmations, iso, o)}<p class="lead">{profile_emphasis(intro, o)}</p><div class="hero-actions">{hero_actions}</div></div></section>{(f'<section class="section muted"><div class="wrap trust-grid"><div><h2>A szervezet adatai</h2></div><div><p>{"<br>".join(details)}</p></div></div></section>' if details else '')}{(f'<section class="section"><div class="wrap trust-grid"><div><h2>Történet</h2></div><div>{history_html}</div></div></section>' if history_html else '')}{(f'<section class="section muted"><div class="wrap trust-grid"><div><h2>Mit csinálnak?</h2></div><div>{activities}</div></div></section>' if activities else '')}{(f'<section class="section"><div class="wrap trust-grid"><div><h2>Kiknek szól?</h2></div><div>{targets}</div></div></section>' if targets else '')}<section class="section muted"><div class="wrap trust-grid"><div><h2>Kapcsolat</h2></div><div>{contact_html}</div></div></section>{(f'<section class="section"><div class="wrap trust-grid"><div><h2>Nyilvános vezetés és közreműködők</h2></div><div>{people_html}</div></div></section>' if people_html else '')}{(f'<section class="section"><div class="wrap trust-grid"><div><h2>Hol találkozhatsz velük?</h2></div><div>{service_html}</div></div></section>' if service_html else '')}{membership_section}{relation_section}{profile_education_section(linked_education.get(eid))}<section class="section muted"><div class="wrap"><div class="section-head"><div><div class="eyebrow">A következő alkalmak</div><h2>Programok</h2></div></div>{events_html}</div></section><section class="section muted" data-ecosystem-program-section hidden><div class="wrap"><h2>Programhírek időpont nélkül</h2><p>A pontos időpontot és helyszínt a szervező oldalán keresd.</p><div data-ecosystem-programs data-organizer-id="{esc(eid)}" data-source="../../../data/member-programs-ecosystem.json"></div></div></section>{(f'<section class="section"><div class="wrap trust-grid"><div><h2>Programforrások</h2></div><div>{calendars}</div></div></section>' if o.get("calendarSources") else '')}{(f'<section class="section muted"><div class="wrap trust-grid"><div><h2>További programforrások</h2></div><div>{legacy_events}</div></div></section>' if o.get("eventSources") else '')}{(f'<section class="section"><div class="wrap trust-grid"><div><h2>Közösségi oldalak és nyilvános csatornák</h2></div><div>{public_channels}</div></div></section>' if o.get("publicChannels") else '')}<section class="section muted"><div class="wrap"><div class="section-head"><div><div class="eyebrow">Háttéranyagok</div><h2>Róluk írták</h2></div></div>{article_html}</div></section><section class="section"><div class="wrap trust-grid"><div><h2>Adatgazda és ellenőrzés</h2></div><div><p>A DORAPP szerkesztősége nyilvános forrásokat rögzít az adatlaphoz. <strong>{len(evidence_urls)} forráshivatkozás</strong> kapcsolódik a rekordhoz; a forráslista önmagában nem igazolja külön az adatlap minden állítását.{(' Utoljára ellenőrizve: <time datetime="'+esc(verified_at)+'">'+esc(verified_at)+'</time>.' if verified_at else '')}</p><p><a href="{url}">Állandó DORAPP-adatlap</a> · <a href="../../../forrasok.html">Forráskezelés és módszertan</a></p>{evidence}</div></div></section></main><footer><div class="wrap footer-grid"><div><b>DORAPP</b><p>Forrásalapú magyar diaszpóra-címtár és programnaptár.</p></div><div><a href="../">Vissza {esc(country_name)} országoldalára</a></div><div><a href="../../../forrasok.html">Források és módszertan</a><br><a href="/impresszum.html">Impresszum</a><br><a href="/impresszum.html#adatvedelem">Adatvédelem</a></div><div class="site-credit">A <a href="https://www.magyariskola.at/" target="_blank" rel="noopener external">Bécsi Magyar Iskola</a> – <a href="https://rolunk.at/aktualis/a-fiataloknak-ma-mar-bizonyitek-kell-egy-becsi-kreativ-kozosseg-uj-generaciot-epit/" target="_blank" rel="noopener external">Be Smart Kids Club</a> csapata hozta létre.<br><a href="mailto:dor@ukkv.at">dor@ukkv.at</a></div></div></footer><script src="../../../member-programs.js" defer></script><script src="../../../ui.js?v={COUNTRY_MENU_VERSION}-ukkv-contact" defer></script></body></html>'''
            (out/f"{eid}.html").write_text(body,encoding="utf-8")
            generated+=1
    print(f"Generated rich worldwide organization profiles={generated}")

if __name__=="__main__":
    main()
