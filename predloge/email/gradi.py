"""Gradi e-poštne predloge Nautium (slog 1, "tiho").

Iz ene lupine (glava, okvir, noga) naredi tri e-pošte:
  prijava-make.html     e-pošta za prijavo v aplikacijo (Make, scenarij 10319747)
  prirocnik-sender.html e-pošta s priročnikom (Sender, workflow eg579Z)
  clanek-sender.html    predloga za pošiljanje članka (Sender, osnutek kampanje)

Zaženi: python3 predloge/email/gradi.py
"""
from pathlib import Path

MAPA = Path(__file__).parent
LOGO = "https://nautium.si/assets/email/logo-nautium-temen.png"

# Barve CGP in odtenki za besedilo
NAVY, TEAL, TEAL_T = "#03263d", "#12a6bf", "#0d7f93"
BESEDILO, SIVA, CRTA, OZADJE, BELA = "#1d3443", "#5b7482", "#e2e9ec", "#f2f5f6", "#fdfefe"
FONT = "Inter,'Segoe UI',Helvetica,Arial,sans-serif"
NASLOVNA = "'Space Grotesk','Segoe UI',Helvetica,Arial,sans-serif"


# ---------------------------------------------------------------- 1. gradniki
def lupina(naslov, predogled, vsebina, desno_zgoraj=""):
    """Celoten dokument: ozadje, bel okvir 600 px, logotip zgoraj."""
    desno = (f'<td align="right" style="font-family:{FONT};font-size:13px;line-height:20px;color:{SIVA};">{desno_zgoraj}</td>'
             if desno_zgoraj else "")
    return f"""<!DOCTYPE html>
<html lang="sl" xmlns="http://www.w3.org/1999/xhtml">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="x-apple-disable-message-reformatting">
<meta name="color-scheme" content="light">
<meta name="supported-color-schemes" content="light">
<title>{naslov}</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Space+Grotesk:wght@700&display=swap');
body{{margin:0;padding:0;background:{OZADJE};}}
a{{color:{TEAL_T};}}
@media (max-width:620px){{
 .okvir{{width:100% !important;border-radius:0 !important;border-left:0 !important;border-right:0 !important;}}
 .notri{{padding:32px 24px 28px 24px !important;}}
 .naslov{{font-size:24px !important;line-height:30px !important;}}
 .slika{{width:100% !important;height:auto !important;}}
}}
</style>
</head>
<body style="margin:0;padding:0;background:{OZADJE};">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all;">{predogled}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{OZADJE};">
<tr><td align="center" style="padding:32px 12px;">
<table role="presentation" class="okvir" width="600" cellpadding="0" cellspacing="0" border="0" style="width:600px;max-width:600px;background:{BELA};border:1px solid {CRTA};border-radius:12px;">
<tr><td class="notri" style="padding:44px 56px 36px 56px;font-family:{FONT};font-size:16px;line-height:26px;color:{BESEDILO};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 40px 0;"><tr>
<td align="left"><a href="https://nautium.si" style="text-decoration:none;"><img src="{LOGO}" width="132" height="22" alt="Nautium" style="display:block;border:0;width:132px;height:22px;"></a></td>
{desno}</tr></table>
{vsebina}
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>
"""


def naslov(t):
    return f'<h1 class="naslov" style="margin:0 0 16px 0;font-family:{NASLOVNA};font-size:26px;line-height:32px;font-weight:700;color:{NAVY};">{t}</h1>'


def odstavek(t, spodaj=16, velikost=16, barva=BESEDILO, krepko=False):
    w = "font-weight:600;" if krepko else ""
    vrstica = round(velikost * 1.62)
    return f'<p style="margin:0 0 {spodaj}px 0;font-size:{velikost}px;line-height:{vrstica}px;color:{barva};{w}">{t}</p>'


def gumb(besedilo, url, spodaj=32):
    """Gumb, ki deluje tudi v Outlooku (barva na celici tabele)."""
    return f"""<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 {spodaj}px 0;"><tr>
<td bgcolor="{TEAL}" style="border-radius:8px;"><a href="{url}" style="display:inline-block;padding:12px 22px;font-family:{FONT};font-size:15px;line-height:20px;font-weight:600;color:#ffffff;text-decoration:none;border-radius:8px;">{besedilo}</a></td>
</tr></table>"""


