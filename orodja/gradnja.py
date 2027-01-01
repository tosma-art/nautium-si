"""Gradnja strani nautium.si iz mape vsebina/.

Zagon:  python3 orodja/gradnja.py            -> _site/ (brez osnutkov)
        python3 orodja/gradnja.py --osnutki  -> vključi tudi članke z osnutek: true

Datoteka je razdeljena na dele:
  1. Nalaganje vsebine (YAML, Markdown)
  2. Slike (pretvorba v WebP, odzivne oznake <img>)
  3. Pomožni HTML deli (glava, noga, kartice, termini, vprašanja)
  4. Strukturirani podatki za iskalnike (schema.org)
  5. Strani
  6. Zapis datotek, sitemap, robots
"""
import json
import math
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date
from html import escape
from pathlib import Path

import markdown
import yaml
from PIL import Image

KOREN = Path(__file__).resolve().parent.parent
VS = KOREN / "vsebina"
OUT = KOREN / "_site"
BASE = "https://nautium.si"
OSNUTKI = "--osnutki" in sys.argv
PREDOGLED = "--predogled" in sys.argv  # obrazci samo simulirajo oddajo
DANES = date.today().isoformat()


def spremenjeno(*viri):
    """Datum zadnje spremembe vsebine (zadnji commit, ki je spremenil katero od poti v vsebina/).

    Uporablja se za lastmod v sitemap.xml in dateModified pri člankih, da datuma kažeta
    dejansko spremembo vsebine in ne dneva gradnje. Če zgodovina gita ni na voljo, vrne None.
    V GitHub Actions mora biti checkout s fetch-depth: 0, sicer imajo vse poti datum zadnjega commita.
    """
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cs", "--", *[str(VS / v) for v in viri]],
                           cwd=KOREN, capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None

# --------------------------------------------------------------- 1. nalaganje vsebine
def yml(name):
    return yaml.safe_load((VS / name).read_text(encoding="utf-8"))


def frontmatter(path):
    """Vrne (metapodatki, besedilo) iz Markdown datoteke z glavo med ---."""
    t = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", t, re.S)
    if not m:
        return {}, t
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


NAS = yml("nastavitve.yaml")
import hashlib as _hashlib
VERZIJA = {n: _hashlib.sha256((KOREN / "staticno" / "assets" / n).read_bytes()).hexdigest()[:8]
           for n in ("style.css", "obrazci.js", "soglasje.js")}

DOM = yml("domaca-stran.yaml")
OC = yml("ocene.yaml") if (VS / "ocene.yaml").exists() else {}
TERMINI = (yml("termini.yaml") or {}).get("termini") or []
FAQ = (yml("pogosta-vprasanja.yaml") or {}).get("vprasanja") or []
BON = yml("darilni-bon.yaml") or {}
SIM = yml("simulator.yaml") or {}
EMAIL = NAS["email"]
CENE = NAS["cene"]
IZP = NAS["izpitnine"]

ZETONI = {
    "email": EMAIL,
    "izpitnina_voditelj_colna": IZP["voditelj_colna"],
    "izpitnina_vhf": IZP["vhf"],
    "cena_voditelj_colna_redna": str(CENE["voditelj_colna"]["redna"]),
    "cena_voditelj_colna_studentska": str(CENE["voditelj_colna"]["studentska"]),
    "cena_vhf_redna": str(CENE["vhf"]["redna"]),
    "cena_vhf_studentska": str(CENE["vhf"]["studentska"]),
    "veljavnost": str(BON.get("veljavnost", "")),
    "dostop_dni": str(SIM.get("dostop_dni", 30)),
}
PONUDNIKI = NAS.get("ponudniki") or {}
for _vl, _p in PONUDNIKI.items():
    for _k in ("naziv", "naslov", "maticna", "davcna", "vpis", "trr"):
        ZETONI[f"{_vl}_{_k}"] = str(_p.get(_k, "[DOPOLNI]"))
    ZETONI[f"{_vl}_ddv_id"] = ("SI" + str(_p.get("davcna", ""))) if _p.get("ddv_zavezanec") else "ni zavezanec za DDV"
    ZETONI[f"{_vl}_ddv_stavek"] = ("Cene vključujejo DDV." if _p.get("ddv_zavezanec")
                                  else "Ponudnik ni zavezanec za DDV, zato DDV ni obračunan (1. odstavek 94. člena ZDDV-1).")


def zetoni(t):
    """Zamenja {{ime}} z vrednostjo iz nastavitev."""
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: ZETONI.get(m.group(1), m.group(0)), t)


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def md(t, inline=False):
    """Markdown v HTML; slike iz /slike/ postanejo odzivne <figure>."""
    conv = markdown.Markdown(extensions=["tables", "sane_lists", "toc"],
                             extension_configs={"toc": {"slugify": lambda v, sep: slug(v)}})
    h = conv.convert(zetoni(t))
    h = re.sub(r'<p><img alt="([^"]*)" src="(/slike/[^"]+)"\s*/?></p>',
               lambda m: f'<figure>{img(m.group(2), m.group(1), "(max-width:760px) 100vw, 720px")}'
                         f'<figcaption>{m.group(1)}</figcaption></figure>', h)
    h = h.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    if inline:
        h = re.sub(r"^<p>(.*)</p>$", r"\1", h.strip(), flags=re.S)
    return h, getattr(conv, "toc_tokens", [])


def mdh(t):
    return md(t)[0]


def mdi(t):
    return md(t, inline=True)[0]


# --------------------------------------------------------------- 2. slike
SLIKE_OUT = OUT / "slike"


def pripravi_slike():
    """Vsako sliko iz vsebina/slike pretvori v WebP širine 800 in 1600 px in JPG širine 1200 px za e-pošto."""
    SLIKE_OUT.mkdir(parents=True, exist_ok=True)
    for f in sorted((VS / "slike").iterdir()):
        if f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
            continue
        im = None
        for w in (800, 1600):
            dst = SLIKE_OUT / f"{slug(f.stem)}-{w}.webp"
            if dst.exists() and dst.stat().st_mtime >= f.stat().st_mtime:
                continue
            im = im or Image.open(f).convert("RGB")
            r = im.copy()
            r.thumbnail((w, w * 2))
            r.save(dst, "WEBP", quality=76, method=6)
        # JPG širine 1200 za e-pošto (Outlook ne prikaže WebP)
        dst = SLIKE_OUT / f"{slug(f.stem)}-1200.jpg"
        if not (dst.exists() and dst.stat().st_mtime >= f.stat().st_mtime):
            im = im or Image.open(f).convert("RGB")
            r = im.copy()
            r.thumbnail((1200, 2400))
            r.save(dst, "JPEG", quality=80, optimize=True, progressive=True)


def img(path, alt, sizes="100vw", cls="", eager=False):
    stem = slug(Path(path).stem)
    load = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    c = f' class="{cls}"' if cls else ""
    return (f'<img{c} src="/slike/{stem}-1600.webp" '
            f'srcset="/slike/{stem}-800.webp 800w, /slike/{stem}-1600.webp 1600w" '
            f'sizes="{sizes}" alt="{escape(alt)}" {load}>')


def og_slika(path):
    return f"{BASE}/slike/{slug(Path(path).stem)}-1600.webp" if path else f"{BASE}/assets/og.png"


# --------------------------------------------------------------- 3. pomožni HTML deli
TECAJI = {
    "voditelj_colna": ("Tečaj za voditelja čolna", "/tecaj-voditelj-colna/"),
    "vhf": ("Tečaj za VHF GMDSS radijsko postajo", "/tecaj-vhf/"),
}
NAV = [
    ("/tecaj-voditelj-colna/", "Voditelj čolna"),
    ("/tecaj-vhf/", "VHF"),
    ("/izpit-za-voditelja-colna/", "Vodnik po izpitu"),
    ("/clanki/", "Članki"),
    ("/kontakt/", "Kontakt"),
]
# "Vprašanja" in "O nas" sta v nogi strani, da meni ostane v eni vrstici.
if BON.get("vklopljen") and BON.get("v_meniju", True):
    NAV.insert(4, ("#darilni-bon", "Darilni bon"))  # odpre pojavno okno na trenutni strani
else:
    NAV.insert(4, ("/o-nas/", "O nas"))
LOGO = '<a class="logo" href="/" aria-label="Nautium, domov"><img src="/assets/logo.svg" alt="Nautium" width="192" height="32"></a>'
CUR = ' aria-current="page"'


def head(p):
    url = BASE + p["path"]
    graph = [ORG] + p.get("schema", [])
    if p["path"] != "/":
        graph.append(crumbs_schema([("Domov", "/")] + p.get("crumbs", [])))
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))
    robots = "noindex" if p.get("noindex") else "index,follow,max-image-preview:large"
    t, d = escape(p["title"]), escape(p["desc"])
    # Oznake za potrditev lastništva (nastavitve.yaml: potrditve) gredo samo na domačo stran.
    potrditve = "".join(f'<meta name="{escape(str(k))}" content="{escape(str(v))}">\n'
                        for k, v in (NAS.get("potrditve") or {}).items()) if p["path"] == "/" else ""
    return f"""<!doctype html>
<html lang="sl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="Članki Nautium" href="{BASE}/clanki/feed.xml">
<meta name="robots" content="{robots}">
{potrditve}<meta property="og:type" content="{p.get('og_type', 'website')}">
<meta property="og:locale" content="sl_SI">
<meta property="og:site_name" content="Nautium">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{p.get('og', BASE + '/assets/og.png')}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0b1c26">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon-96.png" type="image/png" sizes="96x96">
<link rel="icon" href="/favicon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/space-grotesk-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/style.css?v={VERZIJA["style.css"]}">
<script type="application/ld+json">{ld}</script>
{analitika_glava()}
</head>
<body {{BODY_DATA}}>
<a class="skip" href="#vsebina">Skoči na vsebino</a>
"""



