(function () {
  "use strict";
  var OPPS = window.SH_DATA.OPPORTUNITIES, SKILLS = window.SH_DATA.SKILLS, L = window.SH_LOGIC;
  var $ = function (id) { return document.getElementById(id); };

  function load(key, fallback) { try { return JSON.parse(localStorage.getItem(key)) || fallback; } catch (e) { return fallback; } }
  function save(key, val) { try { localStorage.setItem(key, JSON.stringify(val)); } catch (e) {} }
  var favs = load("shh-favs", []);
  var savedPlan = load("shh-plan", null);

  var cats = [];
  OPPS.forEach(function (o) { if (cats.indexOf(o.category) === -1) cats.push(o.category); });
  cats.forEach(function (c) {
    var opt = document.createElement("option"); opt.value = c; opt.textContent = c;
    $("f-category").appendChild(opt);
  });

  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  function prefs() {
    return {
      minutes: Number($("f-minutes").value),
      skill: $("f-skill").value,
      maxSpeedDays: Number($("f-speed").value),
      category: $("f-category").value,
      zeroCostOnly: $("f-zero").checked,
      query: $("f-query").value
    };
  }

  function render() {
    var ranked = L.filterAndRank(OPPS, prefs());
    if ($("f-favs").checked) ranked = ranked.filter(function (r) { return favs.indexOf(r.opp.id) !== -1; });
    $("count").textContent = ranked.length + " فرصة مطابقة، مرتبة بالنقاط (الأعلى أولًا)";
    $("empty").hidden = ranked.length > 0;
    $("list").innerHTML = ranked.map(function (r) {
      var o = r.opp, fav = favs.indexOf(o.id) !== -1;
      return '<article class="card">' +
        "<h2>" + esc(o.title) + "</h2>" +
        '<p class="meta">' + esc(o.category) + " · " + esc(o.market) + " · قنوات: " + esc(o.channels) + "</p>" +
        "<p>" + esc(o.summary) + "</p>" +
        '<div class="badges">' +
          '<span class="badge">⏱ ' + o.minutesPerDay + " دقيقة/يوم</span>" +
          '<span class="badge">' + esc(SKILLS[o.skill]) + "</span>" +
          '<span class="badge' + (o.costEGP ? " cost" : "") + '">' + (o.costEGP === 0 ? "تكلفة صفر" : "~" + o.costEGP + " جنيه بداية") + "</span>" +
          '<span class="badge">أول دخل: ' + o.speedDays[0] + "–" + o.speedDays[1] + " يوم تقديريًا</span>" +
        "</div>" +
        '<p class="score">النقاط: ' + r.score + "/100</p>" +
        "<details><summary>ليه النقاط دي؟ وخطوات أول 3 أيام</summary><ul>" +
          r.reasons.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul><ol>" +
          o.steps3.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ol>" +
          '<p class="warn">⚠️ ' + esc(o.risk) + "</p></details>" +
        '<div class="row">' +
          '<button type="button" data-plan="' + o.id + '">خطة 7 أيام</button>' +
          '<button type="button" class="fav' + (fav ? " on" : "") + '" data-fav="' + o.id + '">' + (fav ? "★ في المفضلة" : "☆ مفضلة") + "</button>" +
        "</div></article>";
    }).join("");
  }

  function showPlan(opp) {
    var plan = L.plan7(opp);
    save("shh-plan", { id: opp.id, text: plan.text });
    $("plan-title").textContent = "خطة 7 أيام — " + plan.title;
    $("plan-text").textContent = plan.text;
    $("plan-box").hidden = false;
    $("copy-msg").textContent = "";
    $("plan-box").scrollIntoView({ behavior: "smooth" });
  }

  document.addEventListener("click", function (e) {
    var planId = e.target.getAttribute && e.target.getAttribute("data-plan");
    var favId = e.target.getAttribute && e.target.getAttribute("data-fav");
    if (planId) showPlan(OPPS.filter(function (o) { return o.id === planId; })[0]);
    if (favId) {
      var i = favs.indexOf(favId);
      if (i === -1) favs.push(favId); else favs.splice(i, 1);
      save("shh-favs", favs); render();
    }
  });

  $("copy-plan").addEventListener("click", function () {
    var text = $("plan-text").textContent;
    function done() { $("copy-msg").textContent = "اتنسخت ✓ الصقها في ملاحظاتك أو واتساب."; }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    } else fallback();
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text; document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); done(); }
      catch (err) { $("copy-msg").textContent = "انسخ يدويًا: اضغط مطولًا على نص الخطة واختر نسخ."; }
      document.body.removeChild(ta);
    }
  });
  $("close-plan").addEventListener("click", function () { $("plan-box").hidden = true; });

  ["f-minutes", "f-skill", "f-speed", "f-category", "f-zero", "f-favs", "f-query"].forEach(function (id) {
    $(id).addEventListener("input", render);
    $(id).addEventListener("change", render);
  });

  render();
  if (savedPlan && savedPlan.id) {
    var opp = OPPS.filter(function (o) { return o.id === savedPlan.id; })[0];
    if (opp) { $("plan-title").textContent = "خطتك المحفوظة — " + opp.title;
      $("plan-text").textContent = savedPlan.text; $("plan-box").hidden = false; }
  }

  function copyText(text, msg) {
    function done() { $("cta-msg").textContent = msg; }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    } else fallback();
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text; document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); done(); }
      catch (err) { $("cta-msg").textContent = text; }
      document.body.removeChild(ta);
    }
  }
  $("share-btn").addEventListener("click", function () {
    var url = "https://side-hustle-hub-six.vercel.app/";
    var text = "فلتر الفرص: 30 فرصة دخل جانبي واقعية لمصر والخليج، بتتفلتر على وقتك ومهارتك وبصفر ميزانية، مع خطة 7 أيام جاهزة للنسخ.";
    if (navigator.share) {
      navigator.share({ title: "فلتر الفرص — Side Hustle Hub", text: text, url: url }).catch(function () {});
    } else copyText(text + "\n" + url, "اتنسخ نص المشاركة والرابط ✓ الصقه في أي مكان.");
  });
  $("order-btn").addEventListener("click", function () {
    var p = prefs();
    var skillLabel = p.skill === "any" ? "أي مهارة" : SKILLS[p.skill];
    var msg = "أهلًا، عايز خطة بداية مخصصة من فلتر الفرص (149 جنيه).\n" +
      "وقتي يوميًا: " + (p.minutes >= 999 ? "أكثر من ساعتين" : p.minutes + " دقيقة") + "\n" +
      "مهارتي الأقرب: " + skillLabel + "\n" +
      "أول دخل مستهدف خلال: " + (p.maxSpeedDays >= 999 ? "أي مدة" : p.maxSpeedDays + " يوم") + "\n" +
      "رأس المال: صفر";
    copyText(msg, "اتنسخت رسالة الطلب ✓ ابعتها لصاحبة الأداة في الخاص.");
  });

  if ("serviceWorker" in navigator && location.protocol.indexOf("http") === 0) {
    navigator.serviceWorker.register("sw.js").catch(function () {});
  }
})();
