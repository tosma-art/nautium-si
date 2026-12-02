# nautium.si

Začasna spletna stran Nautium. Vsebina je v mapi `vsebina/`, stran se zgradi samodejno.

## Kako urejaš vsebino

**Najlažje:** prijavi se na [app.pagescms.org](https://app.pagescms.org) z GitHub računom in izberi ta repozitorij. Tam urejaš:

- **Članki:** nov članek, besedilo, slike, kategorija. Dokler je vklopljen *Osnutek*, članek ni objavljen.
- **Termini:** datum, ura, lokacija in povezava na Fiento za vsak termin.
- **Pogosta vprašanja:** vprašanje, odgovor in na katerih straneh se izpiše.
- **Podstrani:** tečaja, vodnik po izpitu, o nas.
- **Domača stran:** vsa besedila in fotografije.
- **Nastavitve:** cene, izpitnine, številke v naslovnem delu, e-pošta.

Ko shraniš, se stran v 1 do 2 minutah posodobi na nautium.si.

**Brez urejevalnika:** datoteko odpreš na github.com, klikneš svinčnik, urediš in shraniš.

## Posebnosti

- V besedilih lahko uporabiš `{{izpitnina_voditelj_colna}}`, `{{izpitnina_vhf}}` in `{{email}}`. Vrednost se vzame iz nastavitev, zato znesek spremeniš na enem mestu.
- Slike nalagaj v velikosti vsaj 1600 px po širini. Stran jih sama pomanjša in pretvori v WebP.
- Ime datoteke slike naj bo opisno, brez presledkov, na primer `pasnjak-na-palubi.jpg`.

## Za razvijalce

```
pip install -r requirements.txt
python orodja/gradnja.py            # gradnja v _site/
python orodja/gradnja.py --osnutki  # z osnutki člankov
```

Struktura:

| Mapa | Vsebina |
|---|---|
| `vsebina/` | Besedila, termini, članki, slike |
| `staticno/` | CSS, pisave, logotip, favicon, OG slika |
| `orodja/gradnja.py` | Skripta, ki iz vsebine zgradi stran |
| `.github/workflows/objava.yml` | Samodejna gradnja in objava na GitHub Pages |
| `.pages.yml` | Nastavitve urejevalnika Pages CMS |

Pravila za prenovo: URL-ji obstoječih strani in člankov se ne spreminjajo. Če se morajo, je obvezna preusmeritev 301.