def analitika_glava():
    """Consent Mode v2: vse privzeto zavrnjeno. GA se naloži šele po privolitvi (soglasje.js)."""
    ga = (NAS.get("analitika") or {}).get("ga4") or ""
    if not ga:
        return ""
    return ("<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
            "gtag('consent','default',{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',"
            "analytics_storage:'denied',functionality_storage:'granted',security_storage:'granted'});"
            f"window.NAUTIUM_GA='{escape(ga)}';"
            f"window.NAUTIUM_CLARITY='{escape((NAS.get('analitika') or {}).get('clarity') or '')}';"
            f"window.NAUTIUM_META='{escape(str((NAS.get('analitika') or {}).get('meta_pixel') or ''))}';"
            f"window.NAUTIUM_ADS='{escape(str((NAS.get('analitika') or {}).get('google_ads') or ''))}';</script>")


def pasica_piskotki():
    if not (NAS.get("analitika") or {}).get("ga4"):
        return ""
    zas = NAS["povezave"]["zasebnost"]
    return f"""<div class="piskotki" id="piskotki" role="dialog" aria-modal="false" aria-labelledby="piskotki-naslov" hidden>
<div class="piskotki-okno">
<h2 id="piskotki-naslov">Piškotki</h2>
<p>Z <b>analitičnimi piškotki</b> merimo obisk strani in kako se stran uporablja, z <b>oglaševalskimi</b> pa uspešnost oglasov. Uporabimo jih samo, če se strinjaš. Več v <a href="{zas}#{slug("4. Piškotki in analitika")}">politiki zasebnosti</a>.</p>
<div class="piskotki-izbira" hidden>
<label><input type="checkbox" checked disabled> <span><b>Nujni</b> za delovanje strani</span></label>
<label><input type="checkbox" name="analitika"> <span><b>Analitika</b> (Google Analytics, Microsoft Clarity)</span></label>
<label><input type="checkbox" name="oglasi"> <span><b>Oglaševanje</b> (Google Ads, Meta)</span></label>
</div>
<div class="piskotki-gumbi">
<button type="button" class="btn btn-line" data-soglasje="zavrni">Zavrni</button>
<button type="button" class="btn btn-line" data-soglasje="izbira">Izberi</button>
<button type="button" class="btn btn-primary" data-soglasje="sprejmi">Sprejmi vse</button>
</div>
</div></div>"""

def body_data():
    o = NAS.get("obrazci") or {}
    v = NAS.get("vabnik") or {}
    return (f'data-email="{escape(EMAIL)}" data-kontakt="{escape(o.get("kontakt") or "")}" '
            f'data-novice="{escape(o.get("novice") or "")}" data-bon="{escape(o.get("bon") or "")}" '
            f'data-prijavabon="{escape(o.get("prijava_bon") or "")}" data-samodejno="{1 if v.get("vklopljen") else 0}" '
            f'data-zamik="{int(v.get("zamik_sekund") or 12)}" data-demo="{1 if PREDOGLED else 0}"')


def soglasje(id_):
    return (f'<label class="check"><input type="checkbox" name="soglasje" value="da" required id="{id_}"> '
            f'<span>Seznanjen sem s <a href="{NAS["povezave"]["zasebnost"]}">politiko zasebnosti</a>, ki pojasni, kako obdelujete moje podatke.</span></label>')


PAST = '<div class="hp" aria-hidden="true"><label>Spletna stran <input name="spletna_stran" tabindex="-1" autocomplete="off"></label></div>'


def vabnik_html():
    v = NAS.get("vabnik") or {}
    if not v.get("vklopljen"):
        return ""
    return f"""<div class="vabnik" id="vabnik" role="dialog" aria-modal="true" aria-labelledby="vabnik-naslov" aria-hidden="true">
<div class="vabnik-ozadje" data-zapri></div>
<div class="vabnik-okno">
<button class="vabnik-x" type="button" data-zapri aria-label="Zapri">&times;</button>
<div class="vabnik-slika"><img src="/assets/prirocnik.webp" alt="Naslovnica priročnika: {escape(v['naslov'])}" width="320" height="446" loading="lazy"></div>
<div class="vabnik-vsebina">
<span class="eyebrow">{escape(v['nadnaslov'])}</span>
<h2 id="vabnik-naslov">{escape(v['naslov'])}</h2>
<p>{mdi(v['besedilo'])}</p>
<form novalidate>
<input type="hidden" name="tip" value="vabnik">
<label class="fld"><span>Ime</span><input name="ime" autocomplete="given-name"></label>
<label class="fld"><span>E-pošta</span><input type="email" name="email" required autocomplete="email" placeholder="ime@primer.si"></label>
{soglasje("vabnik-soglasje")}
<label class="check"><input type="checkbox" name="novice" value="da"> <span>Želim prejemati tudi e-novice Nautium: nasvete za izpit in plovbo ter obvestila o tečajih. Odjava je mogoča kadarkoli, z enim klikom.</span></label>
{PAST}
<button class="btn btn-primary" type="submit">{escape(v['gumb'])}</button>
<p class="form-msg" role="status"></p>
</form>
<div class="vabnik-hvala" hidden><h3>Hvala!</h3><p>{mdi(v['zahvala'])}</p><button class="btn btn-line" type="button" data-zapri>Zapri</button></div>
</div></div></div>"""


def kontakt_obrazec():
    return f"""<form id="kontakt-obrazec" class="card form" novalidate>
<input type="hidden" name="tip" value="kontakt">
<div class="row2">
<label class="fld"><span>Ime in priimek</span><input name="ime" required autocomplete="name"></label>
<label class="fld"><span>E-pošta</span><input type="email" name="email" required autocomplete="email"></label>
</div>
<div class="row2">
<label class="fld"><span>Telefon <em>(neobvezno)</em></span><input type="tel" name="telefon" autocomplete="tel"></label>
<label class="fld"><span>Zadeva</span><select name="zadeva">
<option>Tečaj za voditelja čolna</option><option>Tečaj VHF</option><option>Skupinski tečaj</option><option>Drugo</option>
</select></label>
</div>
<label class="fld"><span>Sporočilo</span><textarea name="sporocilo" rows="6" required></textarea></label>
{soglasje("kontakt-soglasje")}
{PAST}
<button class="btn btn-primary" type="submit">Pošlji sporočilo</button>
<p class="form-msg" role="status"></p>
</form>"""


def header(path):
    links = "".join(
        f'<a href="{u}"{CUR if path.startswith(u) else ""}>{t}</a>' for u, t in NAV
    )
    return f"""<header class="site-head"><div class="wrap">
{LOGO}
<button class="menu-btn" aria-expanded="false" aria-controls="nav">Meni</button>
<nav class="nav" id="nav" aria-label="Glavna navigacija">{links}<a class="btn btn-primary" href="/#termini">Prijava</a></nav>
</div></header>
<main id="vsebina">
"""


def footer():
    z = DOM["zakljucek"]
    pov = NAS["povezave"]
    return f"""</main>
<section class="dark cta photo">{img(DOM["slike"]["zakljucek"], "Jadrnica na odprtem morju, posneta iz zraka", cls="bg")}<div class="wrap">
<span class="eyebrow">Naslednji korak</span>
<h2>{escape(z["naslov"])}</h2>
<p class="lead">{mdi(z["besedilo"])}</p>
<div class="btns"><a class="btn btn-primary" href="/#termini">Preveri razpisane termine</a><a class="btn btn-ghost" href="mailto:{EMAIL}">Piši nam</a></div>
</div></section>
<footer class="site-foot"><div class="wrap">
<div class="grid">
<div>{LOGO}<p>Navtična šola za voditelja čolna in VHF GMDSS. Od znanja do občutka za morje.</p><p><a href="mailto:{EMAIL}">{EMAIL}</a></p><p class="profili">{profili_html()}</p></div>
<div><h4>Tečaji</h4><a href="/tecaj-voditelj-colna/">Voditelj čolna</a><a href="/tecaj-vhf/">VHF radijska postaja</a><a href="/tecaj-vhf/#simulator">VHF simulator</a><a href="/#termini">Termini in prijava</a>{'<a href="#darilni-bon">Darilni bon</a><a href="#prijava-z-bonom">Prijava z bonom</a>' if BON.get("vklopljen") else ''}</div>
<div><h4>Informacije</h4>{'<a href="#" data-vabnik>Brezplačni priročnik</a>' if NAS.get("vabnik", {}).get("vklopljen") else ''}<a href="/izpit-za-voditelja-colna/">Vodnik po izpitu</a><a href="/clanki/">Članki</a><a href="/pogosta-vprasanja/">Pogosta vprašanja</a><a href="/o-nas/">O nas</a><a href="/kontakt/">Kontakt</a><a href="{pov['zasebnost']}">Zasebnost</a><a href="{pov['pogoji']}">Pogoji poslovanja</a><a href="#" data-piskotki>Nastavitve piškotkov</a></div>
</div>
<p class="legal">Tečaji so priprava na izpit; izpit izvaja Uprava Republike Slovenije za pomorstvo. <a href="{pov['pogoji']}#ponudnik">Podatki o ponudniku</a></p>
</div></footer>
{vabnik_html()}
{bon_modali()}
{pasica_piskotki()}
<script src="/assets/obrazci.js?v={VERZIJA["obrazci.js"]}" defer></script>
<script src="/assets/soglasje.js?v={VERZIJA["soglasje.js"]}" defer></script>
<script>window.fientaSettings={{link_selector:'a.fienta-embed',utm_source:'nautium.si'}};</script>
<script src="https://fienta.com/embed.js" defer></script>
<script>
document.querySelector('.menu-btn').addEventListener('click',function(){{var n=document.getElementById('nav'),o=n.classList.toggle('open');this.setAttribute('aria-expanded',o)}});
</script>
</body>
</html>
"""


