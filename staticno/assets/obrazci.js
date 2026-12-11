/* Nautium: kontaktni obrazec in okno za prijavo na e-novice.
   Nastavitve pridejo iz <body data-*>, ki jih zapiše gradnja iz vsebina/nastavitve.yaml. */
(function () {
  var B = document.body.dataset;
  var demo = B.demo === "1";

  /* 1. Pošiljanje: obrazec gre na webhook kot navaden obrazec (brez CORS predpriprave). */
  function poslji(url, data) {
    if (demo) return new Promise(function (r) { setTimeout(r, 700); });
    if (!url) return Promise.reject(new Error("ni-povezave"));
    return fetch(url, { method: "POST", mode: "no-cors", body: new URLSearchParams(data) });
  }

  function podatki(form) {
    var d = {};
    new FormData(form).forEach(function (v, k) { d[k] = v; });
    d.stran = location.pathname;
    d.cas = new Date().toISOString();
    return d;
  }

  function stanje(form, cls, msg) {
    var box = form.querySelector(".form-msg");
    box.className = "form-msg " + cls;
    box.textContent = msg;
  }

  function obdelaj(form, url, uspeh) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (form.querySelector('[name="spletna_stran"]').value) return; // past za robote
      if (!form.reportValidity()) return;
      var btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      stanje(form, "", "Pošiljam ...");
      poslji(url, podatki(form)).then(function () {
        if (window.nautiumDogodek) window.nautiumDogodek("generate_lead", { obrazec: form.dataset.obrazec || form.id || "obrazec" });
        uspeh(form);
      }).catch(function () {
        btn.disabled = false;
        stanje(form, "err", "Pošiljanje ni uspelo. Piši nam neposredno na " + B.email + ".");
      });
    });
  }

  /* 2. Kontaktni obrazec */
  var kf = document.getElementById("kontakt-obrazec");
  if (kf) obdelaj(kf, B.kontakt, function (f) {
    f.reset();
    f.querySelector("button[type=submit]").disabled = false;
    stanje(f, "ok", "Hvala, sporočilo je oddano. Odgovorimo ti na e-pošto." + (demo ? " (predogled, nič ni poslano)" : ""));
  });

  /* 2b. Ostali obrazci (darilni bon, prijava z bonom): <form data-obrazec="kljuc" data-hvala="...">.
     Webhook pride iz <body data-kljuc>. Po uspehu se obrazec zamenja z zahvalo. */
  document.querySelectorAll("form[data-obrazec]").forEach(function (f) {
    obdelaj(f, B[f.dataset.obrazec], function (form) {
      var ok = document.createElement("div");
      ok.className = "card form-ok";
      ok.setAttribute("role", "status");
      ok.innerHTML = "<h3>Hvala!</h3><p></p>";
      ok.querySelector("p").textContent = (form.dataset.hvala || "Oddano.") + (demo ? " (predogled, nič ni poslano)" : "");
      form.replaceWith(ok);
      ok.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });

  /* 2c. Pojavni okni za darilni bon (#darilni-bon) in prijavo z bonom (#prijava-z-bonom).
     Odpreta se ob kliku na povezavo s tem delom naslova ali ob nalaganju strani z njim
     (npr. nautium.si/#darilni-bon v oglasu). */
  var modalZadnji = null;
  function modalOdpri(id, tecaj) {
    var m = document.getElementById(id);
    if (!m || !m.classList.contains("modal")) return false;
    document.querySelectorAll(".modal.open").forEach(function (o) { if (o !== m) modalZapri(o, true); });
    if (tecaj) {
      var sel = m.querySelector("select[name=tecaj]");
      if (sel) { sel.value = tecaj; sel.dispatchEvent(new Event("change")); }
    }
    if (!m.classList.contains("open")) modalZadnji = document.activeElement;
    m.classList.add("open");
    m.setAttribute("aria-hidden", "false");
    document.documentElement.classList.add("no-scroll");
    if (location.hash !== "#" + id) history.replaceState(null, "", "#" + id);
    setTimeout(function () { var i = m.querySelector("input:not([type=hidden]):not([type=radio]),select,textarea"); if (i) i.focus({ preventScroll: true }); }, 60);
    return true;
  }
  function modalZapri(m, tiho) {
    m.classList.remove("open");
    m.setAttribute("aria-hidden", "true");
    if (tiho) return;
    document.documentElement.classList.remove("no-scroll");
    history.replaceState(null, "", location.pathname + location.search);
    if (modalZadnji) modalZadnji.focus();
  }
  document.querySelectorAll(".modal").forEach(function (m) {
    m.querySelectorAll("[data-zapri]").forEach(function (b) { b.addEventListener("click", function () { modalZapri(m); }); });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    document.querySelectorAll(".modal.open").forEach(function (m) { modalZapri(m); });
  });
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a) return;
    if (modalOdpri(a.getAttribute("href").slice(1), a.dataset.tecaj)) e.preventDefault();
  });
  if (location.hash.length > 1) modalOdpri(location.hash.slice(1));

  /* 3. Okno z brezplačnim priročnikom */
  var dlg = document.getElementById("vabnik");
  if (!dlg) return;
  var shrani = {
    get: function (s, k) { try { return window[s].getItem(k); } catch (e) { return null; } },
    set: function (s, k, v) { try { window[s].setItem(k, v); } catch (e) {} }
  };
  var zadnji = null;

  function tipka() {
    var a = document.activeElement;
    return a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && !dlg.contains(a);
  }
  function samodejno() {
    // ne prekinjaj nekoga, ki ravno izpolnjuje obrazec
    if (tipka() || document.querySelector(".modal.open")) { setTimeout(samodejno, 5000); return; }
    odpri();
  }
  function odpri() {
    if (dlg.classList.contains("open")) return;
    zadnji = document.activeElement;
    dlg.classList.add("open");
    dlg.setAttribute("aria-hidden", "false");
    document.documentElement.classList.add("no-scroll");
    shrani.set("sessionStorage", "nautium_vabnik", "1");
    setTimeout(function () { var i = dlg.querySelector("input[type=email]"); if (i) i.focus(); }, 50);
  }
  function zapri() {
    dlg.classList.remove("open");
    dlg.setAttribute("aria-hidden", "true");
    document.documentElement.classList.remove("no-scroll");
    if (zadnji) zadnji.focus();
  }

  dlg.querySelectorAll("[data-zapri]").forEach(function (b) { b.addEventListener("click", zapri); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && dlg.classList.contains("open")) zapri(); });
  document.querySelectorAll("a[data-vabnik]").forEach(function (a) {
    a.addEventListener("click", function (e) { e.preventDefault(); odpri(); });
  });

  // Samodejno: enkrat na obisk, po zamiku ali ko obiskovalec prebere polovico strani; nikoli po prijavi.
  var ze = shrani.get("sessionStorage", "nautium_vabnik") || shrani.get("localStorage", "nautium_prijavljen");
  // na strani s kontaktnim obrazcem se okno samo ne odpre
  if (!ze && B.samodejno === "1" && !kf) {
    var t = setTimeout(samodejno, (parseInt(B.zamik, 10) || 12) * 1000);
    var onScroll = function () {
      var h = document.documentElement;
      if ((h.scrollTop + innerHeight) / h.scrollHeight > 0.5) {
        clearTimeout(t); window.removeEventListener("scroll", onScroll); samodejno();
      }
    };
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  obdelaj(dlg.querySelector("form"), B.novice, function (f) {
    shrani.set("localStorage", "nautium_prijavljen", "1");
    f.hidden = true;
    dlg.querySelector(".vabnik-hvala").hidden = false;
  });
})();

/* Kazalo članka: označi razdelek, ki ga bralec trenutno bere. */
(function () {
  var toc = document.querySelector(".toc");
  if (!toc) return;
  var links = Array.prototype.slice.call(toc.querySelectorAll("a[href^='#']"));
  var heads = links.map(function (a) { return document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1))); });
  function oznaci() {
    var meja = window.innerHeight * 0.3, i, idx = -1;
    for (i = 0; i < heads.length; i++) {
      if (heads[i] && heads[i].getBoundingClientRect().top <= meja) idx = i;
    }
    if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4) idx = heads.length - 1;
    links.forEach(function (a, k) {
      a.classList.toggle("aktiven", k === idx);
      if (k === idx) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
    });
  }
  var cakam = false;
  window.addEventListener("scroll", function () {
    if (cakam) return; cakam = true;
    requestAnimationFrame(function () { cakam = false; oznaci(); });
  }, { passive: true });
  oznaci();
})();
