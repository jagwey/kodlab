/* Lunax Note Mobile · Red Moon — çevrimdışı quiz/flashcard + AI üretim + PC bağlantısı.
 * Harici bağımlılık yok. Tüm kullanıcı/AI metni textContent ile basılır (HTML enjeksiyonu yok). */
"use strict";

(function () {
  // ---------------------------------------------------------------- sabitler
  var VERSION = "3.4.0";
  var GEMINI_MODEL = "gemini-2.5-flash";
  var CLAUDE_MODEL = "claude-sonnet-4-6";
  var MAX_NOTES = 30000;
  var LETTERS = ["A", "B", "C", "D", "E", "F"];
  var LS = {
    keys: "kodlab.keys",
    pcUrl: "kodlab.pcUrl",
    pcToken: "kodlab.pcToken",
    quizzes: "kodlab.quizzes",
    decks: "kodlab.decks",
    mastered: "kodlab.mastered",
    best: "kodlab.bestScores"
  };
  var BUILTIN_QUIZ_ID = "builtin_quiz";
  var BUILTIN_DECK_ID = "builtin_deck";

  // ---------------------------------------------------------------- durum
  var builtinQuiz = null; // normalize edilmiş {id,title,description,source,questions}
  var builtinError = "";
  var play = null; // aktif quiz oturumu
  var deck = null; // aktif flashcard oturumu

  // ---------------------------------------------------------------- yardımcılar
  function $(id) { return document.getElementById(id); }

  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === "class") el.className = v;
        else if (k === "text") el.textContent = v;
        else if (k.slice(0, 2) === "on" && typeof v === "function") el.addEventListener(k.slice(2), v);
        else el.setAttribute(k, v === true ? "" : String(v));
      });
    }
    for (var i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c === null || c === undefined || c === false) continue;
      if (Array.isArray(c)) c.forEach(function (x) { if (x) el.appendChild(typeof x === "string" ? document.createTextNode(x) : x); });
      else el.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return el;
  }

  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }

  function load(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      if (raw === null) return fallback;
      var v = JSON.parse(raw);
      return v === null || v === undefined ? fallback : v;
    } catch (e) { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; }
    catch (e) { toast("Kaydedilemedi: depolama dolu olabilir."); return false; }
  }

  function uid(prefix) { return prefix + "_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7); }

  var toastTimer = 0;
  function toast(msg) {
    var t = $("toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("show"); }, 2600);
  }

  function setStatus(el, msg, kind) {
    el.textContent = msg || "";
    el.className = "status" + (kind ? " " + kind : "");
  }

  function str(v) { return typeof v === "string" ? v.trim() : (v === null || v === undefined ? "" : String(v).trim()); }

  // ---------------------------------------------------------------- not hesabı
  function gradeFor(pct) {
    if (pct >= 90) return "AA";
    if (pct >= 85) return "BA";
    if (pct >= 80) return "BB";
    if (pct >= 75) return "CB";
    if (pct >= 70) return "CC";
    if (pct >= 65) return "DC";
    if (pct >= 60) return "DD";
    if (pct >= 50) return "FD";
    return "FF";
  }

  // ---------------------------------------------------------------- normalizasyon
  function normQuestion(q) {
    if (!q || typeof q !== "object") return null;
    var options = Array.isArray(q.options) ? q.options.map(str).filter(function (o) { return o !== ""; }) : [];
    if (options.length < 2 || options.length > LETTERS.length) return null;
    var ci = Number(q.correct_index);
    if (!Number.isInteger(ci) || ci < 0 || ci >= options.length) return null;
    var prompt = str(q.prompt || q.question);
    if (!prompt) return null;
    return {
      title: str(q.title),
      prompt: prompt,
      code: str(q.code_snippet || q.code),
      options: options,
      correct: ci,
      explanation: str(q.explanation)
    };
  }

  function normCard(c) {
    if (!c || typeof c !== "object") return null;
    var front = str(c.front || c.question || c.term);
    var back = str(c.back || c.answer || c.definition);
    if (!front || !back) return null;
    return { front: front, back: back, code: str(c.code) };
  }

  function builtinCards() {
    if (!builtinQuiz) return [];
    return builtinQuiz.questions.map(function (q) {
      return {
        front: (q.title ? q.title + "\n\n" : "") + q.prompt,
        code: q.code,
        back: "Doğru cevap: " + q.options[q.correct] + (q.explanation ? "\n\n" + q.explanation : "")
      };
    });
  }

  // ---------------------------------------------------------------- veri erişimi
  function userQuizzes() { var v = load(LS.quizzes, []); return Array.isArray(v) ? v : []; }
  function userDecks() { var v = load(LS.decks, []); return Array.isArray(v) ? v : []; }

  function allQuizzes() {
    var list = [];
    if (builtinQuiz) list.push(builtinQuiz);
    return list.concat(userQuizzes());
  }
  function allDecks() {
    var list = [];
    if (builtinQuiz) {
      list.push({ id: BUILTIN_DECK_ID, title: "Python Sınav Tuzakları", source: "builtin", cards: builtinCards() });
    }
    return list.concat(userDecks());
  }

  function addQuiz(q) { var l = userQuizzes(); l.unshift(q); return save(LS.quizzes, l); }
  function addDeck(d) { var l = userDecks(); l.unshift(d); return save(LS.decks, l); }

  function removeQuiz(id) { save(LS.quizzes, userQuizzes().filter(function (q) { return q.id !== id; })); }
  function removeDeck(id) {
    save(LS.decks, userDecks().filter(function (d) { return d.id !== id; }));
    var m = load(LS.mastered, {});
    delete m[id];
    save(LS.mastered, m);
  }

  function sourceBadge(src) {
    if (src === "ai") return h("span", { class: "badge ai", text: "AI" });
    if (src === "pc") return h("span", { class: "badge pc", text: "PC" });
    return h("span", { class: "badge", text: "Yerleşik" });
  }

  // ================================================================ QUIZ
  function renderQuizList() {
    play = null;
    $("quizPlay").classList.add("hidden");
    var root = clear($("quizList"));
    root.classList.remove("hidden");
    root.appendChild(h("div", { class: "section-title" }, h("h2", { text: "Quizler" })));
    if (builtinError) root.appendChild(h("p", { class: "status err", text: builtinError }));
    var best = load(LS.best, {});
    var list = allQuizzes();
    if (!list.length) {
      root.appendChild(h("div", { class: "card empty", text: "Henüz quiz yok. AI Üret sekmesinden oluşturabilirsin." }));
      return;
    }
    list.forEach(function (qz) {
      var meta = qz.questions.length + " soru" + (best[qz.id] !== undefined ? " · En iyi: %" + best[qz.id] : "");
      var row = h("div", { class: "row" },
        h("button", { class: "item", type: "button", onclick: function () { startQuiz(qz, null); } },
          h("div", { class: "body" },
            h("div", { class: "title" }, sourceBadge(qz.source), qz.title),
            h("div", { class: "meta", text: meta })),
          h("span", { class: "chev", "aria-hidden": "true", text: "›" })),
        qz.source !== "builtin" ? h("button", {
          class: "btn ghost icon", type: "button", "aria-label": "Sil",
          onclick: function () {
            if (confirm("\"" + qz.title + "\" silinsin mi?")) { removeQuiz(qz.id); renderQuizList(); refreshDataSummary(); }
          }
        }, "🗑") : null);
      row.style.marginTop = "0";
      root.appendChild(row);
    });
  }

  function startQuiz(qz, onlyIdx) {
    var idx = onlyIdx || qz.questions.map(function (_, i) { return i; });
    play = { quiz: qz, order: idx, pos: 0, answers: {}, retry: !!onlyIdx };
    $("quizList").classList.add("hidden");
    $("quizPlay").classList.remove("hidden");
    renderQuestion();
    window.scrollTo(0, 0);
  }

  function renderQuestion() {
    var root = clear($("quizPlay"));
    var qi = play.order[play.pos];
    var q = play.quiz.questions[qi];
    var answered = play.answers.hasOwnProperty(qi);
    var total = play.order.length;

    root.appendChild(h("div", { class: "row", style: "margin-top:0" },
      h("button", { class: "btn ghost small", type: "button", onclick: function () {
        if (Object.keys(play.answers).length === 0 || confirm("Quizden çıkılsın mı? İlerleme kaydedilmez.")) renderQuizList();
      } }, "‹ Liste"),
      h("div", { class: "grow muted", style: "text-align:right", text: play.quiz.title + (play.retry ? " · Yanlışlar" : "") })));

    var bar = h("div", { class: "progress" }, h("i", { style: "width:" + Math.round((play.pos + (answered ? 1 : 0)) / total * 100) + "%" }));
    root.appendChild(bar);

    var card = h("div", { class: "card" },
      h("div", { class: "qhead" }, h("span", { text: "Soru " + (play.pos + 1) + " / " + total }),
        h("span", { text: Object.keys(play.answers).filter(function (k) { return play.answers[k].ok; }).length + " doğru" })),
      q.title ? h("div", { class: "qtitle", text: q.title }) : null,
      q.code ? h("pre", { class: "code", text: q.code }) : null,
      h("p", { text: q.prompt }));
    root.appendChild(card);

    var opts = h("div", { class: "opts", role: "list" });
    q.options.forEach(function (o, i) {
      var cls = "opt";
      if (answered) {
        cls += " locked";
        if (i === q.correct) cls += " correct";
        else if (i === play.answers[qi].sel) cls += " wrong";
      }
      opts.appendChild(h("button", {
        class: cls, type: "button", role: "listitem",
        "aria-label": LETTERS[i] + " şıkkı: " + o,
        onclick: function () { if (!play.answers.hasOwnProperty(qi)) answer(qi, i); }
      }, h("span", { class: "letter", text: LETTERS[i] }), h("span", { class: "txt", text: o })));
    });
    root.appendChild(opts);

    if (answered) {
      var ok = play.answers[qi].ok;
      root.appendChild(h("div", { class: "explain" + (ok ? " good" : "") },
        h("strong", { text: ok ? "Doğru. " : "Yanlış. Doğru cevap " + LETTERS[q.correct] + ". " }),
        q.explanation || ""));
      var last = play.pos >= total - 1;
      root.appendChild(h("button", { class: "btn primary block", type: "button", onclick: function () {
        if (last) renderSummary(); else { play.pos += 1; renderQuestion(); window.scrollTo(0, 0); }
      } }, last ? "Sonucu Gör" : "Sonraki Soru ›"));
    }
  }

  function answer(qi, sel) {
    var q = play.quiz.questions[qi];
    play.answers[qi] = { sel: sel, ok: sel === q.correct };
    if (navigator.vibrate) { try { navigator.vibrate(sel === q.correct ? 15 : [30, 40, 30]); } catch (e) { /* yok say */ } }
    renderQuestion();
  }

  function renderSummary() {
    var root = clear($("quizPlay"));
    var total = play.order.length;
    var correct = 0;
    var wrongIdx = [];
    play.order.forEach(function (qi) {
      var a = play.answers[qi];
      if (a && a.ok) correct += 1; else wrongIdx.push(qi);
    });
    var pct = total ? Math.round(correct / total * 100) : 0;
    var grade = gradeFor(pct);

    if (!play.retry) {
      var best = load(LS.best, {});
      if (best[play.quiz.id] === undefined || pct > best[play.quiz.id]) { best[play.quiz.id] = pct; save(LS.best, best); }
    }

    var card = h("div", { class: "card" },
      h("div", { class: "grade" + (pct >= 60 ? " pass" : ""), text: grade }),
      h("div", { class: "scoreline", text: correct + " / " + total + " doğru · %" + pct }));
    if (wrongIdx.length) {
      card.appendChild(h("h3", { text: "Yanlış yapılanlar" }));
      card.appendChild(h("ol", { class: "wronglist" }, wrongIdx.map(function (qi) {
        var q = play.quiz.questions[qi];
        return h("li", { text: (q.title || q.prompt).slice(0, 110) });
      })));
    } else {
      card.appendChild(h("p", { class: "scoreline", text: "Hepsi doğru." }));
    }
    root.appendChild(card);

    var qz = play.quiz;
    if (wrongIdx.length) {
      root.appendChild(h("button", { class: "btn primary block", type: "button", onclick: function () { startQuiz(qz, wrongIdx); } },
        "Sadece Yanlışları Tekrar Çöz (" + wrongIdx.length + ")"));
    }
    root.appendChild(h("div", { class: "row" },
      h("button", { class: "btn ghost grow", type: "button", onclick: function () { startQuiz(qz, null); } }, "Baştan Çöz"),
      h("button", { class: "btn ghost grow", type: "button", onclick: renderQuizList }, "Quiz Listesi")));
    window.scrollTo(0, 0);
  }

  // ================================================================ FLASHCARD
  function masteredSet(deckId) {
    var m = load(LS.mastered, {});
    return Array.isArray(m[deckId]) ? m[deckId] : [];
  }
  function setMastered(deckId, idx, on) {
    var m = load(LS.mastered, {});
    var arr = Array.isArray(m[deckId]) ? m[deckId] : [];
    var has = arr.indexOf(idx) !== -1;
    if (on && !has) arr.push(idx);
    if (!on && has) arr.splice(arr.indexOf(idx), 1);
    m[deckId] = arr;
    save(LS.mastered, m);
  }

  function renderDeckList() {
    deck = null;
    $("deckPlay").classList.add("hidden");
    var root = clear($("deckList"));
    root.classList.remove("hidden");
    root.appendChild(h("div", { class: "section-title" }, h("h2", { text: "Kart desteleri" })));
    var list = allDecks();
    if (!list.length) {
      root.appendChild(h("div", { class: "card empty", text: "Henüz deste yok. AI Üret sekmesinde Flashcard seç." }));
      return;
    }
    list.forEach(function (d) {
      var done = masteredSet(d.id).filter(function (i) { return i < d.cards.length; }).length;
      var row = h("div", { class: "row", style: "margin-top:0" },
        h("button", { class: "item", type: "button", onclick: function () { startDeck(d); } },
          h("div", { class: "body" },
            h("div", { class: "title" }, sourceBadge(d.source), d.title),
            h("div", { class: "meta", text: d.cards.length + " kart · " + done + " biliyorum" })),
          h("span", { class: "chev", "aria-hidden": "true", text: "›" })),
        d.source !== "builtin" ? h("button", {
          class: "btn ghost icon", type: "button", "aria-label": "Sil",
          onclick: function () {
            if (confirm("\"" + d.title + "\" silinsin mi?")) { removeDeck(d.id); renderDeckList(); refreshDataSummary(); }
          }
        }, "🗑") : null);
      root.appendChild(row);
    });
  }

  function startDeck(d) {
    deck = { deck: d, pos: 0, flipped: false, hideKnown: false };
    $("deckList").classList.add("hidden");
    $("deckPlay").classList.remove("hidden");
    renderCard();
    window.scrollTo(0, 0);
  }

  function visibleIdx() {
    var known = masteredSet(deck.deck.id);
    var all = deck.deck.cards.map(function (_, i) { return i; });
    if (!deck.hideKnown) return all;
    return all.filter(function (i) { return known.indexOf(i) === -1; });
  }

  function renderCard() {
    var root = clear($("deckPlay"));
    var d = deck.deck;
    var idxs = visibleIdx();
    var known = masteredSet(d.id);

    root.appendChild(h("div", { class: "row", style: "margin-top:0" },
      h("button", { class: "btn ghost small", type: "button", onclick: renderDeckList }, "‹ Desteler"),
      h("div", { class: "grow muted", style: "text-align:right", text: d.title })));

    var knownCount = known.filter(function (i) { return i < d.cards.length; }).length;
    root.appendChild(h("div", { class: "progress" }, h("i", { style: "width:" + (d.cards.length ? Math.round(knownCount / d.cards.length * 100) : 0) + "%" })));
    root.appendChild(h("div", { class: "qhead" },
      h("span", { text: knownCount + " / " + d.cards.length + " biliyorum" }),
      h("label", { style: "display:flex;align-items:center;gap:8px;min-height:44px" },
        h("input", { type: "checkbox", checked: deck.hideKnown, style: "width:22px;height:22px", onchange: function (e) {
          deck.hideKnown = e.target.checked; deck.pos = 0; deck.flipped = false; renderCard();
        } }), "Bildiklerimi gizle")));

    if (!idxs.length) {
      root.appendChild(h("div", { class: "card empty" },
        h("p", { text: "Bu destedeki bütün kartları biliyorsun." }),
        h("button", { class: "btn ghost", type: "button", onclick: function () {
          var m = load(LS.mastered, {}); m[d.id] = []; save(LS.mastered, m); deck.hideKnown = false; deck.pos = 0; renderCard();
        } }, "İlerlemeyi sıfırla")));
      return;
    }
    if (deck.pos >= idxs.length) deck.pos = idxs.length - 1;
    var ci = idxs[deck.pos];
    var c = d.cards[ci];
    var isKnown = known.indexOf(ci) !== -1;

    var flip = h("div", {
      class: "flip" + (deck.flipped ? " flipped" : ""), role: "button", tabindex: "0",
      "aria-label": deck.flipped ? "Kartın arkası; çevirmek için dokun" : "Kartın önü; cevabı görmek için dokun",
      onclick: function () { deck.flipped = !deck.flipped; flip.classList.toggle("flipped", deck.flipped); },
      onkeydown: function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip.click(); } }
    }, h("div", { class: "flip-inner" },
      h("div", { class: "face front" },
        h("span", { class: "label", text: "Ön · " + (deck.pos + 1) + "/" + idxs.length }),
        h("div", { class: "front-text", style: "white-space:pre-wrap", text: c.front }),
        c.code ? h("pre", { class: "code", text: c.code }) : null,
        h("p", { class: "muted", style: "margin-top:12px", text: "Cevap için dokun" })),
      h("div", { class: "face back" },
        h("span", { class: "label", text: "Arka" }),
        h("div", { style: "white-space:pre-wrap;margin-top:16px", text: c.back }))));
    root.appendChild(flip);

    if (isKnown) root.appendChild(h("div", { class: "mastered-tag", text: "✓ Bu kartı biliyorsun" }));

    root.appendChild(h("div", { class: "cardnav" },
      h("button", { class: "btn ghost", type: "button", disabled: deck.pos === 0, onclick: function () { deck.pos -= 1; deck.flipped = false; renderCard(); } }, "‹ Önceki"),
      h("button", { class: "btn " + (isKnown ? "ghost" : "ok"), type: "button", onclick: function () {
        setMastered(d.id, ci, !isKnown);
        if (!isKnown) {
          toast("Biliyorum olarak işaretlendi.");
          if (!deck.hideKnown && deck.pos < idxs.length - 1) deck.pos += 1;
        } else {
          toast("Tekrar listesine alındı.");
        }
        deck.flipped = false;
        renderCard();
      } }, isKnown ? "Tekrar Et" : "Biliyorum ✓"),
      h("button", { class: "btn ghost", type: "button", disabled: deck.pos >= idxs.length - 1, onclick: function () { deck.pos += 1; deck.flipped = false; renderCard(); } }, "Sonraki ›")));
  }

  // ================================================================ AI ÜRET
  function radioVal(name) {
    var el = document.querySelector('input[name="' + name + '"]:checked');
    return el ? el.value : "";
  }

  function buildPrompt(mode, count, notes) {
    var common =
      "Aşağıdaki ders notlarını kullan. Konu herhangi bir alan olabilir.\n" +
      "Kurallar:\n" +
      "- Türkçe yaz, kısa ve net ol.\n" +
      "- Yalnız notlardaki bilgiye dayan; notlarda olmayan bilgi uydurma.\n" +
      "- Yanıtın SADECE geçerli JSON olsun. Açıklama, markdown veya ``` kullanma.\n";
    if (mode === "mcq") {
      return common +
        "- Tam " + count + " adet çoktan seçmeli soru üret.\n" +
        "- Her soruda tam 4 şık olsun, yalnız biri doğru. Doğru şıkkın yeri sorudan soruya değişsin.\n" +
        "- \"explanation\" 1-2 cümlede doğru cevabın nedenini söylesin.\n" +
        "- Soru kod içeriyorsa kodu \"code\" alanına koy, yoksa \"code\" boş metin olsun.\n" +
        "Şema: {\"title\": string, \"questions\": [{\"prompt\": string, \"code\": string, \"options\": [string, string, string, string], \"correct_index\": 0-3 arası tam sayı, \"explanation\": string}]}\n\n" +
        "NOTLAR:\n" + notes;
    }
    return common +
      "- Tam " + count + " adet flashcard üret.\n" +
      "- \"front\": kısa bir soru ya da kavram. \"back\": 1-3 cümlelik net cevap.\n" +
      "Şema: {\"title\": string, \"cards\": [{\"front\": string, \"back\": string}]}\n\n" +
      "NOTLAR:\n" + notes;
  }

  function fetchWithTimeout(url, opts, ms) {
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = 0;
    if (ctrl) { opts.signal = ctrl.signal; timer = setTimeout(function () { ctrl.abort(); }, ms); }
    return fetch(url, opts).then(function (r) { clearTimeout(timer); return r; }, function (e) {
      clearTimeout(timer);
      if (e && e.name === "AbortError") throw new Error("Zaman aşımı (" + Math.round(ms / 1000) + " sn). Bağlantını kontrol et.");
      throw new Error("Ağ hatası: " + (e && e.message ? e.message : "bağlanılamadı"));
    });
  }

  function apiError(provider, status, body) {
    var msg = "";
    try { var j = JSON.parse(body); msg = (j.error && (j.error.message || j.error.type)) || j.message || ""; } catch (e) { msg = body.slice(0, 200); }
    if (status === 401 || status === 403) return provider + " anahtarı geçersiz ya da yetkisiz (" + status + ").";
    if (status === 429) return provider + " kota/hız sınırı doldu (429). Biraz sonra dene.";
    if (status === 529 || status === 503) return provider + " şu an yoğun (" + status + "). Biraz sonra dene.";
    return provider + " hatası " + status + (msg ? ": " + msg : "");
  }

  function callGemini(key, prompt) {
    var url = "https://generativelanguage.googleapis.com/v1beta/models/" + GEMINI_MODEL + ":generateContent";
    return fetchWithTimeout(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-goog-api-key": key },
      body: JSON.stringify({
        contents: [{ role: "user", parts: [{ text: prompt }] }],
        generationConfig: { responseMimeType: "application/json", temperature: 0.6 }
      })
    }, 120000).then(function (r) {
      return r.text().then(function (t) {
        if (!r.ok) throw new Error(apiError("Gemini", r.status, t));
        var j = JSON.parse(t);
        var cand = j.candidates && j.candidates[0];
        var parts = cand && cand.content && cand.content.parts;
        if (!parts || !parts.length) {
          var why = (cand && cand.finishReason) || (j.promptFeedback && j.promptFeedback.blockReason) || "boş yanıt";
          throw new Error("Gemini yanıt üretmedi (" + why + ").");
        }
        return parts.map(function (p) { return p.text || ""; }).join("");
      });
    });
  }

  function callClaude(key, prompt) {
    return fetchWithTimeout("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "anthropic-dangerous-direct-browser-access": "true"
      },
      body: JSON.stringify({
        model: CLAUDE_MODEL,
        max_tokens: 8000,
        messages: [{ role: "user", content: prompt }]
      })
    }, 120000).then(function (r) {
      return r.text().then(function (t) {
        if (!r.ok) throw new Error(apiError("Claude", r.status, t));
        var j = JSON.parse(t);
        var text = (j.content || []).filter(function (b) { return b.type === "text"; }).map(function (b) { return b.text; }).join("");
        if (!text) throw new Error("Claude boş yanıt döndürdü (" + (j.stop_reason || "?") + ").");
        return text;
      });
    });
  }

  function parseJsonLoose(text) {
    var t = String(text || "").trim().replace(/^```(?:json)?\s*/i, "").replace(/```\s*$/, "");
    try { return JSON.parse(t); } catch (e) { /* aşağıda süslü parantez aralığını dene */ }
    var a = t.indexOf("{");
    var b = t.lastIndexOf("}");
    if (a === -1 || b <= a) throw new Error("Yanıtta JSON bulunamadı.");
    return JSON.parse(t.slice(a, b + 1));
  }

  function generate() {
    var btn = $("aiGenerate");
    var status = $("aiStatus");
    var notes = $("aiNotes").value.trim();
    var provider = radioVal("aiProvider");
    var mode = radioVal("aiMode");
    var count = parseInt(radioVal("aiCount"), 10) || 5;
    var keys = load(LS.keys, {});
    var key = provider === "claude" ? str(keys.claude) : str(keys.gemini);
    var pname = provider === "claude" ? "Claude" : "Gemini";

    if (notes.length < 40) { setStatus(status, "Biraz daha not yapıştır (en az 40 karakter).", "err"); return; }
    if (!key) {
      setStatus(status, pname + " API anahtarı yok. Bağlantı sekmesinden kaydet.", "err");
      return;
    }
    if (notes.length > MAX_NOTES) notes = notes.slice(0, MAX_NOTES);

    btn.disabled = true;
    btn.textContent = "Üretiliyor…";
    setStatus(status, pname + " ile " + count + " " + (mode === "mcq" ? "soru" : "kart") + " hazırlanıyor. 10-60 sn sürebilir.");

    var prompt = buildPrompt(mode, count, notes);
    var call = provider === "claude" ? callClaude(key, prompt) : callGemini(key, prompt);
    call.then(function (text) {
      var data = parseJsonLoose(text);
      var title = str($("aiTitle").value) || str(data.title) || (mode === "mcq" ? "AI Quiz" : "AI Deste");
      title = title.slice(0, 80);
      if (mode === "mcq") {
        var qs = (Array.isArray(data.questions) ? data.questions : []).map(normQuestion).filter(Boolean);
        if (!qs.length) throw new Error("Geçerli soru çıkmadı. Tekrar dene.");
        if (!addQuiz({ id: uid("ai_quiz"), title: title, source: "ai", provider: provider, created: Date.now(), questions: qs })) return;
        setStatus(status, qs.length + " soru kaydedildi: " + title, "ok");
        toast("Quiz hazır.");
        renderQuizList();
        switchView("quiz");
      } else {
        var cs = (Array.isArray(data.cards) ? data.cards : []).map(normCard).filter(Boolean);
        if (!cs.length) throw new Error("Geçerli kart çıkmadı. Tekrar dene.");
        if (!addDeck({ id: uid("ai_deck"), title: title, source: "ai", provider: provider, created: Date.now(), cards: cs })) return;
        setStatus(status, cs.length + " kart kaydedildi: " + title, "ok");
        toast("Deste hazır.");
        renderDeckList();
        switchView("cards");
      }
      $("aiTitle").value = "";
      refreshDataSummary();
    }).catch(function (e) {
      setStatus(status, (e && e.message) ? e.message : String(e), "err");
    }).then(function () {
      btn.disabled = false;
      btn.textContent = "Üret";
    });
  }

  // ================================================================ BAĞLANTI & PC
  function loadKeysIntoForm() {
    var k = load(LS.keys, {});
    $("keyGemini").value = str(k.gemini);
    $("keyClaude").value = str(k.claude);
    $("pcUrl").value = str(load(LS.pcUrl, ""));
    $("pcToken").value = str(load(LS.pcToken, ""));
  }

  var TOKEN_HINT = "PC'deki LAN Eşleştirme Token'ını gir (PC'de Sağlayıcılar → Yerel Ağ bölümünde görünür).";

  function pcToken() {
    var t = $("pcToken").value.trim();
    save(LS.pcToken, t);
    return t;
  }

  function pcErrMsg(e) {
    if (e && e.status === 401) return TOKEN_HINT;
    return e && e.message ? e.message : String(e);
  }

  function saveKeys() {
    var k = { gemini: $("keyGemini").value.trim(), claude: $("keyClaude").value.trim() };
    if (save(LS.keys, k)) {
      var n = (k.gemini ? 1 : 0) + (k.claude ? 1 : 0);
      setStatus($("keysStatus"), n ? n + " anahtar bu cihaza kaydedildi." : "Anahtar alanları boş kaydedildi.", "ok");
    }
  }

  function clearKeys() {
    if (!confirm("Kayıtlı API anahtarları silinsin mi?")) return;
    try { localStorage.removeItem(LS.keys); } catch (e) { /* yok say */ }
    $("keyGemini").value = "";
    $("keyClaude").value = "";
    setStatus($("keysStatus"), "Anahtarlar silindi.", "ok");
  }

  function pcBase() {
    var raw = $("pcUrl").value.trim();
    if (!raw) return "";
    if (!/^https?:\/\//i.test(raw)) raw = "http://" + raw;
    raw = raw.replace(/\/+$/, "");
    try { new URL(raw); } catch (e) { return ""; }
    save(LS.pcUrl, raw);
    return raw;
  }

  function pcGet(path) {
    var base = pcBase();
    if (!base) return Promise.reject(new Error("Geçerli bir PC adresi yaz (örn. http://192.168.1.42:8765)."));
    var headers = { Accept: "application/json" };
    var token = pcToken();
    if (token) headers["X-Lunax-Token"] = token;
    return fetchWithTimeout(base + path, { method: "GET", headers: headers }, 8000).then(function (r) {
      return r.text().then(function (t) {
        var j = null;
        try { j = JSON.parse(t); } catch (e) { /* JSON değil */ }
        if (!r.ok) {
          var err = new Error((j && j.error) ? String(j.error) : "PC yanıtı " + r.status);
          err.status = r.status;
          throw err;
        }
        if (j === null) throw new Error("PC geçerli JSON döndürmedi.");
        return j;
      });
    });
  }

  function pcTest() {
    var st = $("pcStatus");
    setStatus(st, "Bağlanılıyor…");
    pcGet("/api/health").then(function (j) {
      if (!j.ok) throw new Error("Sağlık kontrolü başarısız.");
      var label = "Bağlandı: " + (j.app || "Lunax Note") + " v" + (j.version || "?");
      if (!j.auth_required) { setStatus(st, label, "ok"); return null; }
      // --lan modu: token'ı korumalı bir uç noktayla doğrula.
      return pcGet("/api/network-info").then(function () {
        setStatus(st, label + " · token doğrulandı", "ok");
      });
    }).catch(function (e) {
      if (e && e.status === 401) { setStatus(st, TOKEN_HINT, "err"); return; }
      setStatus(st, e.message + " — Aynı Wi-Fi'da mısınız, PC sunucusu ağa açık mı, güvenlik duvarı 8765'e izin veriyor mu?", "err");
    });
  }

  function pcPacks() {
    var st = $("pcStatus");
    var list = clear($("pcList"));
    setStatus(st, "Paketler alınıyor…");
    pcGet("/api/packs").then(function (j) {
      var packs = Array.isArray(j.packs) ? j.packs : [];
      if (!packs.length) { setStatus(st, "PC'de paket yok.", "err"); return; }
      setStatus(st, packs.length + " paket bulundu. İçe aktarmak istediğine dokun.", "ok");
      packs.forEach(function (p) {
        var meta = [];
        if (p.mcq_count !== undefined) meta.push(p.mcq_count + " test");
        if (p.code_count !== undefined) meta.push(p.code_count + " kod");
        list.appendChild(h("button", { class: "item", type: "button", onclick: function () { pcImportPack(p.id, p.title); } },
          h("div", { class: "body" },
            h("div", { class: "title" }, p.builtin ? h("span", { class: "badge", text: "Yerleşik" }) : h("span", { class: "badge pc", text: "Özel" }), str(p.title) || str(p.id)),
            h("div", { class: "meta", text: (meta.join(" · ") || str(p.description)).slice(0, 120) })),
          h("span", { class: "chev", "aria-hidden": "true", text: "⇩" })));
      });
    }).catch(function (e) { setStatus(st, pcErrMsg(e), "err"); });
  }

  function pcImportPack(id, title) {
    var st = $("pcStatus");
    setStatus(st, "\"" + (title || id) + "\" alınıyor…");
    pcGet("/api/packs/" + encodeURIComponent(id)).then(function (j) {
      var pack = j.pack || {};
      var qs = Array.isArray(pack.questions) ? pack.questions : [];
      var name = (str(pack.title) || str(title) || str(id)).slice(0, 80);
      var mcq = [];
      var cards = [];
      qs.forEach(function (q) {
        if (!q || typeof q !== "object") return;
        var type = str(q.type) || (Array.isArray(q.options) ? "mcq" : "code");
        if (type === "mcq") {
          var nq = normQuestion(q);
          if (nq) mcq.push(nq);
        } else {
          var front = (str(q.title) ? str(q.title) + "\n\n" : "") + str(q.prompt);
          var back = str(q.solution_code) || str(q.hint);
          if (front && back) cards.push({ front: front, back: back, code: str(q.examples) });
        }
      });
      var parts = [];
      if (mcq.length) { addQuiz({ id: uid("pc_quiz"), title: name, source: "pc", created: Date.now(), questions: mcq }); parts.push(mcq.length + " test sorusu → Quiz"); }
      if (cards.length) { addDeck({ id: uid("pc_deck"), title: name, source: "pc", created: Date.now(), cards: cards }); parts.push(cards.length + " kod sorusu → Flashcard"); }
      if (!parts.length) { setStatus(st, "Bu pakette mobilde kullanılabilir soru yok.", "err"); return; }
      setStatus(st, "İçe aktarıldı: " + parts.join(", "), "ok");
      toast("Paket telefona alındı.");
      renderQuizList();
      renderDeckList();
      refreshDataSummary();
    }).catch(function (e) { setStatus(st, pcErrMsg(e), "err"); });
  }

  function pcNotebooks() {
    var st = $("pcStatus");
    var list = clear($("pcList"));
    setStatus(st, "Not defterleri alınıyor…");
    pcGet("/api/notebooks").then(function (j) {
      var nbs = Array.isArray(j) ? j : (Array.isArray(j.notebooks) ? j.notebooks : (Array.isArray(j.items) ? j.items : []));
      if (!nbs.length) { setStatus(st, "PC'de not defteri yok.", "err"); return; }
      setStatus(st, nbs.length + " not defteri. Düzenlemek için PC Studio'da açılır.", "ok");
      nbs.forEach(function (nb) {
        var t = str(nb.title || nb.name || nb.id) || "Not defteri";
        list.appendChild(h("button", { class: "item", type: "button", onclick: function () { openPc("/#notebooks"); } },
          h("div", { class: "body" }, h("div", { class: "title", text: t }),
            h("div", { class: "meta", text: str(nb.updated || nb.modified || nb.description).slice(0, 80) })),
          h("span", { class: "chev", "aria-hidden": "true", text: "↗" })));
      });
    }).catch(function (e) {
      if (e.status === 404) setStatus(st, "Bu PC sürümünde not defteri API'si yok. Lunax Note'u v3'e güncelle.", "err");
      else setStatus(st, pcErrMsg(e), "err");
    });
  }

  function openPc(path) {
    var base = pcBase();
    if (!base) { setStatus($("pcStatus"), "Önce geçerli bir PC adresi yaz.", "err"); return; }
    var url = base + path;
    var token = pcToken();
    if (token) {
      // Token hash'te taşınır (sunucu loglarına / Referer'a düşmez); mevcut hash korunur:
      // "/" → "/#token=…", "/#ide" → "/#ide&token=…".
      var hashAt = url.indexOf("#");
      var hash = hashAt >= 0 ? url.slice(hashAt + 1) : "";
      var noHash = hashAt >= 0 ? url.slice(0, hashAt) : url;
      var parts = hash.split("&").filter(function (p) { return p && p.indexOf("token=") !== 0; });
      parts.push("token=" + encodeURIComponent(token));
      url = noHash + "#" + parts.join("&");
    }
    // Capacitor'da harici adres sistem tarayıcısında açılır; tarayıcıda yeni sekme.
    var w = null;
    try { w = window.open(url, "_blank"); } catch (e) { w = null; }
    if (!w) window.location.href = url;
  }

  function refreshDataSummary() {
    var q = userQuizzes().length;
    var d = userDecks().length;
    $("dataSummary").textContent = "Cihazda " + q + " üretilmiş/aktarılmış quiz ve " + d + " deste var. Uygulama sürümü " + VERSION + ".";
  }

  function resetData() {
    if (!confirm("Üretilen quiz/desteler, en iyi skorlar ve 'Biliyorum' işaretleri silinsin mi? API anahtarları kalır.")) return;
    [LS.quizzes, LS.decks, LS.mastered, LS.best].forEach(function (k) { try { localStorage.removeItem(k); } catch (e) { /* yok say */ } });
    renderQuizList();
    renderDeckList();
    refreshDataSummary();
    toast("Yerel içerik silindi.");
  }

  // ================================================================ gezinme
  var TITLES = { quiz: "Quiz", cards: "Flashcard", ai: "AI Üret", link: "Bağlantı & PC" };
  function switchView(name) {
    document.querySelectorAll(".view").forEach(function (v) { v.classList.toggle("active", v.id === "view-" + name); });
    document.querySelectorAll(".nav").forEach(function (n) {
      var on = n.getAttribute("data-view") === name;
      n.classList.toggle("active", on);
      n.setAttribute("aria-selected", on ? "true" : "false");
    });
    $("topSubtitle").textContent = TITLES[name] || "";
    window.scrollTo(0, 0);
  }

  function bind() {
    document.querySelectorAll(".nav").forEach(function (n) {
      n.addEventListener("click", function () { switchView(n.getAttribute("data-view")); });
    });
    document.querySelectorAll("[data-reveal]").forEach(function (b) {
      b.addEventListener("click", function () {
        var inp = $(b.getAttribute("data-reveal"));
        inp.type = inp.type === "password" ? "text" : "password";
      });
    });
    $("aiNotes").addEventListener("input", function () {
      var n = $("aiNotes").value.length;
      $("aiNotesCount").textContent = n + " karakter" + (n > MAX_NOTES ? " (ilk " + MAX_NOTES + " kullanılır)" : "");
    });
    $("aiGenerate").addEventListener("click", generate);
    $("keysSave").addEventListener("click", saveKeys);
    $("keysClear").addEventListener("click", clearKeys);
    $("pcTest").addEventListener("click", pcTest);
    $("pcPacks").addEventListener("click", pcPacks);
    $("pcNotebooks").addEventListener("click", pcNotebooks);
    $("pcOpenStudio").addEventListener("click", function () { openPc("/"); });
    $("pcOpenIde").addEventListener("click", function () { openPc("/#ide"); });
    $("pcUrl").addEventListener("change", function () { pcBase(); });
    $("pcToken").addEventListener("change", function () { pcToken(); });
    $("dataReset").addEventListener("click", resetData);
  }

  function loadBuiltin() {
    return fetch("builtin_quiz.json").then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (pack) {
      var qs = (pack.questions || []).map(normQuestion).filter(Boolean);
      if (!qs.length) throw new Error("soru yok");
      builtinQuiz = {
        id: BUILTIN_QUIZ_ID,
        title: str(pack.title) || "Python Hızlı Quiz",
        description: str(pack.description),
        source: "builtin",
        questions: qs
      };
    }).catch(function (e) {
      builtinError = "Yerleşik quiz yüklenemedi (" + e.message + ").";
    });
  }

  function init() {
    bind();
    loadKeysIntoForm();
    refreshDataSummary();
    loadBuiltin().then(function () {
      renderQuizList();
      renderDeckList();
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