def profili_html():
    imena = {"instagram.com": "Instagram", "youtube.com": "YouTube", "facebook.com": "Facebook", "tiktok.com": "TikTok"}
    out = []
    for u in NAS.get("profili") or []:
        ime = next((v for k, v in imena.items() if k in u), None)
        if ime:
            out.append(f'<a href="{u}" rel="me noopener" target="_blank">{ime}</a>')
    return "".join(out)


def page_hero(crumbs, eyebrow, h1, lead, cta=None, photo=None):
    trail = '<a href="/">Domov</a> / ' + " / ".join(
        f'<a href="{u}">{escape(n)}</a>' if i < len(crumbs) - 1 else escape(n) for i, (n, u) in enumerate(crumbs))
    btn = f'<div class="btns"><a class="btn btn-primary" href="{cta[1]}">{cta[0]}</a></div>' if cta else ""
    ph = img(photo[0], photo[1], cls="bg", eager=True) if photo and photo[0] else ""
    cl = " photo" if ph else ""
    return f"""<section class="dark page-hero{cl}">{ph}<div class="wrap">
<nav class="crumbs" aria-label="Drobtinice">{trail}</nav>
<span class="eyebrow">{escape(eyebrow)}</span>
<h1>{escape(h1)}</h1>
<p class="lead">{mdi(lead)}</p>{btn}
</div></section>
"""


def faq_za(stran):
    return [(v["vprasanje"], v["odgovor"]) for v in FAQ if stran in (v.get("strani") or [])]


def faq_html(items):
    return '<div class="faq">' + "".join(
        f"<details><summary>{escape(q)}</summary><div>{mdh(a)}</div></details>" for q, a in items
    ) + "</div>"


def termini_html(kind, label=True):
    items = [t for t in TERMINI if t.get("tecaj") == kind]
    if not items:
        return (f'<p class="termini-empty">Novi termini bodo objavljeni kmalu. Piši nam na '
                f'<a href="mailto:{EMAIL}">{EMAIL}</a> in te obvestimo.</p>')
    lis = "".join(
        f'<li><div><b>{escape(str(t["datum"]))}</b><span>{ikona("map-pin-waves", "pin")}{escape(str(t.get("ura", "")))}'
        f'{", " if t.get("ura") and t.get("lokacija") else ""}{escape(str(t.get("lokacija", "")))}</span></div>'
        f'<a class="btn btn-primary fienta-embed" href="{escape(t["povezava"])}">Prijava</a></li>' for t in items
    )
    h = '<span class="eyebrow" style="margin-top:22px">Termini</span>' if label else ""
    bon = (f'<p class="bon-link">{ikona("darilo", "ico-s")}Imaš darilni bon? '
           f'<a href="#prijava-z-bonom" data-tecaj="{kind}">Prijavi se z bonom</a></p>') if BON.get("vklopljen") else ""
    return f'{h}<ul class="termini">{lis}</ul>{bon}'


def tabela_stroskov():
    c = CENE
    return f"""<div class="scroll"><table>
<thead><tr><th>Kaj</th><th>Komu plačaš</th><th>Znesek</th></tr></thead>
<tbody>
<tr><td>Tečaj za voditelja čolna</td><td>Nautium</td><td class="num">{c['voditelj_colna']['redna']} € / {c['voditelj_colna']['studentska']} € študenti</td></tr>
<tr><td>Tečaj za VHF radijsko postajo</td><td>Nautium</td><td class="num">{c['vhf']['redna']} € / {c['vhf']['studentska']} € študenti</td></tr>
<tr><td>Izpit za voditelja čolna po morju</td><td>Uprava RS za pomorstvo</td><td class="num">{IZP['voditelj_colna']}</td></tr>
<tr><td>VHF GMDSS izpit</td><td>Uprava RS za pomorstvo</td><td class="num">{IZP['vhf']}</td></tr>
</tbody></table></div>"""


ZETONI["tabela_stroskov"] = tabela_stroskov()


def ikona(ime, cls="ico"):
    """Ikona iz knjižnice Nautium (staticno/ikone/<ime>.svg)."""
    if not ime:
        return ""
    if not (KOREN / "staticno" / "ikone" / f"{ime}.svg").exists():
        print(f"OPOZORILO: ikona {ime} ne obstaja v staticno/ikone")
        return ""
    return f'<img class="{cls}" src="/ikone/{ime}.svg" alt="" width="40" height="40" aria-hidden="true">'


def garancija_opomba():
    g = DOM.get("garancija")
    if not g:
        return ""
    return (f'<p class="garancija-opomba">{ikona("check", "ico-s")}<span>{escape(g["kratko"])} '
            f'<a href="{g["povezava"]}">Pogoji</a></span></p>')


def garancija_pas():
    g = DOM.get("garancija")
    if not g:
        return ""
    return f"""<section class="dark garancija-pas"><div class="wrap garancija-in">
{ikona("lifebuoy", "garancija-ico")}
<div><span class="eyebrow">{escape(g["nadnaslov"])}</span><h2>{escape(g["naslov"])}</h2>
<p class="lead">{mdi(g["besedilo"])}</p>
<div class="btns"><a class="btn btn-primary" href="#termini">Izberi termin</a><a class="btn btn-ghost" href="{g["povezava"]}">Pogoji garancije</a></div></div>
</div></section>"""


ZVEZDA = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 1.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L10 14.9l-5.2 2.7 1-5.8L1.6 7.7l5.8-.8z"/></svg>'


def zvezdice(n):
    return f'<span class="zvezdice" role="img" aria-label="{n} od 5">' + "".join(
        f'<span class="{"" if i < n else "prazna"}">{ZVEZDA}</span>' for i in range(5)) + "</span>"


def ocene_povzetek(temno=False):
    if not OC:
        return ""
    return (f'<a class="ocene-povzetek{" temno" if temno else ""}" href="{escape(OC["povezava"])}" target="_blank" rel="noopener">'
            f'{zvezdice(5)}<b>{escape(str(OC["povprecje"]))}</b><span>{OC["stevilo"]} ocen na Googlu</span></a>')


TECAJ_IME = {"voditelj_colna": "Voditelj čolna", "vhf": "VHF"}


def ocene_sekcija(alt=False, tecaj=None):
    """Prikaže 3 ocene. Na strani tečaja imajo prednost ocene tega tečaja, preostala mesta zapolnijo druge."""
    if not OC or not OC.get("ocene"):
        return ""
    vse = [o for o in OC["ocene"] if o.get("prikazi", True) is not False]
    if tecaj:
        vse = sorted(vse, key=lambda o: o.get("tecaj") != tecaj)  # stabilno: znotraj skupin ostane vrstni red iz CMS
    izbor = vse[:3]

    def podpis(o):
        t = TECAJ_IME.get(o.get("tecaj"))
        return f'Tečaj {t}, {escape(str(o.get("datum", "")))}' if t else escape(str(o.get("datum", "")))
    kartice = "".join(
        f'<figure class="ocena card">{zvezdice(int(o.get("ocena", 5)))}'
        f'<blockquote>{mdi(o["besedilo"])}</blockquote>'
        f'<figcaption><b>{escape(o["ime"])}</b><span>{podpis(o)}, Google</span></figcaption></figure>'
        for o in izbor)
    return f"""<section class="{'alt ' if alt else ''}ocene-sec" id="ocene"><div class="wrap">
<div class="sec-head row-head"><div><span class="eyebrow">Ocene udeležencev</span><h2>Kaj pravijo udeleženci</h2></div>{ocene_povzetek()}</div>
<div class="grid g3">{kartice}</div>
<p style="margin-top:22px"><a href="{escape(OC["povezava"])}" target="_blank" rel="noopener">Preberi vse ocene na Googlu</a></p>
</div></section>"""


def course_card(kind):
    d = DOM["tecaji"][kind]
    title, href = TECAJI[kind]
    lis = "".join(f"<li>{mdi(b)}</li>" for b in d["alineje"])
    c = CENE[kind]
    return f"""<article class="card course"><div class="card-img">{img(DOM["slike"][kind], title, "(max-width:860px) 100vw, 540px")}</div>
<span class="badge">{ikona(d.get("ikona"))}</span>
<span class="kicker">Tečaj v živo</span>
<h3>{title}</h3>
<p>{mdi(d["opis"])}</p>
<ul>{lis}</ul>
<div class="prices"><div class="price"><b>{c['redna']} €</b><span>redna cena</span></div><div class="price"><b>{c['studentska']} €</b><span>študentska cena</span></div></div>
<div class="btns"><a class="btn btn-primary" href="{href}#termini">Termini in prijava</a><a class="btn btn-line" href="{href}">Več o tečaju</a></div>
</article>"""


def datum_sl(iso):
    d = date.fromisoformat(str(iso))
    return f"{d.day}. {d.month}. {d.year}"