def crta(spodaj=24):
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 {spodaj}px 0;"><tr><td style="height:1px;line-height:1px;font-size:0;background:{CRTA};">&nbsp;</td></tr></table>'


def drobno(t, spodaj=8, velikost=13):
    return f'<p style="margin:0 0 {spodaj}px 0;font-size:{velikost}px;line-height:{round(velikost*1.55)}px;color:{SIVA};">{t}</p>'


NOGA_OSNOVNA = drobno(f'<b style="color:{NAVY};">Nautium</b> · Pivovarniška ulica 6, Ljubljana · <a href="https://nautium.si" style="color:{TEAL_T};text-decoration:none;font-weight:600;">nautium.si</a>', spodaj=0)


def noga_novice(razlog):
    """Noga za komercialna sporočila: pošiljatelj (ZEPT) in odjava (ZEKom-2)."""
    return (drobno(f'<b style="color:{NAVY};">Nautium</b> · Kampus Food d.o.o., Pivovarniška ulica 6, 1000 Ljubljana')
            + drobno(f'{razlog} <a href="{{{{ unsubscribe_link }}}}" style="color:{SIVA};">Odjava</a>', spodaj=0, velikost=12))


# ---------------------------------------------------------------- 2. e-pošta za prijavo (Make)
def prijava():
    povezava = "{{1.povezava}}"
    v = (naslov("Prijava v aplikacijo Nautium")
         + odstavek("Klikni gumb in prijavljen boš na tej napravi. Povezava velja do "
                    "<b>{{escapeHTML(1.velja_do)}}</b> in deluje samo enkrat.", spodaj=28)
         + gumb("Prijavi se", povezava)
         + drobno("Gumb ne deluje? Kopiraj to povezavo v brskalnik:")
         + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 36px 0;"><tr>'
           f'<td style="background:{OZADJE};border-radius:8px;padding:12px 14px;font-family:Menlo,Consolas,monospace;font-size:13px;line-height:20px;color:#2c4a5c;word-break:break-all;">'
           f'<a href="{povezava}" style="color:#2c4a5c;text-decoration:none;">{povezava}</a></td></tr></table>'
         + crta()
         + drobno("Če prijave nisi zahteval ti, sporočilo prezri. Brez klika se nič ne zgodi. "
                  "Aplikacijo lahko uporabljaš na največ dveh napravah. Vprašanja? Odgovori na to sporočilo.", spodaj=18)
         + NOGA_OSNOVNA)
    return lupina("Prijava v aplikacijo Nautium", "Tvoja povezava za prijavo. Velja 24 ur.", v)


# ---------------------------------------------------------------- 3. e-pošta s priročnikom (Sender)
def prirocnik():
    pdf = "https://nautium.si/prirocnik/nautium-10-vprasanj-voditelj-colna.pdf"
    v = (naslov("Tvoj priročnik je pripravljen")
         + odstavek("Živjo{% if firstname != blank %} {{ firstname }}{% endif %}, hvala za prijavo. "
                    "Tukaj je obljubljeni priročnik <b>»10 vprašanj, ki kandidate na izpitu za voditelja čolna pogosto zmedejo«</b>.")
         + odstavek("V njem so kratki odgovori in razlage, zakaj se pri teh vprašanjih kandidatom najpogosteje zatakne. "
                    "Preberi ga pred tečajem in še enkrat pred izpitom.", spodaj=28)
         + gumb("Prenesi priročnik (PDF)", pdf)
         + crta()
         + odstavek(f'Se pripravljaš na izpit? Oglej si <a href="https://nautium.si/#termini" style="color:{TEAL_T};font-weight:600;">razpisane termine tečajev</a>. '
                    "Če imaš vprašanje, preprosto odgovori na to sporočilo.", velikost=15, spodaj=16)
         + odstavek("Mirno morje,<br><b>ekipa Nautium</b>", velikost=15, spodaj=28)
         + crta(20)
         + noga_novice("To sporočilo prejemaš, ker si na nautium.si zahteval brezplačni priročnik."))
    return lupina("Tvoj priročnik", "Kratki odgovori in razlage, zakaj se pri njih zatakne.", v)


