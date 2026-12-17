#!/usr/bin/env python3
import json,html
from pathlib import Path
from country_navigation import COUNTRY_MENU_VERSION
from profile_emphasis import profile_emphasis
from profile_evidence import austria_canonical, primary_entity_id, verified_public_roles, canonical_mirror_graph
from encyclopedia import encyclopedia_badge, load_registry, lookup_organization, person_link, public_related_people
from umbrella_profiles import umbrella_sections, schema_member_of
from organization_confirmation import confirmation_badge, load_confirmations
from organization_education import education_by_organization, profile_education_section

encyclopedia = load_registry()

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"szervezetek"
DATA=ROOT/"data/organizations.json"
confirmations=load_confirmations(DATA.parent / "organization-confirmations.json")
ARTICLES=ROOT/"data/articles.json"
BASE_URL="https://www.diaszporaterkep.hu"
OUT.mkdir(exist_ok=True)
db=json.loads(DATA.read_text(encoding="utf-8"))
states={s["id"]:s["name"] for s in db["states"]}
parents={o["id"]:o for o in db["organizations"]}
umbrellas={u["id"]:u for u in db.get("umbrellaOrganizations",[])}
networks={n["id"]:n for n in db.get("regionalNetworks",[])}
article_db=json.loads(ARTICLES.read_text(encoding="utf-8")) if ARTICLES.exists() else {"articles":{}}
EDUCATION=ROOT/"data/education.json"
education_doc=json.loads(EDUCATION.read_text(encoding="utf-8")) if EDUCATION.exists() else {}
linked_education=education_by_organization(education_doc.get("institutions", []))

expected_files={f"{item['id']}.html" for item in db["organizations"] if item.get("id")}
for path in OUT.glob("*.html"):
    if path.name not in expected_files:
        path.unlink()

def esc(v): return html.escape(str(v or ""),quote=True)

def human_source_label(value):
    label=str(value or "").strip()
    if "ingestion" in label.casefold():
        label=label.split("–",1)[0].split("-",1)[0].strip()
    return label.replace("Parent szervezet","Kapcsolódó szervezet").replace("parent szervezet","kapcsolódó szervezet")

