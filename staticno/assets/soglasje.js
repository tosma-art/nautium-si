/* Nautium: soglasje za piškotke (Consent Mode v2, osnovna izvedba).
   Privzeto je vse zavrnjeno (nastavi <head>). Google Analytics se naloži šele po privolitvi.
   Izbira se shrani v localStorage "nautium_soglasje" za 6 mesecev. */
(function () {
  var GA = window.NAUTIUM_GA, KLJUC = "nautium_soglasje", ROK = 182 * 864e5;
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

  var naloženo = false;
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
  }

  /* Ob umiku privolitve pobriše Googlove piškotke na tej domeni. */
  function pobriši(s) {
    var dom = location.hostname.replace(/^www\./, "");
    document.cookie.split(";").forEach(function (c) {
      var ime = c.split("=")[0].trim();
      var ga = /^_ga/.test(ime), ads = /^_gcl/.test(ime);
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
    if (naloženo && !s.analitika && !s.oglasi) location.reload(); // umik privolitve: ustavi že naloženi GA
  });

  document.addEventListener("click", function (e) {
    var a = e.target.closest("[data-piskotki]");
    if (a) { e.preventDefault(); pokaži(); }
  });

  var s = beri();
  if (s) uporabi(s); else pokaži();

  /* Dogodki za merjenje (pošljejo se samo, če je GA naložen). */
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a.fienta-embed");
    if (a && naloženo) gtag("event", "begin_checkout", { link_url: a.href });
  });
  window.nautiumDogodek = function (ime, param) { if (naloženo) gtag("event", ime, param || {}); };
})();