# ---------------------------------------------------------------- 4. predloga za članek (Sender)
def clanek():
    # Primer z resničnim člankom. Za nov članek zamenjaj besedila, povezave in sliko.
    url = "https://nautium.si/clanki/kako-poteka-izpit-za-voditelja-colna/"
    slika = "https://nautium.si/slike/navticna-karta-jadranskega-morja-1200.jpg"
    url2 = "https://nautium.si/clanki/voditelj-colna-kaj-lahko-upravljas-in-kje-velja/"
    slika2 = "https://nautium.si/slike/lesene-jadrnice-pristanisce-otok-vis-1200.jpg"
    v = (f'<p style="margin:0 0 12px 0;font-size:13px;line-height:20px;color:{SIVA};"><b style="color:{TEAL_T};">Izpit</b> &nbsp;·&nbsp; 3 min branja</p>'
         + f'<h1 class="naslov" style="margin:0 0 14px 0;font-family:{NASLOVNA};font-size:28px;line-height:34px;font-weight:700;color:{NAVY};">'
           f'<a href="{url}" style="color:{NAVY};text-decoration:none;">Kako poteka izpit za voditelja čolna in kje kandidati najpogosteje padejo</a></h1>'
         + drobno(f'Piše <b style="color:{BESEDILO};">Luka Zorman</b>, inštruktor', spodaj=24, velikost=14)
         + f'<a href="{url}"><img class="slika" src="{slika}" width="486" alt="Roka kaže na navtično karto hrvaških otokov v Jadranskem morju" '
           f'style="display:block;border:0;width:486px;max-width:100%;height:auto;border-radius:10px;margin:0 0 28px 0;"></a>'
         + odstavek("Izpit je ustni, traja največ pol ure in nič se ne dogaja na vodi. Kandidate pa najpogosteje ne vrže zakon, ampak vozel in luči.",
                    velikost=17, barva=NAVY, krepko=True)
         + odstavek("Veliko kandidatov pride na izpit s predstavo, da jih čaka pisni test in morda vožnja s čolnom. Oboje je narobe. "
                    "Izpit pri Upravi RS za pomorstvo je <b>ustni</b>, traja <b>največ 30 minut</b> in se v celoti odvije <b>za mizo</b>.", spodaj=28)
         + gumb("Preberi celoten članek", url, spodaj=36)
         + crta()
         + f'<p style="margin:0 0 14px 0;font-size:13px;line-height:20px;font-weight:600;color:{SIVA};">Preberi tudi</p>'
         + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 32px 0;"><tr>'
           f'<td width="96" valign="middle" style="width:96px;padding-right:16px;"><a href="{url2}"><img src="{slika2}" width="96" alt="" style="display:block;border:0;width:96px;height:auto;border-radius:8px;"></a></td>'
           f'<td valign="middle"><a href="{url2}" style="font-family:{NASLOVNA};font-size:16px;line-height:22px;font-weight:700;color:{NAVY};text-decoration:none;">'
           f'Potrdilo za voditelja čolna: kaj lahko upravljaš in ali velja na Hrvaškem</a><br>'
           f'<span style="font-size:13px;line-height:20px;color:{TEAL_T};font-weight:600;">Izpit · nautium.si</span></td></tr></table>'
         + crta(20)
         + noga_novice("To sporočilo prejemaš, ker si se prijavil na novice Nautium."))
    return lupina("Iz dnevnika Nautium", "Izpit je ustni, traja največ pol ure in nič se ne dogaja na vodi.", v,
                  desno_zgoraj="Iz dnevnika Nautium")