def article_card(a, big=False):
    cls = "post-card big" if big else "post-card"
    return f"""<article class="{cls}" data-kat="{escape(a['kat_slug'])}">
<a href="{a['url']}" class="post-img">{img(a['slika'], a['slika_opis'], "(max-width:760px) 100vw, 560px") if a['slika'] else ''}</a>
<div class="post-body">
<span class="kicker">{escape(a['kategorija'])}{' · OSNUTEK' if a['osnutek'] else ''}</span>
<h3><a href="{a['url']}">{escape(a['naslov'])}</a></h3>
<p>{escape(a['povzetek'])}</p>
<span class="post-meta">{datum_sl(a['datum'])} · {a['minute']} min branja</span>
</div></article>"""



# ---- darilni bon in simulator
def bon_kartica(naziv="Tečaj za voditelja čolna", cena=None):
    """Podoba darilnega bona: slika iz nastavitev ali začasna podoba v HTML in CSS."""
    if BON.get("slika"):
        zadaj = img(BON["slika"], BON.get("slika_opis", "Darilni bon Nautium"), "(max-width:860px) 90vw, 520px")
        spredaj = (f'<span class="vi-front">{img(BON["slika_spredaj"], "Sprednja stran darilnega bona Nautium", "(max-width:860px) 80vw, 440px")}</span>'
                   if BON.get("slika_spredaj") else "")
        return f'<figure class="voucher-img{" pair" if spredaj else ""}">{spredaj}<span class="vi-back">{zadaj}</span></figure>'
    c = f'<span class="vb-cena">{cena} €</span>' if cena else ""
    return f"""<div class="voucher" aria-hidden="true">
<img class="vb-topo" src="/assets/topo.svg" alt="">
<div class="vb-top"><img src="/assets/logo.svg" alt="" width="132" height="22"><span>DARILNI BON</span></div>
<div class="vb-mid"><span class="vb-za">Za</span><b>{escape(naziv)}</b>{c}</div>
<div class="vb-bot"><span>Št. bona NB-2026-0001</span><span>Velja {escape(str(BON.get("veljavnost", "")))}</span></div>
</div>"""


def bon_koraki():
    return '<ol class="steps">' + "".join(
        f'<li><b>{escape(k["naslov"])}</b><span>{mdi(k["besedilo"])}</span></li>' for k in BON.get("koraki") or []
    ) + "</ol>"


def bon_pogoji():
    return '<ul class="ticks">' + "".join(
        f"<li>{mdi(p.replace('{veljavnost}', str(BON.get('veljavnost', ''))))}</li>" for p in BON.get("pogoji") or []
    ) + "</ul>"


def bon_obrazec():
    """Naročilnica za darilni bon. Oddaja gre na webhook nastavitve obrazci.bon."""
    opts = "".join(
        f'<label class="opt"><input type="radio" name="bon" value="{escape(m["id"])}" data-cena="{m["cena"]}" data-naziv="{escape(m["naziv"])}" required{" checked" if i == 0 else ""}>'
        f'<span><b>{escape(m["naziv"])}</b><em>{m["cena"]} €</em></span></label>'
        for i, m in enumerate(BON.get("moznosti") or []))
    return f"""<form id="bon-obrazec" class="card form" data-obrazec="bon" novalidate
 data-hvala="Hvala za naročilo. Račun ti pošljemo na e-pošto v enem delovnem dnevu, bon pa po pošti takoj po plačilu.">
<input type="hidden" name="tip" value="darilni_bon">
<input type="hidden" name="naziv_bona"><input type="hidden" name="cena_bona"><input type="hidden" name="skupaj">
<fieldset><legend>Bon</legend>
<div class="opts">{opts}</div>
<div class="row2">
<label class="fld"><span>Število bonov</span><input type="number" name="kolicina" min="1" max="20" value="1" required></label>
<div class="fld total"><span>Skupaj za plačilo</span><output id="bon-skupaj">0 €</output></div>
</div>
</fieldset>
<fieldset><legend>Darilna kartica A4</legend>
<p class="mini">Bonu priložimo kartico A4 z voščilom za izbrano priložnost. Ime in posvetilo napišemo na kartico, na bonu ju ni.</p>
<label class="fld"><span>Priložnost</span><select name="priloznost" required>{"".join(f'<option>{escape(x)}</option>' for x in BON.get("priloznosti") or [])}<option value="Drugo">Drugo (napiši v posvetilo)</option></select></label>
<label class="fld"><span>Ime obdarovanca <em>(neobvezno)</em></span><input name="obdarovanec" maxlength="60"></label>
<label class="fld"><span>Posvetilo <em>(neobvezno, do 160 znakov)</em></span><textarea name="posvetilo" rows="2" maxlength="160" placeholder="Npr. Vse najboljše in mirno morje!"></textarea></label>
</fieldset>
<fieldset><legend>Naročnik</legend>
<div class="row2">
<label class="fld"><span>Ime in priimek</span><input name="ime" required autocomplete="name"></label>
<label class="fld"><span>E-pošta za račun</span><input type="email" name="email" required autocomplete="email"></label>
</div>
<label class="fld"><span>Telefon <em>(neobvezno)</em></span><input type="tel" name="telefon" autocomplete="tel"></label>
<details class="firma"><summary>Račun na podjetje</summary>
<div class="row2">
<label class="fld"><span>Naziv podjetja</span><input name="podjetje" autocomplete="organization"></label>
<label class="fld"><span>ID za DDV ali davčna številka</span><input name="davcna"></label>
</div></details>
</fieldset>
<fieldset><legend>Kam pošljemo bon</legend>
<label class="fld"><span>Prejemnik pošiljke</span><input name="prejemnik" required autocomplete="name" placeholder="Ime in priimek"></label>
<label class="fld"><span>Ulica in hišna številka</span><input name="ulica" required autocomplete="address-line1"></label>
<div class="row2">
<label class="fld"><span>Poštna številka</span><input name="posta" required inputmode="numeric" autocomplete="postal-code"></label>
<label class="fld"><span>Kraj</span><input name="kraj" required autocomplete="address-level2"></label>
</div>
<label class="fld"><span>Opombe <em>(neobvezno)</em></span><textarea name="opombe" rows="2"></textarea></label>
</fieldset>
{soglasje("bon-soglasje")}
{PAST}
<p class="src">Z oddajo naročila sprejemaš <a href="{NAS["povezave"]["pogoji"]}#4-darilni-bon">pogoje nakupa bona</a>, vključno s 14-dnevnim rokom za odstop. Naročilo te zavezuje k plačilu po prejemu računa.</p>
<button class="btn btn-primary" type="submit">Naroči bon z obveznostjo plačila</button>
<p class="form-msg" role="status"></p>
</form>
<script>
(function(){{var f=document.getElementById('bon-obrazec'),o=document.getElementById('bon-skupaj');
function r(){{var c=f.querySelector('input[name=bon]:checked'),n=parseInt(f.kolicina.value,10)||0,v=c?c.dataset.cena*n:0;o.textContent=v+' €';
f.skupaj.value=v;f.cena_bona.value=c?c.dataset.cena:'';f.naziv_bona.value=c?c.dataset.naziv:''}}
f.addEventListener('input',r);r();}})();
</script>"""


def prijava_bon_obrazec():
    """Prijava na tečaj z darilnim bonom (en tečaj ali oba). Oddaja gre na webhook nastavitve obrazci.prijava_bon."""
    def izbira(kind):
        opts = "".join(
            f'<option value="{escape(str(t["datum"]))}{", " + escape(str(t.get("lokacija"))) if t.get("lokacija") else ""}">'
            f'{escape(str(t["datum"]))}{", " + escape(str(t.get("lokacija"))) if t.get("lokacija") else ""}</option>'
            for t in TERMINI if t.get("tecaj") == kind)
        naziv = TECAJI[kind][0]
        return (f'<label class="fld" data-za="{kind}"><span>Termin: {escape(naziv)}</span>'
                f'<select name="termin_{kind}" required>{opts}'
                f'<option value="Termin še ni izbran">Termin izberem kasneje, obvestite me o novih terminih</option></select></label>')
    p = BON.get("prijava") or {}
    return f"""<form id="prijava-bon-obrazec" class="card form" data-obrazec="prijavabon" novalidate
 data-hvala="Prijava je oddana. Potrditev dobiš po e-pošti. {escape(p.get('opomnik', ''))}">
<input type="hidden" name="tip" value="prijava_z_bonom">
<div class="row2">
<label class="fld"><span>Številka bona</span><input name="stevilka_bona" required placeholder="NB-2026-0001-VC" autocomplete="off" style="text-transform:uppercase"></label>
<label class="fld"><span>Tečaj</span><select name="tecaj" required>
<option value="voditelj_colna">Voditelj čolna</option><option value="vhf">VHF radijska postaja</option><option value="oba">Oba tečaja</option></select></label>
</div>
{izbira("voditelj_colna")}
{izbira("vhf")}
<div class="row2">
<label class="fld"><span>Ime</span><input name="ime" required autocomplete="given-name"></label>
<label class="fld"><span>Priimek</span><input name="priimek" required autocomplete="family-name"></label>
</div>
<div class="row2">
<label class="fld"><span>E-pošta</span><input type="email" name="email" required autocomplete="email"></label>
<label class="fld"><span>Telefon</span><input type="tel" name="telefon" required autocomplete="tel"></label>
</div>
<label class="fld"><span>Opombe <em>(neobvezno)</em></span><textarea name="opombe" rows="2"></textarea></label>
<label class="check"><input type="checkbox" name="bon_prinesem" value="da" required> <span>Bon prinesem s seboj na tečaj.</span></label>
{soglasje("prijava-bon-soglasje")}
{PAST}
<button class="btn btn-primary" type="submit">Oddaj prijavo</button>
<p class="form-msg" role="status"></p>
</form>
<script>
(function(){{var f=document.getElementById('prijava-bon-obrazec'),t=f.tecaj;
// Pokaze izbiro termina za izbrani tecaj; pri "Oba tecaja" obe. Skrita izbira se ne odda.
function r(){{f.querySelectorAll('[data-za]').forEach(function(l){{var on=t.value==='oba'||t.value===l.dataset.za;
l.hidden=!on;l.querySelector('select').disabled=!on;}})}}
t.addEventListener('change',r);r();}})();
</script>"""


