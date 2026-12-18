/* Nautium: soglasje za piškotke (Consent Mode v2, osnovna izvedba).
   Privzeto je vse zavrnjeno (nastavi <head>). Google Analytics in Microsoft Clarity se naložita šele po privolitvi.
   Izbira se shrani v localStorage "nautium_soglasje" za 6 mesecev. */
(function () {
  var GA = window.NAUTIUM_GA, CL = window.NAUTIUM_CLARITY, MP = window.NAUTIUM_META, AW = window.NAUTIUM_ADS, KLJUC = "nautium_soglasje", ROK = 182 * 864e5;
  var pas = document.getElementById("piskotki");
  if (!GA || !pas) return;

  function beri() {
    try {
      var s = JSON.parse(localStorage.getItem(KLJUC) || "null");
      return s && Date.now() - s.cas < ROK ? s : null;
    } catch (e) { return null; }
  }
  function shrani(s) {
    s.cas = Date.now();
    try { localStorage.setItem(KLJUC, JSON.stringify(s)); } catch (e) {}
  }

  var naloženo = false, clarityNaložen = false, metaNaložen = false, adsNaložen = false;
  function uporabi(s) {
    var da = function (v) { return v ? "granted" : "denied"; };
    gtag("consent", "update", {
      analytics_storage: da(s.analitika),
      ad_storage: da(s.oglasi), ad_user_data: da(s.oglasi), ad_personalization: da(s.oglasi)
    });
    if ((s.analitika || s.oglasi) && !naloženo) {
      naloženo = true;
      var sc = document.createElement("script");
      sc.async = true;
      sc.src = "https://www.googletagmanager.com/gtag/js?id=" + GA;
      document.head.appendChild(sc);
      gtag("js", new Date());
      gtag("config", GA);
    }
    /* Google Ads: samo s privolitvijo za oglaševanje (isti gtag.js kot GA). */
    if (AW && s.oglasi && !adsNaložen) {
      adsNaložen = true;
      gtag("config", AW, { allow_ad_personalization_signals: false }); // samo merjenje, brez ponovnega oglaševanja (politika zasebnosti)
    }
    /* Microsoft Clarity: samo s privolitvijo za analitiko. Clarity v EGP zahteva signal privolitve (consentv2). */
    if (CL && s.analitika) {
      if (!clarityNaložen) {
        clarityNaložen = true;
        (function (c, l, a, r, i, t, y) {
          c[a] = c[a] || function () { (c[a].q = c[a].q || []).push(arguments); };
          t = l.createElement(r); t.async = 1; t.src = "https://www.clarity.ms/tag/" + i;
          y = l.getElementsByTagName(r)[0]; y.parentNode.insertBefore(t, y);
        })(window, document, "clarity", "script", CL);
      }
      window.clarity("consentv2", { ad_Storage: da(s.oglasi), analytics_Storage: "granted" });
    } else if (clarityNaložen) {
      window.clarity("consent", false); // umik: Clarity pobriše svoje piškotke in neha snemati
    }
    /* Meta pixel: samo s privolitvijo za oglaševanje. Brez privolitve se koda Mete sploh ne naloži. */
    if (MP && s.oglasi && !metaNaložen) {
      metaNaložen = true;
      (function (f, b, e, v, n, t, s2) {
        if (f.fbq) return; n = f.fbq = function () { n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments); };
        if (!f._fbq) f._fbq = n; n.push = n; n.loaded = true; n.version = "2.0"; n.queue = [];
        t = b.createElement(e); t.async = true; t.src = v; s2 = b.getElementsByTagName(e)[0]; s2.parentNode.insertBefore(t, s2);
      })(window, document, "script", "https://connect.facebook.net/en_US/fbevents.js");
      window.fbq("init", MP);
      window.fbq("track", "PageView");
    }
  }

  /* Ob umiku privolitve pobriše piškotke Googla, Clarityja in Mete na tej domeni. */
  function pobriši(s) {
    var dom = location.hostname.replace(/^www\./, "");
    document.cookie.split(";").forEach(function (c) {
      var ime = c.split("=")[0].trim();
      var ga = /^_(ga|clck|clsk)/.test(ime), ads = /^_(gcl|fbp|fbc)/.test(ime);
      if ((ga && !s.analitika) || (ads && !s.oglasi)) {
        ["", "; domain=" + dom, "; domain=." + dom].forEach(function (d) {
          document.cookie = ime + "=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/" + d;
        });
      }
    });
  }

  var izbira = pas.querySelector(".piskotki-izbira");
  var bIzberi = pas.querySelector('[data-soglasje="izbira"]');
  function pokaži() {
    var s = beri() || { analitika: false, oglasi: false };
    pas.querySelector('[name="analitika"]').checked = !!s.analitika;
    pas.querySelector('[name="oglasi"]').checked = !!s.oglasi;
    pas.hidden = false;
  }
  function zapri() { pas.hidden = true; izbira.hidden = true; bIzberi.textContent = "Izberi"; }

  pas.addEventListener("click", function (e) {
    var b = e.target.closest("[data-soglasje]");
    if (!b) return;
    var s;
    if (b.dataset.soglasje === "sprejmi") s = { analitika: true, oglasi: true };
    else if (b.dataset.soglasje === "zavrni") s = { analitika: false, oglasi: false };
    else if (izbira.hidden) { izbira.hidden = false; b.textContent = "Shrani izbiro"; return; }
    else s = { analitika: pas.querySelector('[name="analitika"]').checked, oglasi: pas.querySelector('[name="oglasi"]').checked };
    shrani(s);
    uporabi(s);
    zapri();
    if (!s.analitika || !s.oglasi) pobriši(s);
    // umik privolitve: ponovno naloži stran, da se ustavita že naložena GA in Clarity
    if ((naloženo && !s.analitika && !s.oglasi) || (clarityNaložen && !s.analitika) || (metaNaložen && !s.oglasi) || (adsNaložen && !s.oglasi)) location.reload();
  });

  document.addEventListener("click", function (e) {
    var a = e.target.closest("[data-piskotki]");
    if (a) { e.preventDefault(); pokaži(); }
  });

  var s = beri();
  if (s) uporabi(s); else pokaži();

  /* Dogodki za merjenje (pošljejo se samo v orodja, ki so naložena po privolitvi).
     V Clarity gredo s slovenskimi imeni, da jih je lažje brati v filtrih in lijakih. */
  var CL_IME = { begin_checkout: "klik_prijava", generate_lead: "obrazec_oddan" };
  function dogodek(ime, param) {
    param = param || {};
    if (naloženo) gtag("event", ime, param);
    if (clarityNaložen) {
      window.clarity("event", CL_IME[ime] || ime);
      if (param.obrazec) window.clarity("set", "obrazec", String(param.obrazec));
    }
    /* Meta: naročilo bona in druge oddane obrazce kot Lead, klik na prijavo kot InitiateCheckout. */
    if (metaNaložen) {
      if (ime === "begin_checkout") window.fbq("track", "InitiateCheckout");
      else if (ime === "generate_lead") window.fbq("track", "Lead", { content_name: String(param.obrazec || "obrazec") });
    }
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a.fienta-embed");
    if (a) dogodek("begin_checkout", { link_url: a.href });
  });
  window.nautiumDogodek = dogodek;
})();