# ---------------------------------------------------------------- 5. prodaja: novi termini (Sender)
def termini():
    # Termini in povezave so iz vsebina/termini.yaml, cene iz Fiente. Pred vsakim pošiljanjem posodobi.
    vrstice = [
        ("Voditelj čolna", "12. in 13. januar", "https://fienta.com/sl/navticni-tecaj-nautium-januar-1"),
        ("VHF GMDSS", "14. januar", "https://fienta.com/sl/navticni-tecaj-nautium-januar-1"),
        ("Voditelj čolna", "26. in 27. januar", "https://fienta.com/sl/navticni-tecaj-nautium-januar-2"),
        ("VHF GMDSS", "28. januar", "https://fienta.com/sl/navticni-tecaj-nautium-januar-2"),
    ]
    tabela = "".join(
        f'<tr><td style="padding:14px 0;border-top:1px solid {CRTA};font-family:{FONT};font-size:15px;line-height:22px;color:{BESEDILO};">'
        f'<b style="color:{NAVY};">{tecaj}</b><br><span style="font-size:14px;color:{SIVA};">{datum} · 17.00 do 21.00</span></td>'
        f'<td align="right" valign="middle" style="padding:14px 0;border-top:1px solid {CRTA};">'
        f'<a href="{url}" style="font-family:{FONT};font-size:14px;font-weight:600;color:{TEAL_T};text-decoration:none;">Prijava&nbsp;→</a></td></tr>'
        for tecaj, datum, url in vrstice)
    cene = "".join(
        f'<tr><td style="padding:6px 0;font-family:{FONT};font-size:15px;line-height:22px;color:{BESEDILO};">{t}</td>'
        f'<td align="right" style="padding:6px 0;font-family:{FONT};font-size:15px;line-height:22px;color:{NAVY};"><b>{c}</b> <span style="color:{SIVA};font-size:13px;">študenti {s}</span></td></tr>'
        for t, c, s in [("Voditelj čolna", "100 €", "75 €"), ("VHF GMDSS", "90 €", "70 €"), ("Oba tečaja", "180 €", "140 €")])
    v = (f'<p style="margin:0 0 12px 0;font-size:13px;line-height:20px;color:{SIVA};"><b style="color:{TEAL_T};">Tečaji v živo</b> &nbsp;·&nbsp; Ljubljana</p>'
         + naslov("Novi termini za januar")
         + odstavek("Pozdravljen{% if firstname != blank %} {{ firstname }}{% endif %}! Razpisali smo nove termine tečajev za "
                    "<b>voditelja čolna</b> in <b>VHF GMDSS radijsko postajo</b>. Tečaji so zvečer v Študentskem kampusu, "
                    "Pivovarniška ulica 6, zato jih lahko opraviš ob službi ali študiju.", spodaj=24)
         + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 28px 0;border-bottom:1px solid {CRTA};">{tabela}</table>'
         + gumb("Izberi termin", "https://nautium.si/#termini", spodaj=36)
         + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 28px 0;"><tr>'
           f'<td style="background:{OZADJE};border-radius:10px;padding:18px 20px;">'
           f'<p style="margin:0 0 8px 0;font-family:{FONT};font-size:13px;line-height:20px;font-weight:600;color:{SIVA};">Cene</p>'
           f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{cene}</table></td></tr></table>'
         + odstavek("<b>V ceno je vključeno:</b> pri tečaju za voditelja čolna gradivo in pripomočki, pri VHF vaje na VHF simulatorju.", velikost=15, spodaj=12)
         + odstavek(f'<b>Garancija za izpit:</b> če izpita ne opraviš, greš na tečaj še enkrat brezplačno ali ti vrnemo denar. '
                    f'<a href="https://nautium.si/pogoji/#9-garancija-za-izpit" style="color:{TEAL_T};">Pogoji</a>', velikost=15, spodaj=28)
         + crta()
         + drobno(f'Iščeš darilo? Tečaj lahko podariš z <a href="https://nautium.si/#darilni-bon" style="color:{TEAL_T};font-weight:600;">darilnim bonom</a>.', spodaj=28, velikost=14)
         + crta(20)
         + noga_novice("To sporočilo prejemaš, ker si se prijavil na novice Nautium."))
    return lupina("Novi termini Nautium", "Razpisani so januarski termini za voditelja čolna in VHF.", v,
                  desno_zgoraj="Novi termini")