def sim_funkcije(limit=None):
    items = (SIM.get("funkcije") or [])[:limit]
    return '<div class="grid g3 features">' + "".join(
        f'<div class="feature">{ikona(x.get("ikona"))}<span class="ftag{" soon" if x.get("stanje") == "kmalu" else ""}">'
        f'{escape(x.get("stanje", ""))}</span><h3>{escape(x["naslov"])}</h3><p>{mdi(x["besedilo"])}</p></div>'
        for x in items) + "</div>"


def sim_slika(sizes="(max-width:1120px) 100vw, 1072px"):
    return (f'<figure class="sim-shot">{img("/slike/vhf-simulator.png", "Spletni simulator VHF postaje Sailor RT4822 med demonstracijo klica v sili", sizes)}'
            f'<figcaption>Demonstracija klica v sili: simulator pokaže, katero tipko pritisniti, in razloži vsak korak.</figcaption></figure>')



def bon_modali():
    """Pojavni okni za naročilo darilnega bona in prijavo z bonom (na vseh straneh).
    Odpreta se s povezavo #darilni-bon oziroma #prijava-z-bonom ali z naslovom, ki ima ta del."""
    if not BON.get("vklopljen"):
        return ""
    pr = f'<p class="note">{escape(BON["praznicno"])}</p>' if BON.get("praznicno") else ""
    koraki = "".join(f"<li>{escape(k['naslov'])}</li>" for k in BON.get("koraki") or [])
    slika = (f'<img class="modal-bon" src="/slike/{Path(BON["slika"]).stem}-800.webp" alt="Darilni bon Nautium" width="400" height="189" loading="lazy">'
             if BON.get("slika") else "")
    pb = BON.get("prijava") or {}
    def okno(mid, naslov_id, vsebina):
        return (f'<div class="modal" id="{mid}" role="dialog" aria-modal="true" aria-labelledby="{naslov_id}" aria-hidden="true">'
                f'<div class="modal-ozadje" data-zapri></div><div class="modal-okno">'
                f'<button class="vabnik-x" type="button" data-zapri aria-label="Zapri">&times;</button>{vsebina}</div></div>')
    return okno("darilni-bon", "mb-naslov", f"""<div class="modal-glava">{slika}
<span class="eyebrow">{escape(BON["nadnaslov"])}</span><h2 id="mb-naslov">{escape(BON["naslov"])}</h2>
<p>{mdi(BON["uvod"])}</p><ol class="mini-steps">{koraki}</ol>{pr}</div>
{bon_obrazec()}
<details class="pogoji"><summary>Pogoji in pogosta vprašanja</summary>{bon_pogoji()}</details>""") + okno(
        "prijava-z-bonom", "mp-naslov", f"""<div class="modal-glava"><span class="eyebrow">Darilni bon</span>
<h2 id="mp-naslov">{escape(pb.get("naslov", "Prijava z darilnim bonom"))}</h2><p>{mdi(pb.get("uvod", ""))}</p>
<p class="note">{escape(pb.get("opomnik", ""))} Brez fizičnega bona udeležba ni mogoča.</p></div>
{prijava_bon_obrazec()}""")

# --------------------------------------------------------------- 4. strukturirani podatki
ORG = {
    "@type": "EducationalOrganization", "@id": f"{BASE}/#org", "name": "Nautium",
    "alternateName": "Nautium navtična šola", "url": f"{BASE}/", "email": EMAIL,
    "logo": f"{BASE}/assets/logo.svg",
    "description": "Navtična šola s tečaji za voditelja čolna in VHF GMDSS radijsko postajo v živo. Ekipa pripravlja kandidate na izpit pri Upravi RS za pomorstvo že sedem let, prej pod imenom inženir.SI.",
    "areaServed": {"@type": "Country", "name": "Slovenija"}, "knowsLanguage": "sl",
    "telephone": NAS.get("telefon"),
    "address": {"@type": "PostalAddress", "streetAddress": "Pivovarniška ulica 6", "postalCode": "1000",
                "addressLocality": "Ljubljana", "addressCountry": "SI"},
    "sameAs": NAS.get("profili") or [],
}
ORG = {k: v for k, v in ORG.items() if v}

MESECI = {m: i + 1 for i, m in enumerate("januar februar marec april maj junij julij avgust september oktober november december".split())}


def termin_dnevi(datum):
    """'12. in 13. januar 2027' -> ['2027-01-12', '2027-01-13']"""
    m = re.search(r"([a-zč]+)\s+(\d{4})", datum)
    if not m or m[1] not in MESECI:
        return []
    return [f"{m[2]}-{MESECI[m[1]]:02d}-{int(d):02d}" for d in re.findall(r"(\d{1,2})\.", datum)]


def course_instances(kind):
    out = []
    for t in TERMINI:
        if t.get("tecaj") != kind:
            continue
        dnevi = termin_dnevi(t.get("datum", ""))
        if not dnevi:
            continue
        ure = re.findall(r"(\d{1,2})[.:](\d{2})", t.get("ura", ""))
        od, do = (f"{int(h):02d}:{mm}" for h, mm in ure[:2]) if len(ure) >= 2 else ("17:00", "21:00")
        ur = (int(do[:2]) - int(od[:2])) * len(dnevi)
        out.append({"@type": "CourseInstance", "courseMode": "Onsite",
                    "startDate": f"{dnevi[0]}T{od}:00+01:00", "endDate": f"{dnevi[-1]}T{do}:00+01:00",
                    "courseWorkload": f"PT{ur}H", "inLanguage": "sl",
                    "location": {"@type": "Place", "name": "Študentski kampus",
                                 "address": {"@type": "PostalAddress", "streetAddress": "Pivovarniška ulica 6", "postalCode": "1000",
                                             "addressLocality": "Ljubljana", "addressCountry": "SI"}},
                    "url": t.get("povezava")})
    return out


def course_schema(kind, desc):
    name, path = TECAJI[kind]
    url = BASE + path
    c = CENE[kind]
    offers = [{"@type": "Offer", "name": n, "price": str(v), "priceCurrency": "EUR", "category": "Paid", "url": url}
              for n, v in (("Redna cena", c["redna"]), ("Študentska cena", c["studentska"]))]
    s = {"@type": "Course", "name": name, "description": desc, "url": url, "inLanguage": "sl",
         "provider": {"@id": f"{BASE}/#org"}, "offers": offers,
         "hasCourseInstance": course_instances(kind) or {"@type": "CourseInstance", "courseMode": "Onsite",
                               "location": {"@type": "Place", "name": "Ljubljana", "address": {"@type": "PostalAddress", "addressLocality": "Ljubljana", "addressCountry": "SI"}}}}
    return s


def faq_schema(items):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", mdh(a)).strip()}}
        for q, a in items]}


def crumbs_schema(trail):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate(trail)]}


# --------------------------------------------------------------- 5. strani
PAGES = []


def add(rel, p):
    PAGES.append((rel, p))


# Članki
CLANKI = []
for f in sorted((VS / "clanki").glob("*.md")):
    meta, body = frontmatter(f)
    if meta.get("osnutek") and not OSNUTKI:
        continue
    html, toc = md(body)
    words = len(re.sub(r"<[^>]+>", " ", html).split())
    CLANKI.append({
        "slug": f.stem, "url": f"/clanki/{f.stem}/", "naslov": meta["naslov"],
        "povzetek": meta.get("povzetek", ""), "datum": str(meta.get("datum", DANES)),
        "posodobljeno": spremenjeno(f"clanki/{f.name}"),
        "avtor": meta.get("avtor", "Nautium"), "kategorija": meta.get("kategorija", "Članek"),
        "kat_slug": slug(meta.get("kategorija", "clanek")), "slika": meta.get("slika"),
        "slika_opis": meta.get("slika_opis", ""), "osnutek": bool(meta.get("osnutek")),
        "seo_naslov": meta.get("seo_naslov"), "html": html,
        "na_kratko": [str(x) for x in (meta.get("na_kratko") or [])],
        "toc": [(t["id"], t["name"]) for t in toc], "minute": max(1, math.ceil(words / 200)),
    })
for a in CLANKI:  # posodobitev ne more biti starejša od objave
    a["posodobljeno"] = max(a["posodobljeno"] or a["datum"], a["datum"])
CLANKI.sort(key=lambda a: a["datum"], reverse=True)

