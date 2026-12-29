/* 딱말해 — 화면 조립·복사·검색 (builder / home 공용) */
(function () {
  "use strict";

  var toastTimer = null;

  function $(sel, el) { return (el || document).querySelector(sel); }
  function $all(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }

  function showToast(msg) {
    var t = document.getElementById("toast");
    if (!t) return;
    t.textContent = msg || "복사됨!";
    t.hidden = false;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      t.classList.remove("show");
      t.hidden = true;
    }, 1600);
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () {
        return fallbackCopy(text);
      });
    }
    return Promise.resolve(fallbackCopy(text));
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-1000px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }

  function flashButton(btn, label) {
    var old = btn.getAttribute("data-old-label") || btn.textContent;
    btn.setAttribute("data-old-label", old);
    btn.textContent = label || "복사됨!";
    btn.classList.add("copied");
    clearTimeout(btn._t);
    btn._t = setTimeout(function () {
      btn.textContent = old;
      btn.classList.remove("copied");
    }, 1500);
  }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function readData() {
    var node = document.getElementById("say-data");
    if (!node) return null;
    try { return JSON.parse(node.textContent); } catch (e) { return null; }
  }

  // -------------------------------------------------------------------------
  // 빌더 페이지
  // -------------------------------------------------------------------------
  function initBuilder(data) {
    var page = data.page;
    var state = {
      situation: page.situations[0].id,
      tone: data.tones[0].id,
      channel: data.channelOrder[0],
      svc: "",
      detail: "",
      me: ""
    };

    // URL ?s= 값이 유효하면 그 상황으로 시작
    try {
      var qs = new URLSearchParams(window.location.search);
      var want = qs.get("s");
      if (want && page.situations.some(function (s) { return s.id === want; })) state.situation = want;
      var wantTone = qs.get("t");
      if (wantTone && data.tones.some(function (t) { return t.id === wantTone; })) state.tone = wantTone;
      var wantCh = qs.get("c");
      if (wantCh && data.channelOrder.indexOf(wantCh) >= 0) state.channel = wantCh;
    } catch (e) { /* ignore */ }

    var sitWrap = document.getElementById("situationChips");
    var toneWrap = document.getElementById("toneChips");
    var chWrap = document.getElementById("channelChips");
    var sitDesc = document.getElementById("sitDesc");
    var toneDesc = document.getElementById("toneDesc");
    var chHint = document.getElementById("channelHint");
    var variantsWrap = document.getElementById("variants");
    var checklistWrap = document.getElementById("checklist");
    var countEl = document.getElementById("resultCount");
    var inSvc = document.getElementById("inSvc");
    var inDetail = document.getElementById("inDetail");
    var inMe = document.getElementById("inMe");

    function makeChip(id, label, group, current, onPick) {
      var b = el("button", "chip" + (id === current ? " is-on" : ""));
      b.type = "button";
      b.setAttribute("role", "radio");
      b.setAttribute("aria-checked", id === current ? "true" : "false");
      b.setAttribute("data-id", id);
      b.textContent = label;
      b.addEventListener("click", function () { onPick(id); });
      return b;
    }

    function renderChips() {
      sitWrap.innerHTML = "";
      page.situations.forEach(function (s) {
        sitWrap.appendChild(makeChip(s.id, s.chip, "situation", state.situation, function (id) {
          state.situation = id; renderChips(); render();
        }));
      });
      toneWrap.innerHTML = "";
      data.tones.forEach(function (t) {
        toneWrap.appendChild(makeChip(t.id, t.label, "tone", state.tone, function (id) {
          state.tone = id; renderChips(); render();
        }));
      });
      chWrap.innerHTML = "";
      data.channelOrder.forEach(function (c) {
        chWrap.appendChild(makeChip(c, page.channels[c].label, "channel", state.channel, function (id) {
          state.channel = id; renderChips(); render();
        }));
      });
    }

    function renderResults(res) {
      sitDesc.textContent = res.situationDesc;
      var toneObj = data.tones.filter(function (t) { return t.id === res.tone; })[0];
      toneDesc.textContent = toneObj ? toneObj.desc : "";
      chHint.textContent = res.hint;
      countEl.textContent = res.variants.length + "안";

      variantsWrap.innerHTML = "";
      res.variants.forEach(function (v, idx) {
        var card = el("article", "variant");
        card.setAttribute("data-key", v.key);

        var head = el("div", "variant-head");
        head.appendChild(el("span", "v-name", v.name));
        var meta = el("span", "v-chars", v.chars + "자");
        if (v.subject) meta.textContent = "제목 " + v.subjectChars + "자 · 본문 " + v.chars + "자";
        head.appendChild(meta);
        card.appendChild(head);

        if (v.subject) {
          var sub = el("div", "v-subject");
          sub.appendChild(el("span", "subj-label", "제목"));
          sub.appendChild(el("span", "subj-text", v.subject));
          var sbtn = el("button", "btn small", "제목 복사");
          sbtn.type = "button";
          sbtn.setAttribute("data-copy-subject", String(idx));
          sub.appendChild(sbtn);
          card.appendChild(sub);
        }

        var pre = el("pre", "v-body", v.body);
        card.appendChild(pre);

        var actions = el("div", "v-actions");
        var btn = el("button", "btn primary", "복사");
        btn.type = "button";
        btn.setAttribute("data-copy-body", String(idx));
        actions.appendChild(btn);
        card.appendChild(actions);

        variantsWrap.appendChild(card);
      });

      // 체크리스트
      checklistWrap.innerHTML = "";
      res.checklist.forEach(function (text, i) {
        var li = el("li", "check-item");
        var label = el("label");
        var cb = document.createElement("input");
        cb.type = "checkbox";
        cb.id = "chk-" + i;
        var span = el("span", null, text);
        label.appendChild(cb);
        label.appendChild(span);
        li.appendChild(label);
        cb.addEventListener("change", function () {
          li.classList.toggle("is-done", cb.checked);
        });
        checklistWrap.appendChild(li);
      });

      variantsWrap._variants = res.variants;
    }

    var currentResult = null;
    function render() {
      var res = window.SayBuilder.build(data, state);
      currentResult = res;
      renderResults(res);
    }

    // 복사 위임
    variantsWrap.addEventListener("click", function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      var bodyBtn = t.closest("[data-copy-body]");
      if (bodyBtn && currentResult) {
        var v = currentResult.variants[Number(bodyBtn.getAttribute("data-copy-body"))];
        if (v) copyText(v.body).then(function (ok) {
          if (ok) { showToast("복사됨!"); flashButton(bodyBtn); }
          else showToast("복사에 실패했어요. 길게 눌러 직접 복사해 주세요.");
        });
        return;
      }
      var subBtn = t.closest("[data-copy-subject]");
      if (subBtn && currentResult) {
        var v2 = currentResult.variants[Number(subBtn.getAttribute("data-copy-subject"))];
        if (v2 && v2.subject) copyText(v2.subject).then(function (ok) {
          if (ok) { showToast("제목 복사됨!"); flashButton(subBtn); }
        });
      }
    });

    function bindInput(inp, key) {
      if (!inp) return;
      inp.addEventListener("input", function () {
        state[key] = inp.value;
        render();
      });
    }
    bindInput(inSvc, "svc");
    bindInput(inDetail, "detail");
    bindInput(inMe, "me");

    var resetBtn = document.getElementById("resetBtn");
    if (resetBtn) resetBtn.addEventListener("click", function () {
      state.situation = page.situations[0].id;
      state.tone = data.tones[0].id;
      state.channel = data.channelOrder[0];
      state.svc = state.detail = state.me = "";
      if (inSvc) inSvc.value = "";
      if (inDetail) inDetail.value = "";
      if (inMe) inMe.value = "";
      renderChips();
      render();
      showToast("처음 상태로 돌아왔어요");
    });

    renderChips();
    render();
  }

  // -------------------------------------------------------------------------
  // 홈 페이지
  // -------------------------------------------------------------------------
  function initHome(data) {
    var search = document.getElementById("homeSearch");
    var results = document.getElementById("searchResults");
    var empty = document.getElementById("searchEmpty");
    var quickList = document.getElementById("quickList");
    var quickSection = document.getElementById("quick");
    var quickItems = $all(".quick-item", quickList);

    function norm(s) { return String(s || "").toLowerCase().replace(/\s+/g, " ").trim(); }

    function runSearch() {
      var q = norm(search.value);
      if (!q) {
        results.hidden = true;
        results.innerHTML = "";
        empty.hidden = true;
        quickItems.forEach(function (li) { li.hidden = false; });
        if (quickSection) quickSection.hidden = false;
        return;
      }
      var hits = data.index.filter(function (it) {
        return norm(it.label + " " + it.chip + " " + it.keywords + " " + it.desc + " " + it.nav).indexOf(q) >= 0;
      });
      results.innerHTML = "";
      hits.slice(0, 12).forEach(function (it) {
        var li = el("li", "search-hit");
        var a = el("a");
        a.href = it.path + "?s=" + encodeURIComponent(it.s);
        a.appendChild(el("span", "hit-icon", it.icon));
        var txt = el("span", "hit-text");
        txt.appendChild(el("strong", null, it.label));
        txt.appendChild(el("small", null, it.nav + " · " + it.chip));
        a.appendChild(txt);
        a.appendChild(el("span", "hit-go", "→"));
        li.appendChild(a);
        results.appendChild(li);
      });
      results.hidden = hits.length === 0;
      empty.hidden = hits.length !== 0;

      var shownQuick = 0;
      quickItems.forEach(function (li) {
        var hay = norm(li.getAttribute("data-text") + " " + (li.querySelector(".quick-tag") || {}).textContent);
        var ok = hay.indexOf(q) >= 0;
        li.hidden = !ok;
        if (ok) shownQuick++;
      });
      if (quickSection) quickSection.hidden = shownQuick === 0;
    }

    if (search) {
      search.addEventListener("input", runSearch);
      search.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          var first = results && !results.hidden ? results.querySelector("a") : null;
          if (first) { window.location.href = first.href; }
        }
      });
    }

    // 홈 빠른 문장 복사
    document.addEventListener("click", function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      var btn = t.closest("[data-copy-text]");
      if (btn) {
        copyText(btn.getAttribute("data-copy-text")).then(function (ok) {
          if (ok) { showToast("복사됨!"); flashButton(btn); }
          else showToast("복사에 실패했어요.");
        });
      }
    });
  }

  // 광고가 채워지지 않았을 때 빈 공간이 남지 않게 정리 (멀티플렉스 포함)
  function collapseEmptyAds() {
    var wraps = document.querySelectorAll(".ad-wrap");
    Array.prototype.forEach.call(wraps, function (w) {
      var ins = w.querySelector("ins.adsbygoogle");
      if (!ins) return;
      if (ins.getAttribute("data-ad-status") === "filled") return;
      if (ins.getAttribute("data-ad-status") === "unfilled" ||
          (ins.getAttribute("data-adsbygoogle-status") === "done" && !ins.querySelector("iframe"))) {
        w.style.display = "none";
      }
    });
  }

  // -------------------------------------------------------------------------
  document.addEventListener("DOMContentLoaded", function () {
    var data = readData();
    if (data) {
      if (data.kind === "builder") initBuilder(data);
      else if (data.kind === "home") initHome(data);
    }
    window.addEventListener("load", function () { setTimeout(collapseEmptyAds, 3500); });
  });
})();