# ---------------------------------------------------------------- 6. deli mesečnih e-novic (za Make)
# Gradnja strani (orodja/gradnja.py) iz teh delov zapiše nautium.si/e-novice.json.
# Make vsak mesec vzame nove članke, zlepi: zacetek + bloki člankov + termini + konec
# in v Senderju ustvari osnutek kampanje.
OZNAKA = "<!--VSEBINA-->"


def novice_ovoj():
    """Vrne (zacetek, konec): lupina e-novic, razrezana na mestu vsebine."""
    noga = crta(20) + noga_novice("To sporočilo prejemaš, ker si se prijavil na novice Nautium.")
    celota = lupina("Iz dnevnika Nautium", "Novo iz dnevnika Nautium in prihajajoči termini.",
                    OZNAKA + noga, desno_zgoraj="Iz dnevnika Nautium")
    zacetek, konec = celota.split(OZNAKA)
    uvod = (f'<p style="margin:0 0 12px 0;font-size:13px;line-height:20px;color:{SIVA};"><b style="color:{TEAL_T};">E-novice</b></p>'
            + naslov("Novo iz dnevnika Nautium")
            + odstavek("Pozdravljen{% if firstname != blank %} {{ firstname }}{% endif %}! Tukaj je pregled člankov, "
                       "ki smo jih objavili ta mesec.", spodaj=28))
    return zacetek + uvod, konec


def novice_clanek(c):
    """Blok enega članka. c: naslov, url, povzetek, kategorija, minute, slika (absolutni URL JPG ali None), avtor."""
    slika = (f'<a href="{c["url"]}"><img class="slika" src="{c["slika"]}" width="486" alt="" '
             f'style="display:block;border:0;width:486px;max-width:100%;height:auto;border-radius:10px;margin:0 0 18px 0;"></a>'
             if c.get("slika") else "")
    return (crta(28) + slika
            + f'<p style="margin:0 0 8px 0;font-size:13px;line-height:20px;color:{SIVA};"><b style="color:{TEAL_T};">{c["kategorija"]}</b> &nbsp;·&nbsp; {c["minute"]} min branja</p>'
            + f'<h2 style="margin:0 0 10px 0;font-family:{NASLOVNA};font-size:21px;line-height:27px;font-weight:700;color:{NAVY};">'
              f'<a href="{c["url"]}" style="color:{NAVY};text-decoration:none;">{c["naslov"]}</a></h2>'
            + odstavek(c["povzetek"], spodaj=18, velikost=15)
            + f'<p style="margin:0 0 32px 0;font-size:15px;line-height:22px;"><a href="{c["url"]}" style="color:{TEAL_T};font-weight:600;text-decoration:none;">Preberi članek →</a></p>')


def novice_termini(termini):
    """Blok prihajajočih terminov. termini: seznam (tečaj, datum, ura, povezava)."""
    if not termini:
        return ""
    vrstice = "".join(
        f'<tr><td style="padding:12px 0;border-top:1px solid {CRTA};font-family:{FONT};font-size:15px;line-height:22px;color:{BESEDILO};">'
        f'<b style="color:{NAVY};">{t}</b><br><span style="font-size:14px;color:{SIVA};">{d}{" · " + u if u else ""}</span></td>'
        f'<td align="right" valign="middle" style="padding:12px 0;border-top:1px solid {CRTA};">'
        f'<a href="{p}" style="font-family:{FONT};font-size:14px;font-weight:600;color:{TEAL_T};text-decoration:none;">Prijava&nbsp;→</a></td></tr>'
        for t, d, u, p in termini)
    return (crta(28)
            + f'<p style="margin:0 0 6px 0;font-family:{NASLOVNA};font-size:19px;line-height:25px;font-weight:700;color:{NAVY};">Prihajajoči termini</p>'
            + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 24px 0;border-bottom:1px solid {CRTA};">{vrstice}</table>'
            + gumb("Vsi termini in cene", "https://nautium.si/#termini", spodaj=28))


if __name__ == "__main__":
    for ime, fn in [("prijava-make.html", prijava), ("prirocnik-sender.html", prirocnik), ("clanek-sender.html", clanek),
                    ("termini-sender.html", termini)]:
        (MAPA / ime).write_text(fn(), encoding="utf-8")
        print(ime)