# Domača stran
H = DOM["naslovni_del"]
S = DOM["slike"]
stats = "".join(f'<div class="fact"><b>{escape(s["stevilka"])}</b><span>{escape(s["opis"])}</span></div>' for s in NAS["statistike"])
program = "".join(f'<div class="day">{ikona(s.get("ikona"))}<h3>{escape(s["naslov"])}</h3><p>{mdi(s["opis"])}</p></div>' for s in DOM["program"]["sklopi"])
kd = DOM["kaj_dobis"]
ins = DOM["instruktor"]
cvc, cvhf = CENE["voditelj_colna"], CENE["vhf"]
COBA = CENE.get("oba") or {"redna": cvc["redna"] + cvhf["redna"], "studentska": cvc["studentska"] + cvhf["studentska"]}
skupaj = f'Oba tečaja skupaj: {COBA["redna"]} € redno ali {COBA["studentska"]} € za študente.'
sim_dom = f"""<section class="dark sim-band"><div class="wrap sim-band-in">
<a class="sim-band-img" href="/tecaj-vhf/#simulator">{img("/slike/vhf-simulator.png", "Spletni simulator VHF postaje Sailor RT4822", "(max-width:860px) 100vw, 520px")}</a>
<div><span class="eyebrow">{escape(SIM.get("nadnaslov", ""))}</span><h2>{escape(SIM.get("poudarek_naslov", ""))}</h2>
<p class="lead">{mdi(SIM.get("poudarek_besedilo", ""))}</p>
<a class="btn btn-primary" href="/tecaj-vhf/#simulator">Več o simulatorju</a></div>
</div></section>""" if SIM else ""

bon_dom = ""
if BON.get("vklopljen"):
    moz = BON.get("moznosti") or []
    cenik = "".join(f'<li><span>{escape(m["naziv"])}</span><b>{m["cena"]} €</b></li>' for m in moz)
    pr = f'<p class="note">{escape(BON["praznicno"])}</p>' if BON.get("praznicno") else ""
    bon_dom = f"""<section class="gift"><div class="wrap two">
<div>
<span class="eyebrow">{escape(BON["nadnaslov"])}</span>
<h2>{escape(BON["naslov"])}</h2>
<p class="lead">{mdi(BON["uvod"])}</p>
<ul class="pricelist">{cenik}</ul>
{pr}
<div class="btns"><a class="btn btn-primary" href="#darilni-bon">Naroči darilni bon</a><a class="btn btn-line" href="#prijava-z-bonom">Imam bon, prijava</a></div>
</div>
<div class="gift-visual">{bon_kartica(moz[0]["naziv"] if moz else "Tečaj")}</div>
</div></section>"""

najnovejsi = ""
if CLANKI:
    najnovejsi = f"""<section class="alt"><div class="wrap">
<div class="sec-head row-head"><div><span class="eyebrow">Članki</span><h2>Iz naše navtične beležnice</h2></div><a class="btn btn-line" href="/clanki/">Vsi članki</a></div>
<div class="grid g3">{''.join(article_card(a) for a in CLANKI[:3])}</div>
</div></section>"""

add("index.html", dict(
    path="/", title=DOM["seo_naslov"], desc=DOM["seo_opis"],
    viri=["domaca-stran.yaml", "nastavitve.yaml", "termini.yaml", "ocene.yaml", "pogosta-vprasanja.yaml",
          "darilni-bon.yaml", "simulator.yaml", "clanki"],
    schema=[course_schema("voditelj_colna", DOM["tecaji"]["voditelj_colna"]["opis"]),
            course_schema("vhf", DOM["tecaji"]["vhf"]["opis"]),
            {"@type": "WebSite", "@id": f"{BASE}/#web", "url": f"{BASE}/", "name": "Nautium", "inLanguage": "sl", "publisher": {"@id": f"{BASE}/#org"}}],
    body=f"""<section class="dark hero photo">{img(S["naslovna"], "Krmar za krmilom jadrnice na odprtem morju", cls="bg", eager=True)}<div class="wrap">
<span class="eyebrow">{escape(H["nadnaslov"])}</span>
<h1>{escape(H["naslov"])}</h1>
<p class="tag">{escape(H["slogan"])}</p>
<p class="lead">{mdi(H["uvod"])}</p>
{garancija_opomba()}
{ocene_povzetek(temno=True)}
<div class="btns"><a class="btn btn-primary" href="#termini">Preveri termine in se prijavi</a><a class="btn btn-ghost" href="/izpit-za-voditelja-colna/">Kako do izpita</a></div>
<div class="facts" style="--n:{len(NAS['statistike'])}">{stats}</div>
</div></section>

<section><div class="wrap">
<div class="sec-head"><span class="eyebrow">Tečaji</span><h2>{escape(DOM["tecaji"]["naslov"])}</h2>
<p class="lead">{mdi(DOM["tecaji"]["uvod"])}</p></div>
<div class="grid g2">{course_card("voditelj_colna")}{course_card("vhf")}</div>
<p class="src" style="margin-top:18px">{skupaj}</p>
</div></section>

{ocene_sekcija(alt=False)}

<section class="alt deco-route" id="termini"><img class="el-pot" src="/elementi/pot.svg" alt="" aria-hidden="true"><img class="el-flag" src="/elementi/zastavica.svg" alt="" aria-hidden="true"><div class="wrap">
<div class="sec-head"><span class="eyebrow">Termini</span><h2>Razpisani termini</h2></div>
<div class="grid g2">
<div class="card"><h3>Voditelj čolna</h3>{termini_html("voditelj_colna", False)}</div>
<div class="card"><h3>VHF radijska postaja</h3>{termini_html("vhf", False)}</div>
</div>
</div></section>

{garancija_pas()}

<section><div class="wrap">
<div class="sec-head row-head"><div><span class="eyebrow">Program</span><h2>{escape(DOM["program"]["naslov"])}</h2></div><img class="el-kompas" src="/elementi/kompas-n.svg" alt="" aria-hidden="true"></div>
<figure class="wide">{img(S["program"], "Predavanje o navigaciji v učilnici", "(max-width:1120px) 100vw, 1072px")}</figure>
<div class="grid g3 days">{program}</div>
</div></section>

<section class="alt"><div class="wrap two">
<div>
<span class="eyebrow">Kaj dobiš</span>
<h2>{escape(kd["naslov"])}</h2>
<p class="lead">{mdi(kd["uvod"])}</p>
<ul class="icon-list">{''.join(f"<li>{ikona(a.get('ikona'))}<span>{mdi(a['besedilo'])}</span></li>" for a in kd["alineje"])}</ul>
<figure class="frame dots">{img(S["gradivo"], "Udeleženka tečaja lista priročnik z vozli", "(max-width:860px) 100vw, 600px")}</figure>
</div>
<div class="card">
<span class="eyebrow">Brez presenečenj</span>
<h3>Kaj plačaš nam in kaj državi</h3>
<p>Tečaj je priprava na izpit. Izpit izvaja Uprava RS za pomorstvo in se plača posebej ob prijavi.</p>
<table><tbody>
<tr><td>Tečaj za voditelja čolna<br><span class="src">nam</span></td><td class="num">{cvc['redna']} € / {cvc['studentska']} €</td></tr>
<tr><td>Tečaj VHF<br><span class="src">nam</span></td><td class="num">{cvhf['redna']} € / {cvhf['studentska']} €</td></tr>
<tr><td>Izpit za voditelja čolna<br><span class="src">Upravi RS za pomorstvo</span></td><td class="num">{IZP['voditelj_colna']}</td></tr>
<tr><td>VHF GMDSS izpit<br><span class="src">Upravi RS za pomorstvo</span></td><td class="num">{IZP['vhf']}</td></tr>
</tbody></table>
<p class="src" style="margin-top:12px">Več v <a href="/izpit-za-voditelja-colna/">vodniku po izpitu</a>.</p>
</div>
</div></section>

{sim_dom}

<section><div class="wrap two">
<div>
<span class="eyebrow">Inštruktor</span>
<h2>{escape(ins["ime"])}</h2>
<p class="lead">{mdi(ins["opis"])}</p>
<p>{mdi(ins["opis_2"])}</p>
<div class="support"><span class="eyebrow">{escape(ins.get("podpora_naslov", ""))}</span>
{''.join(f'<div class="support-item">{ikona(x.get("ikona"))}<div><h3>{escape(x["naslov"])}</h3><p>{mdi(x["besedilo"])}</p></div></div>' for x in ins.get("podpora") or [])}
</div>
</div>
<div class="portrait-wrap"><figure class="portrait dots">{img(S["instruktor"], ins.get("slika_opis") or ins["ime"], "(max-width:860px) 100vw, 460px")}</figure></div>
</div></section>

{bon_dom}

{najnovejsi}

<section><div class="wrap">
<div class="sec-head row-head"><div><span class="eyebrow">Pogosta vprašanja</span><h2>Kar te verjetno zanima</h2></div><img class="el-valovi" src="/elementi/valovi.svg" alt="" aria-hidden="true"></div>
{faq_html(faq_za("domaca"))}
<p style="margin-top:24px"><a href="/pogosta-vprasanja/">Vsa vprašanja in odgovori</a></p>
</div></section>
""",
))

