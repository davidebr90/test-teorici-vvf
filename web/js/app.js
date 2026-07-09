/* ============================================================
   PRONTO INTERVENTO — Quiz Antincendio VVF
   SPA vanilla, nessuna dipendenza. Dati in window.QUIZ_DATA.
   ============================================================ */
(function () {
  "use strict";

  const $app = document.getElementById("app");
  const BANKS = window.QUIZ_DATA.banks;
  const LS_KEY = "vvf-quiz-v1";

  /* ---------- persistenza ---------- */
  function loadStore() {
    try { return JSON.parse(localStorage.getItem(LS_KEY)) || {}; }
    catch { return {}; }
  }
  function saveStore() { localStorage.setItem(LS_KEY, JSON.stringify(store)); }
  const store = loadStore();
  function bankStore(id) {
    if (!store[id]) store[id] = { answered: 0, correct: 0, wrong: {} };
    return store[id];
  }

  /* ---------- utilità ---------- */
  const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function shuffle(arr) {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }
  const MARK_V = '<svg class="mark v" viewBox="0 0 32 32"><path d="M7 17l6 6 12-14"/></svg>';
  const MARK_X = '<svg class="mark x" viewBox="0 0 32 32"><path d="M8 8l16 16"/><path d="M24 8L8 24"/></svg>';

  /* ---------- curiosità ---------- */
  const CURIOSITA = [
    {
      id: "sigla-vvf",
      title: "Perché si scrive VV.F. con due V?",
      teaser: "Non è un refuso: è un'antica regola tipografica italiana che arriva dal latino.",
      html: `
        <p>Per prima cosa, una precisazione: <b>«VVF» non è un anagramma</b>
        (che è il rimescolamento delle lettere di una parola, come <i>Roma</i> e
        <i>Amor</i>), ma una <b>sigla</b>, cioè un'abbreviazione.</p>
        <p>Il motivo della doppia «V» è una precisa e antica regola grammaticale
        e tipografica italiana, che deriva direttamente dal latino.</p>
        <h4>La regola del plurale nelle sigle</h4>
        <p>Quando in una sigla si vuole indicare che la parola abbreviata è al
        <b>plurale</b>, se ne <b>raddoppia la lettera iniziale</b>. Nel caso dei
        Vigili del Fuoco:</p>
        <ul>
          <li><b>V</b> sta per <i>Vigile</i> (singolare)</li>
          <li><b>VV</b> sta per <i>Vigili</i> (plurale)</li>
          <li><b>F</b> sta per <i>Fuoco</i> (singolare)</li>
        </ul>
        <p>Ecco perché la sigla ufficiale e corretta è <b>VV.F.</b>
        (Vigili del Fuoco).</p>
        <p>⚠ A volte capita di vedere scritto <b>VV.FF.</b>, ma si tratta di un
        errore molto diffuso: essendo la parola «fuoco» al singolare (il Corpo
        Nazionale è dei Vigili del <i>Fuoco</i>, non dei <i>Fuochi</i>), la «F»
        non andrebbe raddoppiata.</p>
        <h4>Altri esempi della stessa regola</h4>
        <ul>
          <li><b>FF.OO.</b> = Forze dell'Ordine</li>
          <li><b>FF.AA.</b> = Forze Armate</li>
          <li><b>FF.SS.</b> = Ferrovie dello Stato (vecchia sigla)</li>
          <li><b>SS.</b> = Santi</li>
          <li><b>pp.</b> = pagine (quando si cita un testo)</li>
        </ul>`,
    },
  ];

  function isVF(bank) { return bank.id === "storico_vf"; }

  /* ---------- stato quiz corrente ---------- */
  let quiz = null; // { bank, mode, list, i, answers:[], config, timerId, deadline }

  function stopTimer() {
    if (quiz && quiz.timerId) { clearInterval(quiz.timerId); quiz.timerId = null; }
  }

  /* ============================ HOME ============================ */
  function viewHome() {
    stopTimer();
    const cards = group => BANKS.filter(b => b.current === group).map(bankCard).join("");
    $app.innerHTML = `
      <section class="hero hero-logo">
        <img class="logo" src="img/logo.webp" alt="Test Teorici per Aspiranti VVF" width="220" height="220">
        <div>
          <h1>Allenati.<br><span class="accent">Spegni</span> ogni dubbio.</h1>
          <p>Simulatore per l'esame di idoneità tecnica degli addetti antincendio.
          Scegli il banco quesiti: quelli <strong>ufficiali 2026</strong> secondo il
          DM 2 settembre 2021, oppure l'archivio storico per ripasso extra.</p>
        </div>
      </section>
      <div class="section-label"><span class="dot"></span> Banchi ufficiali · DM 2/9/2021</div>
      <div class="bank-grid">${cards(true)}</div>
      <div class="section-label gold"><span class="dot"></span> Archivio storico · DM 10/3/1998</div>
      <div class="bank-grid">${cards(false)}</div>
      <div class="section-label"><span class="dot"></span> Curiosità</div>
      <div class="bank-grid">
        ${CURIOSITA.map(c => `
          <button class="bank-card curio" data-curio="${c.id}">
            <div class="bank-head"><span class="bank-badge curio-badge">LO SAPEVI?</span></div>
            <h2 class="bank-title">${c.title}</h2>
            <p class="bank-desc">${c.teaser}</p>
            <div class="bank-foot"><span></span><span class="bank-cta">Leggi →</span></div>
          </button>`).join("")}
      </div>`;
    $app.querySelectorAll("[data-bank]").forEach(el =>
      el.addEventListener("click", () => viewModes(el.dataset.bank)));
    $app.querySelectorAll("[data-curio]").forEach(el =>
      el.addEventListener("click", () => viewCuriosita(el.dataset.curio)));
  }

  function viewCuriosita(id) {
    stopTimer();
    const c = CURIOSITA.find(x => x.id === id) || CURIOSITA[0];
    $app.innerHTML = `
      <button class="back-link" id="back">← Torna alla home</button>
      <article class="q-card curio-article">
        <div class="bank-head"><span class="bank-badge curio-badge">LO SAPEVI?</span></div>
        <h1 class="bank-title">${c.title}</h1>
        ${c.html}
      </article>`;
    document.getElementById("back").addEventListener("click", viewHome);
    window.scrollTo({ top: 0 });
  }

  function bankCard(b) {
    const st = bankStore(b.id);
    const wrongN = Object.keys(st.wrong).length;
    const rate = st.answered ? Math.round(100 * st.correct / st.answered) : null;
    const stats = st.answered
      ? `<strong>${st.answered}</strong> risposte · <strong>${rate}%</strong> esatte` +
        (wrongN ? ` · <strong>${wrongN}</strong> da ripassare` : "")
      : "Non ancora iniziato";
    return `
      <button class="bank-card ${b.current ? "" : "old"}" data-bank="${b.id}">
        <div class="bank-head">
          <span class="bank-badge">${b.badge}</span>
          <span class="bank-sub">${b.subtitle}</span>
        </div>
        <h2 class="bank-title">${b.title}</h2>
        <p class="bank-desc">${b.desc}</p>
        ${b.warning ? `<p class="bank-warn">⚠ ${b.warning}</p>` : ""}
        <div class="bank-foot">
          <span class="bank-stats">${stats}</span>
          <span class="bank-cta">Inizia →</span>
        </div>
      </button>`;
  }

  /* ============================ MODALITÀ ============================ */
  function viewModes(bankId) {
    stopTimer();
    const bank = BANKS.find(b => b.id === bankId);
    const st = bankStore(bankId);
    const wrongN = Object.keys(st.wrong).length;
    $app.innerHTML = `
      <div class="mode-page">
        <button class="back-link" id="back">← Tutti i banchi</button>
        <div class="bank-head">
          <span class="bank-badge ${bank.current ? "" : "old"}">${bank.badge}</span>
          <span class="bank-sub">${bank.subtitle} · ${bank.law}</span>
        </div>
        <h1 class="bank-title">${bank.title}</h1>
        ${bank.warning ? `<p class="bank-warn">⚠ ${bank.warning}</p>` : ""}
        <div class="mode-grid">
          <button class="mode-card" data-mode="train">
            <span class="mode-ico"><svg viewBox="0 0 24 24"><path d="M4 19.5V6a2 2 0 0 1 2-2h14v14H6a2 2 0 0 0-2 2zm0 0a2 2 0 0 0 2 2h14"/><path d="M9 9h6M9 12h4"/></svg></span>
            <span><span class="mode-name">Allenamento</span><br>
            <span class="mode-hint">Verifica immediata con ✓/✗ animati e spiegazione dopo ogni risposta.</span></span>
            <span class="mode-arrow">→</span>
          </button>
          <button class="mode-card" data-mode="exam">
            <span class="mode-ico"><svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/></svg></span>
            <span><span class="mode-name">Simulazione esame</span><br>
            <span class="mode-hint">Rispondi a tutte le domande, l'esito arriva alla fine. Timer opzionale.</span></span>
            <span class="mode-arrow">→</span>
          </button>
          <button class="mode-card" data-mode="review" ${wrongN ? "" : "disabled"}>
            <span class="mode-ico"><svg viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg></span>
            <span><span class="mode-name">Ripasso errori</span><br>
            <span class="mode-hint">${wrongN ? `Riproponi i <b>${wrongN}</b> quesiti che hai sbagliato.` : "Nessun errore da ripassare, per ora."}</span></span>
            <span class="mode-arrow">→</span>
          </button>
        </div>
        <div class="exam-config" id="exam-config" hidden>
          <div class="config-row"><span class="lbl">Numero domande</span>
            <span id="cfg-n">${[10, 15, 20, 30].map((n, i) =>
              `<button class="chip" data-v="${n}" aria-pressed="${i === 1}">${n}</button>`).join(" ")}</span>
          </div>
          <div class="config-row"><span class="lbl">Tempo massimo</span>
            <span id="cfg-t">${[["0", "Nessuno"], ["15", "15 min"], ["30", "30 min"], ["45", "45 min"]].map(([v, l], i) =>
              `<button class="chip" data-v="${v}" aria-pressed="${i === 2}">${l}</button>`).join(" ")}</span>
          </div>
          <div class="config-row"><span class="lbl">Soglia idoneità</span>
            <span id="cfg-s">${[70, 80, 90].map((n, i) =>
              `<button class="chip" data-v="${n}" aria-pressed="${i === 1}">${n}%</button>`).join(" ")}</span>
          </div>
          <div class="config-row" style="justify-content:flex-end">
            <button class="btn-primary" id="start-exam">Avvia esame</button>
          </div>
        </div>
      </div>`;

    document.getElementById("back").addEventListener("click", viewHome);
    ["cfg-n", "cfg-t", "cfg-s"].forEach(id =>
      document.getElementById(id).addEventListener("click", e => {
        const btn = e.target.closest(".chip");
        if (!btn) return;
        e.currentTarget.querySelectorAll(".chip").forEach(c => c.setAttribute("aria-pressed", "false"));
        btn.setAttribute("aria-pressed", "true");
      }));

    $app.querySelectorAll("[data-mode]").forEach(el =>
      el.addEventListener("click", () => {
        const mode = el.dataset.mode;
        if (mode === "exam") {
          const cfg = document.getElementById("exam-config");
          cfg.hidden = false;
          cfg.scrollIntoView({ behavior: "smooth", block: "nearest" });
        } else if (mode === "train") {
          startQuiz(bank, "train", shuffle(bank.questions));
        } else if (mode === "review") {
          const ids = new Set(Object.keys(bankStore(bank.id).wrong));
          startQuiz(bank, "train", shuffle(bank.questions.filter(q => ids.has(q.id))), true);
        }
      }));

    document.getElementById("start-exam").addEventListener("click", () => {
      const val = id => +document.querySelector(`#${id} .chip[aria-pressed="true"]`).dataset.v;
      const n = Math.min(val("cfg-n"), bank.questions.length);
      startQuiz(bank, "exam", shuffle(bank.questions).slice(0, n), false,
        { minutes: val("cfg-t"), threshold: val("cfg-s") });
    });
  }

  /* ============================ QUIZ ============================ */
  function startQuiz(bank, mode, list, isReview = false, config = {}) {
    if (!list.length) return;
    stopTimer();
    quiz = { bank, mode, list, i: 0, answers: [], isReview, config, timerId: null };
    if (mode === "exam" && config.minutes) {
      quiz.deadline = Date.now() + config.minutes * 60000;
      quiz.timerId = setInterval(tickTimer, 500);
    }
    renderQuestion();
  }

  function tickTimer() {
    const el = document.getElementById("timer");
    if (!el || !quiz) return;
    const ms = quiz.deadline - Date.now();
    if (ms <= 0) { stopTimer(); finishExam(); return; }
    const m = Math.floor(ms / 60000), s = Math.floor(ms % 60000 / 1000);
    el.textContent = `${m}:${String(s).padStart(2, "0")}`;
    el.classList.toggle("low", ms < 60000);
  }

  function renderQuestion() {
    const { bank, list, i, mode } = quiz;
    const q = list[i];
    const vf = isVF(bank);
    // ordine opzioni: mescolato per RM, fisso per Vero/Falso
    const keys = vf ? ["V", "F"] : shuffle(Object.keys(q.opts));
    quiz.currentKeys = keys;

    $app.innerHTML = `
      <div class="quiz-top">
        <div class="quiz-meta">
          <span class="quiz-counter">${i + 1}<small>/${list.length}</small></span>
          <span class="quiz-bank-tag">${bank.badge}${quiz.isReview ? " · ripasso" : mode === "exam" ? " · esame" : " · allenamento"}</span>
        </div>
        ${quiz.deadline ? '<span class="quiz-timer" id="timer">–:––</span>' : ""}
        <button class="btn-ghost" id="quit">Esci</button>
      </div>
      <div class="progress"><div style="width:${(i / list.length) * 100}%"></div></div>
      <div class="q-card">
        ${q.cap ? `<p class="q-chapter">${q.cap}</p>` : ""}
        <p class="q-text">${esc(q.text)}</p>
        ${q.img ? `<img class="q-img" src="${q.img}" alt="Cartello o pittogramma del quesito">` : ""}
        <div class="opts">
          ${keys.map(k => `
            <button class="opt" data-k="${k}">
              <span class="opt-key">${vf ? k : "ABC"[keys.indexOf(k)]}</span>
              <span>${esc(q.opts[k])}</span>
              <span class="opt-mark"></span>
            </button>`).join("")}
        </div>
        <div class="explain" id="explain"></div>
        <div class="quiz-actions">
          <span></span>
          <button class="btn-primary" id="next" hidden>${i + 1 === list.length ? "Risultato" : "Avanti"}</button>
        </div>
      </div>`;

    document.getElementById("quit").addEventListener("click", () => confirmQuit());
    $app.querySelectorAll(".opt").forEach(btn =>
      btn.addEventListener("click", () => answer(btn)));
    document.getElementById("next").addEventListener("click", nextQuestion);
    if (quiz.deadline) tickTimer();
  }

  function confirmQuit() {
    if (quiz.mode === "exam" && quiz.answers.length &&
        !window.confirm("Vuoi davvero uscire? L'esame in corso andrà perso.")) return;
    const id = quiz.bank.id;
    stopTimer(); quiz = null;
    viewModes(id);
  }

  function answer(btn) {
    const { bank, list, i, mode } = quiz;
    const q = list[i];
    const chosen = btn.dataset.k;
    const right = chosen === q.ans;
    quiz.answers.push({ q, chosen, right });

    // statistiche persistenti (l'esame conta a fine prova)
    if (mode === "train") {
      const st = bankStore(bank.id);
      st.answered++; if (right) st.correct++;
      if (right) delete st.wrong[q.id];
      else st.wrong[q.id] = (st.wrong[q.id] || 0) + 1;
      saveStore();
    }

    const opts = $app.querySelectorAll(".opt");
    opts.forEach(o => { o.disabled = true; });

    if (mode === "exam") {
      btn.classList.add("sel");
      setTimeout(nextQuestion, 260);
      return;
    }

    // allenamento: feedback animato
    opts.forEach(o => {
      const k = o.dataset.k;
      if (k === q.ans) {
        o.classList.add("correct");
        o.querySelector(".opt-mark").innerHTML = MARK_V;
      } else if (k === chosen) {
        o.classList.add("wrong");
        o.querySelector(".opt-mark").innerHTML = MARK_X;
      } else {
        o.classList.add("faded");
      }
    });

    const exp = document.getElementById("explain");
    exp.innerHTML = explainHTML(bank, q, right);
    void exp.offsetHeight; // flush: la transizione parte dallo stato chiuso
    exp.classList.add("open");
    document.getElementById("next").hidden = false;
  }

  function explainHTML(bank, q, right) {
    const title = right
      ? '<p class="exp-title ok">Esatto</p>'
      : `<p class="exp-title ko">Risposta errata</p>`;
    const correctLine = right ? "" :
      `<p><strong>Risposta corretta:</strong> ${esc(q.opts[q.ans])}</p>`;
    const body = q.exp
      ? `<p>${q.exp}</p>`
      : `<p class="exp-ref">Spiegazione normativa dettagliata in preparazione.</p>`;
    const ref = q.cap
      ? `<p class="exp-ref">Capitolo: ${q.cap} · ${bank.law}</p>`
      : `<p class="exp-ref">Riferimento: ${bank.law}</p>`;
    return `<div class="explain-inner">${title}${correctLine}${body}${ref}</div>`;
  }

  function nextQuestion() {
    if (!quiz) return;
    if (quiz.i + 1 >= quiz.list.length) {
      quiz.mode === "exam" ? finishExam() : finishTrain();
    } else {
      quiz.i++;
      renderQuestion();
      window.scrollTo({ top: 0 });
    }
  }

  /* ============================ RISULTATI ============================ */
  function finishTrain() {
    const { answers, bank } = quiz;
    const ok = answers.filter(a => a.right).length;
    stopTimer();
    renderResult({
      bank, answers,
      pct: answers.length ? Math.round(100 * ok / answers.length) : 0,
      verdictText: null,
    });
  }

  function finishExam() {
    const { answers, bank, list, config } = quiz;
    // le non risposte (timer scaduto) contano come errate
    const done = new Set(answers.map(a => a.q.id));
    list.filter(q => !done.has(q.id)).forEach(q =>
      answers.push({ q, chosen: null, right: false }));

    const st = bankStore(bank.id);
    answers.forEach(a => {
      st.answered++; if (a.right) st.correct++;
      if (a.right) delete st.wrong[a.q.id];
      else st.wrong[a.q.id] = (st.wrong[a.q.id] || 0) + 1;
    });
    saveStore();

    const ok = answers.filter(a => a.right).length;
    const pct = Math.round(100 * ok / answers.length);
    stopTimer();
    renderResult({
      bank, answers, pct,
      verdictText: pct >= config.threshold ? "Idoneo" : "Non idoneo",
      threshold: config.threshold,
    });
  }

  function renderResult({ bank, answers, pct, verdictText, threshold }) {
    const ok = answers.filter(a => a.right).length;
    const wrong = answers.filter(a => !a.right);
    const pass = verdictText ? pct >= threshold : pct >= 50;
    const dash = 502 - 502 * pct / 100;

    $app.innerHTML = `
      <div class="result-wrap">
        <div class="quiz-bank-tag">${bank.badge} · ${bank.title}</div>
        <div class="gauge ${pass ? "" : "fail"}">
          <svg viewBox="0 0 190 190" width="190" height="190">
            <circle class="track" cx="95" cy="95" r="80"/>
            <circle class="fill" cx="95" cy="95" r="80" stroke-dashoffset="502"/>
          </svg>
          <span class="gauge-num">${pct}%</span>
        </div>
        ${verdictText ? `<div class="verdict ${pass ? "ok" : "ko"}">${verdictText}</div>` : ""}
        <p class="result-sub">${ok} risposte esatte su ${answers.length}${
          verdictText ? ` · soglia ${threshold}%` : ""}</p>
        <div class="result-actions">
          <button class="btn-primary" id="again">Riprova</button>
          ${wrong.length ? '<button class="btn-ghost" id="go-review">Ripassa gli errori</button>' : ""}
          <button class="btn-ghost" id="go-bank">Cambia modalità</button>
        </div>
        ${wrong.length ? `
          <div class="section-label" style="margin-top:40px"><span class="dot"></span> Quesiti sbagliati</div>
          <div class="review">
            ${wrong.map(a => `
              <div class="q-card">
                ${a.q.cap ? `<p class="q-chapter">${a.q.cap}</p>` : ""}
                <p class="q-text">${esc(a.q.text)}</p>
                ${a.q.img ? `<img class="q-img" src="${a.q.img}" alt="">` : ""}
                <div class="rev-row ko"><span class="tag">La tua:</span><span>${a.chosen ? esc(a.q.opts[a.chosen]) : "— non risposta —"}</span></div>
                <div class="rev-row ok"><span class="tag">Corretta:</span><span>${esc(a.q.opts[a.q.ans])}</span></div>
              </div>`).join("")}
          </div>` : ""}
      </div>`;

    const fill = $app.querySelector(".gauge .fill");
    if (fill) {
      void fill.getBoundingClientRect(); // flush prima di animare
      setTimeout(() => { fill.style.strokeDashoffset = dash; }, 60);
    }

    const bankId = bank.id;
    document.getElementById("again").addEventListener("click", () => viewModes(bankId));
    document.getElementById("go-bank").addEventListener("click", () => viewModes(bankId));
    const rev = document.getElementById("go-review");
    if (rev) rev.addEventListener("click", () => {
      const ids = new Set(Object.keys(bankStore(bankId).wrong));
      const b = BANKS.find(x => x.id === bankId);
      startQuiz(b, "train", shuffle(b.questions.filter(q => ids.has(q.id))), true);
    });
    quiz = null;
  }

  /* ============================ tema & avvio ============================ */
  const $shell = document.getElementById("shell");
  const savedTheme = localStorage.getItem("vvf-theme");
  if (savedTheme) $shell.dataset.theme = savedTheme;
  document.getElementById("btn-theme").addEventListener("click", () => {
    const cur = $shell.dataset.theme === "light" ? "" : "light";
    if (cur) $shell.dataset.theme = cur;
    else $shell.removeAttribute("data-theme");
    localStorage.setItem("vvf-theme", cur);
  });

  document.getElementById("btn-home").addEventListener("click", () => {
    if (quiz && quiz.mode === "exam" && quiz.answers.length &&
        !window.confirm("Vuoi davvero uscire? L'esame in corso andrà perso.")) return;
    stopTimer(); quiz = null; viewHome();
  });

  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }

  viewHome();
})();