for o in db["organizations"]:
    social=[]
    primary_link = next((o.get(key) for key in ("website","facebook","instagram") if o.get(key)), None)
    for label,key in [("Hivatalos weboldal","website"),("Facebook","facebook"),("Instagram","instagram")]:
        if o.get(key):
            social.append(f'<a class="btn{" primary" if o[key] == primary_link else ""}" href="{esc(o[key])}" target="_blank" rel="noopener external">{label}</a>')
    if not social:
        for ch in (o.get("publicChannels") or [])[:2]:
            if ch.get("url"):
                social.append(f'<a class="btn" href="{esc(ch.get("url"))}" target="_blank" rel="noopener external">{esc(ch.get("label") or "Kapcsolódó nyilvános csatorna")}</a>')
    national_role=o.get("nationalRole") or None
    national_role_html=(f'<a class="membership" href="{esc(national_role.get("sourceUrl"))}" target="_blank" rel="noopener external"><span>Országos szerep</span><strong>{esc(national_role.get("label"))}</strong></a><p>{esc(national_role.get("description"))}</p>') if national_role else ""
    service_locations=o.get("serviceLocations") or []
    service_html="<ul class=\"source-list\">"+"".join(f'<li><strong>{esc(x.get("city"))}</strong> — {esc(x.get("label"))}</li>' for x in service_locations)+"</ul>" if service_locations else ""
    history=o.get("history") or {}
    milestones=history.get("milestones") or []
    milestone_html="<ul class=\"source-list\">"+"".join(
        f'<li><strong>{esc(m.get("date") or m.get("year") or "")}</strong>{" — " if (m.get("date") or m.get("year")) else ""}{esc(m.get("title") or "")}{(": "+esc(m.get("description"))) if m.get("description") else ""}{(" <a href=\"" + esc(m.get("sourceUrl")) + "\" target=\"_blank\" rel=\"noopener external\">Forrás</a>") if m.get("sourceUrl") else ""}</li>'
        for m in milestones
    )+"</ul>" if milestones else ""
    history_parts=[]
    if history.get("summary"): history_parts.append(f'<p>{profile_emphasis(history.get("summary"), o, history=True, limit=1)}</p>')
    if milestone_html: history_parts.append(milestone_html)
    history_html="".join(history_parts)
    activities=o.get("activities") or []
    activities_html="<ul class=\"source-list\">"+"".join(f'<li>{esc(x)}</li>' for x in activities)+"</ul>" if activities else ""
    target_groups=o.get("targetGroups") or []
    target_html="<ul class=\"source-list\">"+"".join(f'<li>{esc(x)}</li>' for x in target_groups)+"</ul>" if target_groups else ""
    languages=o.get("languages") or []
    wiki = lookup_organization(encyclopedia, "at", o["id"]).get("wikipedia", [])
    people=verified_public_roles(o.get("people"))
    related_people=public_related_people(encyclopedia, "at", o["id"], people)
    people_html="<ul class=\"source-list\">"+"".join(
        f'<li><strong>{esc(x.get("name"))}</strong>{(" — "+esc(x.get("role"))) if x.get("role") else ""}{(f""" <a href="{esc(x.get("sourceUrl"))}" target="_blank" rel="noopener external">Forrás</a>""" if x.get("sourceUrl") else "")}{person_link(encyclopedia, "at", o["id"], x.get("name"))}</li>'
        for x in people if x.get("name")
    )+"</ul>" if people else ""
    if related_people:
        references="".join(f'<li><strong>{esc(row["name"])}</strong> — {esc(row["connection"])} {encyclopedia_badge(row["wikipedia"])}</li>' for row in related_people)
        people_html=(people_html[:-5]+references+"</ul>") if people_html else ('<ul class="source-list">'+references+"</ul>")
    parent_for_contact=parents.get(o.get("parentOrganizationId")) if o.get("parentOrganizationId") else None
    contact_bits=[]
    if o.get("email"): contact_bits.append(f'<a href="mailto:{esc(o.get("email"))}">{esc(o.get("email"))}</a>')
    if o.get("phone"): contact_bits.append(f'<a href="tel:{esc(o.get("phone"))}">{esc(o.get("phone"))}</a>')
    if o.get("address"): contact_bits.append("Cím: "+esc(o.get("address")))
    if o.get("contactUrl"): contact_bits.append(f'<a href="{esc(o.get("contactUrl"))}" target="_blank" rel="noopener external">Kapcsolat / hivatalos referencia</a>')
    if not o.get("email") and parent_for_contact and parent_for_contact.get("email"): contact_bits.append(f'Kapcsolódó szervezet e-mail: <a href="mailto:{esc(parent_for_contact.get("email"))}">{esc(parent_for_contact.get("email"))}</a>')
    if not o.get("phone") and parent_for_contact and parent_for_contact.get("phone"): contact_bits.append(f'Kapcsolódó szervezet telefon: <a href="tel:{esc(parent_for_contact.get("phone"))}">{esc(parent_for_contact.get("phone"))}</a>')
    if not o.get("contactUrl") and parent_for_contact:
        parent_contact=parent_for_contact.get("contactUrl") or parent_for_contact.get("website") or parent_for_contact.get("facebook") or parent_for_contact.get("instagram")
        if parent_contact: contact_bits.append(f'<a href="{esc(parent_contact)}" target="_blank" rel="noopener external">Kapcsolódó szervezet elérhetősége</a>')
    if languages: contact_bits.append("Nyelv: "+", ".join(esc(x) for x in languages))
    if o.get("profileVerifiedAt"): contact_bits.append("Profiladatok ellenőrizve: "+esc(o.get("profileVerifiedAt")))
    contact_html="<p>"+"<br>".join(contact_bits)+"</p>" if contact_bits else ""
    status_html=('<p class="site-status"><strong>Státusz:</strong> megszűnt szervezet · történeti rekord</p>' if o.get("status")=="ceased" else "")
    if o.get("entityClass")=="host-institution":
        status_html+='<p class="site-status"><strong>Réteg:</strong> osztrák intézmény magyar szolgáltatással</p>'
    affiliations=o.get("affiliations") or []
    affiliation_html="<div class=\"membership-list\">"+"".join(
        f'<a class="membership" href="../szervezetek/{esc(a.get("organizationId"))}.html"><span>{esc(a.get("label") or "Kapcsolódás")}</span><strong>{esc((parents.get(a.get("organizationId")) or {}).get("name") or a.get("organizationId"))}</strong></a>'
        for a in affiliations
    )+"</div>" if affiliations else ""
    parent=parents.get(o.get("parentOrganizationId")) if o.get("parentOrganizationId") else None
    parent_html=(f'<a class="membership" href="../szervezetek/{esc(parent.get("id"))}.html"><span>Kapcsolódó / szülő szervezet</span><strong>{esc(parent.get("name"))}</strong></a>') if parent else ""
    membership_section = umbrella_sections(o, {key: value for key, value in parents.items() if value.get("entityClass") != "activity"}, umbrellas)
    regional=o.get("regionalNetworks") or []
    regional_html="<div class=\"membership-list\">"+"".join(
        f'<a class="membership" href="{esc(r.get("sourceUrl"))}" target="_blank" rel="noopener external"><span>{esc("Regionális központ" if r.get("role")=="hub" else "Regionális együttműködés")}</span><strong>{esc((networks.get(r.get("networkId")) or {}).get("name") or r.get("networkId"))}</strong></a>'
        for r in regional
    )+"</div>" if regional else ""
    articles=(article_db.get("articles") or {}).get(o["id"],[])
    articles_html="<div class=\"article-grid\">"+"".join(
        f'<a class="article-card" href="{esc(a.get("url"))}" target="_blank" rel="noopener external"><span>{esc(a.get("source") or "Cikk")}</span><strong>{esc(a.get("title") or a.get("url"))}</strong><i>Megnyitás</i></a>'
        for a in articles if a.get("url")
    )+"</div>" if articles else "<p>Még gyűjtjük a róluk szóló cikkeket.</p>"
    src=(o.get("eventSources") or [])
    calendars=(o.get("calendarSources") or [])
    public_channels=(o.get("publicChannels") or [])
    evidence=(o.get("evidenceSources") or [])
    public_channels_html="<ul class=\"source-list\">"+"".join(f'<li><a href="{esc(x.get("url"))}" target="_blank" rel="noopener external">{esc(x.get("label") or x.get("url"))}</a>{(" · "+esc(x.get("platform"))) if x.get("platform") else ""}{(" · kapcsolódó / szülőszervezeti csatorna" if x.get("ownership") in ("parent","related") else "")}</li>' for x in public_channels if x.get("url"))+"</ul>" if public_channels else "<p>Nincs külön igazolt nyilvános profil vagy kapcsolódó hivatalos csatorna rögzítve.</p>"
    evidence_html="<ul class=\"source-list\">"+"".join(f'<li><a href="{esc(x.get("url"))}" target="_blank" rel="noopener external">{esc(x.get("label") or x.get("url"))}</a></li>' for x in evidence if x.get("url"))+"</ul>" if evidence else "<p>Még nincs külön háttéranyagunk ehhez a közösséghez.</p>"
    src_html="<ul class=\"source-list\">"+"".join(f'<li><a href="{esc(u)}" target="_blank" rel="noopener external">{esc(u)}</a></li>' for u in src)+"</ul>" if src else "<p>Nincs külön automatikusan importált eseményforrás.</p>"
    calendar_html="<ul class=\"source-list\">"+"".join(f'<li><a href="{esc(c.get("url"))}" target="_blank" rel="noopener external">{esc(human_source_label(c.get("label") or c.get("url")))}</a>{(" · "+esc(c.get("platform"))) if c.get("platform") else ""}{(" · automatikus import" if c.get("ingestEvents") else " · ellenőrzött hivatkozás")}</li>' for c in calendars if c.get("url"))+"</ul>" if calendars else "<p>Nincs külön igazolt eseménynaptár vagy social programforrás rögzítve.</p>"
    page_url=austria_canonical("organizations", o)
    entity_id=primary_entity_id(page_url, "#organization")
    publisher={"@type":"Organization","@id":BASE_URL+"/#publisher","name":"Ausztriai Magyar Egyesületek és Szervezetek Központi Szövetsége","url":"https://www.kozpontiszovetseg.at/","identifier":{"@type":"PropertyValue","propertyID":"ZVR","value":"079797621"}}
    entity_class=o.get("entityClass")
    haystack=(o.get("type","")+" "+o.get("name","")).casefold()
    if entity_class=="host-institution" and any(k in haystack for k in ("könyvtár","bibliothek","library")):
        schema_type="Library"
    elif entity_class=="activity":
        schema_type="EventSeries"
    elif entity_class=="media":
        schema_type="CreativeWork"
    elif entity_class=="project":
        schema_type="Project"
    elif entity_class=="group":
        schema_type="Organization"
    else:
        schema_type="Organization"
    if "/countries/" in page_url:
        schema_type="Organization"
    org_schema={"@type":schema_type,"@id":entity_id,"name":o["name"],"description":o["intro"],
       "url":page_url,"sameAs":[x for x in [o.get("website"),o.get("facebook"),o.get("instagram"),*wiki] if x],
       **({"dateModified":o.get("profileVerifiedAt")} if o.get("profileVerifiedAt") else {}),
       **({"foundingDate":o.get("founded")} if o.get("founded") else {}),
       **({"email":o.get("email")} if o.get("email") else {}),
       **({"telephone":o.get("phone")} if o.get("phone") else {}),
       "areaServed":({"@type":"Country","name":"Ausztria"} if o.get("scope")=="national" else {"@type":"City","name":o["city"]}),
       "location":{"@type":"Place","address":{"@type":"PostalAddress","addressLocality":o["city"],"addressCountry":"AT",**({"streetAddress":o.get("address")} if o.get("address") else {})}}}
    if o.get("email") or o.get("phone"):
        org_schema["contactPoint"]={"@type":"ContactPoint","contactType":"public information and communications",**({"email":o.get("email")} if o.get("email") else {}),**({"telephone":o.get("phone")} if o.get("phone") else {})}
    members = schema_member_of(o, umbrellas)
    if members:
        org_schema["memberOf"] = members
    if parent:
        org_schema["parentOrganization"]={"@type":"Organization","name":parent.get("name"),"url":austria_canonical("organizations", parent)}
    schema={"@context":"https://schema.org","@graph":[
      {"@type":"ProfilePage","@id":page_url+"#page","name":o["name"]+" | Magyar Programok Ausztriában","url":page_url,"inLanguage":"hu-AT","mainEntity":{"@id":entity_id},"isPartOf":{"@id":BASE_URL+"/#website"},"publisher":{"@id":BASE_URL+"/#publisher"},**({"dateModified":o.get("profileVerifiedAt")} if o.get("profileVerifiedAt") else {})},
      org_schema,
      publisher,
      {"@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Magyar Programok Ausztriában","item":BASE_URL+"/"},
        {"@type":"ListItem","position":2,"name":"Szervezetek","item":BASE_URL+"/#szervezetek"},
        {"@type":"ListItem","position":3,"name":o["name"],"item":page_url}
      ]}
    ]}
    schema=canonical_mirror_graph(ROOT, page_url, schema)
    body=f'''<!doctype html><html lang="hu-AT"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><link rel="icon" href="https://www.diaszporaterkep.hu/favicon.svg?v=dor-logo-clean-20261217" type="image/svg+xml"><title>{esc(o["name"])} | Magyar Programok Ausztriában</title><meta name="description" content="{esc(o["intro"])}"><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large"><link rel="canonical" href="{esc(page_url)}"><meta property="og:type" content="profile"><meta property="og:title" content="{esc(o["name"])}"><meta property="og:description" content="{esc(o["intro"])}"><meta property="og:url" content="{esc(page_url)}"><meta property="og:image" content="https://www.diaszporaterkep.hu/assets/dor-social-card-v3.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:type" content="image/jpeg"><meta property="og:image:alt" content="DORAPP – Magyar diaszpóra-térkép"><meta name="twitter:image" content="https://www.diaszporaterkep.hu/assets/dor-social-card-v3.jpg"><meta name="twitter:card" content="summary_large_image"><link rel="stylesheet" href="../styles.css"><link rel="stylesheet" href="/design-editorial.css?v={COUNTRY_MENU_VERSION}"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False).replace("</","<\\/")}</script></head><body><header class="topbar"><div class="wrap navrow"><a class="brand" href="../"><span class="mark">AT×HU</span><span>Magyar Programok Ausztriában</span></a><nav><a href="../#vilag">Térkép</a><a href="../#szervezetek">Szervezetek</a><a href="../#programnaptar">Események</a></nav></div></header><main><section class="hero"><div class="wrap"><div class="eyebrow">{esc(states.get(o["state"],o["state"]))} · {esc(o["city"])} · {esc(o["type"])}</div><h1>{esc(o["name"])}</h1>{confirmation_badge(confirmations, "at", o)}<p class="lead">{profile_emphasis(o["intro"], o)}</p>{status_html}<div class="hero-actions">{"".join(social)}{encyclopedia_badge(wiki)}</div></div></section><section class="section muted"><div class="wrap trust-grid"><div><h2>Róluk röviden</h2></div><div><p>{esc(o["intro"])}</p><p><strong>Hely:</strong> {esc(o["city"])}, {esc(states.get(o["state"],o["state"]))}<br><strong>Típus:</strong> {esc(o["type"])}</p></div></div></section>{("<section class=\"section\"><div class=\"wrap trust-grid\"><div><h2>Történet</h2></div><div>"+history_html+"</div></div></section>") if history_html else ""}{("<section class=\"section muted\"><div class=\"wrap trust-grid\"><div><h2>Mit csinálnak?</h2></div><div>"+activities_html+"</div></div></section>") if activities_html else ""}{("<section class=\"section\"><div class=\"wrap trust-grid\"><div><h2>Kiknek szól?</h2></div><div>"+target_html+"</div></div></section>") if target_html else ""}{("<section class=\"section muted\"><div class=\"wrap trust-grid\"><div><h2>Kapcsolat és profiladatok</h2></div><div>"+contact_html+"</div></div></section>") if contact_html else ""}{("<section class=\"section\"><div class=\"wrap trust-grid\"><div><h2>Nyilvános vezetés és közreműködők</h2></div><div>"+people_html+"</div></div></section>") if people_html else ""}{("<section class=\"section\"><div class=\"wrap trust-grid\"><div><h2>Országos szerep</h2></div><div>"+national_role_html+"</div></div></section>") if national_role_html else ""}{("<section class=\"section\"><div class=\"wrap trust-grid\"><div><h2>Hol találkozhatsz velük?</h2></div><div>"+service_html+"</div></div></section>") if service_html else ""}{("<section class=\"section\"><div class=\"wrap trust-grid\"><div><h2>Kapcsolódó szervezet</h2></div><div>"+parent_html+"</div></div></section>") if parent_html else ""}{("<section class=\"section\"><div class=\"wrap trust-grid\"><div><h2>Kapcsolódó szervezetek</h2></div><div>"+affiliation_html+"</div></div></section>") if affiliation_html else ""}{membership_section}{profile_education_section(linked_education.get(o["id"]))}{("<section class=\"section muted\"><div class=\"wrap trust-grid\"><div><h2>Regionális együttműködés</h2></div><div>"+regional_html+"</div></div></section>") if regional_html else ""}<section class="section"><div class="wrap"><div class="section-head"><div><div class="eyebrow">A következő alkalmak</div><h2>Programok</h2></div></div><div id="relatedEvents" class="event-grid"></div></div></section><section class="section" data-ecosystem-program-section hidden><div class="wrap"><h2>Tagszervezeti programbejelentések – időpont ellenőrzés alatt</h2><p>Az Ökoszisztéma forrásnyilvántartásából; ezek nem megerősített dátumos események.</p><div data-ecosystem-programs data-organizer-id="{esc(o["id"])}" data-source="../data/member-programs-ecosystem.json"></div></div></section><section class="section muted"><div class="wrap trust-grid"><div><h2>Eseménynaptárak és social programforrások</h2></div><div>{calendar_html}</div></div></section><section class="section"><div class="wrap trust-grid"><div><h2>Automatikus eseményforrás</h2></div><div>{src_html}</div></div></section><section class="section"><div class="wrap trust-grid"><div><h2>Nyilvános profilok és kapcsolódó csatornák</h2></div><div>{public_channels_html}</div></div></section><section class="section"><div class="wrap"><div class="section-head"><div><div class="eyebrow">Cikkek és háttéranyagok</div><h2>Róluk írták.</h2></div></div>{articles_html}</div></section><section class="section muted"><div class="wrap trust-grid"><div><h2>Róluk máshol</h2></div><div>{evidence_html}</div></div></section></main><footer><div class="wrap footer-grid"><div><b>Magyar Programok Ausztriában</b><p>Forrásalapú közösségi címtár és programnaptár.</p></div><div><a href="../forrasok.html">Hogyan működik?</a><br><a href="/impresszum.html">Impresszum</a><br><a href="/impresszum.html#adatvedelem">Adatvédelem</a></div><div><a href="https://www.kozpontiszovetseg.at/post/gdpr-ai-trust" target="_blank" rel="noopener external">GDPR & AI Trust</a><br>A <a href="https://www.magyariskola.at/" target="_blank" rel="noopener external">Bécsi Magyar Iskola</a> – <a href="https://rolunk.at/aktualis/a-fiataloknak-ma-mar-bizonyitek-kell-egy-becsi-kreativ-kozosseg-uj-generaciot-epit/" target="_blank" rel="noopener external">Be Smart Kids Club</a> csapata hozta létre.<br><a href="mailto:marketing@kozpontiszovetseg.at">marketing@kozpontiszovetseg.at</a></div></div></footer><script>const ORG_ID={json.dumps(o["id"])};const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));const fmt=s=>{{if(!s)return"";const d=new Date(s);return Number.isNaN(d)?s:new Intl.DateTimeFormat("hu-AT",{{dateStyle:"long",timeStyle:String(s).includes("T")?"short":undefined}}).format(d)}};const routes=a=>{{if(!a)return"";const q=encodeURIComponent(a);return '<a href="https://www.google.com/maps/dir/?api=1&destination='+q+'" target="_blank" rel="noopener external">Google Maps útvonal</a><a href="https://maps.apple.com/?daddr='+q+'" target="_blank" rel="noopener external">Apple Maps</a>'}};fetch("../data/events.json",{{cache:"no-store"}}).then(r=>r.json()).then(d=>{{const now=new Date(),x=(d.events||[]).filter(e=>e.organizationId===ORG_ID&&(!e.endDate||new Date(e.endDate)>=now)).sort((a,b)=>String(a.startDate).localeCompare(String(b.startDate)));document.querySelector("#relatedEvents").innerHTML=x.length?x.map(e=>'<article class="event"><div class="date">'+esc(fmt(e.startDate))+(e.endDate?' – '+esc(fmt(e.endDate)):'')+'</div><h3>'+esc(e.name)+'</h3><p>'+esc([e.venue,e.address||e.city].filter(Boolean).join(" · "))+'</p>'+(e.description?'<p>'+esc(e.description)+'</p>':'')+((e.performers||[]).length?'<p><strong>Fellépők / közreműködők:</strong> '+esc(e.performers.join(", "))+'</p>':'')+(e.audience?'<p><strong>Célcsoport:</strong> '+esc(e.audience)+'</p>':'')+(e.price!=null?'<p><strong>Ár:</strong> '+esc(e.price+' '+(e.priceCurrency||''))+'</p>':'')+'<div class="event-links"><a href="../esemenyek/'+encodeURIComponent(e.id)+'.html">DORAPP programoldal →</a>'+(e.registrationUrl?'<a href="'+esc(e.registrationUrl)+'" target="_blank" rel="noopener external">Regisztráció / jegy</a>':'')+(e.sourceUrl?'<a href="'+esc(e.sourceUrl)+'" target="_blank" rel="noopener external">Forrás</a>':'')+routes(e.address)+'</div></article>').join(""):'<div class="empty">Most nincs olyan közelgő program, amit biztos forrásból meg tudunk mutatni.</div>'}});</script><script src="../member-programs.js" defer></script><script src="../ui.js?v={COUNTRY_MENU_VERSION}" defer></script></body></html>'''
    (OUT/f'{o["id"]}.html').write_text(body,encoding="utf-8")
print(f"generated={len(db['organizations'])}")