# Strani iz vsebina/strani
def stran(file, kind=None, faq_key=None, aside=None, form=False, extra="", ocene=False, izhod=None):
    meta, body = frontmatter(VS / "strani" / file)
    path = "/" + (izhod or Path(file).stem) + "/"
    crumbs = [(meta["naslov"] if not kind else TECAJI[kind][0], path)]
    cta = ("Termini in prijava", "#termini") if kind else None
    faq = faq_za(faq_key) if faq_key else []
    schema = []
    if kind:
        schema.append(course_schema(kind, meta.get("uvod", "")))
    if faq:
        schema.append(faq_schema(faq))
    if kind:
        c = CENE[kind]
        oba = CENE.get("oba") or {k: c[k] + CENE["vhf" if kind == "voditelj_colna" else "voditelj_colna"][k] for k in ("redna", "studentska")}
        ime_drugi = "VHF tečajem" if kind == "voditelj_colna" else "tečajem za voditelja čolna"
        aside = f"""<aside class="card sticky" id="termini">
<span class="eyebrow">Cena</span>
<div class="prices" style="margin:0 0 18px"><div class="price"><b>{c['redna']} €</b><span>redna cena</span></div><div class="price"><b>{c['studentska']} €</b><span>študentska cena</span></div></div>
<p class="src">Z {ime_drugi} skupaj {oba['redna']} € oziroma {oba['studentska']} € za študente.</p>
{termini_html(kind)}
{garancija_opomba()}
{ocene_povzetek() if ocene else ""}
</aside>"""
    if form:
        layout = f'<section><div class="wrap two"><div><div class="prose">{mdh(body)}</div>{kontakt_obrazec()}</div>{aside}</div></section>'
    elif aside:
        layout = f'<section><div class="wrap two"><div class="prose">{mdh(body)}</div>{aside}</div></section>'
    else:
        layout = f'<section><div class="wrap prose">{mdh(body)}</div></section>'
    faq_sec = f'<section class="alt"><div class="wrap"><div class="sec-head"><h2>Pogosta vprašanja</h2></div>{faq_html(faq)}</div></section>' if faq else ""
    viri = [f"strani/{file}"] + (["nastavitve.yaml", "termini.yaml"] if kind else []) \
        + (["pogosta-vprasanja.yaml"] if faq_key else []) + (["ocene.yaml"] if ocene else []) \
        + (["simulator.yaml"] if kind == "vhf" else [])
    add((izhod or Path(file).stem) + "/index.html", dict(
        path=path, crumbs=crumbs, title=meta["seo_naslov"], desc=meta["seo_opis"], schema=schema,
        og=og_slika(meta.get("slika")), noindex=bool(izhod), viri=viri,
        body=page_hero(crumbs, meta["nadnaslov"], meta["naslov"], meta["uvod"], cta,
                       (meta.get("slika"), meta.get("slika_opis", ""))) + layout
             + (ocene_sekcija(alt=False, tecaj=kind) if ocene else "") + extra + faq_sec,
    ))


stran("tecaj-voditelj-colna.md", kind="voditelj_colna", faq_key="voditelj_colna", ocene=True)
stran("tecaj-vhf.md", kind="vhf", faq_key="vhf", ocene=True, extra=f"""<section class="dark sim-sec" id="simulator"><div class="el-mreza" aria-hidden="true"></div><div class="wrap">
<div class="sec-head"><span class="eyebrow">{escape(SIM.get("nadnaslov", ""))}, vključen v tečaj</span><h2>{escape(SIM.get("naslov", ""))}</h2>
<p class="lead">{mdi(SIM.get("uvod", ""))}</p></div>
{sim_slika()}
{sim_funkcije()}
<p class="sim-note">Na dan tečaja dobiš po e-pošti osebno povezavo, ki velja {SIM.get("dostop_dni", 30)} dni. Gesla ne potrebuješ. Funkcije z oznako <b>kmalu</b> so v razvoju in jih dobiš brezplačno, ko bodo pripravljene.</p>
</div></section>""")
stran("izpit-za-voditelja-colna.md", faq_key="vodnik")
stran("pogoji.md")
stran("zasebnost.md")
stran("o-nas.md", aside=f"""<aside class="card"><span class="eyebrow">Kontakt</span><h3>Piši nam</h3>
<p><a href="mailto:{EMAIL}">{EMAIL}</a></p><a class="btn btn-primary" href="/kontakt/">Kontaktni obrazec</a></aside>""")
stran("kontakt.md", form=True, aside=f"""<aside class="card sticky contact-card">{ikona("map-pin-waves")}
<span class="eyebrow">Neposredno</span><h3><a href="mailto:{EMAIL}">{EMAIL}</a></h3>
<p class="src">Za vprašanja o terminih in prijavi.</p>
{f'<hr><span class="eyebrow">Telefon</span><h3><a href="tel:{NAS["telefon"].replace(" ", "")}">{escape(NAS["telefon"])}</a></h3><p class="src">Pokliči ali pošlji SMS.</p>' if NAS.get("telefon") else ""}
<hr><span class="eyebrow">Termini</span><p>Razpisane termine najdeš na <a href="/#termini">domači strani</a>.</p></aside>""")


# Pogosta vprašanja
vsa = faq_za("vprasanja")
add("pogosta-vprasanja/index.html", dict(
    path="/pogosta-vprasanja/", crumbs=[("Pogosta vprašanja", "/pogosta-vprasanja/")], viri=["pogosta-vprasanja.yaml"],
    title="Izpit za čoln: pogosta vprašanja o tečaju in izpitu | Nautium",
    desc="Odgovori na vprašanja o izpitu za čoln (voditelj čolna), tečaju in VHF: cena, potek, starost, predznanje, stroški izpita in prijava.",
    schema=[faq_schema(vsa)],
    body=page_hero([("Pogosta vprašanja", "")], "Vprašanja in odgovori", "Pogosta vprašanja",
                   f"Če odgovora ne najdeš, nam piši na [{EMAIL}](mailto:{EMAIL}).")
    + f'<section><div class="wrap">{faq_html(vsa)}</div></section>',
))

# Seznam člankov
kategorije = sorted({(a["kat_slug"], a["kategorija"]) for a in CLANKI}, key=lambda k: k[1])
chips = '<button class="chip on" data-k="">Vse</button>' + "".join(
    f'<button class="chip" data-k="{k}">{escape(n)}</button>' for k, n in kategorije)
if CLANKI:
    seznam = f"""<div class="chips" role="group" aria-label="Kategorije">{chips}</div>
{article_card(CLANKI[0], big=True)}
<div class="grid g3 posts">{''.join(article_card(a) for a in CLANKI[1:])}</div>
<script>
document.querySelectorAll('.chip').forEach(function(b){{b.addEventListener('click',function(){{
document.querySelectorAll('.chip').forEach(function(x){{x.classList.toggle('on',x===b)}});
var k=b.dataset.k;document.querySelectorAll('[data-kat]').forEach(function(a){{a.hidden=k&&a.dataset.kat!==k}});}})}});
</script>"""
else:
    seznam = '<p class="lead">Prvi članki so v pripravi.</p>'
add("clanki/index.html", dict(
    path="/clanki/", crumbs=[("Članki", "/clanki/")], viri=["clanki"],
    title="Članki o navtiki, izpitu za voditelja čolna in VHF | Nautium",
    desc="Članki Nautium: kako poteka izpit za voditelja čolna, navigacija, vozli, predpisi, vreme in nasveti za prve dni na morju.",
    schema=[{"@type": "Blog", "name": "Članki Nautium", "url": f"{BASE}/clanki/", "inLanguage": "sl",
             "publisher": {"@id": f"{BASE}/#org"},
             "blogPost": [{"@type": "BlogPosting", "headline": a["naslov"], "url": BASE + a["url"], "datePublished": a["datum"]} for a in CLANKI]}],
    body=page_hero([("Članki", "")], "Članki", "Navtična beležnica",
                   "Izpit, navigacija, vozli, predpisi in vreme. Razloženo tako, kot razlagamo na tečaju.")
    + f'<section><div class="wrap">{seznam}</div></section>',
))

# Posamezni članki
def clanek_stran(a, izhod=None):
    sorodni = [b for b in CLANKI if b is not a and b["kat_slug"] == a["kat_slug"]]
    sorodni += [b for b in CLANKI if b is not a and b not in sorodni]
    toc = "".join(f'<a href="#{i}">{escape(n)}</a>' for i, n in a["toc"])
    toc_box = f'<nav class="toc" aria-label="V članku"><span class="eyebrow">V članku</span>{toc}</nav>' if toc else ""
    osn = '<p class="note">To je osnutek. Na objavljeni strani ga ni, dokler v članku ne izklopiš možnosti osnutek.</p>' if a["osnutek"] else ""
    cover = f'<figure class="cover">{img(a["slika"], a["slika_opis"], "(max-width:1120px) 100vw, 1072px", eager=True)}</figure>' if a["slika"] else ""
    kratko = ""
    if a["na_kratko"]:
        li = "".join(f"<li>{mdi(t)}</li>" for t in a["na_kratko"])
        kratko = f'<div class="na-kratko"><span class="eyebrow">Na kratko</span><ul>{li}</ul></div>'
    rel = f"""<section class="alt"><div class="wrap"><div class="sec-head"><h2>Sorodni članki</h2></div>
<div class="grid g3">{''.join(article_card(b) for b in sorodni[:3])}</div></div></section>""" if sorodni else ""
    add(izhod or f"clanki/{a['slug']}/index.html", dict(
        path=("/" + izhod.removesuffix("index.html")) if izhod else a["url"], crumbs=[("Članki", "/clanki/"), (a["naslov"], a["url"])],
        title=(a["seo_naslov"] or a["naslov"]) + " | Nautium", desc=a["povzetek"], og_type="article",
        og=og_slika(a["slika"]), noindex=a["osnutek"] or bool(izhod), lastmod=a["posodobljeno"],
        schema=[{"@type": "BlogPosting", "headline": a["naslov"], "description": a["povzetek"],
                 "datePublished": a["datum"], "dateModified": a["posodobljeno"], "inLanguage": "sl",
                 "author": {"@type": "Person", "name": a["avtor"], "jobTitle": "Inštruktor", "url": f"{BASE}/o-nas/", "worksFor": {"@id": f"{BASE}/#org"}}, "publisher": {"@id": f"{BASE}/#org"},
                 "image": og_slika(a["slika"]), "mainEntityOfPage": BASE + a["url"],
                 "articleSection": a["kategorija"]}],
        body=f"""<section class="article-head"><div class="el-lok" aria-hidden="true"></div><div class="wrap narrow">
<nav class="crumbs" aria-label="Drobtinice"><a href="/">Domov</a> / <a href="/clanki/">Članki</a> / {escape(a['kategorija'])}</nav>
<span class="eyebrow">{escape(a['kategorija'])}</span>
<h1>{escape(a['naslov'])}</h1>
<p class="lead">{escape(a['povzetek'])}</p>
<p class="post-meta">{escape(a['avtor'])} · {datum_sl(a['datum'])}{", posodobljeno " + datum_sl(a['posodobljeno']) if a['posodobljeno'] != a['datum'] else ""} · {a['minute']} min branja</p>
</div></section>
<div class="wrap">{cover}</div>
<section class="article"><div class="wrap article-grid">
<article class="prose">{osn}{kratko}{a['html']}</article>
<aside class="article-side">{toc_box}
<div class="card side-cta"><span class="eyebrow">Tečaj v živo</span><h3>Pripravi se na izpit z nami</h3>
<p>Tečaj za voditelja čolna in VHF, od osnov do izpita.</p><a class="btn btn-primary" href="/#termini">Termini in prijava</a></div>
</aside></div></section>
{rel}""",
    ))


for a in CLANKI:
    clanek_stran(a)

# --------------------------------------------------------------- 6. zapis
if OUT.exists():
    for x in OUT.iterdir():
        if x.name != "slike":
            shutil.rmtree(x) if x.is_dir() else x.unlink()
OUT.mkdir(exist_ok=True)
shutil.copytree(KOREN / "staticno", OUT, dirs_exist_ok=True)
pripravi_slike()

for rel, p in PAGES:
    f = OUT / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(head(p).replace("{BODY_DATA}", body_data()) + header(p["path"]) + p["body"] + footer(), encoding="utf-8")

nf = dict(path="/404", title="Stran ne obstaja | Nautium", desc="Stran ne obstaja.", noindex=True,
          crumbs=[("Stran ne obstaja", "")],
          body=page_hero([("Stran ne obstaja", "")], "404", "Te strani ni.",
                         "Morda je bila prestavljena. Pojdi na [domačo stran](/) ali v [vodnik po izpitu](/izpit-za-voditelja-colna/)."))
(OUT / "404.html").write_text(head(nf).replace("{BODY_DATA}", body_data()) + header("") + nf["body"] + footer(), encoding="utf-8")

(OUT / "robots.txt").write_text(f"""User-agent: *
Allow: /
Disallow: /prirocnik/
Disallow: /test/

User-agent: OAI-SearchBot
Allow: /
Disallow: /prirocnik/
Disallow: /test/

User-agent: ChatGPT-User
Allow: /
Disallow: /prirocnik/
Disallow: /test/

User-agent: Claude-SearchBot
Allow: /
Disallow: /prirocnik/
Disallow: /test/

User-agent: Claude-User
Allow: /
Disallow: /prirocnik/
Disallow: /test/

User-agent: PerplexityBot
Allow: /
Disallow: /prirocnik/
Disallow: /test/

Sitemap: {BASE}/sitemap.xml
""", encoding="utf-8")

# lastmod je datum zadnje spremembe vsebine strani (ne dan gradnje); brez zgodovine gita ostane današnji dan.
urls = "".join(
    f"<url><loc>{BASE}{p['path']}</loc><lastmod>{p.get('lastmod') or spremenjeno(*p.get('viri', ['.'])) or DANES}</lastmod></url>"
    for _, p in PAGES if not p.get("noindex"))
(OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding="utf-8")
(OUT / "CNAME").write_text("nautium.si\n")

# llms.txt: kratek povzetek strani za AI iskalnike (ChatGPT, Claude, Perplexity). Gradi se iz istih podatkov kot stran.
def _llms():
    vrstice = [f"# Nautium", "",
               "> Navtična šola v Ljubljani. Tečaja v živo za izpit za čoln (uradno izpit za voditelja čolna) in za VHF GMDSS radijsko postajo "
               "pri Upravi RS za pomorstvo.", "",
               "## Ključna dejstva", "",
               f"- Tečaj za voditelja čolna: {CENE['voditelj_colna']['redna']} € (študenti {CENE['voditelj_colna']['studentska']} €).",
               f"- Tečaj za VHF GMDSS radijsko postajo: {CENE['vhf']['redna']} € (študenti {CENE['vhf']['studentska']} €).",
               f"- Lokacija: {NAS.get('naslov_sole', 'Ljubljana')} (Študentski kampus). Tečaji potekajo zvečer.",
               "- Izpit opravljaš pri Upravi RS za pomorstvo; izpitnina se plača posebej.",
               "- Garancija: če izpita v 60 dneh po tečaju ne opraviš, se tečaja brezplačno udeležiš še enkrat ali dobiš vračilo.",
               "- Na voljo je darilni bon za enega ali oba tečaja, velja eno leto.",
               f"- Kontakt: {EMAIL}" + (f", {NAS['telefon']}" if NAS.get("telefon") else ""), ""]
    if TERMINI:
        vrstice += ["## Razpisani termini", ""]
        for t in TERMINI:
            vrstice.append(f"- {TECAJI[t['tecaj']][0]}: {t['datum']}, {t.get('ura', '')}, {t.get('lokacija', '')}")
        vrstice.append("")
    vrstice += ["## Strani", ""]
    for _, pg in PAGES:
        if pg.get("noindex") or pg["path"] in ("/404",):
            continue
        naslov = re.sub(r"\s*\|\s*Nautium$", "", pg.get("title", "")).strip() or "Nautium"
        vrstice.append(f"- [{naslov}]({BASE}{pg['path']}): {pg.get('desc', '')}")
    return "\n".join(vrstice) + "\n"


(OUT / "llms.txt").write_text(_llms(), encoding="utf-8")


# RSS vir člankov (za bralnike novic in AI iskalnike) in e-novice.json (za mesečne e-novice v Makeu).
# Oboje vsebuje samo objavljene članke; osnutki niso nikoli vključeni.
def _rss_in_novice():
    from email.utils import format_datetime
    from datetime import datetime, timezone
    from xml.sax.saxutils import escape as xesc
    import importlib.util
    spec = importlib.util.spec_from_file_location("gradi_email", KOREN / "predloge" / "email" / "gradi.py")
    em = importlib.util.module_from_spec(spec); spec.loader.exec_module(em)

    objavljeni = [a for a in CLANKI if not a["osnutek"]]

    def jpg(a):
        return f"{BASE}/slike/{slug(Path(a['slika']).stem)}-1200.jpg" if a.get("slika") else None

    def rfc(datum):
        d = datetime.strptime(str(datum)[:10], "%Y-%m-%d").replace(hour=8, tzinfo=timezone.utc)
        return format_datetime(d)

    items = "".join(
        f"<item><title>{xesc(a['naslov'])}</title><link>{BASE}{a['url']}</link>"
        f"<guid isPermaLink=\"true\">{BASE}{a['url']}</guid><pubDate>{rfc(a['datum'])}</pubDate>"
        f"<dc:creator>{xesc(a['avtor'])}</dc:creator><category>{xesc(a['kategorija'])}</category>"
        f"<description>{xesc(a['povzetek'])}</description>"
        + (f"<enclosure url=\"{jpg(a)}\" type=\"image/jpeg\" length=\"0\"/>" if jpg(a) else "")
        + "</item>"
        for a in objavljeni[:20])
    rss = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
           f'<title>Članki Nautium</title><link>{BASE}/clanki/</link>'
           f'<atom:link href="{BASE}/clanki/feed.xml" rel="self" type="application/rss+xml"/>'
           '<description>Nasveti za izpit za voditelja čolna, VHF in varno plovbo.</description><language>sl</language>'
           f'{items}</channel></rss>\n')
    (OUT / "clanki").mkdir(exist_ok=True)
    (OUT / "clanki" / "feed.xml").write_text(rss, encoding="utf-8")

    zacetek, konec = em.novice_ovoj()
    clanki = []
    for a in objavljeni:
        c = {"naslov": a["naslov"], "url": f"{BASE}{a['url']}", "povzetek": a["povzetek"], "kategorija": a["kategorija"],
             "minute": a["minute"], "slika": jpg(a), "avtor": a["avtor"], "datum": str(a["datum"])[:10]}
        c["html"] = em.novice_clanek(c)
        clanki.append(c)
    termini = [(TECAJI[t["tecaj"]][0], t["datum"], t.get("ura", ""), t.get("povezava", f"{BASE}/#termini")) for t in TERMINI]
    novice = {"zgrajeno": DANES, "clanki": clanki, "html_zacetek": zacetek,
              "html_termini": em.novice_termini(termini), "html_konec": konec}
    (OUT / "e-novice.json").write_text(json.dumps(novice, ensure_ascii=False), encoding="utf-8")


_rss_in_novice()

print(f"Zgrajeno: {len(PAGES)} strani, {len(CLANKI)} člankov" + (" (z osnutki)" if OSNUTKI else ""))
