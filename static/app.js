/* =====================================================================
   Lunax Note · Red Moon — frontend
   Vanilla ES2020, no dependencies, works fully offline.
   ===================================================================== */
(() => {
  'use strict';

  /* ------------------------------------------------------------------ *
   * Small helpers
   * ------------------------------------------------------------------ */
  const SVGNS = 'http://www.w3.org/2000/svg';
  const $ = (id) => document.getElementById(id);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function h(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === 'class') e.className = v;
        else if (k === 'text') e.textContent = v;
        else if (k === 'dataset') Object.assign(e.dataset, v);
        else if (k.startsWith('on') && typeof v === 'function') e.addEventListener(k.slice(2), v);
        else e.setAttribute(k, v === true ? '' : String(v));
      }
    }
    for (const c of kids.flat()) {
      if (c === null || c === undefined || c === false) continue;
      e.append(c instanceof Node ? c : String(c));
    }
    return e;
  }

  function icon(name, cls = 'icon') {
    const s = document.createElementNS(SVGNS, 'svg');
    s.setAttribute('class', cls);
    s.setAttribute('aria-hidden', 'true');
    const u = document.createElementNS(SVGNS, 'use');
    u.setAttribute('href', '#i-' + name);
    s.append(u);
    return s;
  }

  const escHtml = (s) => String(s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');

  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

  function fmtMs(ms) {
    const n = Number(ms);
    if (!Number.isFinite(n)) return '';
    if (n < 1000) return `${Math.round(n)}ms`;
    return `${(n / 1000).toFixed(1).replace('.', ',')} sn`;
  }

  function fmtClock(totalSec) {
    const s = Math.max(0, Math.floor(totalSec));
    const hh = Math.floor(s / 3600);
    const mm = Math.floor((s % 3600) / 60);
    const ss = s % 60;
    const p = (n) => String(n).padStart(2, '0');
    return hh > 0 ? `${hh}:${p(mm)}:${p(ss)}` : `${p(mm)}:${p(ss)}`;
  }

  function fmtBytes(n) {
    const b = Number(n) || 0;
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${Math.round(b / 1024)} KB`;
    return `${(b / 1024 / 1024).toFixed(1).replace('.', ',')} MB`;
  }

  const trunc = (s, n = 1500) => {
    if (typeof s !== 'string') return s;
    return s.length > n ? s.slice(0, n) + '\n…(kısaltıldı)' : s;
  };

  const fmtNum = (n) => Number(n || 0).toLocaleString('tr-TR');

  /* localStorage, never throws (private mode, quota, disabled storage) */
  const LS = {
    get(k, d = null) {
      try { const v = localStorage.getItem(k); return v === null ? d : v; } catch { return d; }
    },
    set(k, v) {
      try { localStorage.setItem(k, String(v)); } catch { /* ignore */ }
    },
    del(k) {
      try { localStorage.removeItem(k); } catch { /* ignore */ }
    },
    getJSON(k, d = null) {
      const raw = LS.get(k, null);
      if (raw === null) return d;
      try { return JSON.parse(raw); } catch { return d; }
    },
    setJSON(k, v) { LS.set(k, JSON.stringify(v)); },
    keys() {
      try { return Object.keys(localStorage); } catch { return []; }
    },
  };

  const K = {
    activePack: 'kodlab.activePack',
    activeQ: (p) => `kodlab.activeQuestion.${p}`,
    provider: 'kodlab.provider',
    customCommand: 'kodlab.customCommand',
    model: 'kodlab.model',
    exam: 'kodlab.exam',
    layout: 'kodlab.layout',
    genMode: 'kodlab.genMode',
    genSubject: 'kodlab.genSubject',
    genCount: 'kodlab.genCount',
    genDiff: 'kodlab.genDiff',
    packFilter: 'kodlab.packFilter',
    activeNotebook: 'kodlab.activeNotebook',
    nbTab: 'kodlab.nbTab',
    pomodoro: 'lunax_pomodoro_v1',
    flags: 'lunax_flags_v1',
    code: (p, q) => `kodlab.code.${p}.${q}`,
    codePrefix: (p) => `kodlab.code.${p}.`,
  };

  const PROVIDER_IDS = ['auto', 'claude', 'gemini_api', 'claude_api', 'gemini', 'codex', 'agy', 'custom'];
  const CLI_IDS = ['claude', 'gemini', 'codex', 'agy'];
  const API_IDS = ['gemini_api', 'claude_api'];
  const ENGINE_IDS = ['claude', 'gemini_api', 'claude_api', 'gemini', 'codex', 'agy'];
  const PROVIDER_LABELS = {
    auto: 'Otomatik',
    claude: 'Claude CLI',
    gemini_api: 'Gemini API',
    claude_api: 'Claude API',
    gemini: 'Gemini CLI',
    codex: 'Codex CLI',
    agy: 'Antigravity',
    custom: 'Özel CLI',
  };
  const NB_TABS = ['sources', 'guide', 'flashcards', 'chat'];
  const COACH_MODE_LABELS = { hint: 'İpucu', explain_error: 'Hata açıklaması', review: 'Kod yorumu', explain_mcq: 'Şık açıklaması' };
  const DIFF_CLASS = { kolay: 'tag-green', orta: 'tag-amber', zor: 'tag-red' };
  const MODE_LABELS = { mcq: 'Çoktan Seçmeli', code: 'Kod Yazmalı', mixed: 'Karışık' };
  const PACK_FILTERS = ['all', 'mcq', 'code', 'mixed', 'mine'];
  const GEN_MODES = ['mcq', 'code', 'mixed'];
  const GEN_SUBJECTS = ['auto', 'code', 'math', 'science', 'verbal'];
  const GEN_COUNTS = [3, 5, 8, 10];
  const GEN_DIFFS = ['karışık', 'kolay', 'orta', 'zor'];
  const FC_FILTERS = ['due', 'all', 'pending', 'hard', 'mastered'];
  const QUICK_QUIZ_PACK_ID = 'builtin_00_hizli_quiz';
  const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];

  const providerLabel = (id) => PROVIDER_LABELS[id] || (id ? String(id) : 'AI');


  /* ------------------------------------------------------------------ *
   * DOM references (every id here exists in index.html)
   * ------------------------------------------------------------------ */
  const DOM_IDS = `
    app brandHome appVersion navStudioBtn navNotebooksBtn navNotebooksCount navAnalyticsBtn
    pomodoroPill pomodoroDot pomodoroTime pomodoroPopover pomoModeLabel pomoToggleBtn pomoResetBtn
    globalProgress globalBar globalSolved globalPoints
    providersPill providersDot providersLabel cheatsheetBtn

    studioView heroTitle generateForm dropZone fileInput presetList sourceMeta sourceClearBtn sourceText
    genOpenProviders genProviderPills genCustomHint subjectChips modeCards countChips diffChips genAdvanced
    genTitle genFocus genModel genError genSubmitBtn genLoading genElapsed genLoadingText genCancelBtn
    packsTitle packsCount compressShareBtn importBundleBtn compressFileInput importBundleInput packFilters packGrid

    playerView backToStudioBtn playerPackTitle playerQBadge playerSessionBadge playerSessionText playerFullPackBtn flagBtn examToggle examTimer examTimerText
    finishTestBtn stepper prevQBtn qCounter nextQBtn

    mcqStage mcqBadges mcqTitle mcqPrompt mcqSnippetWrap mcqSnippet mcqOptions mcqKeysHint mcqBanner
    mcqExplain mcqExplainBody mcqCoachBtn mcqCoachMeta mcqCoachBody mcqHint mcqHintBody mcqExamNote
    mcqPrimaryBtn

    codeStage workspace problemPane problemEmpty problemContent problemBadges problemTitle problemPrompt
    trapsBox trapsList examplesBox examplesCode examLockNotice studyAids hintAccordion hintBody
    solutionAccordion solutionCode copySolutionBtn coachBox coachProvider coachOutput coachMeta
    coachClose coachBody splitX ideColumn editorPanel fileBadge fileBadgeText saveStatus saveStatusText
    resetCodeBtn runScratchBtn runTestsBtn editor gutter gutterLines highlight highlightCode codeInput
    splitY consolePanel tabTests testsTabBadge tabScratch consoleStatus testsView testSummary
    testOutput scratchView scratchExtra scratchRunBtn scratchOutput

    resultsView resGrade resModeTag resPackName resScore resCorrect resWrong resBlank resElapsed
    resAccuracyBar resAccuracyText resRetryWrongBtn resRetryFlaggedBtn resAiWeakBtn resRestartBtn resStudioBtn resBreakdown

    notebooksView nbListCount nbNewBtn nbImportNlmBtn nbNewForm nbNewTitle nbNewDesc nbNewCancelBtn
    nbNewCreateBtn nbList nbEmpty nbEmptyNewBtn nbEmptyNlmBtn nbDetail nbDetailHead nbTitle nbDesc nbMeta
    nbGeneratePackBtn nbExportBtn nbDeleteBtn nbTabSources nbTabSourcesCount nbTabGuide nbTabFlashcards
    nbTabFlashcardsCount nbTabChat nbTabChatCount nbPanelSources nbPackBox nbPackSubject nbPackMode nbPackCount
    nbPackDiff nbPackFocus nbPackGenBtn nbPackLoading nbPackElapsed nbPackCancelBtn nbPackError
    nbCompressShareBtn nbDropZone nbFileInput nbUrlForm nbUrlInput nbUrlAddBtn nbPresetList nbTextForm nbTextName
    nbTextInput nbTextAddBtn nbSourcesSummary nbSourcesList nbPanelGuide nbGuideGenBtn nbGuideCopyBtn
    nbGuideMeta nbGuideError nbGuideLoading nbGuideElapsed nbGuideEmpty nbGuideBody nbPanelFlashcards
    nbFcCount nbFcGenBtn nbFcFilters nbFcMeta nbFcError nbFcLoading nbFcElapsed nbFcProgressWrap
    nbFcMasteryText nbFcMasteryBar nbFcEmpty nbFcDeck nbFcTopic nbFcStatusTag nbFcBoxTag nbFcDueTag nbFcDueText nbFcCounter nbFcCard
    nbFcFront nbFcBack nbFcPrevBtn fcHardBtn fcMedBtn fcEasyBtn nbFcNextBtn nbFcDots nbFcDone nbFcDoneStats
    nbFcRestartBtn nbFcHardOnlyBtn nbFcDueBtn nbFcDueBtnText nbFcResetSrsBtn nbPanelChat
    nbChatStarters nbChatMessages nbChatEmpty nbChatForm nbChatInput nbChatSendBtn

    analyticsView analyticsRefreshBtn statStreak statStreakSub statAccuracy statAccuracySub
    statFocusMins statFocusSub statFlashcards statFlashcardsSub analyticsChart
    analyticsWeakBox analyticsWeakDesc analyticsWeakTags analyticsPracticeWeakBtn analyticsRemedialBtn analyticsQuickQuizBtn analyticsTopics

    providersModal providersTitle providersRefreshBtn defaultProviderGroup providersList
    credentialsForm credsGcloudBadge credGeminiKey credGeminiStatus credGeminiClear
    credAnthropicKey credAnthropicStatus credAnthropicClear credOpenaiKey credOpenaiStatus credOpenaiClear
    credGcpProject credGcpStatus credGcpClear credNlmToken credNlmStatus credNlmClear
    credsSaveBtn credsStatusMsg customCommandInput defaultModelInput lanHostBadge lanUrlsList

    nlmModal nlmTitle nlmCloudRefreshBtn nlmCloudBadge nlmOpenCredsBtn nlmCloudReason nlmCloudList
    nlmSetupSteps nlmManualForm nlmManualTitle nlmManualText nlmManualError nlmManualSubmitBtn
    nlmTakeoutDrop nlmTakeoutInput nlmTakeoutBtn nlmTakeoutStatus nlmTakeoutError

    confirmModal confirmTitle confirmText confirmCancel confirmOk
    drawerBackdrop cheatsheetDrawer cheatsheetTitle cheatsheetTitleText cheatsheetRefresh
    cheatsheetClose cheatsheetBody toasts
    importConfirmModal importConfirmPackTitle importConfirmTotal importConfirmCode importConfirmMcq importConfirmWarn
    importConfirmRiskWrap importConfirmRisky importConfirmCancel importConfirmOk
    lanAuthModal lanAuthMsg lanAuthForm lanAuthTokenInput lanAuthRemember lanAuthForgetBtn lanAuthConnectBtn
  `.trim().split(/\s+/);

  const D = {};
  for (const id of DOM_IDS) {
    D[id] = $(id);
    if (!D[id]) console.warn(`[Lunax Note] #${id} bulunamadı`);
  }

  /* ------------------------------------------------------------------ *
   * State
   * ------------------------------------------------------------------ */
  const storedProvider = LS.get(K.provider, 'auto');
  const storedGenMode = LS.get(K.genMode, 'mixed');
  const storedGenSubject = LS.get(K.genSubject, 'auto');
  const storedGenCount = parseInt(LS.get(K.genCount, '5'), 10);
  const storedGenDiff = LS.get(K.genDiff, 'karışık');
  const storedPackFilter = LS.get(K.packFilter, 'all');
  const storedNbTab = LS.get(K.nbTab, 'sources');
  const storedFlags = LS.getJSON(K.flags, {});
  const state = {
    view: 'studio',
    providers: [],
    credentials: null,
    networkInfo: null,
    presets: [],
    packs: [],
    packCache: {},          // packId -> { pack, progress }
    packId: null,
    pack: null,
    progress: {},           // qid -> progress entry (same object as packCache[packId].progress)
    qid: null,
    session: null,          // { packId, ids: string[] | null, startedAt }
    mcqUI: {},              // `${packId}/${qid}` -> { selected, checked, result }
    mcqBusy: false,
    mcqCoachBusy: false,
    mcqCoachToken: 0,
    lastReport: null,       // results-view payload
    finishing: false,
    packFilter: PACK_FILTERS.includes(storedPackFilter) ? storedPackFilter : 'all',
    genMode: GEN_MODES.includes(storedGenMode) ? storedGenMode : 'mixed',
    genSubject: GEN_SUBJECTS.includes(storedGenSubject) ? storedGenSubject : 'auto',
    genCount: GEN_COUNTS.includes(storedGenCount) ? storedGenCount : 5,
    genDiff: GEN_DIFFS.includes(storedGenDiff) ? storedGenDiff : 'karışık',
    lastResults: {},        // `${packId}/${qid}` -> run-tests response
    provider: PROVIDER_IDS.includes(storedProvider) ? storedProvider : 'auto',
    customCommand: LS.get(K.customCommand, '') || '',
    model: LS.get(K.model, '') || '',
    exam: null,             // { packId, packTitle, startedAt, durationMs, solved, tried, answers }
    examTimer: null,
    saveTimer: null,
    savePending: null,      // { packId, qid, code }
    running: false,
    scratchRunning: false,
    coachBusy: false,
    coachToken: 0,
    genBusy: false,
    genAbort: null,
    genTimer: null,
    genSourceFilename: '',
    genSourceMeta: '',
    presetsLoaded: false,
    cheatsheetLoaded: false,
    confirmResolve: null,
    modalStack: [],
    lastFocus: [],
    gutterCount: 0,
    activeLine: -1,
    errLine: -1,
    renderQueued: false,
    selectSeq: 0,
    // v3 · Notebooks
    notebooks: [],
    notebooksLoaded: false,
    activeNotebookId: LS.get(K.activeNotebook, null),
    activeNotebook: null,
    nbTab: NB_TABS.includes(storedNbTab) ? storedNbTab : 'sources',
    nbFcIndex: 0,
    nbFcFlipped: false,
    nbFcDone: false,
    lanAuthOpenedAt: 0,
    drawerOpener: null,
    editorEscArmed: false,
    nbFcFilter: 'all',
    nbBusy: { source: false, guide: false, flashcards: false, chat: false, pack: false },
    nbTimers: { guide: null, flashcards: null, pack: null },
    nbPackAbort: null,
    nbSelectSeq: 0,
    // v3.1 · Flags, Pomodoro, Analytics, Transfer
    flags: storedFlags && typeof storedFlags === 'object' && !Array.isArray(storedFlags) ? storedFlags : {},
    pomodoro: { modeMins: 25, isBreak: false, remainingSec: 25 * 60, running: false, endTs: null },
    pomoTimer: null,
    pomoOpen: false,
    analytics: null,
    analyticsLoading: false,
    compressBusy: false,
    importBusy: false,
    pendingImportFile: null,
    analyticsWeakIds: [],
    nbFcOrder: null,
    nbFcResetBusy: false,
  };

  const resultKey = (p, q) => `${p}/${q}`;


  /* ------------------------------------------------------------------ *
   * v3.2 · LAN pairing token
   *   #token=… / #ide&token=… (yeni) veya ?token=… (eski) → depolama → X-Lunax-Token
   *   "Bu cihazda hatırla" → localStorage, aksi hâlde sessionStorage.
   * ------------------------------------------------------------------ */
  const LAN_TOKEN_KEY = 'lunax_lan_token';
  const LAN_TOKEN_PERSIST_KEY = 'lunax_lan_token_persist';

  function readStore(store, key) {
    try { return (store.getItem(key) || '').trim(); } catch { return ''; }
  }

  function getLanToken() {
    return readStore(window.localStorage, LAN_TOKEN_PERSIST_KEY) || readStore(window.sessionStorage, LAN_TOKEN_KEY);
  }

  function hasPersistedLanToken() {
    return !!readStore(window.localStorage, LAN_TOKEN_PERSIST_KEY);
  }

  function setLanToken(token, remember) {
    const t = String(token || '').trim();
    try {
      if (remember) {
        localStorage.setItem(LAN_TOKEN_PERSIST_KEY, t);
        sessionStorage.removeItem(LAN_TOKEN_KEY);
      } else {
        sessionStorage.setItem(LAN_TOKEN_KEY, t);
        localStorage.removeItem(LAN_TOKEN_PERSIST_KEY);
      }
    } catch { /* storage unavailable */ }
  }

  function forgetLanToken() {
    try { localStorage.removeItem(LAN_TOKEN_PERSIST_KEY); } catch { /* ignore */ }
    try { sessionStorage.removeItem(LAN_TOKEN_KEY); } catch { /* ignore */ }
  }

  // Açılışta URL'deki token'ı yakala, adresten sil; görünüm hedefini (#ide, #notebooks…) koru.
  const INITIAL_HASH_VIEW = (function captureLanTokenFromUrl() {
    let token = '';
    let view = '';
    let search = window.location.search;
    let hash = window.location.hash;
    try {
      const params = new URLSearchParams(search);
      const qt = (params.get('token') || '').trim();
      if (params.has('token')) {
        params.delete('token');
        const qs = params.toString();
        search = qs ? `?${qs}` : '';
      }
      if (qt) token = qt;
    } catch { /* ignore */ }
    const rawHash = hash.replace(/^#/, '');
    if (rawHash) {
      const keep = [];
      for (const part of rawHash.split('&')) {
        if (!part) continue;
        if (/^token=/i.test(part)) {
          let v = part.slice(part.indexOf('=') + 1);
          try { v = decodeURIComponent(v); } catch { /* keep raw */ }
          if (v.trim()) token = v.trim();
          continue;
        }
        keep.push(part);
        if (!view && !part.includes('=')) view = part.toLowerCase();
      }
      hash = keep.length ? `#${keep.join('&')}` : '';
    }
    if (token) {
      // Mevcut "hatırla" tercihi korunur: kalıcı token varsa onu günceller.
      setLanToken(token, hasPersistedLanToken());
    }
    if (search !== window.location.search || hash !== window.location.hash) {
      try { history.replaceState(null, '', window.location.pathname + search + hash); } catch { /* ignore */ }
    }
    return view;
  })();

  function withLanToken(headers = {}) {
    const t = getLanToken();
    if (t) headers['X-Lunax-Token'] = t;
    return headers;
  }

  /* ------------------------------------------------------------------ *
   * API
   * ------------------------------------------------------------------ */
  async function api(path, { method = 'GET', body, signal, keepalive } = {}) {
    const init = { method, signal, keepalive, headers: withLanToken({ Accept: 'application/json' }) };
    if (body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(path, init);
    } catch (err) {
      if (err && err.name === 'AbortError') return { ok: false, aborted: true, error: 'İptal edildi.' };
      return { ok: false, network: true, error: 'Sunucuya ulaşılamadı. Lunax Note sunucusu çalışıyor mu?' };
    }
    let data = null;
    try {
      const text = await res.text();
      data = text ? JSON.parse(text) : null;
    } catch (err) {
      if (err && err.name === 'AbortError') return { ok: false, aborted: true, error: 'İptal edildi.' };
      data = null;
    }
    if (res.status === 401) {
      const code = data && typeof data === 'object' ? String(data.code || '') : '';
      handleLanUnauthorized(code);
      return {
        ...(data && typeof data === 'object' && !Array.isArray(data) ? data : {}),
        ok: false,
        status: 401,
        code: code || 'lan_token_required',
        error: (data && data.error) || 'Bu cihazın erişim kodu yok veya geçersiz.',
      };
    }
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      return { ok: false, status: res.status, error: res.ok ? 'Sunucudan geçersiz yanıt geldi.' : `Sunucu hatası (HTTP ${res.status}).` };
    }
    if (!res.ok) {
      if (data.ok !== false) data.ok = false;
      if (!data.error) data.error = data.message || `Sunucu hatası (HTTP ${res.status}).`;
    }
    data.status = res.status;
    return data;
  }

  /* ------------------------------------------------------------------ *
   * v3.1 · Auto-Gzip Binary Uploader & File Transfer Helpers
   * ------------------------------------------------------------------ */
  const MAX_UPLOAD_BYTES = 150 * 1024 * 1024;

  async function uploadFileAutoGzipRaw(url, file, extraHeaders = {}) {
    if (!file) throw new Error('Dosya seçilmedi.');
    if (file.size > MAX_UPLOAD_BYTES) {
      throw new Error('Dosya 150 MB sınırını aşıyor.');
    }
    let body = file;
    const headers = withLanToken({
      'Content-Type': 'application/octet-stream',
      'X-Filename': encodeURIComponent(file.name || 'dosya'),
      ...extraHeaders,
    });
    if (file.size > 2 * 1024 * 1024 && typeof CompressionStream === 'function') {
      let dismissZipToast = null;
      if (file.size > 10 * 1024 * 1024) {
        dismissZipToast = toast('info', 'Dosya sıkıştırılıyor (gzip)…', `${file.name} (${fmtBytes(file.size)})`, { timeout: 0 });
      }
      try {
        const gzBlob = await new Response(file.stream().pipeThrough(new CompressionStream('gzip'))).blob();
        if (gzBlob.size < file.size) {
          body = gzBlob;
          headers['Content-Encoding'] = 'gzip';
          toast('info', 'Otomatik gzip sıkıştırma', `${fmtBytes(file.size)} → ${fmtBytes(gzBlob.size)}`, { timeout: 3000 });
        }
      } catch {
        // Fallback to uncompressed upload if CompressionStream fails.
      } finally {
        if (dismissZipToast) dismissZipToast();
      }
    }
    try {
      return await fetch(url, { method: 'POST', headers, body });
    } catch {
      throw new Error('Sunucuya ulaşılamadı. Lunax Note sunucusu çalışıyor mu?');
    }
  }

  async function uploadFileAutoGzip(url, file, extraHeaders = {}, { rawResponse = false } = {}) {
    if (rawResponse) return uploadFileAutoGzipRaw(url, file, extraHeaders);
    let res;
    try {
      res = await uploadFileAutoGzipRaw(url, file, extraHeaders);
    } catch (err) {
      return { ok: false, error: (err && err.message) || 'Dosya yüklenemedi.' };
    }
    if (res.status === 401) handleLanUnauthorized('');
    let data = null;
    try {
      const text = await res.text();
      data = text ? JSON.parse(text) : null;
    } catch {
      data = null;
    }
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      return { ok: false, status: res.status, error: res.ok ? 'Sunucudan geçersiz yanıt geldi.' : `Sunucu hatası (HTTP ${res.status}).` };
    }
    if (!res.ok) {
      if (data.ok !== false) data.ok = false;
      if (!data.error) data.error = data.message || `Sunucu hatası (HTTP ${res.status}).`;
    }
    data.status = res.status;
    return data;
  }

  function filenameFromDisposition(header, fallback) {
    if (header) {
      const utf8 = header.match(/filename\*\s*=\s*UTF-8''([^;\r\n]+)/i);
      if (utf8 && utf8[1]) {
        try { return decodeURIComponent(utf8[1].trim().replace(/^"|"$/g, '')); } catch { /* ignore */ }
      }
      const basic = header.match(/filename\s*=\s*"([^"]+)"/i) || header.match(/filename\s*=\s*([^;\r\n]+)/i);
      if (basic && basic[1]) return basic[1].trim().replace(/^"|"$/g, '');
    }
    return fallback;
  }

  function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = h('a', { href: url, download: filename || 'lunax-export.zip', style: 'display:none' });
    document.body.append(a);
    a.click();
    // Büyük dosyalarda tarayıcı indirmeyi geç başlatabilir; URL'yi erken iptal etme.
    setTimeout(() => { a.remove(); URL.revokeObjectURL(url); }, 60000);
  }

  async function downloadUrl(url, fallbackFilename) {
    try {
      const res = await fetch(url, { headers: withLanToken({}) });
      if (res.status === 401) handleLanUnauthorized('');
      if (!res.ok) {
        let errMsg = `İndirme başarısız (HTTP ${res.status}).`;
        try {
          const j = await res.json();
          if (j && j.error) errMsg = j.error;
        } catch { /* ignore */ }
        toast('error', 'Dışa aktarılamadı', errMsg);
        return false;
      }
      const blob = await res.blob();
      const fname = filenameFromDisposition(res.headers.get('Content-Disposition'), fallbackFilename);
      triggerBlobDownload(blob, fname);
      toast('success', 'İndirme başlatıldı', fname, { timeout: 2600 });
      return true;
    } catch {
      toast('error', 'Sunucuya ulaşılamadı', 'Dosya indirilemedi.');
      return false;
    }
  }

  function formatExtractMeta(meta) {
    if (!meta || typeof meta !== 'object') return '';
    const parts = [];
    if (Number(meta.slides) > 0) parts.push(`${fmtNum(meta.slides)} slayt`);
    if (Number(meta.pages) > 0) parts.push(`${fmtNum(meta.pages)} sayfa`);
    const filesN = Number(meta.files_count ?? meta.file_count ?? (Array.isArray(meta.files) ? meta.files.length : (meta.entries ?? 0))) || 0;
    if (filesN > 0) parts.push(`${fmtNum(filesN)} dosya (.zip)`);
    if (Number(meta.sheets) > 0) parts.push(`${fmtNum(meta.sheets)} tablo`);
    if (!parts.length && Number(meta.paragraphs) > 0) parts.push(`${fmtNum(meta.paragraphs)} paragraf`);
    return parts.join(' · ');
  }

  async function compressAndShareFile(file) {
    if (!file || state.compressBusy) return;
    state.compressBusy = true;
    setRunBusy(D.compressShareBtn, true);
    if (D.nbCompressShareBtn) setRunBusy(D.nbCompressShareBtn, true);
    const dismissPending = toast('info', 'Dosya sıkıştırılıyor…', `${file.name} (${fmtBytes(file.size)})`, { timeout: 0 });
    try {
      const res = await uploadFileAutoGzipRaw('/api/compress-file?target_mb=18', file);
      if (!res.ok) {
        let msg = `Sıkıştırma başarısız (HTTP ${res.status}).`;
        try {
          const j = await res.json();
          if (j && j.error) msg = j.error;
        } catch { /* ignore */ }
        toast('error', 'Dosya sıkıştırılamadı', msg);
        return;
      }
      const blob = await res.blob();
      const fallbackName = `${file.name.replace(/\.[^.]+$/, '') || 'dosya'}.zip`;
      const fname = filenameFromDisposition(res.headers.get('Content-Disposition'), fallbackName);
      const origBytes = Number(res.headers.get('X-Original-Bytes')) || file.size;
      const outBytes = Number(res.headers.get('X-Output-Bytes')) || blob.size;
      const method = res.headers.get('X-Compression-Method') || '';
      const underLimit = res.headers.get('X-Under-Limit');
      triggerBlobDownload(blob, fname);
      const limitNote = underLimit === 'false' ? ' (18 MB hedefinin biraz üstünde kaldı)' : '';
      toast('success', 'Hazır!',
        `${fmtBytes(origBytes)} → ${fmtBytes(outBytes)} küçültüldü${method ? ` [${method}]` : ''} (${fname} indirildi, WhatsApp/Discord'da paylaşabilirsin)${limitNote}`,
        { timeout: 6500 });
    } catch (err) {
      toast('error', 'Dosya sıkıştırılamadı', (err && err.message) || 'Bilinmeyen hata.');
    } finally {
      dismissPending();
      state.compressBusy = false;
      setRunBusy(D.compressShareBtn, false);
      if (D.nbCompressShareBtn) setRunBusy(D.nbCompressShareBtn, false);
      D.compressFileInput.value = '';
    }
  }

  function showImportConfirm(file, r) {
    const pv = (r && typeof r.preview === 'object' && r.preview) || {};
    const warn = Array.isArray(r && r.warnings) ? r.warnings.find((w) => w && w.code === 'runs_code') : null;
    const total = Number(pv.question_count) || 0;
    const code = Number(pv.code_question_count) || (warn ? Number(warn.count) || 0 : 0);
    const mcq = Number(pv.mcq_question_count) || 0;
    state.pendingImportFile = file;
    D.importConfirmPackTitle.textContent = String(pv.title || file.name || 'Adsız paket');
    D.importConfirmTotal.textContent = `${fmtNum(total)} soru`;
    D.importConfirmCode.textContent = `${fmtNum(code)} kod sorusu`;
    D.importConfirmMcq.textContent = `${fmtNum(mcq)} çoktan seçmeli`;
    const risky = Array.isArray(pv.risky_calls) ? [...new Set(pv.risky_calls.map((x) => String(x || '').trim()).filter(Boolean))] : [];
    D.importConfirmRiskWrap.hidden = !risky.length;
    D.importConfirmRisky.replaceChildren(...risky.slice(0, 24).map((name) => h('code', { class: 'tag tag-red mono' }, name)));
    openModal('importConfirmModal');
  }

  async function confirmPendingImport() {
    const file = state.pendingImportFile;
    if (!file) { closeModal('importConfirmModal'); return; }
    state.pendingImportFile = null;
    closeModal('importConfirmModal');
    await importBundleFile(file, { confirmed: true });
  }

  async function importBundleFile(file, { confirmed = false } = {}) {
    if (!file || state.importBusy) return;
    state.importBusy = true;
    setRunBusy(D.importBundleBtn, true);
    try {
      const r = await uploadFileAutoGzip(confirmed ? '/api/import/bundle?confirm=1' : '/api/import/bundle', file);
      if (r && r.needs_confirmation === true && !confirmed) {
        showImportConfirm(file, r);
        return;
      }
      if (!r.ok) {
        toast('error', 'İçe aktarılamadı', r.error || 'Geçersiz .lunax.zip veya .json dosyası.');
        return;
      }
      const item = r.item || {};
      if (r.kind === 'pack') {
        state.packFilter = 'all';
        LS.set(K.packFilter, 'all');
        await loadPacks();
        if (item.id) {
          const card = D.packGrid.querySelector(`[data-pack-id="${CSS.escape(item.id)}"]`);
          if (card) {
            card.classList.add('is-imported');
            card.scrollIntoView({ behavior: 'smooth', block: 'center' });
            setTimeout(() => card.classList.remove('is-imported'), 3200);
          }
        }
        toast('success', 'Paket içe aktarıldı', item.title || file.name, {
          timeout: 5500,
          action: item.id ? { label: 'Hemen Aç', run: () => openPack(item.id, { fresh: true }) } : null,
        });
      } else if (r.kind === 'notebook') {
        await loadNotebooks({ selectId: item.id || null });
        if (state.view !== 'notebooks') showView('notebooks');
        if (item.id) await selectNotebook(item.id);
        toast('success', 'Defter içe aktarıldı', item.title || file.name, { timeout: 4500 });
      } else {
        await loadPacks();
        await loadNotebooks();
        toast('success', 'İçe aktarıldı', file.name, { timeout: 3200 });
      }
    } finally {
      state.importBusy = false;
      setRunBusy(D.importBundleBtn, false);
      D.importBundleInput.value = '';
    }
  }

  /* ------------------------------------------------------------------ *
   * Toasts
   * ------------------------------------------------------------------ */
  const TOAST_ICONS = { success: 'check', error: 'alert', warn: 'alert', info: 'spark', celebrate: 'trophy' };

  function toast(type, title, msg = '', { timeout = 4200, action = null } = {}) {
    const t = h('div', { class: `toast ${type}`, role: type === 'error' ? 'alert' : 'status' });
    const body = h('div', { class: 'toast-body' }, h('div', { class: 'toast-title' }, title));
    if (msg) body.append(h('div', { class: 'toast-msg' }, msg));
    let timer = null;
    const dismiss = () => {
      if (!t.isConnected || t.classList.contains('leaving')) return;
      clearTimeout(timer);
      t.classList.add('leaving');
      setTimeout(() => t.remove(), 220);
    };
    if (action) {
      const b = h('button', { class: 'link-btn inline', type: 'button' }, action.label);
      b.addEventListener('click', () => { dismiss(); action.run(); });
      body.append(h('div', { style: 'margin-top:4px' }, b));
    }
    const x = h('button', { class: 'icon-btn', type: 'button', 'aria-label': 'Kapat' }, icon('close'));
    x.addEventListener('click', dismiss);
    t.append(icon(TOAST_ICONS[type] || 'spark'), body, x);
    D.toasts.append(t);
    while (D.toasts.children.length > 5) D.toasts.firstElementChild.remove();
    if (timeout > 0) {
      timer = setTimeout(dismiss, timeout);
      t.addEventListener('mouseenter', () => clearTimeout(timer));
      t.addEventListener('mouseleave', () => { timer = setTimeout(dismiss, 1800); });
    }
    return dismiss;
  }

  function legacyCopy(text) {
    const prevFocus = document.activeElement;
    const el = h('textarea', { style: 'position:fixed;left:-9999px;top:0;opacity:0', readonly: true, 'aria-hidden': 'true' });
    el.value = String(text);
    document.body.append(el);
    let ok = false;
    try {
      el.focus({ preventScroll: true });
      el.select();
      el.setSelectionRange(0, el.value.length);
      ok = !!document.execCommand('copy');
    } catch { ok = false; }
    el.remove();
    if (prevFocus && prevFocus.isConnected && typeof prevFocus.focus === 'function') {
      try { prevFocus.focus({ preventScroll: true }); } catch { /* ignore */ }
    }
    return ok;
  }

  async function copyText(text) {
    let ok = false;
    // http:// LAN adreslerinde navigator.clipboard ya yoktur ya da reddeder → gizli textarea yedeği.
    if (navigator.clipboard && window.isSecureContext) {
      try { await navigator.clipboard.writeText(String(text)); ok = true; } catch { ok = false; }
    }
    if (!ok) ok = legacyCopy(text);
    if (ok) toast('success', 'Kopyalandı', '', { timeout: 1600 });
    else toast('error', 'Kopyalanamadı', 'Tarayıcı panoya erişime izin vermedi. Metni seçip elle kopyala.');
    return ok;
  }

  /* ------------------------------------------------------------------ *
   * Python syntax highlighter (escaped output; the only innerHTML sink)
   * ------------------------------------------------------------------ */
  const PY_KEYWORDS = new Set([
    'def', 'return', 'if', 'elif', 'else', 'for', 'while', 'in', 'not', 'and', 'or',
    'import', 'from', 'as', 'class', 'try', 'except', 'with', 'lambda', 'yield', 'pass',
    'break', 'continue', 'global', 'assert', 'is', 'raise', 'finally', 'del', 'nonlocal',
    'async', 'await', 'match', 'case',
  ]);
  const PY_SOFT_KEYWORDS = new Set(['match', 'case']);
  const PY_CONSTS = new Set(['True', 'False', 'None']);
  const PY_BUILTINS = new Set([
    'print', 'len', 'range', 'int', 'str', 'float', 'list', 'dict', 'set', 'tuple', 'input',
    'open', 'sum', 'min', 'max', 'abs', 'sorted', 'enumerate', 'zip', 'map', 'filter',
    'isinstance', 'type', 'round', 'any', 'all', 'reversed', 'bool', 'chr', 'ord', 'super',
    'object', 'repr', 'hasattr', 'getattr', 'setattr', 'iter', 'next', 'divmod', 'pow',
    'format', 'id', 'hex', 'bin', 'oct', 'frozenset', 'bytes', 'callable', 'vars', 'dir',
    'help', 'hash', 'slice', 'property', 'staticmethod', 'classmethod', 'issubclass',
    'Exception', 'BaseException', 'ValueError', 'TypeError', 'KeyError', 'IndexError',
    'ZeroDivisionError', 'StopIteration', 'AttributeError', 'NameError', 'RuntimeError',
    'NotImplementedError', 'FileNotFoundError', 'ArithmeticError', 'OSError', 'IOError',
    'AssertionError', 'RecursionError', 'OverflowError', 'ImportError', 'ModuleNotFoundError',
    'UnicodeDecodeError', 'LookupError', 'PermissionError', 'KeyboardInterrupt',
  ]);
  // groups: 1 comment, 2 triple string, 3 string, 4 decorator, 5 number, 6 identifier, 7 operator/punct
  const PY_TOKEN_RE = new RegExp([
    '(#[^\\n]*)',
    "((?:[rRbBuUfF]{1,2})?(?:'''[\\s\\S]*?(?:'''|$)|\"\"\"[\\s\\S]*?(?:\"\"\"|$)))",
    "((?:[rRbBuUfF]{1,2})?(?:'(?:\\\\.|[^'\\\\\\n])*'?|\"(?:\\\\.|[^\"\\\\\\n])*\"?))",
    '(@[\\p{L}_][\\p{L}\\p{N}_.]*)',
    '(\\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|\\d[\\d_]*(?:\\.[\\d_]*)?(?:[eE][+-]?\\d+)?[jJ]?)|\\.\\d[\\d_]*(?:[eE][+-]?\\d+)?[jJ]?)',
    '([\\p{L}_][\\p{L}\\p{N}_]*)',
    '([-+*/%=<>!&|^~]+|[()[\\]{}:,.;])',
  ].join('|'), 'gu');

  function highlightPython(src) {
    const text = String(src);
    const re = PY_TOKEN_RE;
    re.lastIndex = 0;
    let out = '';
    let last = 0;
    let prevWord = '';
    let prevTok = '';
    let m;
    while ((m = re.exec(text)) !== null) {
      const tok = m[0];
      if (tok.length === 0) { re.lastIndex++; continue; }
      if (m.index > last) out += escHtml(text.slice(last, m.index));
      let cls = null;
      let word = '';
      if (m[1] !== undefined) cls = 'com';
      else if (m[2] !== undefined || m[3] !== undefined) cls = 'str';
      else if (m[4] !== undefined) cls = 'dec';
      else if (m[5] !== undefined) cls = 'num';
      else if (m[6] !== undefined) {
        word = tok;
        const afterDot = prevTok === '.';
        const rest = text.slice(re.lastIndex, re.lastIndex + 40);
        const isCall = /^\s*\(/.test(rest);
        if (prevWord === 'def') cls = 'fn';
        else if (prevWord === 'class') cls = 'cls';
        else if (PY_CONSTS.has(tok)) cls = 'const';
        else if (PY_KEYWORDS.has(tok) && !afterDot) {
          // match/case are soft keywords; only colour them at line start
          if (PY_SOFT_KEYWORDS.has(tok)) {
            const lineStart = text.lastIndexOf('\n', m.index - 1) + 1;
            cls = /^\s*$/.test(text.slice(lineStart, m.index)) && !isCall && !/^\s*[=.,)\]]/.test(rest) ? 'kw' : (isCall ? 'call' : null);
          } else cls = 'kw';
        } else if (tok === 'self' || tok === 'cls') cls = 'self';
        else if (PY_BUILTINS.has(tok) && !afterDot) cls = 'bi';
        else if (isCall) cls = 'call';
      } else cls = 'op';
      out += cls ? `<span class="tok-${cls}">${escHtml(tok)}</span>` : escHtml(tok);
      last = m.index + tok.length;
      if (m[1] === undefined) { prevWord = word; prevTok = tok; }
    }
    if (last < text.length) out += escHtml(text.slice(last));
    return out;
  }

  const PY_LANGS = new Set(['', 'python', 'py', 'python3', 'py3', 'pycon', 'ipython']);

  /* ------------------------------------------------------------------ *
   * Safe markdown → DOM (createElement + textContent only)
   * ------------------------------------------------------------------ */
  const INLINE_RE = new RegExp([
    '(`+)([^`]|[^`][\\s\\S]*?[^`])\\1(?!`)',                                   // 1,2 code span
    '\\[([^\\]\\n]+)\\]\\((https?:\\/\\/[^\\s)]+)\\)',                          // 3,4 link
    '(?<![\\w*])\\*\\*(?!\\s)([^\\n]+?)(?<!\\s)\\*\\*(?![\\w*])',              // 5 bold
    '(?<![\\w*])\\*(?![\\s*])([^*\\n]+?)(?<![\\s*])\\*(?![\\w*])',             // 6 italic
    '~~(?!\\s)([^\\n]+?)(?<!\\s)~~',                                           // 7 strike
    '(https?:\\/\\/[^\\s<>()`]+[^\\s<>()`.,;:!?\'"])',                          // 8 bare url
  ].join('|'), 'g');

  function appendInline(parent, text) {
    const src = String(text);
    const re = new RegExp(INLINE_RE.source, 'g');
    let last = 0;
    let m;
    while ((m = re.exec(src)) !== null) {
      if (m[0].length === 0) { re.lastIndex++; continue; }
      if (m.index > last) parent.append(document.createTextNode(src.slice(last, m.index)));
      if (m[1] !== undefined) {
        let code = m[2];
        if (code.length > 2 && code.startsWith(' ') && code.endsWith(' ')) code = code.slice(1, -1);
        parent.append(h('code', { class: 'inline-code' }, code));
      } else if (m[3] !== undefined) {
        parent.append(h('a', { href: m[4], target: '_blank', rel: 'noopener noreferrer' }, m[3]));
      } else if (m[5] !== undefined) {
        const s = h('strong');
        appendInline(s, m[5]);
        parent.append(s);
      } else if (m[6] !== undefined) {
        const s = h('em');
        appendInline(s, m[6]);
        parent.append(s);
      } else if (m[7] !== undefined) {
        const s = h('del');
        appendInline(s, m[7]);
        parent.append(s);
      } else if (m[8] !== undefined) {
        parent.append(h('a', { href: m[8], target: '_blank', rel: 'noopener noreferrer' }, m[8]));
      }
      last = m.index + m[0].length;
    }
    if (last < src.length) parent.append(document.createTextNode(src.slice(last)));
  }

  function codeBlock(code, lang = '') {
    const l = String(lang || '').toLowerCase();
    const pre = h('pre', { class: 'code-block mono' });
    const c = h('code');
    if (PY_LANGS.has(l)) c.innerHTML = highlightPython(code);
    else c.textContent = code;
    pre.append(c);
    const btn = h('button', { class: 'icon-btn code-copy', type: 'button', title: 'Kopyala', 'aria-label': 'Kodu kopyala' }, icon('copy'));
    btn.addEventListener('click', () => copyText(code));
    const wrap = h('div', { class: 'code-wrap' }, pre, btn);
    if (l && !PY_LANGS.has(l)) wrap.append(h('span', { class: 'code-lang' }, l));
    return wrap;
  }

  function splitTableRow(row) {
    let s = row.trim();
    if (s.startsWith('|')) s = s.slice(1);
    if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1);
    const cells = [];
    let cur = '';
    let inCode = false;
    for (let i = 0; i < s.length; i++) {
      const ch = s[i];
      if (ch === '\\' && s[i + 1] === '|') { cur += '|'; i++; continue; }
      if (ch === '`') inCode = !inCode;
      if (ch === '|' && !inCode) { cells.push(cur.trim()); cur = ''; continue; }
      cur += ch;
    }
    cells.push(cur.trim());
    return cells;
  }

  const LIST_RE = /^(\s*)([-*+]|\d{1,3}[.)])\s+(.*)$/;
  const TABLE_SEP_RE = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;
  const FENCE_RE = /^\s*(```+|~~~+)\s*([\w+#.-]*)\s*$/;

  function parseList(lines, start) {
    const stack = [];
    let top = null;
    let i = start;
    const mkList = (ordered, n) => {
      const l = h(ordered ? 'ol' : 'ul');
      if (ordered && n !== 1) l.setAttribute('start', String(n));
      return l;
    };
    while (i < lines.length) {
      const line = lines[i];
      const m = line.match(LIST_RE);
      if (!m) {
        if (!line.trim()) {
          const nx = lines[i + 1];
          if (nx !== undefined && LIST_RE.test(nx)) { i++; continue; }
          break;
        }
        if (/^\s{2,}\S/.test(line) && stack.length && stack[stack.length - 1].lastLi) {
          const li = stack[stack.length - 1].lastLi;
          li.append(h('br'));
          appendInline(li, line.trim());
          i++;
          continue;
        }
        break;
      }
      const indent = m[1].replace(/\t/g, '    ').length;
      const ordered = /\d/.test(m[2]);
      while (stack.length && indent < stack[stack.length - 1].indent) stack.pop();
      let cur = stack[stack.length - 1];
      if (!cur) {
        if (!top) top = mkList(ordered, ordered ? parseInt(m[2], 10) : 1);
        cur = { indent, list: top, lastLi: null };
        stack.push(cur);
      } else if (indent > cur.indent && cur.lastLi) {
        const nested = mkList(ordered, ordered ? parseInt(m[2], 10) : 1);
        cur.lastLi.append(nested);
        cur = { indent, list: nested, lastLi: null };
        stack.push(cur);
      }
      const li = h('li');
      appendInline(li, m[3]);
      cur.list.append(li);
      cur.lastLi = li;
      i++;
    }
    return [top, i];
  }

  function mdBlocks(src) {
    const lines = String(src || '').replace(/\r\n?/g, '\n').split('\n');
    const out = [];
    let para = [];
    const flushPara = () => {
      if (!para.length) return;
      const p = h('p');
      para.forEach((l, idx) => {
        if (idx) p.append(h('br'));
        appendInline(p, l);
      });
      out.push(p);
      para = [];
    };
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];

      const fm = line.match(FENCE_RE);
      if (fm) {
        flushPara();
        const fence = fm[1];
        const buf = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith(fence)) { buf.push(lines[i]); i++; }
        i++; // closing fence (or EOF)
        // drop common indentation (fences inside list items)
        const ind = Math.min(...buf.filter((l) => l.trim()).map((l) => l.match(/^ */)[0].length), Infinity);
        const body = Number.isFinite(ind) && ind > 0 ? buf.map((l) => l.slice(ind)) : buf;
        out.push(codeBlock(body.join('\n'), fm[2]));
        continue;
      }

      if (!line.trim()) { flushPara(); i++; continue; }

      const hm = line.match(/^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/);
      if (hm) {
        flushPara();
        const lvl = Math.min(6, hm[1].length + 1);
        const el = h('h' + lvl);
        appendInline(el, hm[2]);
        out.push(el);
        i++;
        continue;
      }

      if (/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(line)) { flushPara(); out.push(h('hr')); i++; continue; }

      if (line.includes('|') && i + 1 < lines.length && TABLE_SEP_RE.test(lines[i + 1]) && lines[i + 1].includes('-')) {
        flushPara();
        const head = splitTableRow(line);
        const aligns = splitTableRow(lines[i + 1]).map((c) => {
          const l = c.startsWith(':');
          const r = c.endsWith(':');
          return l && r ? 'center' : r ? 'right' : l ? 'left' : '';
        });
        i += 2;
        const table = h('table');
        const thead = h('thead');
        const trh = h('tr');
        head.forEach((c, ci) => {
          const th = h('th', aligns[ci] ? { style: `text-align:${aligns[ci]}` } : null);
          appendInline(th, c);
          trh.append(th);
        });
        thead.append(trh);
        const tbody = h('tbody');
        while (i < lines.length && lines[i].trim() && lines[i].includes('|')) {
          const cells = splitTableRow(lines[i]);
          const tr = h('tr');
          for (let ci = 0; ci < head.length; ci++) {
            const td = h('td', aligns[ci] ? { style: `text-align:${aligns[ci]}` } : null);
            appendInline(td, cells[ci] || '');
            tr.append(td);
          }
          tbody.append(tr);
          i++;
        }
        table.append(thead, tbody);
        out.push(h('div', { class: 'table-wrap' }, table));
        continue;
      }

      if (/^\s{0,3}>/.test(line)) {
        flushPara();
        const buf = [];
        while (i < lines.length && /^\s{0,3}>/.test(lines[i])) { buf.push(lines[i].replace(/^\s{0,3}>\s?/, '')); i++; }
        const bq = h('blockquote');
        bq.append(...mdBlocks(buf.join('\n')));
        out.push(bq);
        continue;
      }

      if (LIST_RE.test(line)) {
        flushPara();
        const [node, ni] = parseList(lines, i);
        if (node) out.push(node);
        i = ni > i ? ni : i + 1;
        continue;
      }

      para.push(line.trim());
      i++;
    }
    flushPara();
    return out;
  }

  function renderMarkdown(container, src) {
    container.replaceChildren(...mdBlocks(src));
  }

  /* ------------------------------------------------------------------ *
   * Modals, drawer, confirm
   * ------------------------------------------------------------------ */
  function openModal(id) {
    const m = $(id);
    if (!m || !m.hidden) return;
    state.lastFocus.push(document.activeElement);
    m.hidden = false;
    state.modalStack = state.modalStack.filter((x) => x !== id);
    state.modalStack.push(id);
    requestAnimationFrame(() => {
      const f = m.querySelector('[autofocus], .modal-body input:not([hidden]), .modal-body textarea, .modal-body select, .modal-foot .btn-primary, button');
      if (f && typeof f.focus === 'function') f.focus({ preventScroll: true });
    });
  }

  function closeModal(id, { force = false } = {}) {
    const m = $(id);
    if (!m || m.hidden) return;
    m.hidden = true;
    state.modalStack = state.modalStack.filter((x) => x !== id);
    if (id === 'importConfirmModal') state.pendingImportFile = null;
    if (id === 'confirmModal' && state.confirmResolve) {
      const r = state.confirmResolve;
      state.confirmResolve = null;
      r(false);
    }
    const prev = state.lastFocus.pop();
    if (prev && prev.isConnected && typeof prev.focus === 'function') prev.focus({ preventScroll: true });
  }

  function confirmDialog({ title = 'Emin misin?', text = '', okText = 'Tamam', cancelText = 'Vazgeç', danger = false } = {}) {
    if (state.confirmResolve) { state.confirmResolve(false); state.confirmResolve = null; }
    D.confirmTitle.textContent = title;
    D.confirmText.textContent = text;
    D.confirmOk.textContent = okText;
    D.confirmCancel.textContent = cancelText;
    D.confirmOk.className = danger ? 'btn btn-outline-danger' : 'btn btn-primary';
    return new Promise((resolve) => {
      state.confirmResolve = resolve;
      openModal('confirmModal');
      requestAnimationFrame(() => D.confirmOk.focus());
    });
  }

  function confirmAccept() {
    const r = state.confirmResolve;
    state.confirmResolve = null;
    closeModal('confirmModal');
    if (r) r(true);
  }

  function drawerOpen() { return D.cheatsheetDrawer.classList.contains('open'); }

  function openCheatsheet() {
    const opener = document.activeElement;
    state.drawerOpener = opener && opener !== document.body ? opener : D.cheatsheetBtn;
    D.drawerBackdrop.hidden = false;
    D.cheatsheetDrawer.classList.add('open');
    D.cheatsheetDrawer.setAttribute('aria-hidden', 'false');
    D.cheatsheetClose.focus({ preventScroll: true });
    if (!state.cheatsheetLoaded) loadCheatsheet();
  }

  function closeCheatsheet() {
    D.drawerBackdrop.hidden = true;
    D.cheatsheetDrawer.classList.remove('open');
    D.cheatsheetDrawer.setAttribute('aria-hidden', 'true');
    const back = state.drawerOpener;
    state.drawerOpener = null;
    const target = back && back.isConnected && !back.closest('[hidden]') ? back : D.cheatsheetBtn;
    if (target && typeof target.focus === 'function' && target.offsetParent !== null) {
      target.focus({ preventScroll: true });
    }
  }

  async function loadCheatsheet() {
    D.cheatsheetBody.replaceChildren(h('p', { class: 'muted' }, 'Yükleniyor…'));
    const r = await api('/api/cheatsheet');
    if (!r.ok) {
      D.cheatsheetBody.replaceChildren(h('div', { class: 'callout callout-error' }, r.error || 'Özet yüklenemedi.'));
      return;
    }
    state.cheatsheetLoaded = true;
    D.cheatsheetTitleText.textContent = r.title || 'Hızlı Özet';
    renderMarkdown(D.cheatsheetBody, r.markdown || '');
    D.cheatsheetBody.scrollTop = 0;
  }


  /* ------------------------------------------------------------------ *
   * Views
   * ------------------------------------------------------------------ */
  function showView(v) {
    state.view = v;
    D.studioView.hidden = v !== 'studio';
    D.notebooksView.hidden = v !== 'notebooks';
    D.analyticsView.hidden = v !== 'analytics';
    D.playerView.hidden = v !== 'player';
    D.resultsView.hidden = v !== 'results';
    D.navStudioBtn.setAttribute('aria-pressed', v === 'studio' ? 'true' : 'false');
    D.navNotebooksBtn.setAttribute('aria-pressed', v === 'notebooks' ? 'true' : 'false');
    D.navAnalyticsBtn.setAttribute('aria-pressed', v === 'analytics' ? 'true' : 'false');
    setPomodoroPopover(false);
    document.body.dataset.view = v;
    const scroller = v === 'studio' ? D.studioView : v === 'results' ? D.resultsView : v === 'analytics' ? D.analyticsView : null;
    if (scroller) scroller.scrollTop = 0;
  }

  async function leaveActiveExamIfAny(targetLabel) {
    if (!examActive()) return true;
    const ok = await confirmDialog({
      title: 'Sınav sürüyor',
      text: `${targetLabel} ekranına geçersen sınav iptal edilir: süre durur ve puan hesaplanmaz. Cevap taslakların saklanır.`,
      okText: 'Sınavı İptal Et',
      cancelText: 'Sınava Dön',
      danger: true,
    });
    if (!ok) return false;
    abandonExam();
    return true;
  }

  async function goStudio() {
    if (state.view === 'studio') return;
    if (!(await leaveActiveExamIfAny('Stüdyo'))) return;
    await flushSave();
    showView('studio');
    renderPackGrid();
    updateGlobalProgress();
  }

  async function goNotebooks() {
    if (state.view === 'notebooks') return;
    if (!(await leaveActiveExamIfAny('Defterler'))) return;
    await flushSave();
    showView('notebooks');
    renderNbPresets();
    if (!state.notebooksLoaded) await loadNotebooks();
    else if (!state.activeNotebook && state.notebooks.length) {
      const target = (state.activeNotebookId && state.notebooks.some((n) => n.id === state.activeNotebookId))
        ? state.activeNotebookId
        : state.notebooks[0].id;
      await selectNotebook(target);
    } else renderNotebooksList();
  }

  async function goAnalytics() {
    if (state.view === 'analytics') {
      loadAnalytics();
      return;
    }
    if (!(await leaveActiveExamIfAny('Analiz'))) return;
    await flushSave();
    showView('analytics');
    loadAnalytics();
  }

  /* ------------------------------------------------------------------ *
   * Packs
   * ------------------------------------------------------------------ */
  function sortPacks(list) {
    return list.slice().sort((a, b) => {
      if (!!a.builtin !== !!b.builtin) return a.builtin ? -1 : 1;
      if (a.builtin) return (Number(a.order) || 0) - (Number(b.order) || 0) || String(a.title).localeCompare(String(b.title), 'tr');
      return String(b.created_at || '').localeCompare(String(a.created_at || ''));
    });
  }

  async function loadPacks() {
    const r = await api('/api/packs');
    if (!r.ok) {
      toast('error', 'Paketler yüklenemedi', r.error);
      return false;
    }
    state.packs = sortPacks(Array.isArray(r.packs) ? r.packs : []);
    renderPackGrid();
    updateGlobalProgress();
    return true;
  }

  function packMeta(id) { return state.packs.find((p) => p.id === id) || null; }

  /** 'mcq' | 'code' | 'mixed' for a pack list item or a full pack. */
  function packMode(p) {
    if (!p) return 'code';
    if (GEN_MODES.includes(p.question_mode)) return p.question_mode;
    let mcq = Number(p.mcq_count);
    let code = Number(p.code_count);
    if (!Number.isFinite(mcq) || !Number.isFinite(code)) {
      const qs = Array.isArray(p.questions) ? p.questions : [];
      mcq = qs.filter((q) => qType(q) === 'mcq').length;
      code = qs.length - mcq;
    }
    if (mcq && code) return 'mixed';
    return mcq ? 'mcq' : 'code';
  }

  function packModeTag(mode) {
    const cls = { mcq: 'tag-violet', code: 'tag-amber', mixed: 'tag-red' }[mode] || 'tag-muted';
    const ic = { mcq: 'list', code: 'code', mixed: 'mix' }[mode] || 'code';
    return h('span', { class: `tag ${cls}` }, icon(ic), MODE_LABELS[mode] || mode);
  }

  function packCountText(p) {
    const mode = packMode(p);
    const total = Number(p.question_count) || 0;
    if (mode === 'mixed' && (Number(p.mcq_count) || Number(p.code_count))) {
      return `${Number(p.mcq_count) || 0} MCQ · ${Number(p.code_count) || 0} Kod`;
    }
    return `${total} soru`;
  }

  function setPackFilter(f) {
    if (!PACK_FILTERS.includes(f)) return;
    state.packFilter = f;
    LS.set(K.packFilter, f);
    renderPackGrid();
  }

  function renderPackGrid() {
    $$('.tab[data-filter]', D.packFilters).forEach((t) => {
      t.setAttribute('aria-selected', t.dataset.filter === state.packFilter ? 'true' : 'false');
    });
    D.packsCount.textContent = String(state.packs.length);
    const f = state.packFilter;
    const list = state.packs.filter((p) => {
      if (f === 'all') return true;
      if (f === 'mine') return !p.builtin;
      return packMode(p) === f;
    });
    if (!list.length) {
      const msg = !state.packs.length
        ? 'Henüz paket yok. Yukarıdan bir not bırakıp "Testi Hazırla"ya bas.'
        : f === 'mine' ? 'AI ile ürettiğin paket yok. Notunu bırak, ilk testini hazırla.' : 'Bu filtrede paket yok.';
      D.packGrid.replaceChildren(h('div', { class: 'pack-empty' }, icon('layers', 'icon icon-lg'), h('p', null, msg)));
      return;
    }
    D.packGrid.replaceChildren(...list.map(packCard));
  }

  function packCard(p) {
    const solved = Number(p.solved_count) || 0;
    const total = Number(p.question_count) || 0;
    const pct = total ? Math.round((solved / total) * 100) : 0;
    const mode = packMode(p);
    const mins = Number(p.exam_minutes) || 0;
    const done = total > 0 && solved >= total;

    const head = h('div', { class: 'pack-card-head' }, h('h3', { title: p.title || '' }, p.title || 'Adsız paket'));
    if (!p.builtin) {
      const del = h('button', { class: 'icon-btn pack-del', type: 'button', title: 'Paketi sil', 'aria-label': `${p.title || 'Paket'} sil` }, icon('trash'));
      del.addEventListener('click', (e) => { e.stopPropagation(); deletePack(p.id); });
      head.append(del);
    }

    const meta = h('div', { class: 'pack-meta' },
      packModeTag(mode),
      h('span', { class: 'tag' }, packCountText(p)),
      mins ? h('span', { class: 'tag tag-muted', title: 'Sınav Modu süresi' }, icon('clock'), `${mins} dk`) : null,
      Number(p.total_points) ? h('span', { class: 'tag tag-points' }, `${fmtNum(Number(p.total_points))}p`) : null,
      p.builtin ? null : h('span', { class: 'tag tag-muted', title: p.provider ? `Üreten: ${providerLabel(p.provider)}` : 'AI ile üretildi' }, icon('spark'), p.provider ? providerLabel(p.provider) : 'AI'));

    const progress = h('div', { class: 'pack-progress', title: `${solved}/${total} soru çözüldü` },
      h('div', { class: 'score-bar' }, h('span', { style: `width:${pct}%` })),
      h('span', { class: 'mono' }, `${solved}/${total}`));

    const start = h('button', { class: 'btn btn-primary btn-sm', type: 'button' }, solved > 0 && !done ? 'Devam Et' : 'Teste Başla', icon('right'));
    start.addEventListener('click', () => openPack(p.id, { fresh: done }));
    const exam = h('button', { class: 'btn btn-ghost btn-sm', type: 'button', title: mins ? `${mins} dakikalık süreli deneme` : 'Süreli deneme' }, icon('clock'), 'Sınav Modu');
    exam.addEventListener('click', () => startPackExam(p.id));
    const flaggedIds = flaggedQuestionIds(p.id);
    let flagBtn = null;
    if (flaggedIds.length > 0) {
      flagBtn = h('button', {
        class: 'btn btn-ghost btn-sm pack-flag-btn',
        type: 'button',
        title: 'Sonra bakmak için işaretlediğin soruları çöz',
        'aria-label': `${p.title || 'Paket'}: ${flaggedIds.length} işaretli soruyu çöz`,
      }, icon('flag'), `Bayraklılar (${flaggedIds.length})`);
      flagBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openPack(p.id, { ids: flaggedIds, fresh: true });
      });
    }
    const expBtn = h('button', {
      class: 'btn btn-ghost btn-sm pack-export-btn',
      type: 'button',
      title: 'Paylaş / .lunax.zip indir',
      'aria-label': `${p.title || 'Paket'} paylaş (.zip)`,
    }, icon('share'), '.zip');
    expBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      downloadUrl(`/api/export/pack/${encodeURIComponent(p.id)}`, `${p.id}.lunax.zip`);
    });

    return h('article', { class: `pack-card${done ? ' is-done' : ''}`, dataset: { packId: p.id } },
      head,
      p.description ? h('p', { class: 'pack-desc' }, p.description) : h('p', { class: 'pack-desc muted' }, ' '),
      meta,
      progress,
      h('div', { class: 'pack-actions' }, start, exam, flagBtn, expBtn));
  }

  function updateGlobalProgress() {
    let solved = 0;
    let total = 0;
    let points = 0;
    for (const p of state.packs) {
      solved += Number(p.solved_count) || 0;
      total += Number(p.question_count) || 0;
      const c = state.packCache[p.id];
      if (c) {
        for (const q of c.pack.questions || []) {
          if (c.progress[q.id] && c.progress[q.id].passed) points += Number(q.points) || 0;
        }
      }
    }
    D.globalSolved.textContent = `${solved}/${total}`;
    D.globalPoints.textContent = `${fmtNum(points)}p`;
    D.globalBar.style.width = total ? `${Math.round((solved / total) * 100)}%` : '0%';
    D.globalProgress.title = `Tüm paketler: ${solved}/${total} soru çözüldü, ${points} puan`;
  }

  async function prefetchPackDetails() {
    for (const p of state.packs) {
      if (state.packCache[p.id] || !(Number(p.solved_count) > 0)) continue;
      const r = await api(`/api/packs/${encodeURIComponent(p.id)}`);
      if (r.ok && r.pack && !state.packCache[p.id]) {
        state.packCache[p.id] = { pack: r.pack, progress: r.progress || {} };
        updateGlobalProgress();
      }
    }
  }

  async function ensurePack(id, force = false) {
    let cached = state.packCache[id];
    if (cached && !force) return cached;
    const r = await api(`/api/packs/${encodeURIComponent(id)}`);
    if (!r.ok || !r.pack) {
      toast('error', 'Paket açılamadı', r.error || 'Bilinmeyen hata.');
      return null;
    }
    cached = { pack: r.pack, progress: r.progress || {} };
    state.packCache[id] = cached;
    return cached;
  }

  /**
   * Open a pack in the player.
   *  ids:        restrict the session to these question ids (retry wrong answers)
   *  questionId: start at this question
   *  fresh:      start at Soru 1 instead of the saved position
   */
  async function openPack(id, { ids = null, questionId = null, fresh = false, force = false } = {}) {
    if (!id) return false;
    if (state.exam && state.exam.packId !== id) abandonExam();
    await flushSave();
    const seq = ++state.selectSeq;
    const cached = await ensurePack(id, force);
    if (!cached || seq !== state.selectSeq) return false;
    const all = Array.isArray(cached.pack.questions) ? cached.pack.questions : [];
    if (!all.length) {
      toast('warn', 'Bu pakette soru yok', cached.pack.title || '');
      return false;
    }
    state.packId = id;
    state.pack = cached.pack;
    state.progress = cached.progress;
    state.session = { packId: id, ids: Array.isArray(ids) && ids.length ? ids.slice() : null, startedAt: Date.now() };
    LS.set(K.activePack, id);

    const qs = questions();
    let qid = questionId;
    if (!qs.some((q) => q.id === qid)) qid = fresh || state.session.ids ? null : LS.get(K.activeQ(id));
    if (!qs.some((q) => q.id === qid)) {
      const firstOpen = fresh ? null : qs.find((q) => !isAnswered(q, null));
      qid = (firstOpen || qs[0]).id;
    }

    D.playerPackTitle.textContent = cached.pack.title || 'Paket';
    D.playerPackTitle.title = cached.pack.title || '';
    state.qid = null;
    showView('player');
    applyExamUI({ rerender: false });
    selectQuestion(qid, { scroll: true });
    updateGlobalProgress();
    return true;
  }

  async function deletePack(id) {
    const meta = packMeta(id);
    if (!meta || meta.builtin) return;
    const ok = await confirmDialog({
      title: 'Paket silinsin mi?',
      text: `"${meta.title}" paketi ve bu paketteki ilerlemen kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
      okText: 'Sil',
      danger: true,
    });
    if (!ok) return;
    const r = await api(`/api/packs/${encodeURIComponent(id)}`, { method: 'DELETE' });
    if (!r.ok) {
      toast('error', 'Paket silinemedi', r.error);
      return;
    }
    clearLocalCode(id);
    clearPackFlags(id);
    delete state.packCache[id];
    LS.del(K.activeQ(id));
    if (state.packId === id) { state.packId = null; state.pack = null; state.progress = {}; state.qid = null; }
    toast('success', 'Paket silindi', meta.title);
    await loadPacks();
  }

  function clearLocalCode(packId) {
    const prefix = K.codePrefix(packId);
    for (const k of LS.keys()) if (k.startsWith(prefix)) LS.del(k);
    for (const k of Object.keys(state.lastResults)) if (k.startsWith(packId + '/')) delete state.lastResults[k];
    for (const k of Object.keys(state.mcqUI)) if (k.startsWith(packId + '/')) delete state.mcqUI[k];
  }

  /* ------------------------------------------------------------------ *
   * Questions
   * ------------------------------------------------------------------ */
  function allQuestions() { return (state.pack && Array.isArray(state.pack.questions)) ? state.pack.questions : []; }

  /** Questions of the current session (a retry session shows only the missed ones). */
  function questions() {
    const all = allQuestions();
    const s = state.session;
    if (s && s.packId === state.packId && Array.isArray(s.ids)) {
      const set = new Set(s.ids);
      const sub = all.filter((q) => set.has(q.id));
      if (sub.length) return sub;
    }
    return all;
  }
  function currentQuestion() { return questions().find((q) => q.id === state.qid) || null; }
  function questionIndex(qid) { return questions().findIndex((q) => q.id === qid); }
  function qType(q) { return q && q.type === 'mcq' ? 'mcq' : 'code'; }
  function examActive() { return !!(state.exam && state.exam.packId === state.packId); }

  function cleanTitle(t) {
    return String(t || '').replace(/^\s*Soru\s*\d+\s*[:.\-–—)]\s*/i, '').trim() || String(t || '');
  }

  function qStatus(qid) {
    const p = state.progress[qid];
    if (p && p.passed) return 'pass';
    if (p && Number(p.attempts) > 0) return 'fail';
    return 'none';
  }

  /** Stepper status: pass | fail | answered | none */
  function stepStatus(q) {
    const exam = examActive() ? state.exam : null;
    if (qType(q) === 'mcq') {
      if (exam) return exam.answers[q.id] != null ? 'answered' : 'none';
      const s = mcqState(q);
      if (s.checked && s.result) return s.result.correct ? 'pass' : 'fail';
      return 'none';
    }
    if (exam && exam.solved[q.id]) return 'pass';
    return qStatus(q.id);
  }

  /** Has the learner given an answer (exam: during this exam)? */
  function isAnswered(q, exam) {
    if (qType(q) === 'mcq') {
      if (exam) return exam.answers[q.id] != null;
      return mcqState(q).checked;
    }
    if (exam) return !!(exam.solved[q.id] || (exam.tried && exam.tried[q.id]));
    const p = state.progress[q.id];
    return !!(p && (p.passed || Number(p.attempts) > 0));
  }

  function diffTag(d) {
    const v = String(d || '').toLowerCase();
    return h('span', { class: `tag ${DIFF_CLASS[v] || 'tag-muted'}` }, v || '—');
  }

  function fileNameFor(q) {
    const m = String(q.starter_code || q.solution_code || '').match(/^\s*def\s+([\p{L}_][\p{L}\p{N}_]*)/mu);
    return m ? `${m[1]}.py` : 'main.py';
  }

  function isQuestionFlagged(packId, qid) {
    if (!packId || !qid) return false;
    return !!state.flags[resultKey(packId, qid)];
  }

  /** Question ids flagged in this pack (localStorage keys are `${packId}/${qid}`). */
  function flaggedQuestionIds(packId) {
    if (!packId) return [];
    const prefix = `${packId}/`;
    const ids = [];
    for (const [key, on] of Object.entries(state.flags || {})) {
      if (on && key.startsWith(prefix)) ids.push(key.slice(prefix.length));
    }
    const cached = state.packCache[packId];
    if (cached && Array.isArray(cached.pack.questions)) {
      const order = cached.pack.questions.map((q) => q.id);
      return order.filter((id) => ids.includes(id));
    }
    return ids;
  }

  function isPartialSession() {
    return !!(state.session && state.session.packId === state.packId && Array.isArray(state.session.ids) && state.session.ids.length);
  }

  function updateSessionBadge() {
    const partial = isPartialSession() && questions().length < allQuestions().length;
    D.playerSessionBadge.hidden = !partial;
    D.playerFullPackBtn.hidden = !partial;
    if (partial) {
      D.playerSessionText.textContent = `Seçili ${questions().length} soru`;
      D.playerSessionBadge.title = `Kısmi oturum: paketin ${allQuestions().length} sorusundan ${questions().length} tanesi`;
    }
  }

  function updateFlagBtn() {
    const flagged = isQuestionFlagged(state.packId, state.qid);
    D.flagBtn.classList.toggle('is-flagged', flagged);
    D.flagBtn.setAttribute('aria-pressed', flagged ? 'true' : 'false');
    const lbl = D.flagBtn.querySelector('.lbl');
    if (lbl) lbl.textContent = flagged ? 'İşaretlendi' : 'Sonra Bak';
  }

  function clearPackFlags(packId) {
    const prefix = `${packId}/`;
    let changed = false;
    for (const key of Object.keys(state.flags || {})) {
      if (key.startsWith(prefix)) { delete state.flags[key]; changed = true; }
    }
    if (changed) LS.setJSON(K.flags, state.flags);
  }

  function toggleCurrentFlag() {
    if (!state.packId || !state.qid) return;
    const key = resultKey(state.packId, state.qid);
    if (state.flags[key]) delete state.flags[key];
    else state.flags[key] = true;
    LS.setJSON(K.flags, state.flags);
    updateFlagBtn();
    renderStepper();
    renderPackGrid();
  }

  function renderStepper() {
    const qs = questions();
    D.stepper.replaceChildren(...qs.map((q, i) => {
      const st = stepStatus(q);
      const active = q.id === state.qid;
      const flagged = isQuestionFlagged(state.packId, q.id);
      const label = { pass: 'doğru', fail: 'yanlış', answered: 'cevaplandı', none: 'boş' }[st];
      const b = h('button', {
        type: 'button',
        class: `step${st !== 'none' ? ' ' + st : ''}${qType(q) === 'mcq' ? ' is-mcq' : ''}${flagged ? ' is-flagged' : ''}${active ? ' active' : ''}`,
        title: `${i + 1}. ${cleanTitle(q.title)} · ${qType(q) === 'mcq' ? 'çoktan seçmeli' : 'kod'} · ${label}${flagged ? ' · işaretli' : ''}`,
        'aria-label': `Soru ${i + 1} (${label}${flagged ? ', işaretli' : ''})`,
        'aria-current': active ? 'step' : null,
        dataset: { qid: q.id },
      }, String(i + 1));
      b.addEventListener('click', () => selectQuestion(q.id));
      return b;
    }));
    const act = D.stepper.querySelector('.step.active');
    if (act) act.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }

  function updatePlayerNav() {
    const qs = questions();
    const n = qs.length;
    const i = questionIndex(state.qid);
    const label = `Soru ${i + 1} / ${n}`;
    D.playerQBadge.textContent = label;
    D.qCounter.textContent = label;
    updateSessionBadge();
    D.prevQBtn.disabled = i <= 0;
    const last = i >= n - 1;
    D.nextQBtn.disabled = i < 0;
    D.nextQBtn.replaceChildren(last ? (examActive() ? 'Sınavı Bitir & Sonuçları Gör' : 'Testi Bitir & Sonuçları Gör') : 'Sonraki Soru', icon('right'));
    D.nextQBtn.classList.toggle('is-finish', last);
  }

  function gotoRelative(delta) {
    const qs = questions();
    const i = questionIndex(state.qid);
    const j = i + delta;
    if (i < 0) return;
    if (j >= qs.length && delta > 0) { finishTest(); return; }
    if (j < 0 || j >= qs.length) return;
    selectQuestion(qs[j].id, { scroll: true });
  }

  function selectQuestion(qid, { scroll = false } = {}) {
    const q = questions().find((x) => x.id === qid);
    if (!q) return;
    if (state.qid && state.qid !== qid) flushSave();
    state.qid = qid;
    LS.set(K.activeQ(state.packId), qid);
    state.coachToken++;
    state.mcqCoachToken++;

    const isMcq = qType(q) === 'mcq';
    D.mcqStage.hidden = !isMcq;
    D.codeStage.hidden = isMcq;
    if (isMcq) {
      cancelPendingSave();
      renderMcq(q);
      D.mcqStage.scrollTop = 0;
    } else {
      renderProblem(q);
      loadCodeFor(q);
      restoreResult(q);
      applyLayout();
    }
    renderStepper();
    updateFlagBtn();
    updatePlayerNav();
    if (scroll && isMcq) D.mcqStage.scrollTop = 0;
  }

  function renderProblem(q) {
    D.problemEmpty.hidden = true;
    D.problemContent.hidden = false;
    D.problemPane.scrollTop = 0;

    const idx = questionIndex(q.id);
    const badges = [
      h('span', { class: 'tag' }, `Soru ${idx + 1}/${questions().length}`),
      h('span', { class: 'tag tag-amber' }, icon('code'), 'Kod'),
      diffTag(q.difficulty),
      h('span', { class: 'tag tag-points' }, `${Number(q.points) || 0} puan`),
    ];
    if (q.topic) badges.push(h('span', { class: 'tag tag-violet' }, q.topic));
    const st = qStatus(q.id);
    if (st === 'pass') badges.push(h('span', { class: 'tag tag-green' }, icon('check'), 'Çözüldü'));
    else if (st === 'fail') {
      const p = state.progress[q.id] || {};
      badges.push(h('span', { class: 'tag tag-amber', title: 'Son deneme' }, `${p.passed_count || 0}/${p.total_count || 0} test · ${p.attempts} deneme`));
    }
    if (state.exam && state.exam.packId === state.packId && state.exam.solved[q.id]) {
      badges.push(h('span', { class: 'tag tag-red' }, icon('flag'), 'Sınavda çözüldü'));
    }
    D.problemBadges.replaceChildren(...badges);
    D.problemTitle.textContent = cleanTitle(q.title);

    renderMarkdown(D.problemPrompt, q.prompt || '');

    const traps = Array.isArray(q.traps) ? q.traps.filter((t) => String(t || '').trim()) : [];
    D.trapsBox.hidden = !traps.length;
    D.trapsList.replaceChildren(...traps.map((t) => {
      const li = h('li');
      appendInline(li, String(t));
      return li;
    }));

    const ex = typeof q.examples === 'string' ? q.examples : (q.examples ? JSON.stringify(q.examples, null, 2) : '');
    D.examplesBox.hidden = !ex.trim();
    D.examplesCode.textContent = ex.replace(/\s+$/, '');

    D.hintAccordion.open = false;
    D.solutionAccordion.open = false;
    renderMarkdown(D.hintBody, q.hint || '_Bu soru için ipucu yok._');
    D.solutionCode.innerHTML = highlightPython(q.solution_code || '# Referans çözüm yok.');
    D.copySolutionBtn.disabled = !q.solution_code;

    D.coachOutput.hidden = true;
    D.coachOutput.classList.remove('loading', 'error');
    applyExamLock();

    D.fileBadgeText.textContent = fileNameFor(q);
  }

  function applyExamLock() {
    const locked = examActive();
    D.examLockNotice.hidden = !locked;
    D.studyAids.hidden = locked;
    D.coachBox.hidden = locked;
    if (locked) {
      D.hintAccordion.open = false;
      D.solutionAccordion.open = false;
    }
  }

  /* ------------------------------------------------------------------ *
   * Multiple-choice questions
   * ------------------------------------------------------------------ */
  function mcqOptions(q) { return Array.isArray(q.options) ? q.options.slice(0, LETTERS.length) : []; }

  function mcqState(q) {
    const k = resultKey(state.packId, q.id);
    let s = state.mcqUI[k];
    if (s) return s;
    s = { selected: null, checked: false, result: null };
    const p = state.progress[q.id];
    const sel = p && p.selected_index != null && p.selected_index !== '' ? Number(p.selected_index) : NaN;
    if (p && Number.isInteger(sel) && sel >= 0) {
      s.selected = sel;
      if (Number(p.attempts) > 0) {
        const ci = Number.isInteger(q.correct_index) ? q.correct_index : null;
        s.checked = true;
        s.result = {
          correct: ci != null ? sel === ci : !!p.passed,
          correct_index: ci,
          explanation: q.explanation || '',
        };
      }
    }
    state.mcqUI[k] = s;
    return s;
  }

  function resetMcqState(packId, ids) {
    for (const id of ids) state.mcqUI[resultKey(packId, id)] = { selected: null, checked: false, result: null };
  }

  function renderMcqBadges(q) {
    const idx = questionIndex(q.id);
    const badges = [
      h('span', { class: 'tag' }, `Soru ${idx + 1}/${questions().length}`),
      h('span', { class: 'tag tag-violet' }, icon('list'), 'Çoktan Seçmeli'),
      diffTag(q.difficulty),
      h('span', { class: 'tag tag-points' }, `${Number(q.points) || 0} puan`),
    ];
    if (q.topic) badges.push(h('span', { class: 'tag tag-muted' }, q.topic));
    if (!examActive()) {
      const s = mcqState(q);
      if (s.checked && s.result) {
        badges.push(s.result.correct
          ? h('span', { class: 'tag tag-green' }, icon('check'), 'Doğru')
          : h('span', { class: 'tag tag-red' }, icon('x'), 'Yanlış'));
      }
    }
    D.mcqBadges.replaceChildren(...badges);
  }

  function renderMcq(q) {
    const exam = examActive();
    renderMcqBadges(q);
    D.mcqTitle.textContent = cleanTitle(q.title);
    renderMarkdown(D.mcqPrompt, q.prompt || '');
    const snip = String(q.code_snippet || '').replace(/\s+$/, '');
    D.mcqSnippetWrap.hidden = !snip;
    D.mcqSnippet.innerHTML = snip ? highlightPython(snip) : '';
    renderMcqOptions(q);
    D.mcqHint.open = false;
    D.mcqHint.hidden = exam || !String(q.hint || '').trim();
    renderMarkdown(D.mcqHintBody, q.hint || '');
    D.mcqExamNote.hidden = !exam;
    D.mcqCoachBody.hidden = true;
    D.mcqCoachBody.classList.remove('loading', 'error');
    D.mcqCoachMeta.textContent = '';
    updateMcqFeedback(q);
  }

  function renderMcqOptions(q) {
    const s = examActive() ? { selected: state.exam.answers[q.id] ?? null, checked: false, result: null } : mcqState(q);
    const reveal = s.checked && s.result;
    const ci = reveal ? s.result.correct_index : null;
    D.mcqOptions.replaceChildren(...mcqOptions(q).map((text, i) => {
      let cls = 'mcq-option';
      let mark = null;
      if (reveal) {
        if (i === ci) { cls += ' correct'; mark = icon('check'); }
        else if (i === s.selected) { cls += ' wrong'; mark = icon('x'); }
        else cls += ' dimmed';
      } else if (i === s.selected) {
        cls += ' selected';
      }
      const body = h('span', { class: 'mcq-text' });
      appendInline(body, String(text ?? ''));
      const b = h('button', {
        type: 'button',
        class: cls,
        role: 'radio',
        'aria-checked': i === s.selected ? 'true' : 'false',
        'aria-label': `${LETTERS[i]} şıkkı`,
        disabled: !!reveal,
        dataset: { index: String(i) },
      }, h('span', { class: 'mcq-letter' }, LETTERS[i]), body, h('span', { class: 'mcq-mark' }, mark));
      b.addEventListener('click', () => chooseMcq(i));
      return b;
    }));
  }

  function setPrimary(label, action, disabled = false, iconName = 'right') {
    const b = D.mcqPrimaryBtn;
    b.dataset.action = action;
    b.disabled = disabled;
    b.replaceChildren(label, iconName ? icon(iconName) : '');
  }

  function updateMcqFeedback(q) {
    const last = questionIndex(q.id) >= questions().length - 1;
    if (examActive()) {
      const sel = state.exam.answers[q.id];
      D.mcqBanner.hidden = sel == null;
      if (sel != null) {
        D.mcqBanner.className = 'mcq-banner info';
        D.mcqBanner.replaceChildren(icon('check'), h('span', null, `Cevabın kaydedildi: ${LETTERS[sel]}. Değerlendirme "Sınavı Bitir" ile yapılır.`));
      }
      D.mcqExplain.hidden = true;
      setPrimary(last ? 'Sınavı Bitir' : 'Sonraki Soru', last ? 'finish' : 'next', false, last ? 'flag' : 'right');
      return;
    }
    const s = mcqState(q);
    if (s.checked && s.result) {
      const ok = s.result.correct;
      const ci = s.result.correct_index;
      D.mcqBanner.hidden = false;
      D.mcqBanner.className = `mcq-banner ${ok ? 'ok' : 'bad'}`;
      D.mcqBanner.replaceChildren(icon(ok ? 'check' : 'x'),
        h('span', null, ok ? 'Doğru!' : `Yanlış — Doğru cevap: ${ci != null && LETTERS[ci] ? LETTERS[ci] : '?'}`));
      D.mcqExplain.hidden = false;
      renderMarkdown(D.mcqExplainBody, s.result.explanation || q.explanation || '_Bu soru için açıklama yok._');
      setPrimary(last ? 'Sonuçları Gör' : 'Sonraki Soru', last ? 'finish' : 'next');
    } else {
      D.mcqBanner.hidden = true;
      D.mcqExplain.hidden = true;
      setPrimary('Cevabı Kontrol Et', 'check', s.selected == null, 'check');
    }
  }

  function mcqPrimary() {
    const a = D.mcqPrimaryBtn.dataset.action;
    if (D.mcqPrimaryBtn.disabled) return;
    if (a === 'check') checkMcq();
    else if (a === 'next') gotoRelative(1);
    else if (a === 'finish') finishTest();
  }

  function chooseMcq(i) {
    const q = currentQuestion();
    if (!q || qType(q) !== 'mcq' || i < 0 || i >= mcqOptions(q).length) return;
    if (examActive()) {
      state.exam.answers[q.id] = i;
      LS.setJSON(K.exam, state.exam);
      const cache = state.packCache[state.packId];
      if (cache) cache.progress[q.id] = { ...(cache.progress[q.id] || {}), selected_index: i };
      renderMcqOptions(q);
      updateMcqFeedback(q);
      renderStepper();
      // Exam draft: stored server-side without grading.
      api('/api/progress/save', { method: 'POST', body: { question_id: q.id, selected_index: i } });
      return;
    }
    const s = mcqState(q);
    if (s.checked || state.mcqBusy) return;
    s.selected = i;
    renderMcqOptions(q);
    updateMcqFeedback(q);
  }

  function applyMcqResult(packId, q, sel, r) {
    const ci = Number.isInteger(r.correct_index) ? r.correct_index : (Number.isInteger(q.correct_index) ? q.correct_index : null);
    const correct = typeof r.correct === 'boolean' ? r.correct : (ci != null && sel === ci);
    state.mcqUI[resultKey(packId, q.id)] = {
      selected: sel,
      checked: true,
      result: { correct, correct_index: ci, explanation: r.explanation || q.explanation || '' },
    };
    const cache = state.packCache[packId];
    if (cache) {
      const prev = cache.progress[q.id] || {};
      cache.progress[q.id] = {
        ...prev,
        selected_index: sel,
        passed: !!prev.passed || correct,
        attempts: Number(r.attempts) || (Number(prev.attempts) || 0) + 1,
        solved_at: prev.solved_at || (correct ? new Date().toISOString() : null),
      };
    }
    if (r.newly_solved) {
      const meta = packMeta(packId);
      if (meta) meta.solved_count = (Number(meta.solved_count) || 0) + 1;
    }
    return correct;
  }

  async function checkMcq() {
    const q = currentQuestion();
    if (!q || qType(q) !== 'mcq' || examActive() || state.mcqBusy) return;
    const s = mcqState(q);
    if (s.checked || s.selected == null) return;
    const packId = state.packId;
    const sel = s.selected;
    state.mcqBusy = true;
    setRunBusy(D.mcqPrimaryBtn, true);
    const r = await api('/api/check-mcq', { method: 'POST', body: { pack_id: packId, question_id: q.id, selected_index: sel } });
    state.mcqBusy = false;
    setRunBusy(D.mcqPrimaryBtn, false);
    if (!r.ok) {
      toast('error', 'Cevap kontrol edilemedi', r.error || '');
      if (packId === state.packId && q.id === state.qid) updateMcqFeedback(q);
      return;
    }
    const correct = applyMcqResult(packId, q, sel, r);
    if (packId === state.packId && q.id === state.qid) {
      renderMcqBadges(q);
      renderMcqOptions(q);
      updateMcqFeedback(q);
      D.mcqPrimaryBtn.focus({ preventScroll: true });
    }
    renderStepper();
    if (correct && r.newly_solved) toast('celebrate', `+${Number(q.points) || 0}p · Doğru`, cleanTitle(q.title), { timeout: 2600 });
    if (r.newly_solved) { updateGlobalProgress(); renderPackGrid(); }
  }

  async function askMcqCoach() {
    const q = currentQuestion();
    if (!q || qType(q) !== 'mcq' || state.mcqCoachBusy) return;
    if (examActive()) {
      toast('warn', 'AI Koç kapalı', 'Sınav Modu açıkken AI Koç kullanılamaz.');
      return;
    }
    const base = aiOptions(state.provider, state.model);
    if (!base) {
      toast('warn', 'Özel CLI komutu boş', 'AI Bağlantıları penceresinden komutu gir.');
      openProviders();
      return;
    }
    const s = mcqState(q);
    const body = { ...base, pack_id: state.packId, question_id: q.id, mode: 'explain_mcq' };
    if (s.selected != null) body.selected_index = s.selected;

    const token = ++state.mcqCoachToken;
    state.mcqCoachBusy = true;
    setRunBusy(D.mcqCoachBtn, true);
    D.mcqCoachBody.hidden = false;
    D.mcqCoachBody.classList.add('loading');
    D.mcqCoachBody.classList.remove('error');
    D.mcqCoachBody.replaceChildren(h('p', { class: 'muted' }, 'AI Koç şıkları inceliyor…'));
    const started = Date.now();
    const tick = () => { D.mcqCoachMeta.textContent = `${providerLabel(state.provider)} · ${Math.floor((Date.now() - started) / 1000)} sn`; };
    tick();
    const timer = setInterval(tick, 1000);

    const r = await api('/api/ai-coach', { method: 'POST', body });
    clearInterval(timer);
    state.mcqCoachBusy = false;
    setRunBusy(D.mcqCoachBtn, false);
    if (token !== state.mcqCoachToken) return;
    D.mcqCoachBody.classList.remove('loading');
    if (!r.ok) {
      D.mcqCoachBody.classList.add('error');
      D.mcqCoachMeta.textContent = `${providerLabel(r.provider_used || state.provider)} · hata`;
      D.mcqCoachBody.replaceChildren(h('div', { class: 'callout callout-error' }, r.error || 'AI Koç yanıt veremedi.'));
      return;
    }
    notifyFallback(r);
    D.mcqCoachMeta.textContent = [providerLabel(r.provider_used), COACH_MODE_LABELS.explain_mcq, fmtMs(r.elapsed_ms)].filter(Boolean).join(' · ');
    renderMarkdown(D.mcqCoachBody, r.response || '_Boş yanıt geldi._');
  }

  function onMcqKeydown(e) {
    if (state.view !== 'player' || D.playerView.hidden || state.modalStack.length || drawerOpen() || state.pomoOpen) return false;
    if (e.ctrlKey || e.metaKey || e.altKey) return false;
    const q = currentQuestion();
    if (!q || qType(q) !== 'mcq') return false;
    const t = e.target;
    const act = document.activeElement;
    if ((t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)))
      || (act && (act.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(act.tagName)))) return false;
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      gotoRelative(-1);
      return true;
    }
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      gotoRelative(1);
      return true;
    }
    const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    let idx = -1;
    if (key >= '1' && key <= String(LETTERS.length)) idx = Number(key) - 1;
    else {
      const li = LETTERS.findIndex((l) => l.toLowerCase() === key);
      if (li >= 0) idx = li;
    }
    if (idx >= 0) {
      e.preventDefault();
      chooseMcq(idx);
      return true;
    }
    if (key === 'Enter') {
      // Let other focused buttons/links/summaries do their own thing.
      const focusedCtl = t && t.closest && t.closest('button, a, summary');
      if (focusedCtl && !focusedCtl.classList.contains('mcq-option')) return false;
      e.preventDefault();
      mcqPrimary();
      return true;
    }
    return false;
  }

  /* ------------------------------------------------------------------ *
   * Code persistence
   * ------------------------------------------------------------------ */
  function setSaveStatus(st, text) {
    const labels = { idle: 'Hazır', dirty: 'Kaydedilmedi', saving: 'Kaydediliyor…', saved: 'Kaydedildi', local: 'Yerelde saklandı' };
    D.saveStatus.dataset.state = st;
    D.saveStatusText.textContent = text || labels[st] || '';
    D.saveStatus.title = st === 'local' ? 'Sunucuya kaydedilemedi; kod tarayıcıda yedeklendi ve tekrar denenecek.' : '';
  }

  function loadCodeFor(q) {
    cancelPendingSave();
    const local = LS.getJSON(K.code(state.packId, q.id));
    const prog = state.progress[q.id];
    let code;
    let needSync = false;
    if (local && typeof local.code === 'string' && local.synced === false) {
      code = local.code;
      needSync = true;
    } else if (prog && typeof prog.code === 'string' && prog.code.length) {
      code = prog.code;
    } else if (local && typeof local.code === 'string') {
      code = local.code;
    } else {
      code = q.starter_code || '';
    }
    D.codeInput.disabled = false;
    setEditorValue(code);
    state.errLine = -1;
    if (needSync) {
      setSaveStatus('dirty');
      scheduleSave(code, 200);
    } else {
      setSaveStatus(prog && prog.code ? 'saved' : 'idle');
    }
  }

  function cancelPendingSave() {
    clearTimeout(state.saveTimer);
    state.saveTimer = null;
    state.savePending = null;
  }

  function scheduleSave(code, delay = 900) {
    if (!state.packId || !state.qid) return;
    const packId = state.packId;
    const qid = state.qid;
    LS.setJSON(K.code(packId, qid), { code, t: Date.now(), synced: false });
    state.savePending = { packId, qid, code };
    clearTimeout(state.saveTimer);
    state.saveTimer = setTimeout(() => { flushSave(); }, delay);
  }

  async function flushSave() {
    clearTimeout(state.saveTimer);
    state.saveTimer = null;
    const job = state.savePending;
    if (!job) return;
    state.savePending = null;
    const isCurrent = () => job.packId === state.packId && job.qid === state.qid;
    if (isCurrent()) setSaveStatus('saving');
    const r = await api('/api/progress/save', { method: 'POST', body: { question_id: job.qid, code: job.code } });
    if (r.ok) {
      const k = K.code(job.packId, job.qid);
      const entry = LS.getJSON(k);
      if (entry && entry.code === job.code) LS.setJSON(k, { ...entry, synced: true });
      const cache = state.packCache[job.packId];
      if (cache) cache.progress[job.qid] = { ...(cache.progress[job.qid] || {}), code: job.code };
      if (isCurrent() && !state.savePending) setSaveStatus('saved');
    } else if (isCurrent()) {
      setSaveStatus('local');
    }
  }

  function flushSaveOnUnload() {
    const job = state.savePending;
    if (!job) return;
    try {
      fetch('/api/progress/save', {
        method: 'POST',
        keepalive: true,
        headers: withLanToken({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ question_id: job.qid, code: job.code }),
      }).catch(() => {});
    } catch { /* local backup already written */ }
  }

  async function resetCode() {
    const q = currentQuestion();
    if (!q) return;
    const ok = await confirmDialog({
      title: 'Kod sıfırlansın mı?',
      text: 'Editördeki kod başlangıç şablonuna döner. Geri almak için Ctrl+Z kullanabilirsin.',
      okText: 'Sıfırla',
      danger: true,
    });
    if (!ok) return;
    const ta = D.codeInput;
    ta.focus();
    ta.setSelectionRange(0, ta.value.length);
    insertText(q.starter_code || '');
    ta.setSelectionRange(0, 0);
    ta.scrollTop = 0;
    ta.scrollLeft = 0;
    syncScroll();
  }

  /* ------------------------------------------------------------------ *
   * Editor
   * ------------------------------------------------------------------ */
  const ta = D.codeInput;

  function setEditorValue(code) {
    ta.value = code;
    ta.setSelectionRange(0, 0);
    ta.scrollTop = 0;
    ta.scrollLeft = 0;
    state.activeLine = -1;
    renderEditor();
    syncScroll();
  }

  function renderEditor() {
    const v = ta.value;
    D.highlightCode.innerHTML = highlightPython(v) + (v.endsWith('\n') || v === '' ? ' ' : '');
    renderGutter();
  }

  function queueRender() {
    if (state.renderQueued) return;
    state.renderQueued = true;
    requestAnimationFrame(() => {
      state.renderQueued = false;
      renderEditor();
      syncScroll();
    });
  }

  function renderGutter() {
    let n = 1;
    const v = ta.value;
    for (let i = 0; i < v.length; i++) if (v.charCodeAt(i) === 10) n++;
    if (n !== state.gutterCount) {
      const frag = document.createDocumentFragment();
      for (let i = 1; i <= n; i++) {
        const d = document.createElement('div');
        d.textContent = String(i);
        frag.append(d);
      }
      D.gutterLines.replaceChildren(frag);
      state.gutterCount = n;
      state.activeLine = -1;
    }
    updateActiveLine();
    const errEl = D.gutterLines.querySelector('.err');
    if (errEl) errEl.classList.remove('err');
    if (state.errLine > 0 && state.errLine <= n) D.gutterLines.children[state.errLine - 1].classList.add('err');
  }

  function updateActiveLine() {
    const pos = ta.selectionStart;
    let line = 0;
    const v = ta.value;
    for (let i = 0; i < pos && i < v.length; i++) if (v.charCodeAt(i) === 10) line++;
    if (line === state.activeLine) return;
    const kids = D.gutterLines.children;
    if (state.activeLine >= 0 && kids[state.activeLine]) kids[state.activeLine].classList.remove('active');
    if (kids[line]) kids[line].classList.add('active');
    state.activeLine = line;
  }

  function syncScroll() {
    D.highlight.scrollTop = ta.scrollTop;
    D.highlight.scrollLeft = ta.scrollLeft;
    D.gutter.scrollTop = ta.scrollTop;
  }

  function insertText(text) {
    ta.focus();
    let ok = false;
    try { ok = document.execCommand('insertText', false, text); } catch { ok = false; }
    if (!ok) {
      ta.setRangeText(text, ta.selectionStart, ta.selectionEnd, 'end');
      onEditorInput();
    }
  }

  function deleteRange(start, end) {
    ta.setSelectionRange(start, end);
    let ok = false;
    try { ok = document.execCommand('delete', false); } catch { ok = false; }
    if (!ok) {
      ta.setRangeText('', start, end, 'end');
      onEditorInput();
    }
  }

  function lineBounds(v, s, e) {
    const ls = v.lastIndexOf('\n', s - 1) + 1;
    const endPos = e > s && v[e - 1] === '\n' ? e - 1 : e;
    let le = v.indexOf('\n', endPos);
    if (le === -1) le = v.length;
    return [ls, le];
  }

  /** Replace the lines touched by the selection with transform(lines). */
  function transformLines(transform) {
    const v = ta.value;
    const s = ta.selectionStart;
    const e = ta.selectionEnd;
    const [ls, le] = lineBounds(v, s, e);
    const lines = v.slice(ls, le).split('\n');
    const res = transform(lines);
    const nb = res.lines.join('\n');
    if (nb === v.slice(ls, le)) return;
    ta.setSelectionRange(ls, le);
    insertText(nb);
    if (s === e) {
      const ns = Math.max(ls, s + res.firstDelta);
      ta.setSelectionRange(ns, ns);
    } else {
      ta.setSelectionRange(ls, ls + nb.length);
    }
  }

  function dedentLine(line) {
    if (line.startsWith('\t')) return [line.slice(1), -1];
    const m = line.match(/^ {1,4}/);
    if (!m) return [line, 0];
    return [line.slice(m[0].length), -m[0].length];
  }

  function onEditorKeydown(e) {
    if (e.isComposing || e.keyCode === 229) return;
    const mod = e.ctrlKey || e.metaKey;

    // WCAG 2.1.2: Esc → sonraki Tab/Shift+Tab odağı editörden normal sırayla çıkarır.
    if (e.key === 'Escape') { state.editorEscArmed = true; return; }
    if (e.key === 'Tab' && state.editorEscArmed) { state.editorEscArmed = false; return; }
    if (!['Shift', 'Control', 'Alt', 'Meta', 'CapsLock'].includes(e.key)) state.editorEscArmed = false;

    if (e.key === 'Enter' && mod) {
      e.preventDefault();
      if (drawerOpen() || state.modalStack.length) return;
      runTests();
      return;
    }
    if (e.key === 'Enter' && e.shiftKey && !e.altKey) { e.preventDefault(); runScratch(); return; }
    if (mod && !e.shiftKey && !e.altKey && (e.key === 's' || e.key === 'S')) {
      e.preventDefault();
      if (state.savePending) flushSave();
      else { setSaveStatus('saving'); scheduleSave(ta.value, 0); }
      return;
    }
    if (mod && (e.key === '/' || e.code === 'Slash')) {
      e.preventDefault();
      toggleComment();
      return;
    }
    if (e.key === 'Tab' && !mod && !e.altKey) {
      e.preventDefault();
      const v = ta.value;
      const s = ta.selectionStart;
      const en = ta.selectionEnd;
      const multi = v.slice(s, en).includes('\n');
      if (e.shiftKey) {
        transformLines((lines) => {
          let first = 0;
          const out = lines.map((l, i) => {
            const [nl, d] = dedentLine(l);
            if (i === 0) first = d;
            return nl;
          });
          return { lines: out, firstDelta: first };
        });
      } else if (multi) {
        transformLines((lines) => ({ lines: lines.map((l) => (l.trim() ? '    ' + l : l)), firstDelta: 4 }));
      } else {
        const ls = v.lastIndexOf('\n', s - 1) + 1;
        const col = s - ls;
        insertText(' '.repeat(4 - (col % 4)));
      }
      return;
    }
    if (e.key === 'Enter' && !mod && !e.altKey && !e.shiftKey) {
      e.preventDefault();
      const v = ta.value;
      const s = ta.selectionStart;
      const ls = v.lastIndexOf('\n', s - 1) + 1;
      const before = v.slice(ls, s);
      let indent = (before.match(/^[ \t]*/) || [''])[0];
      const code = before.replace(/\s+#[^'"]*$/, '').trimEnd();
      if (code.endsWith(':')) indent += '    ';
      else if (/^\s*(return|pass|break|continue|raise)\b/.test(before) && indent.length >= 4) indent = indent.slice(0, indent.length - 4);
      insertText('\n' + indent);
      return;
    }
    if (e.key === 'Backspace' && !mod && !e.altKey) {
      const s = ta.selectionStart;
      if (s !== ta.selectionEnd || s === 0) return;
      const v = ta.value;
      const ls = v.lastIndexOf('\n', s - 1) + 1;
      const before = v.slice(ls, s);
      if (before.length && /^ +$/.test(before)) {
        e.preventDefault();
        const del = ((before.length - 1) % 4) + 1;
        deleteRange(s - del, s);
      }
    }
  }

  function toggleComment() {
    transformLines((lines) => {
      const nonEmpty = lines.filter((l) => l.trim());
      if (!nonEmpty.length) return { lines, firstDelta: 0 };
      const allCommented = nonEmpty.every((l) => /^\s*#/.test(l));
      let first = 0;
      if (allCommented) {
        const out = lines.map((l, i) => {
          const nl = l.replace(/^(\s*)# ?/, '$1');
          if (i === 0) first = nl.length - l.length;
          return nl;
        });
        return { lines: out, firstDelta: first };
      }
      const minInd = Math.min(...nonEmpty.map((l) => l.match(/^\s*/)[0].length));
      const out = lines.map((l, i) => {
        if (!l.trim()) return l;
        if (i === 0) first = 2;
        return l.slice(0, minInd) + '# ' + l.slice(minInd);
      });
      return { lines: out, firstDelta: first };
    });
  }

  function onEditorInput() {
    if (state.errLine > 0) state.errLine = -1;
    queueRender();
    if (!state.qid) return;
    setSaveStatus('dirty');
    scheduleSave(ta.value);
  }

  /* ------------------------------------------------------------------ *
   * Console: tabs, tests, scratch
   * ------------------------------------------------------------------ */
  function switchTab(tab) {
    const tests = tab === 'tests';
    D.tabTests.classList.toggle('active', tests);
    D.tabScratch.classList.toggle('active', !tests);
    D.tabTests.setAttribute('aria-selected', tests ? 'true' : 'false');
    D.tabScratch.setAttribute('aria-selected', tests ? 'false' : 'true');
    D.testsView.hidden = !tests;
    D.scratchView.hidden = tests;
  }

  function placeholder(iconName, html) {
    const p = h('p');
    // html here is a fixed, author-controlled string with only <kbd> markup
    p.innerHTML = html;
    return h('div', { class: 'console-placeholder' }, icon(iconName), p);
  }

  function outBlock(kind, title, text, iconName) {
    const pre = h('pre', { class: 'mono' });
    if (text === '' || text === null || text === undefined) pre.append(h('span', { class: 'out-empty' }, '(boş)'));
    else pre.textContent = String(text);
    return h('div', { class: `out-block ${kind}` },
      h('div', { class: 'out-block-head' }, icon(iconName || 'terminal'), title), pre);
  }

  function resetTestView() {
    D.testSummary.hidden = true;
    D.testSummary.className = 'test-summary';
    D.testsTabBadge.hidden = true;
    D.consoleStatus.textContent = '';
    D.testOutput.replaceChildren(placeholder('flask', 'Kodunu yaz, <kbd>Ctrl</kbd>+<kbd>Enter</kbd> ile testleri çalıştır.'));
  }

  function restoreResult(q) {
    const r = state.lastResults[resultKey(state.packId, q.id)];
    if (r) renderTestResult(r, { quiet: true });
    else resetTestView();
  }

  function isFullPass(r) {
    return Number(r.total) > 0 && Number(r.passed) === Number(r.total) && !r.compile_error && !r.timed_out;
  }

  function extractErrorLine(text) {
    if (!text) return -1;
    const all = [...String(text).matchAll(/(?:\bline|Satır)\s+(\d+)/giu)];
    if (!all.length) return -1;
    return parseInt(all[all.length - 1][1], 10);
  }

  function setSummary(kind, iconName, title, meta) {
    D.testSummary.hidden = false;
    D.testSummary.className = `test-summary ${kind}`;
    const kids = [icon(iconName), h('span', null, title)];
    if (meta) kids.push(h('span', { class: 'meta' }, meta));
    D.testSummary.replaceChildren(...kids);
  }

  function renderTestResult(r, { quiet = false } = {}) {
    const full = isFullPass(r);
    const passed = Number(r.passed) || 0;
    const total = Number(r.total) || 0;
    const ms = Number.isFinite(Number(r.elapsed_ms)) ? fmtMs(r.elapsed_ms) : '';

    D.testsTabBadge.hidden = false;
    D.testsTabBadge.textContent = `${passed}/${total}`;
    D.testsTabBadge.className = `tab-badge ${full ? 'pass' : 'fail'}`;

    if (r.compile_error) setSummary('error', 'alert', 'Sözdizimi hatası, testler çalışmadı', ms ? `• ${ms}` : '');
    else if (r.timed_out) setSummary('error', 'clock', `Zaman aşımı • ${passed}/${total} Test Geçti`, ms ? `• ${ms}` : '');
    else if (full) setSummary('pass', 'check', `${passed}/${total} Test Geçti`, ms ? `• ${ms}` : '');
    else setSummary(total ? 'fail' : 'error', total ? 'x' : 'alert', `${passed}/${total} Test Geçti`, ms ? `• ${ms}` : '');

    const out = [];
    if (r.compile_error) {
      out.push(outBlock('compile', 'Derleme / Sözdizimi Hatası', r.compile_error, 'alert'));
      state.errLine = extractErrorLine(r.compile_error);
      renderGutter();
    }
    if (r.timed_out) {
      out.push(outBlock('warn', 'Zaman aşımı', 'Kod süre sınırını aştı. Sonsuz döngü ya da çok yavaş bir işlem olabilir.', 'clock'));
    }
    if (r.error && r.error !== r.compile_error) out.push(outBlock('err', 'Hata', r.error, 'alert'));
    if (r.stdout && String(r.stdout).trim()) out.push(outBlock('stdout', 'Program Çıktısı', r.stdout, 'terminal'));

    const results = Array.isArray(r.results) ? r.results : [];
    results.forEach((t, i) => {
      const ok = !!t.passed;
      const body = h('div', { class: 'test-card-body' });
      if (t.error) {
        body.append(h('span', { class: 'label' }, 'Hata'), h('pre', { class: 'mono err-text' }, String(t.error)));
      }
      if (t.stdout && String(t.stdout).trim()) {
        body.append(h('span', { class: 'label' }, 'Çıktı'), h('pre', { class: 'mono' }, String(t.stdout)));
      }
      const card = h('div', { class: `test-card ${ok ? 'pass' : 'fail'}` },
        h('div', { class: 'test-card-head' },
          h('span', { class: 'test-badge' }, icon(ok ? 'check' : 'x'), ok ? 'GEÇTİ' : 'KALDI'),
          h('span', { class: 'name mono', title: t.name || '' }, t.name || `test ${i + 1}`)));
      if (body.childNodes.length) card.append(body);
      out.push(card);
    });

    if (full) {
      const qs = questions();
      const i = questionIndex(state.qid);
      const hasNext = i >= 0 && i < qs.length - 1;
      const p = h('p', null, hasNext ? 'Tebrikler, tüm testler geçti.' : 'Tebrikler, bu paketin son sorusunu da geçtin.');
      let btn;
      if (hasNext) {
        btn = h('button', { class: 'btn btn-primary btn-sm', type: 'button' }, 'Sonraki Soru', icon('right'));
        btn.addEventListener('click', () => gotoRelative(1));
      } else {
        btn = h('button', { class: 'btn btn-primary btn-sm', type: 'button' }, icon('flag'), examActive() ? 'Sınavı Bitir & Sonuçları Gör' : 'Testi Bitir & Sonuçları Gör');
        btn.addEventListener('click', () => finishTest());
      }
      out.push(h('div', { class: 'next-cta' }, p, btn || null));
    }

    if (!out.length) out.push(placeholder('flask', 'Test sonucu boş geldi.'));
    D.testOutput.replaceChildren(...out);
    if (!quiet) D.testsView.scrollTop = 0;
  }

  function compactResult(r) {
    if (!r) return undefined;
    return {
      passed: r.passed,
      total: r.total,
      elapsed_ms: r.elapsed_ms,
      compile_error: trunc(r.compile_error || ''),
      timed_out: !!r.timed_out,
      error: trunc(r.error || ''),
      stdout: trunc(r.stdout || ''),
      results: (Array.isArray(r.results) ? r.results : []).slice(0, 20).map((t) => ({
        name: t.name,
        passed: !!t.passed,
        error: trunc(t.error || '', 800),
        stdout: trunc(t.stdout || '', 500),
      })),
    };
  }

  function setRunBusy(btn, busy) {
    btn.disabled = busy;
    btn.classList.toggle('is-busy', busy);
  }

  async function runTests() {
    const q = currentQuestion();
    if (!q || qType(q) !== 'code' || state.running) return;
    state.running = true;
    setRunBusy(D.runTestsBtn, true);
    switchTab('tests');
    setSummary('running', 'flask', 'Testler çalışıyor…', '');
    D.consoleStatus.textContent = '';

    const packId = state.packId;
    const qid = q.id;
    const code = ta.value;
    const r = await api('/api/run-tests', { method: 'POST', body: { pack_id: packId, question_id: qid, code } });

    state.running = false;
    setRunBusy(D.runTestsBtn, false);

    const isResult = r && (typeof r.total === 'number' || typeof r.passed === 'number' || r.compile_error || Array.isArray(r.results));
    if (!isResult) {
      if (packId === state.packId && qid === state.qid) {
        setSummary('error', 'alert', 'Testler çalıştırılamadı', '');
        D.testOutput.replaceChildren(outBlock('err', 'Hata', r.error || 'Bilinmeyen hata.', 'alert'));
      }
      toast('error', 'Testler çalıştırılamadı', r.error || '');
      return;
    }

    state.lastResults[resultKey(packId, qid)] = r;
    const full = isFullPass(r);

    // Server stored the code with the run; mirror that locally.
    const cache = state.packCache[packId];
    if (cache) {
      const prev = cache.progress[qid] || {};
      cache.progress[qid] = {
        ...prev,
        code,
        passed: !!prev.passed || full,
        passed_count: Number(r.passed) || 0,
        total_count: Number(r.total) || 0,
        attempts: (Number(prev.attempts) || 0) + 1,
        solved_at: prev.solved_at || (full ? new Date().toISOString() : null),
      };
    }
    const k = K.code(packId, qid);
    const entry = LS.getJSON(k);
    if (entry && entry.code === code) LS.setJSON(k, { ...entry, synced: true });
    if (state.savePending && state.savePending.qid === qid && state.savePending.code === code) cancelPendingSave();
    if (packId === state.packId && qid === state.qid && !state.savePending) setSaveStatus('saved');

    if (state.exam && state.exam.packId === packId) {
      state.exam.tried = state.exam.tried || {};
      state.exam.tried[qid] = true;
      LS.setJSON(K.exam, state.exam);
    }
    let examNew = false;
    if (full && state.exam && state.exam.packId === packId && !state.exam.solved[qid]) {
      state.exam.solved[qid] = { at: Date.now(), points: Number(q.points) || 0 };
      LS.setJSON(K.exam, state.exam);
      examNew = true;
    }

    const now = new Date();
    D.consoleStatus.textContent = `son çalıştırma ${now.toLocaleTimeString('tr-TR')}`;
    if (packId === state.packId && qid === state.qid) {
      renderTestResult(r);
      renderProblem(q);
    }
    if (packId === state.packId) { renderStepper(); updatePlayerNav(); }

    if (full) {
      D.editorPanel.classList.add('celebrate');
      setTimeout(() => D.editorPanel.classList.remove('celebrate'), 1600);
      const pts = Number(q.points) || 0;
      if (r.newly_solved) {
        toast('celebrate', `+${pts}p · Tüm testler geçti`, cleanTitle(q.title));
      } else if (examNew) {
        toast('celebrate', `Sınavda +${pts}p`, cleanTitle(q.title));
      } else {
        toast('success', 'Tüm testler geçti', 'Bu soruyu daha önce de çözmüştün.', { timeout: 2600 });
      }
    }
    if (r.newly_solved) {
      const meta = packMeta(packId);
      if (meta) meta.solved_count = (Number(meta.solved_count) || 0) + 1;
      updateGlobalProgress();
      loadPacks();
    }
  }

  async function runScratch() {
    if (state.scratchRunning || ta.disabled) return;
    state.scratchRunning = true;
    setRunBusy(D.runScratchBtn, true);
    setRunBusy(D.scratchRunBtn, true);
    switchTab('scratch');
    D.scratchOutput.replaceChildren(h('div', { class: 'test-summary running' }, icon('terminal'), h('span', null, 'Çalışıyor…')));

    const body = { code: ta.value };
    const extra = D.scratchExtra.value;
    if (extra.trim()) body.extra_code = extra;
    const r = await api('/api/run-scratch', { method: 'POST', body });

    state.scratchRunning = false;
    setRunBusy(D.runScratchBtn, false);
    setRunBusy(D.scratchRunBtn, false);

    const out = [];
    const hasRun = r && ('stdout' in r || 'stderr' in r || 'elapsed_ms' in r);
    if (!hasRun) {
      out.push(outBlock('err', 'Çalıştırılamadı', r.error || 'Bilinmeyen hata.', 'alert'));
    } else {
      const failed = !!(r.error || r.timed_out || (r.stderr && String(r.stderr).trim()));
      out.push(h('div', { class: `test-summary ${failed ? 'error' : 'pass'}` },
        icon(failed ? 'alert' : 'check'),
        h('span', null, r.timed_out ? 'Zaman aşımı' : failed ? 'Hata ile bitti' : 'Çalıştı'),
        h('span', { class: 'meta' }, r.elapsed_ms !== undefined ? `• ${fmtMs(r.elapsed_ms)}` : '')));
      out.push(outBlock('stdout', 'stdout', r.stdout || '', 'terminal'));
      if (r.stderr && String(r.stderr).trim()) out.push(outBlock('stderr', 'stderr', r.stderr, 'alert'));
      if (r.error) out.push(outBlock('err', 'Hata', r.error, 'alert'));
      if (r.timed_out) out.push(outBlock('warn', 'Zaman aşımı', 'Kod süre sınırını aştı. input() bekleyen ya da bitmeyen bir döngü olabilir.', 'clock'));
      const errLine = extractErrorLine(r.stderr || r.error || '');
      if (errLine > 0 && errLine <= body.code.split('\n').length) { state.errLine = errLine; renderGutter(); }
    }
    D.scratchOutput.replaceChildren(...out);
    D.scratchView.scrollTop = 0;
  }

  /* ------------------------------------------------------------------ *
   * AI providers, API credentials & LAN info
   * ------------------------------------------------------------------ */
  function isApiProvider(p) {
    return !!p && (p.kind === 'api' || API_IDS.includes(p.id));
  }

  function engineProviders() {
    return state.providers.filter((p) => ENGINE_IDS.includes(p.id) || p.kind === 'cli' || p.kind === 'api');
  }

  function isProviderReady(p) {
    if (!p) return false;
    return isApiProvider(p) ? !!p.authenticated : !!(p.installed && p.authenticated);
  }

  async function loadProviders() {
    D.providersRefreshBtn.disabled = true;
    const r = await api('/api/providers');
    D.providersRefreshBtn.disabled = false;
    if (!r.ok) {
      state.providers = [];
      D.providersList.replaceChildren(h('div', { class: 'callout callout-error' }, r.error || 'Sağlayıcı durumu alınamadı.'));
      updateProvidersPill();
      renderDefaultProviderGroup();
      return;
    }
    state.providers = Array.isArray(r.providers) ? r.providers : [];
    healStaleProvider();
    updateProvidersPill();
    renderProvidersList();
    renderDefaultProviderGroup();
  }

  /** A stored engine that is no longer ready (e.g. Gemini CLI OAuth shut down) falls back to 'auto'. */
  function healStaleProvider() {
    if (state.provider === 'auto' || state.provider === 'custom') return;
    const sel = state.providers.find((x) => x.id === state.provider);
    if (isProviderReady(sel)) return;
    const ready = engineProviders().filter(isProviderReady);
    if (!ready.length) return;
    state.provider = 'auto';
    LS.set(K.provider, 'auto');
    const genSel = document.getElementById('genProvider');
    if (genSel && 'value' in genSel) genSel.value = 'auto';
  }

  /** Informs the user when the backend replaced the chosen engine with another ready one. */
  function notifyFallback(r) {
    if (!r || !r.fallback_from) return;
    toast('info', 'Otomatik sağlayıcı geçişi',
      `${providerLabel(r.fallback_from)} yerine ${providerLabel(r.provider_used)} kullanıldı`);
  }

  function providerStatus(p) {
    if (!p) return 'off';
    if (isApiProvider(p)) return p.authenticated ? 'ok' : 'warn';
    if (p.installed && p.authenticated) return 'ok';
    if (p.installed) return 'warn';
    return 'off';
  }

  function updateProvidersPill() {
    const engines = engineProviders();
    const ready = engines.filter(isProviderReady);
    const installed = engines.filter((p) => p.installed || isApiProvider(p));
    let dot = ready.length ? 'ok' : installed.length ? 'warn' : 'off';
    if (ENGINE_IDS.includes(state.provider)) dot = providerStatus(state.providers.find((x) => x.id === state.provider));
    D.providersDot.className = 'status-dot ' + dot;
    let label = providerLabel(state.provider);
    if (state.provider === 'auto' && ready.length) label = `Otomatik · ${providerLabel(ready[0].id)}`;
    D.providersLabel.textContent = label;
    D.providersPill.title = ready.length
      ? `Bağlı: ${ready.map((p) => p.name || providerLabel(p.id)).join(', ')}`
      : (state.providers.length ? 'Hazır AI sağlayıcı yok. CLI girişi veya API anahtarı eklemek için tıkla.' : 'AI durumu bilinmiyor.');
    D.coachProvider.textContent = providerLabel(state.provider);
    renderGenProviderPills();
  }

  function setDefaultProvider(id) {
    if (!PROVIDER_IDS.includes(id)) return;
    state.provider = id;
    LS.set(K.provider, id);
    updateProvidersPill();
    renderDefaultProviderGroup();
    renderProvidersList();
  }

  function renderDefaultProviderGroup() {
    const g = D.defaultProviderGroup;
    g.replaceChildren();
    for (const id of PROVIDER_IDS) {
      const p = state.providers.find((x) => x.id === id);
      const on = id === state.provider;
      const b = h('button', { type: 'button', role: 'radio', 'aria-checked': on ? 'true' : 'false', title: p && p.note ? p.note : '' });
      if (ENGINE_IDS.includes(id)) b.append(h('span', { class: `status-dot ${providerStatus(p)}` }));
      b.append(PROVIDER_LABELS[id]);
      b.addEventListener('click', () => setDefaultProvider(id));
      g.append(b);
    }
  }

  function kvRow(label, value) {
    const copy = h('button', { class: 'icon-btn', type: 'button', title: 'Kopyala', 'aria-label': `${label} kopyala` }, icon('copy'));
    copy.addEventListener('click', () => copyText(value));
    return [h('dt', null, label), h('dd', { title: value }, value), copy];
  }

  const providerTests = {};

  function focusCredInputForProvider(pid) {
    const el = pid === 'gemini_api' ? D.credGeminiKey : pid === 'claude_api' ? D.credAnthropicKey : null;
    if (!el) return;
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setTimeout(() => el.focus({ preventScroll: true }), 180);
  }

  function renderProvidersList() {
    const list = D.providersList;
    const engines = engineProviders();
    if (!engines.length) {
      if (state.providers.length || !list.querySelector('.callout-error')) {
        list.replaceChildren(h('div', { class: 'muted small' }, 'Sağlayıcı bilgisi yok.'));
      }
      return;
    }
    const auto = state.providers.find((p) => p.id === 'auto');
    const nodes = [];
    if (auto && auto.note) nodes.push(h('p', { class: 'muted small' }, h('strong', null, 'Otomatik: '), auto.note));
    for (const p of engines) {
      const apiMode = isApiProvider(p);
      const st = providerStatus(p);
      const badge = apiMode
        ? (st === 'ok'
            ? h('span', { class: 'tag tag-green' }, icon('check'), 'Anahtar Hazır')
            : h('span', { class: 'tag tag-amber' }, icon('key'), 'Anahtar Gerekli'))
        : (st === 'ok'
            ? h('span', { class: 'tag tag-green' }, icon('check'), 'Bağlı & Hazır')
            : st === 'warn'
              ? h('span', { class: 'tag tag-amber' }, icon('key'), 'Kurulu (Giriş Gerekli)')
              : h('span', { class: 'tag tag-muted' }, icon('x'), 'Kurulu Değil'));
      const kindTag = apiMode
        ? h('span', { class: 'tag tag-sky' }, 'API')
        : h('span', { class: 'tag tag-muted' }, 'CLI');
      const head = h('div', { class: 'provider-card-head' },
        h('strong', null, h('span', { class: `status-dot ${st}` }), p.name || providerLabel(p.id)),
        kindTag,
        badge,
        p.recommended ? h('span', { class: 'tag tag-violet' }, 'Önerilen') : null,
        h('span', { class: 'bar-spacer' }),
        p.id === state.provider ? h('span', { class: 'tag tag-red' }, 'Varsayılan') : null);
      const card = h('div', { class: `provider-card ${st === 'ok' ? 'ready' : st === 'warn' ? 'need-login' : ''}${p.id === state.provider ? ' active' : ''}` }, head);
      if (p.note) {
        const note = h('p', { class: 'muted small' });
        appendInline(note, p.note);
        card.append(note);
      }
      const kv = h('dl', { class: 'kv' });
      if (p.path) kv.append(...kvRow('Konum', p.path));
      if (p.login_cmd) kv.append(...kvRow('Giriş', p.login_cmd));
      if (kv.childNodes.length) card.append(kv);
      const actions = h('div', { class: 'provider-actions' });
      if (apiMode && !p.authenticated) {
        const kb = h('button', { class: 'btn btn-sm btn-secondary', type: 'button' }, icon('key'), 'Anahtar Gir');
        kb.addEventListener('click', () => focusCredInputForProvider(p.id));
        actions.append(kb);
      }
      if (!apiMode && p.installed && p.login_cmd) {
        const b = h('button', { class: `btn btn-sm ${st === 'ok' ? 'btn-ghost' : 'btn-secondary'}`, type: 'button' }, icon('terminal'), 'Terminalde Giriş Aç');
        b.addEventListener('click', () => openLogin(p, b));
        actions.append(b);
      }
      if (apiMode ? p.authenticated : p.installed) {
        const tb = h('button', { class: 'btn btn-sm btn-ghost', type: 'button' }, icon('flask'), 'Test Et');
        tb.addEventListener('click', () => testProviderConnection(p, tb));
        actions.append(tb);
      }
      if (p.id !== state.provider) {
        const b = h('button', { class: 'btn btn-sm btn-ghost', type: 'button' }, 'Varsayılan Yap');
        b.addEventListener('click', () => setDefaultProvider(p.id));
        actions.append(b);
      }
      if (actions.childNodes.length) card.append(actions);
      const testRes = providerTests[p.id];
      if (testRes) {
        card.append(h('div', { class: `provider-test-msg ${testRes.ok ? 'ok' : 'err'}` }, testRes.text));
      }
      nodes.push(card);
    }
    list.replaceChildren(...nodes);
  }

  async function testProviderConnection(p, btn) {
    setRunBusy(btn, true);
    providerTests[p.id] = { ok: true, text: 'Bağlantı test ediliyor…' };
    renderProvidersList();
    const sig = typeof AbortSignal !== 'undefined' && AbortSignal.timeout ? AbortSignal.timeout(30000) : undefined;
    const r = await api('/api/providers/test', {
      method: 'POST',
      body: { provider_id: p.id, model: state.model || undefined },
      signal: sig,
    });
    if (r.ok) {
      const sec = ((r.elapsed_ms || 0) / 1000).toFixed(1);
      providerTests[p.id] = { ok: true, text: `✓ Çalışıyor (${sec} sn)${r.message ? ` · ${r.message}` : ''}` };
    } else {
      providerTests[p.id] = { ok: false, text: r.error || 'Bağlantı testi başarısız.' };
    }
    renderProvidersList();
  }

  async function openLogin(p, btn) {
    setRunBusy(btn, true);
    const r = await api('/api/providers/login', { method: 'POST', body: { provider_id: p.id } });
    setRunBusy(btn, false);
    const cmd = r.command || p.login_cmd || '';
    if (r.ok && r.launched) {
      toast('success', 'Terminal açıldı', (r.message || 'Girişi terminalde tamamla, sonra Yenile\'ye bas.'), { timeout: 7000 });
    } else {
      toast(r.ok ? 'info' : 'warn', r.ok ? 'Terminal açılamadı' : 'Giriş başlatılamadı',
        `${r.message || r.error || ''}${cmd ? `\nKomutu kendin çalıştır: ${cmd}` : ''}`.trim(),
        { timeout: 9000, action: cmd ? { label: 'Komutu kopyala', run: () => copyText(cmd) } : null });
    }
  }

  function renderCredentials(creds) {
    state.credentials = creds || null;
    if (!creds) return;
    const setSecretRow = (info, inputEl, statusEl, clearBtn) => {
      const isSet = !!(info && info.set);
      statusEl.textContent = isSet ? `Ayarlı (${info.masked || '****'})` : 'Ayarlanmadı';
      statusEl.className = `tag ${isSet ? 'tag-green' : 'tag-muted'}`;
      clearBtn.hidden = !isSet;
      inputEl.value = '';
      if (isSet && info.masked) inputEl.placeholder = `Kayıtlı: ${info.masked} (değiştirmek için yenisini gir)`;
    };
    setSecretRow(creds.gemini_api_key, D.credGeminiKey, D.credGeminiStatus, D.credGeminiClear);
    setSecretRow(creds.anthropic_api_key, D.credAnthropicKey, D.credAnthropicStatus, D.credAnthropicClear);
    setSecretRow(creds.openai_api_key, D.credOpenaiKey, D.credOpenaiStatus, D.credOpenaiClear);
    setSecretRow(creds.notebooklm_oauth_token, D.credNlmToken, D.credNlmStatus, D.credNlmClear);

    const gcp = String(creds.google_cloud_project || '').trim();
    D.credGcpProject.value = gcp;
    D.credGcpStatus.textContent = gcp ? gcp : 'Ayarlanmadı';
    D.credGcpStatus.className = `tag ${gcp ? 'tag-green' : 'tag-muted'}`;
    D.credGcpClear.hidden = !gcp;

    D.credsGcloudBadge.textContent = creds.gcloud_available ? 'gcloud CLI mevcut' : 'gcloud CLI yok';
    D.credsGcloudBadge.className = `tag ${creds.gcloud_available ? 'tag-green' : 'tag-muted'}`;
  }

  async function loadCredentials() {
    const r = await api('/api/credentials');
    if (!r.ok) {
      D.credsStatusMsg.textContent = r.error || 'Kimlik bilgileri okunamadı.';
      return;
    }
    D.credsStatusMsg.textContent = '';
    renderCredentials(r.credentials);
  }

  async function saveCredentials(e) {
    if (e) e.preventDefault();
    const payload = {};
    const gk = D.credGeminiKey.value.trim();
    const ak = D.credAnthropicKey.value.trim();
    const ok = D.credOpenaiKey.value.trim();
    const nt = D.credNlmToken.value.trim();
    const gcp = D.credGcpProject.value.trim();
    const prevGcp = String((state.credentials && state.credentials.google_cloud_project) || '').trim();

    if (gk) payload.gemini_api_key = gk;
    if (ak) payload.anthropic_api_key = ak;
    if (ok) payload.openai_api_key = ok;
    if (nt) payload.notebooklm_oauth_token = nt;
    if (gcp !== prevGcp) payload.google_cloud_project = gcp;

    if (!Object.keys(payload).length) {
      D.credsStatusMsg.textContent = 'Değişiklik yapılmadı.';
      return;
    }

    setRunBusy(D.credsSaveBtn, true);
    D.credsStatusMsg.textContent = 'Kaydediliyor…';
    const r = await api('/api/credentials', { method: 'POST', body: payload });
    setRunBusy(D.credsSaveBtn, false);
    if (!r.ok) {
      D.credsStatusMsg.textContent = r.error || 'Kaydedilemedi.';
      toast('error', 'Anahtarlar kaydedilemedi', r.error || '');
      return;
    }
    renderCredentials(r.credentials);
    D.credsStatusMsg.textContent = 'Kaydedildi.';
    toast('success', 'Kimlik bilgileri güncellendi', 'AI sağlayıcıları yenileniyor…', { timeout: 2600 });
    loadProviders();
  }

  async function clearCredentialField(field, label) {
    const r = await api('/api/credentials', { method: 'POST', body: { [field]: '' } });
    if (!r.ok) {
      toast('error', `${label} silinemedi`, r.error || '');
      return;
    }
    renderCredentials(r.credentials);
    D.credsStatusMsg.textContent = `${label} temizlendi.`;
    toast('info', `${label} temizlendi`, '', { timeout: 2200 });
    loadProviders();
  }

  async function loadNetworkInfo() {
    const r = await api('/api/network-info');
    if (!r.ok) {
      D.lanHostBadge.textContent = 'bilinmiyor';
      D.lanUrlsList.replaceChildren(h('div', { class: 'muted small' }, r.error || 'Ağ bilgisi alınamadı.'));
      return;
    }
    state.networkInfo = r;
    D.lanHostBadge.textContent = `${r.host || '127.0.0.1'}:${r.port || 8765}`;
    const urls = Array.isArray(r.lan_urls) ? r.lan_urls.filter(Boolean) : [];
    if (!urls.length) {
      D.lanUrlsList.replaceChildren(
        h('div', { class: 'muted small' },
          'LAN adresi bulunamadı veya sunucu yalnızca yerel bağlantıya (127.0.0.1) açık. Telefondan bağlanmak için sunucuyu ',
          h('code', { class: 'inline-code' }, '--host 0.0.0.0'), ' ile başlat.'));
      return;
    }
    const rows = urls.map((rawUrl) => {
      const base = String(rawUrl).replace(/\/+$/, '');
      // Token hash'te taşınır: sunucu loglarına ve Referer başlığına düşmez.
      const url = r.lan_token ? `${base}/#token=${encodeURIComponent(String(r.lan_token))}` : base;
      const copyBtn = h('button', { class: 'icon-btn', type: 'button', title: 'Bağlantıyı kopyala', 'aria-label': `${base} bağlantısını kopyala` }, icon('copy'));
      copyBtn.addEventListener('click', () => copyText(url));
      const qrBtn = h('button', { class: 'icon-btn', type: 'button', title: 'QR kodu göster', 'aria-label': `${base} için QR kodu göster`, 'aria-expanded': 'false' }, icon('grid'));
      const row = h('div', { class: 'lan-url-row' },
        icon('wifi', 'icon dim'),
        h('a', { class: 'mono', href: url, target: '_blank', rel: 'noopener noreferrer', title: r.lan_token ? `${base} (eşleştirme kodu dahil)` : base }, base),
        qrBtn,
        copyBtn);
      qrBtn.addEventListener('click', () => toggleLanQr(row, qrBtn, url, base));
      return row;
    });
    if (r.lan_mode && r.lan_token) {
      const token = String(r.lan_token);
      const tokenBtn = h('button', { class: 'icon-btn', type: 'button', title: 'Token\'ı kopyala', 'aria-label': 'LAN eşleştirme token\'ını kopyala' }, icon('copy'));
      tokenBtn.addEventListener('click', () => copyText(token));
      rows.push(h('div', { class: 'lan-url-row lan-token-row' },
        icon('key', 'icon dim'),
        h('span', { class: 'muted small' }, 'LAN Eşleştirme Token\'ı:'),
        h('code', { class: 'mono', title: 'Telefondaki uygulamaya bu token\'ı gir' }, token),
        tokenBtn));
    }
    if (getLanToken()) {
      const forgetBtn = h('button', { class: 'btn btn-ghost btn-sm', type: 'button' }, icon('x'), 'Bu cihazdaki erişim kodunu unut');
      forgetBtn.addEventListener('click', () => {
        forgetLanToken();
        toast('info', 'Erişim kodu silindi', 'Bu cihaz bir sonraki istekte kodu yeniden soracak.', { timeout: 3200 });
        forgetBtn.remove();
      });
      rows.push(h('div', { class: 'lan-url-row lan-forget-row' }, forgetBtn));
    }
    D.lanUrlsList.replaceChildren(...rows);
  }

  /** Builds an SVG element for `text` without innerHTML (offline, MIT qrcode-generator). */
  function buildQrSvg(text) {
    if (typeof window.qrcode !== 'function') return null;
    const qr = window.qrcode(0, 'M');
    qr.addData(String(text), 'Byte');
    qr.make();
    const svgText = qr.createSvgTag(4, 2);
    const doc = new DOMParser().parseFromString(svgText, 'image/svg+xml');
    const root = doc.documentElement;
    if (!root || root.nodeName.toLowerCase() !== 'svg' || doc.getElementsByTagName('parsererror').length) return null;
    // Yalnız rect/path içeren temiz SVG kabul edilir.
    const bad = root.querySelector('script, foreignObject, image, use, a');
    if (bad) return null;
    const svg = document.importNode(root, true);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Bağlantı QR kodu');
    return svg;
  }

  function closeLanQr() {
    const box = D.lanUrlsList.querySelector('.lan-qr-box');
    if (box) box.remove();
    D.lanUrlsList.querySelectorAll('[aria-expanded="true"]').forEach((b) => b.setAttribute('aria-expanded', 'false'));
  }

  function toggleLanQr(row, btn, url, base) {
    const open = btn.getAttribute('aria-expanded') === 'true';
    closeLanQr();
    if (open) return;
    let svg = null;
    try {
      svg = buildQrSvg(url);
    } catch (err) {
      svg = null;
    }
    if (!svg) {
      toast('error', 'QR kodu oluşturulamadı', typeof window.qrcode === 'function' ? 'Bağlantı QR için çok uzun olabilir.' : 'QR kütüphanesi yüklenemedi.');
      return;
    }
    const closeBtn = h('button', { class: 'btn btn-ghost btn-sm', type: 'button' }, icon('close'), 'Kapat');
    closeBtn.addEventListener('click', () => { closeLanQr(); btn.focus({ preventScroll: true }); });
    const box = h('div', { class: 'lan-qr-box' },
      h('div', { class: 'lan-qr-code' }, svg),
      h('div', { class: 'lan-qr-caption small' }, `Telefon kamerasıyla okut: ${base}`),
      closeBtn);
    row.after(box);
    btn.setAttribute('aria-expanded', 'true');
  }

  function openProviders({ focusCred = null } = {}) {
    D.customCommandInput.value = state.customCommand;
    D.defaultModelInput.value = state.model;
    renderDefaultProviderGroup();
    renderProvidersList();
    openModal('providersModal');
    loadProviders();
    loadCredentials();
    loadNetworkInfo();
    if (focusCred) {
      setTimeout(() => {
        const el = $(focusCred);
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
          el.focus({ preventScroll: true });
        }
      }, 220);
    }
  }

  /** Common AI request fields. Returns null when the custom command is missing. */
  function aiOptions(providerId, model) {
    const o = { provider_id: providerId };
    const m = String(model || '').trim();
    if (m) o.model = m;
    if (providerId === 'custom') {
      const cmd = state.customCommand.trim();
      if (!cmd) return null;
      o.custom_command = cmd;
    }
    return o;
  }

  /* ------------------------------------------------------------------ *
   * AI Coach
   * ------------------------------------------------------------------ */
  async function askCoach(mode) {
    const q = currentQuestion();
    if (!q || state.coachBusy) return;
    if (state.exam) {
      toast('warn', 'AI Koç kapalı', 'Sınav Modu açıkken AI Koç kullanılamaz.');
      return;
    }
    const base = aiOptions(state.provider, state.model);
    if (!base) {
      toast('warn', 'Özel CLI komutu boş', 'AI Bağlantıları penceresinden komutu gir.');
      openProviders();
      return;
    }
    const last = state.lastResults[resultKey(state.packId, q.id)];
    const body = { ...base, pack_id: state.packId, question_id: q.id, code: ta.value, mode };
    if (last) body.last_result = compactResult(last);

    const token = ++state.coachToken;
    state.coachBusy = true;
    const btns = $$('[data-coach-mode]', D.coachBox);
    btns.forEach((b) => { b.disabled = true; b.classList.toggle('is-busy', b.dataset.coachMode === mode); });
    D.coachOutput.hidden = false;
    D.coachOutput.classList.add('loading');
    D.coachOutput.classList.remove('error');
    const started = Date.now();
    const tick = () => { D.coachMeta.textContent = `${providerLabel(state.provider)} · ${COACH_MODE_LABELS[mode] || mode} · ${Math.floor((Date.now() - started) / 1000)} sn`; };
    tick();
    const timer = setInterval(tick, 1000);
    D.coachBody.replaceChildren(h('p', null, mode === 'explain_error' && !last
      ? 'Henüz test çalıştırmadın; koç kodunu okuyup olası hataları arıyor…'
      : 'AI Koç düşünüyor…'));

    const r = await api('/api/ai-coach', { method: 'POST', body });
    clearInterval(timer);
    state.coachBusy = false;
    btns.forEach((b) => { b.disabled = false; b.classList.remove('is-busy'); });
    if (token !== state.coachToken) return; // user moved to another question
    D.coachOutput.classList.remove('loading');
    if (!r.ok) {
      D.coachOutput.classList.add('error');
      D.coachMeta.textContent = `${providerLabel(r.provider_used || state.provider)} · hata`;
      D.coachBody.replaceChildren(h('div', { class: 'callout callout-error' }, r.error || 'AI Koç yanıt veremedi.'));
      return;
    }
    notifyFallback(r);
    D.coachMeta.textContent = [providerLabel(r.provider_used), COACH_MODE_LABELS[r.mode] || COACH_MODE_LABELS[mode], fmtMs(r.elapsed_ms)].filter(Boolean).join(' · ');
    renderMarkdown(D.coachBody, r.response || '_Boş yanıt geldi._');
  }

  /* ------------------------------------------------------------------ *
   * Studio · generate a test pack from notes
   * ------------------------------------------------------------------ */
  function renderGenProviderPills() {
    const g = D.genProviderPills;
    if (!g) return;
    g.replaceChildren(...PROVIDER_IDS.map((id) => {
      const p = state.providers.find((x) => x.id === id);
      const on = id === state.provider;
      const b = h('button', {
        type: 'button',
        class: 'provider-pill',
        role: 'radio',
        'aria-checked': on ? 'true' : 'false',
        disabled: state.genBusy,
        title: p && p.note ? p.note : (id === 'auto' ? 'Hazır olan ilk sağlayıcı kullanılır' : PROVIDER_LABELS[id]),
      });
      if (ENGINE_IDS.includes(id)) b.append(h('span', { class: `status-dot ${providerStatus(p)}` }));
      else if (id === 'auto') b.append(h('span', { class: `status-dot ${engineProviders().some(isProviderReady) ? 'ok' : 'off'}` }));
      else b.append(h('span', { class: `status-dot ${state.customCommand.trim() ? 'ok' : 'off'}` }));
      b.append(PROVIDER_LABELS[id]);
      b.addEventListener('click', () => { if (!state.genBusy) setDefaultProvider(id); });
      return b;
    }));
    D.genCustomHint.hidden = !(state.provider === 'custom' && !state.customCommand.trim());
    D.genModel.placeholder = state.model ? `varsayılan: ${state.model}` : 'boş: varsayılan model';
  }

  function setGenMode(m) {
    if (!GEN_MODES.includes(m)) return;
    state.genMode = m;
    LS.set(K.genMode, m);
    $$('.mode-card[data-mode]', D.modeCards).forEach((c) => c.setAttribute('aria-checked', c.dataset.mode === m ? 'true' : 'false'));
  }

  function setGenSubject(s, { autoSwitchMode = true } = {}) {
    if (!GEN_SUBJECTS.includes(s)) return;
    state.genSubject = s;
    LS.set(K.genSubject, s);
    $$('.chip[data-subject]', D.subjectChips).forEach((c) => c.setAttribute('aria-checked', c.dataset.subject === s ? 'true' : 'false'));
    if (autoSwitchMode && (s === 'math' || s === 'science' || s === 'verbal') && state.genMode !== 'mcq') {
      setGenMode('mcq');
    }
  }

  function setGenCount(n) {
    const v = Number(n);
    if (!GEN_COUNTS.includes(v)) return;
    state.genCount = v;
    LS.set(K.genCount, String(v));
    $$('.chip[data-count]', D.countChips).forEach((c) => c.setAttribute('aria-checked', Number(c.dataset.count) === v ? 'true' : 'false'));
  }

  function setGenDiff(d) {
    if (!GEN_DIFFS.includes(d)) return;
    state.genDiff = d;
    LS.set(K.genDiff, d);
    $$('.chip[data-diff]', D.diffChips).forEach((c) => c.setAttribute('aria-checked', c.dataset.diff === d ? 'true' : 'false'));
  }

  function updateSourceMeta() {
    const n = D.sourceText.value.length;
    const parts = [`${fmtNum(n)} karakter`];
    if (state.genSourceMeta) parts.push(state.genSourceMeta);
    if (state.genSourceFilename) parts.push(state.genSourceFilename);
    D.sourceMeta.textContent = parts.join(' · ');
    D.sourceClearBtn.hidden = n === 0 && !state.genSourceFilename;
  }

  function clearSource() {
    if (state.genBusy) return;
    D.sourceText.value = '';
    state.genSourceFilename = '';
    state.genSourceMeta = '';
    updateSourceMeta();
    showGenError('');
    D.sourceText.focus();
  }

  function showGenError(msg) {
    D.genError.hidden = !msg;
    D.genError.textContent = msg || '';
  }

  async function loadPresets() {
    const r = await api('/api/preset-notes');
    if (!r.ok) {
      D.presetList.replaceChildren(h('span', { class: 'muted small' }, 'Hazır notlar yüklenemedi.'));
      renderNbPresets();
      return;
    }
    state.presetsLoaded = true;
    const presets = Array.isArray(r.presets) ? r.presets : [];
    state.presets = presets;
    if (!presets.length) {
      D.presetList.replaceChildren(h('span', { class: 'muted small' }, 'Hazır not bulunamadı.'));
      renderNbPresets();
      return;
    }
    D.presetList.replaceChildren(...presets.map((p) => {
      const b = h('button', { class: 'preset-btn', type: 'button', title: p.filename || '' },
        icon('file'), h('span', null, p.name || p.filename || p.id),
        p.size ? h('span', { class: 'size' }, fmtBytes(p.size)) : null);
      b.addEventListener('click', () => loadPreset(p, b));
      return b;
    }));
    renderNbPresets();
  }

  async function loadPreset(p, btn) {
    if (state.genBusy) return;
    btn.disabled = true;
    const r = await api(`/api/preset-notes/${encodeURIComponent(p.id)}`);
    btn.disabled = false;
    if (!r.ok) {
      toast('error', 'Not yüklenemedi', r.error);
      return;
    }
    D.sourceText.value = r.text || '';
    state.genSourceFilename = r.filename || p.filename || '';
    state.genSourceMeta = '';
    if (!D.genTitle.value.trim() && p.name) D.genTitle.placeholder = `ör. ${p.name} Provası`;
    updateSourceMeta();
    showGenError('');
    toast('success', 'Not yüklendi', `${p.name || r.filename} · ${fmtNum((r.text || '').length)} karakter`, { timeout: 2600 });
  }

  async function handleFile(file) {
    if (!file || state.genBusy) return;
    if (file.size > MAX_UPLOAD_BYTES) {
      showGenError(`Dosya 150 MB sınırını aşıyor (${fmtBytes(file.size)}).`);
      return;
    }
    D.dropZone.classList.add('busy');
    showGenError('');
    try {
      const r = await uploadFileAutoGzip('/api/extract-file', file);
      if (!r.ok) {
        showGenError(r.error || 'Dosya okunamadı.');
        return;
      }
      D.sourceText.value = r.text || '';
      state.genSourceFilename = r.filename || file.name;
      state.genSourceMeta = formatExtractMeta(r.meta);
      updateSourceMeta();
      const metaLabel = state.genSourceMeta ? ` · ${state.genSourceMeta}` : '';
      toast('success', 'Dosya okundu', `${r.filename || file.name} · ${fmtNum(r.chars ?? (r.text || '').length)} karakter${metaLabel}`, { timeout: 3000 });
    } catch (err) {
      showGenError((err && err.message) || 'Dosya okunamadı.');
    } finally {
      D.dropZone.classList.remove('busy');
      D.fileInput.value = '';
    }
  }

  function setGenBusy(busy) {
    state.genBusy = busy;
    D.genLoading.hidden = !busy;
    D.genSubmitBtn.disabled = busy;
    D.generateForm.classList.toggle('is-busy', busy);
    $$('input, textarea, button', D.generateForm).forEach((el) => { el.disabled = busy; });
    D.dropZone.setAttribute('aria-disabled', busy ? 'true' : 'false');
    clearInterval(state.genTimer);
    if (busy) {
      const started = Date.now();
      const tick = () => { D.genElapsed.textContent = fmtClock((Date.now() - started) / 1000).replace(/^0(\d:)/, '$1'); };
      tick();
      state.genTimer = setInterval(tick, 1000);
    } else {
      renderGenProviderPills();
    }
  }

  async function submitGenerate(e) {
    if (e) e.preventDefault();
    if (state.genBusy) return;
    const text = D.sourceText.value;
    if (text.trim().length < 40) {
      showGenError('Kaynak metin çok kısa. Bir dosya bırak, hazır not seç ya da en az birkaç paragraf yapıştır.');
      D.sourceText.focus();
      return;
    }
    const base = aiOptions(state.provider, D.genModel.value.trim() || state.model);
    if (!base) {
      showGenError('Özel CLI seçili ama komut boş. AI Bağlantıları penceresinden komutu gir.');
      return;
    }
    const body = {
      ...base,
      source_text: text,
      subject: state.genSubject,
      question_mode: state.genMode,
      num_questions: state.genCount,
      difficulty: state.genDiff,
    };
    if (state.genSourceFilename) body.source_filename = state.genSourceFilename;
    const title = D.genTitle.value.trim();
    if (title) body.title = title;
    const focus = D.genFocus.value.trim();
    if (focus) body.focus_topics = focus;

    showGenError('');
    D.genLoadingText.textContent = state.genMode === 'mcq'
      ? 'AI çoktan seçmeli soruları yazıyor. Bu işlem bir iki dakika sürebilir.'
      : 'AI soruları yazıyor; kod sorularının testleri sunucuda doğrulanıyor. Bu işlem birkaç dakika sürebilir.';
    setGenBusy(true);
    const ctrl = new AbortController();
    state.genAbort = ctrl;
    const r = await api('/api/generate-pack', { method: 'POST', body, signal: ctrl.signal });
    state.genAbort = null;
    setGenBusy(false);

    if (r.aborted) {
      toast('info', 'Üretim iptal edildi', 'Arka planda çalışan CLI süreci kendi kendine bitebilir.');
      return;
    }
    if (!r.ok || !r.pack || !r.pack.id) {
      showGenError(r.error || 'Paket üretilemedi.');
      return;
    }
    const qn = Array.isArray(r.pack.questions) ? r.pack.questions.length : (Number(r.verified_count) || 0);
    const rejected = Array.isArray(r.rejected) ? r.rejected.length : (Number(r.rejected) || 0);
    notifyFallback(r);
    toast('success', `Test hazır: ${r.pack.title || 'Yeni paket'}`,
      [`${qn} soru`, providerLabel(r.provider_used), r.elapsed_ms ? fmtMs(r.elapsed_ms) : '', rejected ? `${rejected} soru elendi` : '']
        .filter(Boolean).join(' · '),
      { timeout: 7000 });
    D.sourceText.value = '';
    D.genTitle.value = '';
    D.genFocus.value = '';
    state.genSourceFilename = '';
    state.genSourceMeta = '';
    updateSourceMeta();
    state.packCache[r.pack.id] = { pack: r.pack, progress: {} };
    await loadPacks();
    if (state.view === 'studio') await openPack(r.pack.id, { fresh: true });
  }

  /* ------------------------------------------------------------------ *
   * Exam mode
   * ------------------------------------------------------------------ */
  function examMinutes() {
    const meta = packMeta(state.packId) || {};
    return Number((state.pack && state.pack.exam_minutes) || meta.exam_minutes) || 40;
  }

  async function startExam({ confirm = true } = {}) {
    if (!state.pack || state.exam) return false;
    const mins = examMinutes();
    const qs = allQuestions();
    const pts = qs.reduce((a, q) => a + (Number(q.points) || 0), 0);
    if (confirm) {
      const ok = await confirmDialog({
        title: 'Sınav Modu başlasın mı?',
        text: `"${state.pack.title}" için ${mins} dakikalık süre başlayacak (${qs.length} soru, ${pts} puan). İpucu, referans çözüm ve AI Koç kapanır; çoktan seçmeli cevaplar sınav bitince değerlendirilir.`,
        okText: 'Sınavı Başlat',
      });
      if (!ok) return false;
    }
    await flushSave();
    state.session = { packId: state.packId, ids: null, startedAt: Date.now() };
    state.exam = {
      packId: state.packId,
      packTitle: state.pack.title || '',
      startedAt: Date.now(),
      durationMs: mins * 60 * 1000,
      solved: {},
      tried: {},
      answers: {},
    };
    LS.setJSON(K.exam, state.exam);
    state.qid = null;
    applyExamUI({ rerender: false });
    startExamTimer();
    if (qs[0]) selectQuestion(qs[0].id, { scroll: true });
    toast('info', 'Sınav başladı', `${mins} dakikan var. Başarılar.`);
    return true;
  }

  async function startPackExam(packId) {
    if (state.exam) {
      toast('warn', 'Sınav sürüyor', 'Önce mevcut sınavı bitir.');
      return;
    }
    const meta = packMeta(packId) || {};
    const mins = Number(meta.exam_minutes) || 40;
    const ok = await confirmDialog({
      title: 'Sınav Modu başlasın mı?',
      text: `"${meta.title || 'Paket'}" için ${mins} dakikalık süre başlayacak (${Number(meta.question_count) || 0} soru, ${Number(meta.total_points) || 0} puan). İpucu, referans çözüm ve AI Koç kapanır; çoktan seçmeli cevaplar sınav bitince değerlendirilir.`,
      okText: 'Sınavı Başlat',
    });
    if (!ok) return;
    const opened = await openPack(packId, { fresh: true });
    if (opened) await startExam({ confirm: false });
  }

  function toggleExam() {
    if (examActive()) finishTest();
    else startExam();
  }

  function applyExamUI({ rerender = true } = {}) {
    const on = examActive();
    D.examToggle.setAttribute('aria-checked', on ? 'true' : 'false');
    D.examTimer.hidden = !on;
    document.body.classList.toggle('exam-on', on);
    const label = D.finishTestBtn.querySelector('span');
    if (label) label.textContent = on ? 'Sınavı Bitir' : 'Testi Bitir';
    if (!on) D.examTimer.classList.remove('warn', 'critical');
    if (!rerender || state.view !== 'player') return;
    const q = currentQuestion();
    if (q) {
      if (qType(q) === 'mcq') renderMcq(q);
      else {
        const scroll = D.problemPane.scrollTop;
        renderProblem(q);
        D.problemPane.scrollTop = scroll;
      }
    }
    renderStepper();
    updatePlayerNav();
  }

  function startExamTimer() {
    clearInterval(state.examTimer);
    const tick = () => {
      if (!state.exam) { clearInterval(state.examTimer); return; }
      const remain = state.exam.startedAt + state.exam.durationMs - Date.now();
      D.examTimerText.textContent = fmtClock(remain / 1000);
      D.examTimer.classList.toggle('warn', remain <= 5 * 60 * 1000 && remain > 60 * 1000);
      D.examTimer.classList.toggle('critical', remain <= 60 * 1000);
      if (remain <= 0) {
        clearInterval(state.examTimer);
        finishTest({ auto: true });
      }
    };
    tick();
    state.examTimer = setInterval(tick, 1000);
  }

  /** Cancel a running exam without grading (answers stay as drafts). */
  function abandonExam() {
    if (!state.exam) return;
    clearInterval(state.examTimer);
    state.exam = null;
    LS.del(K.exam);
    applyExamUI({ rerender: false });
  }

  function gradeFor(pct) {
    if (pct >= 90) return 'AA';
    if (pct >= 80) return 'BA';
    if (pct >= 70) return 'BB';
    if (pct >= 60) return 'CB';
    if (pct >= 50) return 'CC';
    if (pct >= 40) return 'DC';
    if (pct >= 30) return 'DD';
    return 'FF';
  }

  /* ------------------------------------------------------------------ *
   * Finish test → results
   * ------------------------------------------------------------------ */
  function resultItem(q, exam) {
    const pts = Number(q.points) || 0;
    const base = { id: q.id, type: qType(q), title: cleanTitle(q.title), topic: q.topic || '', points: pts, q };
    if (qType(q) === 'mcq') {
      if (exam) {
        const sel = exam.answers[q.id];
        if (sel == null) return { ...base, status: 'blank', earned: 0, selected: null, correctIndex: q.correct_index };
        const s = state.mcqUI[resultKey(exam.packId, q.id)];
        const correct = s && s.checked && s.result ? s.result.correct : sel === q.correct_index;
        const ci = s && s.result && s.result.correct_index != null ? s.result.correct_index : q.correct_index;
        return { ...base, status: correct ? 'pass' : 'fail', earned: correct ? pts : 0, selected: sel, correctIndex: ci };
      }
      const s = mcqState(q);
      if (!s.checked || !s.result) return { ...base, status: 'blank', earned: 0, selected: s.selected, correctIndex: q.correct_index };
      return {
        ...base,
        status: s.result.correct ? 'pass' : 'fail',
        earned: s.result.correct ? pts : 0,
        selected: s.selected,
        correctIndex: s.result.correct_index != null ? s.result.correct_index : q.correct_index,
      };
    }
    const p = state.progress[q.id] || {};
    if (exam) {
      if (exam.solved[q.id]) return { ...base, status: 'pass', earned: pts, passed: p.passed_count, total: p.total_count };
      if (exam.tried && exam.tried[q.id]) return { ...base, status: 'fail', earned: 0, passed: p.passed_count, total: p.total_count };
      return { ...base, status: 'blank', earned: 0 };
    }
    if (p.passed) return { ...base, status: 'pass', earned: pts, passed: p.passed_count, total: p.total_count };
    if (Number(p.attempts) > 0) return { ...base, status: 'fail', earned: 0, passed: p.passed_count, total: p.total_count };
    return { ...base, status: 'blank', earned: 0 };
  }

  async function finishTest({ auto = false } = {}) {
    if (!state.pack || state.finishing) return;
    const exam = examActive() ? state.exam : null;
    const qs = exam ? allQuestions() : questions();
    if (!auto) {
      const answered = qs.filter((q) => isAnswered(q, exam)).length;
      const blank = qs.length - answered;
      const ok = await confirmDialog({
        title: exam ? 'Sınav bitirilsin mi?' : 'Test bitirilsin mi?',
        text: `${qs.length} sorudan ${answered} tanesini cevapladın${blank ? `, ${blank} soru boş` : ''}. ${exam ? 'Bitirince cevapların değerlendirilir ve kilitler kalkar.' : 'Sonuç ekranı açılacak; istediğin zaman geri dönebilirsin.'}`,
        okText: exam ? 'Sınavı Bitir' : 'Sonuçları Gör',
        danger: !!exam && blank > 0,
      });
      if (!ok) return;
      if (exam && state.exam !== exam) return;
    }
    state.finishing = true;
    setRunBusy(D.finishTestBtn, true);
    try {
      await flushSave();
      const packId = state.packId;
      let elapsedMs = state.session && state.session.startedAt ? Date.now() - state.session.startedAt : 0;
      if (exam) {
        clearInterval(state.examTimer);
        elapsedMs = Math.min(Date.now() - exam.startedAt, exam.durationMs);
        // Grade every answered MCQ on the server (sequential: progress file is shared).
        for (const q of qs) {
          if (qType(q) !== 'mcq' || exam.answers[q.id] == null) continue;
          const sel = Number(exam.answers[q.id]);
          const r = await api('/api/check-mcq', { method: 'POST', body: { pack_id: packId, question_id: q.id, selected_index: sel } });
          if (r.ok) applyMcqResult(packId, q, sel, r);
          else {
            applyMcqResult(packId, q, sel, { correct: Number.isInteger(q.correct_index) ? sel === q.correct_index : false, correct_index: q.correct_index, explanation: q.explanation });
          }
        }
        state.exam = null;
        LS.del(K.exam);
      }
      const items = qs.map((q) => resultItem(q, exam));
      state.lastReport = {
        packId,
        title: (state.pack && state.pack.title) || 'Paket',
        mode: exam ? 'exam' : (state.session && state.session.ids ? 'retry' : 'practice'),
        items,
        elapsedMs,
        auto,
        questionMode: packMode(state.pack),
      };
      applyExamUI({ rerender: false });
      renderResults();
      showView('results');
      if (auto) toast('warn', 'Süre doldu', 'Sınav otomatik olarak bitirildi.');
      loadPacks();
    } finally {
      state.finishing = false;
      setRunBusy(D.finishTestBtn, false);
    }
  }

  function renderResults() {
    const rep = state.lastReport;
    if (!rep) return;
    const items = rep.items;
    const total = items.reduce((a, it) => a + it.points, 0);
    const earned = items.reduce((a, it) => a + it.earned, 0);
    const nPass = items.filter((it) => it.status === 'pass').length;
    const nFail = items.filter((it) => it.status === 'fail').length;
    const nBlank = items.length - nPass - nFail;
    const pct = total ? Math.round((earned / total) * 100) : 0;
    const acc = items.length ? Math.round((nPass / items.length) * 100) : 0;
    const grade = gradeFor(pct);

    D.resGrade.textContent = grade;
    D.resGrade.className = 'grade-badge ' + (pct >= 80 ? 'g-top' : pct >= 50 ? 'g-mid' : '');
    const modeText = { exam: 'Sınav Modu', retry: 'Yanlışları Tekrar', practice: 'Alıştırma' }[rep.mode] || 'Alıştırma';
    D.resModeTag.textContent = rep.auto ? `${modeText} · süre doldu` : modeText;
    D.resModeTag.className = `tag ${rep.mode === 'exam' ? 'tag-red' : rep.mode === 'retry' ? 'tag-amber' : 'tag-violet'}`;
    D.resPackName.textContent = rep.title;
    D.resScore.textContent = `${fmtNum(earned)} / ${fmtNum(total)}`;
    D.resCorrect.textContent = String(nPass);
    D.resWrong.textContent = String(nFail);
    D.resBlank.textContent = String(nBlank);
    D.resElapsed.textContent = rep.elapsedMs > 0 ? fmtClock(rep.elapsedMs / 1000) : '—';
    D.resAccuracyText.textContent = `%${acc}`;
    D.resAccuracyBar.style.width = '0%';
    requestAnimationFrame(() => requestAnimationFrame(() => { D.resAccuracyBar.style.width = `${acc}%`; }));

    const missed = items.filter((it) => it.status !== 'pass');
    D.resRetryWrongBtn.disabled = !missed.length;
    D.resRetryWrongBtn.title = missed.length ? `${missed.length} soruyu yeniden çöz` : 'Yanlış ya da boş soru yok';
    D.resAiWeakBtn.disabled = !missed.length;
    const flaggedN = items.filter((it) => isQuestionFlagged(rep.packId, it.id)).length;
    D.resRetryFlaggedBtn.disabled = !flaggedN;
    D.resRetryFlaggedBtn.replaceChildren(icon('flag'), `İşaretlileri Çöz (${flaggedN})`);
    D.resRetryFlaggedBtn.title = flaggedN ? `${flaggedN} işaretli soruyu çöz` : 'Bu testte işaretli soru yok';

    D.resBreakdown.replaceChildren(...items.map((it, i) => {
      const sub = h('span', { class: 'bd-sub' });
      if (it.type === 'mcq') {
        const opts = mcqOptions(it.q);
        const optText = (idx) => (idx != null && opts[idx] != null ? `${LETTERS[idx]}) ${String(opts[idx])}` : '—');
        if (it.status === 'blank' && it.selected == null) sub.append('Boş bırakıldı · Doğru: ', h('b', null, optText(it.correctIndex)));
        else if (it.status === 'blank') sub.append('Kontrol edilmedi · Seçimin: ', h('b', null, optText(it.selected)));
        else if (it.status === 'pass') sub.append('Cevabın: ', h('b', null, optText(it.selected)));
        else sub.append('Cevabın: ', h('b', null, optText(it.selected)), ' · Doğru: ', h('b', null, optText(it.correctIndex)));
        const expl = String(it.q.explanation || '').trim();
        if (expl && it.status !== 'pass') {
          const e = h('span', { class: 'bd-expl' });
          appendInline(e, expl.length > 260 ? expl.slice(0, 257) + '…' : expl);
          sub.append(e);
        }
      } else if (it.status === 'blank') {
        sub.append('Test çalıştırılmadı');
      } else {
        const t = Number(it.total) || 0;
        sub.append(t ? `${Number(it.passed) || 0}/${t} test geçti` : (it.status === 'pass' ? 'Tüm testler geçti' : 'Testler geçmedi'));
      }
      const b = h('button', { type: 'button', class: it.status, title: 'Bu soruya git' },
        h('span', { class: 'bd-icon' }, icon(it.status === 'pass' ? 'check' : it.status === 'fail' ? 'x' : 'clock')),
        h('span', { class: 'bd-main' },
          h('span', { class: 'bd-title' }, `${i + 1}. ${it.title}`),
          h('span', { class: 'bd-tags' },
            h('span', { class: `tag ${it.type === 'mcq' ? 'tag-violet' : 'tag-amber'}` }, it.type === 'mcq' ? 'MCQ' : 'Kod'),
            it.topic ? h('span', { class: 'tag tag-muted' }, it.topic) : null,
            isQuestionFlagged(rep.packId, it.id)
              ? h('span', { class: 'tag tag-flag', title: 'Sonra bakmak için işaretlendi' },
                icon('flag'), h('span', { class: 'sr-only' }, 'İşaretli'))
              : null),
          sub),
        h('span', { class: 'bd-pts mono' }, `${it.earned}/${it.points}p`));
      b.addEventListener('click', () => jumpToQuestion(it.id));
      return h('li', null, b);
    }));
  }

  async function jumpToQuestion(qid) {
    const rep = state.lastReport;
    if (!rep) return;
    await openPack(rep.packId, { questionId: qid });
  }

  async function retryWrong() {
    const rep = state.lastReport;
    if (!rep) return;
    const ids = rep.items.filter((it) => it.status !== 'pass').map((it) => it.id);
    if (!ids.length) return;
    resetMcqState(rep.packId, ids.filter((id) => (rep.items.find((it) => it.id === id) || {}).type === 'mcq'));
    const ok = await openPack(rep.packId, { ids, fresh: true });
    if (ok) toast('info', 'Yanlışları tekrar', `${ids.length} soru seni bekliyor.`, { timeout: 2600 });
  }

  async function retryFlagged() {
    const rep = state.lastReport;
    if (!rep) return;
    const ids = rep.items.filter((it) => isQuestionFlagged(rep.packId, it.id)).map((it) => it.id);
    if (!ids.length) return;
    resetMcqState(rep.packId, ids.filter((id) => (rep.items.find((it) => it.id === id) || {}).type === 'mcq'));
    const ok = await openPack(rep.packId, { ids, fresh: true });
    if (ok) toast('info', 'İşaretli sorular', `${ids.length} soru seni bekliyor.`, { timeout: 2600 });
  }

  function aiFromWeak() {
    const rep = state.lastReport;
    if (!rep || state.genBusy) return;
    const missed = rep.items.filter((it) => it.status !== 'pass');
    if (!missed.length) return;
    const topics = [...new Set(missed.map((it) => String(it.topic || '').trim()).filter(Boolean))];
    const md = [`# ${rep.title} · yanlış ya da boş kalan sorular`, ''];
    missed.forEach((it, i) => {
      const q = it.q;
      md.push(`## ${i + 1}. ${it.title}${it.topic ? ` (${it.topic})` : ''}`, '', String(q.prompt || '').trim(), '');
      if (it.type === 'mcq') {
        if (q.code_snippet) md.push('```python', String(q.code_snippet).replace(/\s+$/, ''), '```', '');
        mcqOptions(q).forEach((o, k) => md.push(`- ${LETTERS[k]}) ${o}`));
        if (Number.isInteger(it.correctIndex)) md.push('', `Doğru cevap: ${LETTERS[it.correctIndex]}`);
        if (q.explanation) md.push('', `Açıklama: ${String(q.explanation).trim()}`);
      } else if (q.solution_code) {
        md.push('Örnek çözüm:', '```python', String(q.solution_code).replace(/\s+$/, ''), '```');
      }
      md.push('');
    });
    D.sourceText.value = md.join('\n');
    state.genSourceFilename = '';
    state.genSourceMeta = '';
    D.genFocus.value = topics.join(', ');
    D.genTitle.value = `${rep.title} · Tekrar`;
    if (GEN_MODES.includes(rep.questionMode)) setGenMode(rep.questionMode);
    D.genAdvanced.open = true;
    updateSourceMeta();
    showGenError('');
    showView('studio');
    renderPackGrid();
    D.genSubmitBtn.focus({ preventScroll: true });
    D.generateForm.scrollIntoView({ block: 'start', behavior: 'smooth' });
    toast('info', 'Kaynak hazır', `${missed.length} sorudan not çıkarıldı${topics.length ? ` · odak: ${topics.slice(0, 3).join(', ')}` : ''}. "Testi Hazırla"ya bas.`, { timeout: 5000 });
  }

  async function restartPack() {
    const rep = state.lastReport;
    const packId = rep ? rep.packId : state.packId;
    if (!packId) return;
    const meta = packMeta(packId) || {};
    const ok = await confirmDialog({
      title: 'Paket baştan çözülsün mü?',
      text: `"${meta.title || (rep && rep.title) || 'Paket'}" için tüm ilerlemen, cevapların ve kayıtlı kodların silinir. Bu işlem geri alınamaz.`,
      okText: 'Baştan Çöz',
      danger: true,
    });
    if (!ok) return;
    cancelPendingSave();
    const r = await api('/api/progress/reset', { method: 'POST', body: { pack_id: packId } });
    if (!r.ok) {
      toast('error', 'İlerleme sıfırlanamadı', r.error);
      return;
    }
    clearLocalCode(packId);
    LS.del(K.activeQ(packId));
    await openPack(packId, { force: true, fresh: true });
    loadPacks();
  }

  /* ------------------------------------------------------------------ *
   * Layout: splitters
   * ------------------------------------------------------------------ */
  const layout = Object.assign({ problemPct: 42, consolePx: 280 }, LS.getJSON(K.layout, {}) || {});

  function applyLayout() {
    layout.problemPct = clamp(Number(layout.problemPct) || 42, 18, 75);
    layout.consolePx = clamp(Number(layout.consolePx) || 280, 90, 2000);
    D.workspace.style.setProperty('--problem-w', `${layout.problemPct}%`);
    D.ideColumn.style.setProperty('--console-h', `${layout.consolePx}px`);
    D.splitX.setAttribute('aria-valuenow', String(Math.round(layout.problemPct)));
  }

  function saveLayout() { LS.setJSON(K.layout, layout); }

  function initSplitter(handle, axis) {
    const update = (clientX, clientY) => {
      if (axis === 'x') {
        const r = D.workspace.getBoundingClientRect();
        if (r.width > 0) layout.problemPct = clamp(((clientX - r.left) / r.width) * 100, 18, 75);
      } else {
        const r = D.ideColumn.getBoundingClientRect();
        layout.consolePx = clamp(r.bottom - clientY - 3, 90, Math.max(120, r.height - 140));
      }
      applyLayout();
    };
    handle.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      handle.setPointerCapture(e.pointerId);
      handle.classList.add('dragging');
      document.body.classList.add('is-dragging', axis === 'x' ? 'drag-x' : 'drag-y');
      const move = (ev) => update(ev.clientX, ev.clientY);
      const up = () => {
        handle.classList.remove('dragging');
        document.body.classList.remove('is-dragging', 'drag-x', 'drag-y');
        handle.removeEventListener('pointermove', move);
        handle.removeEventListener('pointerup', up);
        handle.removeEventListener('pointercancel', up);
        saveLayout();
      };
      handle.addEventListener('pointermove', move);
      handle.addEventListener('pointerup', up);
      handle.addEventListener('pointercancel', up);
    });
    handle.addEventListener('keydown', (e) => {
      const step = e.shiftKey ? 10 : 2;
      let used = true;
      if (axis === 'x' && e.key === 'ArrowLeft') layout.problemPct -= step;
      else if (axis === 'x' && e.key === 'ArrowRight') layout.problemPct += step;
      else if (axis === 'y' && e.key === 'ArrowUp') layout.consolePx += step * 10;
      else if (axis === 'y' && e.key === 'ArrowDown') layout.consolePx -= step * 10;
      else used = false;
      if (used) { e.preventDefault(); applyLayout(); saveLayout(); }
    });
    handle.addEventListener('dblclick', () => {
      if (axis === 'x') layout.problemPct = 42; else layout.consolePx = 280;
      applyLayout();
      saveLayout();
    });
  }


  /* ------------------------------------------------------------------ *
   * v3 · Study Notebooks (NotebookLM-style) & Cloud Import
   * ------------------------------------------------------------------ */
  const SOURCE_KIND_LABELS = {
    file: 'Dosya',
    url: 'Web URL',
    text: 'Metin',
    notebooklm: 'NotebookLM',
  };

  function nbSummaryFromFull(nb) {
    const sources = Array.isArray(nb.sources) ? nb.sources : [];
    const flashcards = Array.isArray(nb.flashcards) ? nb.flashcards : [];
    const chat = Array.isArray(nb.chat) ? nb.chat : [];
    const totalChars = Number.isFinite(Number(nb.total_chars))
      ? Number(nb.total_chars)
      : sources.reduce((a, s) => a + (Number(s.chars) || String(s.text || '').length), 0);
    const guideMd = typeof nb.study_guide === 'string'
      ? nb.study_guide
      : (nb.study_guide && typeof nb.study_guide.markdown === 'string' ? nb.study_guide.markdown : '');
    return {
      id: nb.id,
      title: nb.title || 'Adsız Defter',
      description: nb.description || '',
      source_count: Number.isFinite(Number(nb.source_count)) ? Number(nb.source_count) : sources.length,
      total_chars: totalChars,
      flashcard_count: Number.isFinite(Number(nb.flashcard_count)) ? Number(nb.flashcard_count) : flashcards.length,
      mastered_count: Number.isFinite(Number(nb.mastered_count)) ? Number(nb.mastered_count) : flashcards.filter((c) => c && c.mastered).length,
      has_study_guide: typeof nb.has_study_guide === 'boolean' ? nb.has_study_guide : !!guideMd.trim(),
      chat_count: Number.isFinite(Number(nb.chat_count)) ? Number(nb.chat_count) : chat.length,
      updated_at: nb.updated_at || new Date().toISOString(),
    };
  }

  function syncActiveNotebookIntoList() {
    const nb = state.activeNotebook;
    if (!nb || !nb.id) return;
    const sum = nbSummaryFromFull(nb);
    const idx = state.notebooks.findIndex((x) => x.id === nb.id);
    if (idx >= 0) state.notebooks[idx] = { ...state.notebooks[idx], ...sum };
    else state.notebooks.unshift(sum);
    renderNotebooksList();
  }

  function updateNotebooksCountBadges() {
    const n = String(state.notebooks.length);
    D.navNotebooksCount.textContent = n;
    D.nbListCount.textContent = n;
  }

  async function loadNotebooks({ selectId = null, keepActive = false } = {}) {
    const r = await api('/api/notebooks');
    if (!r.ok) {
      if (state.view === 'notebooks') {
        D.nbList.replaceChildren(h('div', { class: 'callout callout-error' }, r.error || 'Defterler yüklenemedi.'));
      }
      return false;
    }
    state.notebooksLoaded = true;
    state.notebooks = Array.isArray(r.notebooks) ? r.notebooks : [];
    renderNotebooksList();

    const targetId = selectId || (keepActive ? state.activeNotebookId : null) || state.activeNotebookId;
    if (targetId && state.notebooks.some((n) => n.id === targetId)) {
      if (!keepActive || !state.activeNotebook || state.activeNotebook.id !== targetId) {
        if (state.view === 'notebooks' || selectId) await selectNotebook(targetId);
      }
    } else if (state.notebooks.length) {
      if (state.view === 'notebooks') await selectNotebook(state.notebooks[0].id);
    } else {
      state.activeNotebookId = null;
      state.activeNotebook = null;
      LS.del(K.activeNotebook);
      renderActiveNotebook();
    }
    return true;
  }

  function renderNotebooksList() {
    updateNotebooksCountBadges();
    if (!state.notebooks.length) {
      D.nbList.replaceChildren(h('div', { class: 'muted small nb-list-placeholder' }, 'Henüz defter yok. "+ Yeni Defter" ile başla.'));
      return;
    }
    D.nbList.replaceChildren(...state.notebooks.map((nb) => {
      const active = nb.id === state.activeNotebookId;
      const srcCount = Number(nb.source_count) || 0;
      const fcCount = Number(nb.flashcard_count) || 0;
      const mastCount = Number(nb.mastered_count) || 0;
      const item = h('button', {
        type: 'button',
        class: `nb-item${active ? ' active' : ''}`,
        role: 'listitem',
        'aria-current': active ? 'true' : null,
        dataset: { nbId: nb.id },
      },
      h('div', { class: 'nb-item-top' },
        h('span', { class: 'nb-item-title', title: nb.title || '' }, nb.title || 'Adsız Defter'),
        nb.has_study_guide ? h('span', { class: 'tag tag-green', title: 'Çalışma rehberi hazır' }, icon('book')) : null),
      h('div', { class: 'nb-item-meta mono' },
        h('span', null, icon('layers'), `${srcCount} kaynak`),
        fcCount ? h('span', null, icon('cards'), `${mastCount}/${fcCount}`) : null,
        Number(nb.total_chars) ? h('span', null, `${fmtNum(nb.total_chars)} kr`) : null));
      item.addEventListener('click', () => selectNotebook(nb.id));
      return item;
    }));
  }

  async function selectNotebook(id) {
    if (!id) return;
    const seq = ++state.nbSelectSeq;
    state.activeNotebookId = id;
    LS.set(K.activeNotebook, id);
    renderNotebooksList();

    const r = await api(`/api/notebooks/${encodeURIComponent(id)}`);
    if (seq !== state.nbSelectSeq) return;
    if (!r.ok || !r.notebook) {
      toast('error', 'Defter açılamadı', r.error || 'Bilinmeyen hata.');
      return;
    }
    state.activeNotebook = r.notebook;
    state.nbFcIndex = 0;
    state.nbFcFlipped = false;
    state.nbFcDone = false;
    D.nbPackError.hidden = true;
    D.nbGuideError.hidden = true;
    D.nbFcError.hidden = true;
    syncActiveNotebookIntoList();
    renderActiveNotebook();
  }

  function showNewNotebookForm(show) {
    D.nbNewForm.hidden = !show;
    if (show) {
      D.nbNewTitle.value = '';
      D.nbNewDesc.value = '';
      requestAnimationFrame(() => D.nbNewTitle.focus({ preventScroll: true }));
    }
  }

  async function submitNewNotebook(e) {
    if (e) e.preventDefault();
    const title = D.nbNewTitle.value.trim();
    const description = D.nbNewDesc.value.trim();
    if (!title) {
      D.nbNewTitle.focus();
      return;
    }
    setRunBusy(D.nbNewCreateBtn, true);
    const body = { title };
    if (description) body.description = description;
    const r = await api('/api/notebooks', { method: 'POST', body });
    setRunBusy(D.nbNewCreateBtn, false);
    if (!r.ok || !r.notebook) {
      toast('error', 'Defter oluşturulamadı', r.error || '');
      return;
    }
    showNewNotebookForm(false);
    state.activeNotebook = r.notebook;
    state.activeNotebookId = r.notebook.id;
    LS.set(K.activeNotebook, r.notebook.id);
    syncActiveNotebookIntoList();
    renderActiveNotebook();
    switchNbTab('sources');
    toast('success', 'Defter oluşturuldu', r.notebook.title, { timeout: 2400 });
  }

  async function deleteActiveNotebook() {
    const nb = state.activeNotebook;
    if (!nb) return;
    const ok = await confirmDialog({
      title: 'Defter silinsin mi?',
      text: `"${nb.title}" defteri ve içindeki tüm kaynaklar, çalışma rehberi, flashcard'lar ve sohbet geçmişi kalıcı olarak silinecek.`,
      okText: 'Sil',
      danger: true,
    });
    if (!ok) return;
    const r = await api(`/api/notebooks/${encodeURIComponent(nb.id)}`, { method: 'DELETE' });
    if (!r.ok) {
      toast('error', 'Defter silinemedi', r.error || '');
      return;
    }
    toast('success', 'Defter silindi', nb.title);
    state.activeNotebook = null;
    state.activeNotebookId = null;
    LS.del(K.activeNotebook);
    await loadNotebooks();
  }

  function switchNbTab(tab) {
    if (!NB_TABS.includes(tab)) return;
    state.nbTab = tab;
    LS.set(K.nbTab, tab);
    const map = {
      sources: [D.nbTabSources, D.nbPanelSources],
      guide: [D.nbTabGuide, D.nbPanelGuide],
      flashcards: [D.nbTabFlashcards, D.nbPanelFlashcards],
      chat: [D.nbTabChat, D.nbPanelChat],
    };
    for (const [k, [tabBtn, panel]] of Object.entries(map)) {
      const on = k === tab;
      tabBtn.classList.toggle('active', on);
      tabBtn.setAttribute('aria-selected', on ? 'true' : 'false');
      panel.hidden = !on;
    }
    if (tab === 'chat') {
      requestAnimationFrame(() => { D.nbChatMessages.scrollTop = D.nbChatMessages.scrollHeight; });
    }
  }

  function renderActiveNotebook() {
    const nb = state.activeNotebook;
    D.nbEmpty.hidden = !!nb;
    D.nbDetail.hidden = !nb;
    if (!nb) return;

    const sources = Array.isArray(nb.sources) ? nb.sources : [];
    const flashcards = Array.isArray(nb.flashcards) ? nb.flashcards : [];
    const chat = normalizeNbChat(nb.chat);
    const sum = nbSummaryFromFull(nb);

    D.nbTitle.textContent = nb.title || 'Adsız Defter';
    D.nbDesc.textContent = nb.description || '';
    D.nbDesc.hidden = !nb.description;

    const badges = [
      h('span', { class: 'tag' }, icon('layers'), `${sources.length} kaynak`),
      h('span', { class: 'tag tag-muted mono' }, `${fmtNum(sum.total_chars)} karakter`),
    ];
    if (sum.has_study_guide) badges.push(h('span', { class: 'tag tag-green' }, icon('book'), 'Rehber hazır'));
    if (flashcards.length) {
      badges.push(h('span', { class: 'tag tag-violet' }, icon('cards'), `${sum.mastered_count}/${flashcards.length} kart`));
    }
    D.nbMeta.replaceChildren(...badges);

    D.nbTabSourcesCount.textContent = String(sources.length);
    D.nbTabFlashcardsCount.textContent = String(flashcards.length);
    D.nbTabChatCount.textContent = String(chat.length);

    renderNbPresets();
    renderNbSources();
    renderNbGuide();
    renderNbFlashcards();
    renderNbChat();
    switchNbTab(state.nbTab);
  }

  function renderNbPresets() {
    if (!D.nbPresetList) return;
    if (!state.presets.length) {
      D.nbPresetList.replaceChildren(h('span', { class: 'muted small' }, state.presetsLoaded ? 'Hazır not yok.' : 'Yükleniyor…'));
      return;
    }
    D.nbPresetList.replaceChildren(...state.presets.map((p) => {
      const b = h('button', { class: 'preset-btn', type: 'button', title: `${p.name || p.filename} kaynağını deftere ekle` },
        icon('plus'), h('span', null, p.name || p.filename || p.id));
      b.addEventListener('click', () => addNotebookPreset(p, b));
      return b;
    }));
  }

  /* ---------- Notebooks · Sources ---------- */
  function renderNbSources() {
    const nb = state.activeNotebook;
    if (!nb) return;
    const sources = Array.isArray(nb.sources) ? nb.sources : [];
    const totalChars = sources.reduce((a, s) => a + (Number(s.chars) || String(s.text || '').length), 0);
    D.nbSourcesSummary.textContent = `${sources.length} kaynak · ${fmtNum(totalChars)} karakter`;

    if (!sources.length) {
      D.nbSourcesList.replaceChildren(
        h('div', { class: 'nb-panel-empty' },
          icon('layers', 'icon icon-lg dim'),
          h('p', null, 'Bu defterde henüz kaynak yok. Dosya bırak, URL ekle, hazır not seç ya da metin yapıştır.')));
      return;
    }

    D.nbSourcesList.replaceChildren(...sources.map((src) => {
      const kind = String(src.kind || 'text').toLowerCase();
      const kindCls = kind === 'file' ? 'tag-amber' : kind === 'url' ? 'tag-sky' : kind === 'notebooklm' ? 'tag-green' : 'tag-violet';
      const chars = Number(src.chars) || String(src.text || '').length;
      const preview = String(src.preview || src.text || src.url || '').trim().replace(/\s+/g, ' ');
      const del = h('button', { class: 'icon-btn danger-hover', type: 'button', title: 'Kaynağı sil', 'aria-label': `${src.name || 'Kaynak'} sil` }, icon('trash'));
      del.addEventListener('click', () => deleteNotebookSource(src.id, src.name || 'Kaynak'));

      return h('article', { class: 'nb-source-card' },
        h('div', { class: 'nb-source-head' },
          h('span', { class: `tag ${kindCls}` }, SOURCE_KIND_LABELS[kind] || kind),
          h('span', { class: 'nb-source-name', title: src.name || src.url || '' }, src.name || src.filename || src.url || 'Kaynak'),
          h('span', { class: 'muted small mono' }, `${fmtNum(chars)} kr`),
          del),
        preview ? h('p', { class: 'nb-source-preview' }, preview.slice(0, 260)) : null);
    }));
  }

  async function postNotebookSource(payload, label) {
    const nb = state.activeNotebook;
    if (!nb) return null;
    const r = await api(`/api/notebooks/${encodeURIComponent(nb.id)}/sources`, { method: 'POST', body: payload });
    if (!r.ok) {
      toast('error', `${label || 'Kaynak'} eklenemedi`, r.error || '');
      return null;
    }
    if (r.notebook) {
      state.activeNotebook = r.notebook;
      syncActiveNotebookIntoList();
      renderActiveNotebook();
    } else {
      await selectNotebook(nb.id);
    }
    return r;
  }

  async function addNotebookFiles(fileList) {
    const nb = state.activeNotebook;
    if (!nb || !fileList || !fileList.length || state.nbBusy.source) return;
    const files = Array.from(fileList);
    state.nbBusy.source = true;
    D.nbDropZone.classList.add('busy');
    let added = 0;
    try {
      for (const file of files) {
        if (file.size > MAX_UPLOAD_BYTES) {
          toast('warn', 'Dosya atlandı', `${file.name} 150 MB sınırını aşıyor (${fmtBytes(file.size)}).`);
          continue;
        }
        const r = await uploadFileAutoGzip(
          `/api/notebooks/${encodeURIComponent(nb.id)}/sources`,
          file,
          { 'X-Source-Name': encodeURIComponent(file.name) },
        );
        if (!r.ok) {
          toast('error', `${file.name} eklenemedi`, r.error || '');
          continue;
        }
        if (r.notebook) {
          state.activeNotebook = r.notebook;
          syncActiveNotebookIntoList();
          renderActiveNotebook();
        } else {
          await selectNotebook(nb.id);
        }
        added++;
      }
      if (added) toast('success', `${added} dosya eklendi`, nb.title, { timeout: 2600 });
    } catch (err) {
      toast('error', 'Dosya okunamadı', (err && err.message) || '');
    } finally {
      state.nbBusy.source = false;
      D.nbDropZone.classList.remove('busy');
      D.nbFileInput.value = '';
    }
  }

  async function addNotebookUrl(e) {
    if (e) e.preventDefault();
    const nb = state.activeNotebook;
    if (!nb || state.nbBusy.source) return;
    const url = D.nbUrlInput.value.trim();
    if (!url) return;
    state.nbBusy.source = true;
    setRunBusy(D.nbUrlAddBtn, true);
    const r = await postNotebookSource({ kind: 'url', url }, 'URL');
    state.nbBusy.source = false;
    setRunBusy(D.nbUrlAddBtn, false);
    if (r) {
      D.nbUrlInput.value = '';
      toast('success', 'URL kaynağı eklendi', (r.source && r.source.name) || url, { timeout: 2600 });
    }
  }

  async function addNotebookPreset(p, btn) {
    const nb = state.activeNotebook;
    if (!nb || state.nbBusy.source) return;
    state.nbBusy.source = true;
    btn.disabled = true;
    const pr = await api(`/api/preset-notes/${encodeURIComponent(p.id)}`);
    if (!pr.ok || !pr.text) {
      state.nbBusy.source = false;
      btn.disabled = false;
      toast('error', 'Hazır not okunamadı', pr.error || '');
      return;
    }
    const r = await postNotebookSource({ kind: 'text', name: p.name || pr.filename || p.id, text: pr.text }, p.name || 'Not');
    state.nbBusy.source = false;
    btn.disabled = false;
    if (r) toast('success', 'Hazır not eklendi', p.name || pr.filename, { timeout: 2400 });
  }

  async function addNotebookText(e) {
    if (e) e.preventDefault();
    const nb = state.activeNotebook;
    if (!nb || state.nbBusy.source) return;
    const text = D.nbTextInput.value.trim();
    if (text.length < 10) {
      toast('warn', 'Metin çok kısa', 'En az birkaç kelime yapıştır.');
      D.nbTextInput.focus();
      return;
    }
    const name = D.nbTextName.value.trim() || `Not ${(Array.isArray(nb.sources) ? nb.sources.length : 0) + 1}`;
    state.nbBusy.source = true;
    setRunBusy(D.nbTextAddBtn, true);
    const r = await postNotebookSource({ kind: 'text', name, text }, name);
    state.nbBusy.source = false;
    setRunBusy(D.nbTextAddBtn, false);
    if (r) {
      D.nbTextName.value = '';
      D.nbTextInput.value = '';
      toast('success', 'Metin kaynağı eklendi', name, { timeout: 2400 });
    }
  }

  async function deleteNotebookSource(srcId, name) {
    const nb = state.activeNotebook;
    if (!nb || !srcId) return;
    const ok = await confirmDialog({
      title: 'Kaynak kaldırılsın mı?',
      text: `"${name}" kaynağı bu defterden silinecek.`,
      okText: 'Kaldır',
      danger: true,
    });
    if (!ok) return;
    const r = await api(`/api/notebooks/${encodeURIComponent(nb.id)}/sources/${encodeURIComponent(srcId)}`, { method: 'DELETE' });
    if (!r.ok) {
      toast('error', 'Kaynak silinemedi', r.error || '');
      return;
    }
    toast('info', 'Kaynak kaldırıldı', name, { timeout: 2000 });
    await selectNotebook(nb.id);
  }

  /* ---------- Notebooks · Generate Pack ---------- */
  function startNbTimer(key, el) {
    clearInterval(state.nbTimers[key]);
    const started = Date.now();
    const tick = () => { el.textContent = fmtClock((Date.now() - started) / 1000).replace(/^0(\d:)/, '$1'); };
    tick();
    state.nbTimers[key] = setInterval(tick, 1000);
  }

  function stopNbTimer(key) {
    clearInterval(state.nbTimers[key]);
    state.nbTimers[key] = null;
  }

  async function generateNotebookPack() {
    const nb = state.activeNotebook;
    if (!nb || state.nbBusy.pack) return;
    const sources = Array.isArray(nb.sources) ? nb.sources : [];
    if (!sources.length) {
      switchNbTab('sources');
      toast('warn', 'Önce kaynak ekle', 'Test üretmek için deftere en az bir kaynak eklemelisin.');
      return;
    }
    const base = aiOptions(state.provider, state.model);
    if (!base) {
      toast('warn', 'Özel CLI komutu boş', 'AI Bağlantıları penceresinden komutu gir.');
      openProviders();
      return;
    }
    switchNbTab('sources');
    D.nbPackError.hidden = true;
    state.nbBusy.pack = true;
    setRunBusy(D.nbPackGenBtn, true);
    setRunBusy(D.nbGeneratePackBtn, true);
    D.nbPackLoading.hidden = false;
    startNbTimer('pack', D.nbPackElapsed);

    const body = {
      ...base,
      subject: (D.nbPackSubject && D.nbPackSubject.value) || 'auto',
      question_mode: D.nbPackMode.value || 'mixed',
      num_questions: Number(D.nbPackCount.value) || 5,
      difficulty: D.nbPackDiff.value || 'karışık',
      title: `${nb.title} · Sınav`,
    };
    const focus = D.nbPackFocus.value.trim();
    if (focus) body.focus_topics = focus;

    const ctrl = new AbortController();
    state.nbPackAbort = ctrl;
    const r = await api(`/api/notebooks/${encodeURIComponent(nb.id)}/generate-pack`, { method: 'POST', body, signal: ctrl.signal });
    state.nbPackAbort = null;
    state.nbBusy.pack = false;
    stopNbTimer('pack');
    D.nbPackLoading.hidden = true;
    setRunBusy(D.nbPackGenBtn, false);
    setRunBusy(D.nbGeneratePackBtn, false);

    if (r.aborted) {
      toast('info', 'Test üretimi iptal edildi', '');
      return;
    }
    if (!r.ok || !r.pack || !r.pack.id) {
      D.nbPackError.hidden = false;
      D.nbPackError.textContent = r.error || 'Defterden test paketi üretilemedi.';
      return;
    }
    const qn = Array.isArray(r.pack.questions) ? r.pack.questions.length : (Number(r.verified_count) || 0);
    notifyFallback(r);
    toast('success', `Test hazır: ${r.pack.title || nb.title}`,
      [`${qn} soru`, providerLabel(r.provider_used), r.elapsed_ms ? fmtMs(r.elapsed_ms) : ''].filter(Boolean).join(' · '),
      { timeout: 6000 });
    state.packCache[r.pack.id] = { pack: r.pack, progress: {} };
    await loadPacks();
    await openPack(r.pack.id, { fresh: true });
  }

  /* ---------- Notebooks · Study Guide ---------- */
  function studyGuideMarkdown(nb) {
    if (!nb || !nb.study_guide) return '';
    if (typeof nb.study_guide === 'string') return nb.study_guide;
    return String(nb.study_guide.markdown || '');
  }

  function renderNbGuide() {
    const nb = state.activeNotebook;
    if (!nb) return;
    const md = studyGuideMarkdown(nb).trim();
    const has = !!md;
    D.nbGuideEmpty.hidden = has || state.nbBusy.guide;
    D.nbGuideBody.hidden = !has;
    D.nbGuideCopyBtn.disabled = !has;
    D.nbGuideGenBtn.replaceChildren(icon('spark'), has ? 'Rehberi Yeniden Oluştur' : 'Çalışma Rehberi Oluştur');
    if (has) {
      renderMarkdown(D.nbGuideBody, md);
      const sg = typeof nb.study_guide === 'object' ? nb.study_guide : {};
      const meta = [
        sg.provider_used ? providerLabel(sg.provider_used) : '',
        sg.generated_at ? new Date(sg.generated_at).toLocaleString('tr-TR') : '',
      ].filter(Boolean).join(' · ');
      D.nbGuideMeta.textContent = meta;
    } else {
      D.nbGuideBody.replaceChildren();
      D.nbGuideMeta.textContent = '';
    }
  }

  async function generateStudyGuide() {
    const nb = state.activeNotebook;
    if (!nb || state.nbBusy.guide) return;
    if (!Array.isArray(nb.sources) || !nb.sources.length) {
      toast('warn', 'Önce kaynak ekle', 'Çalışma rehberi için deftere en az bir kaynak ekle.');
      switchNbTab('sources');
      return;
    }
    const base = aiOptions(state.provider, state.model);
    if (!base) {
      toast('warn', 'Özel CLI komutu boş', 'AI Bağlantıları penceresinden komutu gir.');
      openProviders();
      return;
    }
    D.nbGuideError.hidden = true;
    state.nbBusy.guide = true;
    setRunBusy(D.nbGuideGenBtn, true);
    D.nbGuideLoading.hidden = false;
    D.nbGuideEmpty.hidden = true;
    startNbTimer('guide', D.nbGuideElapsed);

    const nbId = nb.id;
    const r = await api(`/api/notebooks/${encodeURIComponent(nbId)}/study-guide`, { method: 'POST', body: base });
    state.nbBusy.guide = false;
    stopNbTimer('guide');
    D.nbGuideLoading.hidden = true;
    setRunBusy(D.nbGuideGenBtn, false);

    if (!r.ok || !r.study_guide) {
      D.nbGuideError.hidden = false;
      D.nbGuideError.textContent = r.error || 'Çalışma rehberi üretilemedi.';
      renderNbGuide();
      return;
    }
    notifyFallback(r);
    if (state.activeNotebook && state.activeNotebook.id === nbId) {
      state.activeNotebook.study_guide = r.study_guide;
      syncActiveNotebookIntoList();
      renderActiveNotebook();
      D.nbGuideMeta.textContent = [providerLabel(r.provider_used || r.study_guide.provider_used), r.elapsed_ms ? fmtMs(r.elapsed_ms) : ''].filter(Boolean).join(' · ');
    }
    toast('success', 'Çalışma rehberi hazır', [providerLabel(r.provider_used), r.elapsed_ms ? fmtMs(r.elapsed_ms) : ''].filter(Boolean).join(' · '), { timeout: 3500 });
  }

  /* ---------- Notebooks · Flashcards ---------- */
  function allNbFlashcards() {
    return state.activeNotebook && Array.isArray(state.activeNotebook.flashcards) ? state.activeNotebook.flashcards : [];
  }

  function cardConfidence(c) {
    if (!c) return '';
    const v = String(c.confidence || '').toLowerCase();
    if (v === 'hard' || v === 'medium' || v === 'easy') return v;
    return c.mastered ? 'easy' : '';
  }

  /* ---- Leitner / SRS helpers ---- */
  const SRS_BOX_DAYS = [0, 1, 3, 7, 14, 30];
  const DAY_MS = 86400000;

  function cardBox(c) {
    const b = Math.round(Number(c && c.box) || 1);
    return clamp(b, 1, 5);
  }

  function cardDueTime(c) {
    if (!c || !c.due_at) return null;
    const t = Date.parse(c.due_at);
    return Number.isFinite(t) ? t : null;
  }

  function isCardDue(c, now = Date.now()) {
    if (!c) return false;
    if (cardConfidence(c) === 'hard') return true;
    const t = cardDueTime(c);
    return t === null || t <= now;
  }

  function dueLabel(c) {
    if (isCardDue(c)) return 'Bugün';
    const t = cardDueTime(c);
    const startOf = (ms) => { const d = new Date(ms); d.setHours(0, 0, 0, 0); return d.getTime(); };
    const days = Math.round((startOf(t) - startOf(Date.now())) / DAY_MS);
    if (days <= 0) return 'Bugün';
    if (days === 1) return 'Yarın';
    return `${days} gün sonra`;
  }

  /** Leitner priority: hard → never reviewed → lowest box → earliest due. */
  function leitnerCompare(a, b) {
    const ha = cardConfidence(a) === 'hard' ? 0 : 1;
    const hb = cardConfidence(b) === 'hard' ? 0 : 1;
    if (ha !== hb) return ha - hb;
    const na = a.last_reviewed_at ? 1 : 0;
    const nbv = b.last_reviewed_at ? 1 : 0;
    if (na !== nbv) return na - nbv;
    const ba = cardBox(a);
    const bb = cardBox(b);
    if (ba !== bb) return ba - bb;
    const da = cardDueTime(a);
    const db = cardDueTime(b);
    return (da === null ? -Infinity : da) - (db === null ? -Infinity : db) || 0;
  }

  /**
   * The Leitner order is frozen per deck pass so rating a card does not reshuffle
   * the deck under the user; it is rebuilt on filter change / restart / new cards.
   */
  function leitnerOrder(list) {
    const nb = state.activeNotebook;
    const key = `${nb ? nb.id : ''}|${state.nbFcFilter}`;
    let o = state.nbFcOrder;
    if (!o || o.key !== key || list.some((c) => !o.rank.has(c.id))) {
      const sorted = list.slice().sort(leitnerCompare);
      o = { key, rank: new Map(sorted.map((c, i) => [c.id, i])) };
      state.nbFcOrder = o;
    }
    return list.slice().sort((a, b) => o.rank.get(a.id) - o.rank.get(b.id));
  }

  function visibleNbFlashcards() {
    const all = allNbFlashcards();
    const f = state.nbFcFilter;
    if (f === 'pending') return all.filter((c) => !c.mastered && cardConfidence(c) !== 'easy');
    if (f === 'hard') return all.filter((c) => cardConfidence(c) === 'hard');
    if (f === 'mastered') return all.filter((c) => !!c.mastered || cardConfidence(c) === 'easy');
    if (f === 'due') return leitnerOrder(all.filter((c) => isCardDue(c)));
    return leitnerOrder(all);
  }

  /** Applies server SRS fields to the local card. */
  function applyFlashcardFields(card, fc) {
    if (!card || !fc || typeof fc !== 'object') return;
    if ('mastered' in fc) card.mastered = !!fc.mastered;
    if ('confidence' in fc) card.confidence = fc.confidence || '';
    if ('box' in fc) card.box = fc.box;
    if ('reviews' in fc) card.reviews = fc.reviews;
    if ('due_at' in fc) card.due_at = fc.due_at;
    if ('last_reviewed_at' in fc) card.last_reviewed_at = fc.last_reviewed_at;
  }

  function mergeNotebookSummary(sum) {
    if (!sum || typeof sum !== 'object' || !sum.id) return;
    const idx = state.notebooks.findIndex((x) => x.id === sum.id);
    if (idx >= 0) state.notebooks[idx] = { ...state.notebooks[idx], ...sum };
  }

  function setNbFcFilter(f) {
    if (!FC_FILTERS.includes(f)) return;
    state.nbFcFilter = f;
    state.nbFcOrder = null;
    state.nbFcIndex = 0;
    state.nbFcFlipped = false;
    state.nbFcDone = false;
    renderNbFlashcards();
  }

  function restartFlashcardDeck() {
    state.nbFcOrder = null;
    state.nbFcIndex = 0;
    state.nbFcFlipped = false;
    state.nbFcDone = false;
    renderNbFlashcards();
    if (!D.nbFcDeck.hidden) D.nbFcCard.focus({ preventScroll: true });
  }

  function renderNbFcDoneSummary(all) {
    const counts = { easy: 0, medium: 0, hard: 0, pending: 0 };
    for (const c of all) {
      const cc = cardConfidence(c);
      if (cc === 'easy' || cc === 'medium' || cc === 'hard') counts[cc]++;
      else counts.pending++;
    }
    const stat = (cls, label, n) => h('div', { class: `fc-done-stat ${cls}` },
      h('span', { class: 'fc-done-num mono' }, String(n)),
      h('span', { class: 'fc-done-lbl' }, label));
    D.nbFcDoneStats.replaceChildren(
      stat('is-easy', 'Biliyorum', counts.easy),
      stat('is-medium', 'Orta', counts.medium),
      stat('is-hard', 'Zor', counts.hard),
      stat('is-pending', 'Bekliyor', counts.pending),
    );
    D.nbFcHardOnlyBtn.hidden = !counts.hard || state.nbFcFilter === 'hard';
    const dueN = all.filter((c) => isCardDue(c)).length;
    D.nbFcDueBtn.hidden = !dueN;
    D.nbFcDueBtnText.textContent = `Bugün Vadesi Gelenler (${dueN})`;
    D.nbFcResetSrsBtn.hidden = !all.length;
    D.nbFcResetSrsBtn.disabled = state.nbFcResetBusy;
  }

  async function resetFlashcardSrs() {
    const nb = state.activeNotebook;
    const cards = allNbFlashcards();
    if (!nb || !cards.length || state.nbFcResetBusy) return;
    const ok = await confirmDialog({
      title: 'SRS sıfırlansın mı?',
      text: `Bu defterdeki ${cards.length} kartın Leitner kutusu, tekrar sayısı ve vadesi sıfırlanacak. Kartların kendisi silinmez.`,
      okText: 'Sıfırla',
      danger: true,
    });
    if (!ok || state.activeNotebook !== nb) return;
    state.nbFcResetBusy = true;
    setRunBusy(D.nbFcResetSrsBtn, true);
    let failed = 0;
    let lastSummary = null;
    try {
      for (const card of cards) {
        const r = await api(`/api/notebooks/${encodeURIComponent(nb.id)}/flashcards/${encodeURIComponent(card.id)}`, {
          method: 'POST',
          body: { reset_srs: true },
        });
        if (!r.ok) { failed++; continue; }
        applyFlashcardFields(card, r.flashcard);
        if (r.notebook_summary) lastSummary = r.notebook_summary;
      }
    } finally {
      state.nbFcResetBusy = false;
      setRunBusy(D.nbFcResetSrsBtn, false);
    }
    if (state.activeNotebook === nb) {
      syncActiveNotebookIntoList();
      mergeNotebookSummary(lastSummary);
      state.nbFcFilter = 'due';
      restartFlashcardDeck();
    }
    if (failed) toast('warn', 'SRS kısmen sıfırlandı', `${failed} kart kaydedilemedi.`);
    else toast('success', 'SRS sıfırlandı', `${cards.length} kart yeniden Kutu 1'de.`, { timeout: 2600 });
  }

  function renderNbFlashcards() {
    const all = allNbFlashcards();
    const mastered = all.filter((c) => !!c.mastered || cardConfidence(c) === 'easy').length;
    const pct = all.length ? Math.round((mastered / all.length) * 100) : 0;

    $$('[data-fc-filter]', D.nbFcFilters).forEach((btn) => {
      const on = btn.dataset.fcFilter === state.nbFcFilter;
      btn.setAttribute('aria-checked', on ? 'true' : 'false');
      btn.setAttribute('aria-selected', on ? 'true' : 'false');
    });

    D.nbFcProgressWrap.hidden = !all.length;
    D.nbFcMasteryText.textContent = `${mastered} / ${all.length} öğrenildi (%${pct})`;
    D.nbFcMasteryBar.style.width = `${pct}%`;

    const cards = visibleNbFlashcards();
    if (!cards.length) state.nbFcDone = false;
    D.nbFcDone.hidden = !(state.nbFcDone && cards.length);
    if (state.nbFcDone && cards.length) {
      D.nbFcDeck.hidden = true;
      D.nbFcEmpty.hidden = true;
      renderNbFcDoneSummary(all);
      return;
    }
    if (!cards.length) {
      D.nbFcDeck.hidden = true;
      D.nbFcEmpty.hidden = state.nbBusy.flashcards;
      const emptyMsg = !all.length
        ? 'Henüz flashcard yok. Kaynaklarını ekleyip "Flashcard Üret"e tıkla.'
        : state.nbFcFilter === 'due'
          ? 'Bugün vadesi gelen kart yok. Yarın tekrar uğra ya da "Tümü" sekmesine geç.'
          : state.nbFcFilter === 'hard'
          ? 'Zor olarak işaretlenmiş kart yok.'
          : state.nbFcFilter === 'mastered'
            ? 'Henüz "Biliyorum ✓" olarak işaretlenmiş kart yok.'
            : 'Harika! Bekleyen kart kalmadı. Tümünü görmek için "Tümü" sekmesine geç.';
      D.nbFcEmpty.querySelector('p').textContent = emptyMsg;
      return;
    }

    D.nbFcEmpty.hidden = true;
    D.nbFcDeck.hidden = false;
    state.nbFcIndex = clamp(state.nbFcIndex, 0, cards.length - 1);
    const card = cards[state.nbFcIndex];
    const conf = cardConfidence(card);

    D.nbFcTopic.textContent = card.topic || 'Genel';
    D.nbFcTopic.hidden = !card.topic;
    if (conf === 'easy') {
      D.nbFcStatusTag.textContent = 'Biliyorum ✓';
      D.nbFcStatusTag.className = 'tag tag-green';
    } else if (conf === 'hard') {
      D.nbFcStatusTag.textContent = 'Zor · Tekrar';
      D.nbFcStatusTag.className = 'tag tag-red';
    } else if (conf === 'medium') {
      D.nbFcStatusTag.textContent = 'Orta';
      D.nbFcStatusTag.className = 'tag tag-amber';
    } else {
      D.nbFcStatusTag.textContent = 'Bekliyor';
      D.nbFcStatusTag.className = 'tag tag-muted';
    }
    D.nbFcCounter.textContent = `${state.nbFcIndex + 1} / ${cards.length}`;
    const box = cardBox(card);
    D.nbFcBoxTag.textContent = `Kutu ${box}/5`;
    D.nbFcBoxTag.title = `Leitner kutusu ${box}/5${Number(card.reviews) ? ` · ${Number(card.reviews)} tekrar` : ''}`;
    const due = dueLabel(card);
    D.nbFcDueText.textContent = due;
    D.nbFcDueTag.className = `tag fc-due-tag ${due === 'Bugün' ? 'tag-amber' : 'tag-muted'}`;
    D.nbFcDueTag.title = `Sonraki tekrar: ${due}`;

    [
      [D.fcHardBtn, 'hard'],
      [D.fcMedBtn, 'medium'],
      [D.fcEasyBtn, 'easy'],
    ].forEach(([btn, key]) => {
      const on = conf === key;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });

    D.nbFcCard.classList.toggle('is-flipped', state.nbFcFlipped);
    renderMarkdown(D.nbFcFront, String(card.front || ''));
    renderMarkdown(D.nbFcBack, String(card.back || ''));

    D.nbFcPrevBtn.disabled = state.nbFcIndex <= 0;
    D.nbFcNextBtn.disabled = state.nbFcIndex >= cards.length - 1;

    D.nbFcDots.replaceChildren(...cards.map((c, idx) => {
      const cc = cardConfidence(c);
      const cls = `fc-dot${cc === 'easy' ? ' mastered' : cc === 'hard' ? ' is-hard' : cc === 'medium' ? ' is-medium' : ''}${idx === state.nbFcIndex ? ' active' : ''}`;
      const confLabel = cc === 'easy' ? 'biliyorum' : cc === 'hard' ? 'zor' : cc === 'medium' ? 'orta' : 'bekliyor';
      const b = h('button', {
        type: 'button',
        class: cls,
        title: `Kart ${idx + 1}${c.topic ? ` · ${c.topic}` : ''}`,
        'aria-label': `Kart ${idx + 1} (${confLabel})${c.topic ? `, ${c.topic}` : ''}`,
        'aria-current': idx === state.nbFcIndex ? 'true' : null,
      }, String(idx + 1));
      b.addEventListener('click', () => {
        state.nbFcIndex = idx;
        state.nbFcFlipped = false;
        state.nbFcDone = false;
        renderNbFlashcards();
      });
      return b;
    }));
  }

  function flipFlashcard() {
    if (state.nbFcDone || !visibleNbFlashcards().length) return;
    state.nbFcFlipped = !state.nbFcFlipped;
    D.nbFcCard.classList.toggle('is-flipped', state.nbFcFlipped);
  }

  function stepFlashcard(delta) {
    const cards = visibleNbFlashcards();
    if (!cards.length) return;
    if (state.nbFcDone) {
      // Özetten geri dönüş: son karta (←) ya da başa (→).
      state.nbFcDone = false;
      state.nbFcIndex = delta < 0 ? cards.length - 1 : 0;
      state.nbFcFlipped = false;
      renderNbFlashcards();
      return;
    }
    const next = clamp(state.nbFcIndex + delta, 0, cards.length - 1);
    if (next === state.nbFcIndex) return;
    state.nbFcIndex = next;
    state.nbFcFlipped = false;
    renderNbFlashcards();
  }

  async function setFlashcardConfidence(confidence) {
    const nb = state.activeNotebook;
    if (state.nbFcDone) return;
    const cards = visibleNbFlashcards();
    const idx = state.nbFcIndex;
    const card = cards[idx];
    if (!nb || !card) return;
    const mastered = confidence === 'easy';
    const prev = {
      mastered: !!card.mastered,
      confidence: card.confidence,
      box: card.box,
      reviews: card.reviews,
      due_at: card.due_at,
      last_reviewed_at: card.last_reviewed_at,
    };
    const prevIndex = idx;

    // İyimser Leitner tahmini; sunucunun döndürdüğü değerler bunun üzerine yazılır.
    const nowMs = Date.now();
    const box0 = cardBox(card);
    const box1 = confidence === 'easy' ? Math.min(5, box0 + 1) : confidence === 'hard' ? 1 : box0;
    card.mastered = mastered;
    card.confidence = confidence;
    card.box = box1;
    card.reviews = (Number(card.reviews) || 0) + 1;
    card.last_reviewed_at = new Date(nowMs).toISOString();
    card.due_at = new Date(nowMs + SRS_BOX_DAYS[confidence === 'hard' ? 0 : box1] * DAY_MS).toISOString();
    // Filtre (bekleyen / zor / öğrenilen) kartı listeden düşürebilir: listeyi yeniden hesapla.
    const after = visibleNbFlashcards();
    const stillListed = after.includes(card);
    const wasLast = idx >= cards.length - 1;
    if (!after.length) {
      state.nbFcIndex = 0;
    } else if (wasLast) {
      // Son kart değerlendirildi → deste bitiş özeti.
      state.nbFcDone = true;
      state.nbFcIndex = Math.min(idx, after.length - 1);
    } else if (stillListed) {
      state.nbFcIndex = Math.min(idx + 1, after.length - 1);
    } else {
      // Kart listeden düştü: aynı indekste yeni kart durur.
      state.nbFcIndex = Math.min(idx, after.length - 1);
    }
    state.nbFcFlipped = false;
    syncActiveNotebookIntoList();
    renderActiveNotebook();
    if (state.nbFcDone && !D.nbFcDone.hidden) D.nbFcRestartBtn.focus({ preventScroll: true });

    const r = await api(`/api/notebooks/${encodeURIComponent(nb.id)}/flashcards/${encodeURIComponent(card.id)}`, {
      method: 'POST',
      body: { mastered, confidence },
    });
    if (!r.ok) {
      Object.assign(card, prev);
      state.nbFcDone = false;
      const back = visibleNbFlashcards().indexOf(card);
      state.nbFcIndex = back >= 0 ? back : prevIndex;
      syncActiveNotebookIntoList();
      renderActiveNotebook();
      toast('error', 'Kart durumu kaydedilemedi', r.error || '');
      return;
    }
    if (r.flashcard && typeof r.flashcard === 'object') {
      // Ekrandaki kart sabit kalsın: sunucu alanları listeyi değiştirse bile.
      const shown = state.nbFcDone ? null : visibleNbFlashcards()[state.nbFcIndex] || null;
      applyFlashcardFields(card, r.flashcard);
      if (shown) {
        const pos = visibleNbFlashcards().indexOf(shown);
        if (pos >= 0) state.nbFcIndex = pos;
      }
      syncActiveNotebookIntoList();
      mergeNotebookSummary(r.notebook_summary);
      renderNbFlashcards();
    } else if (r.notebook_summary) {
      mergeNotebookSummary(r.notebook_summary);
    }
  }

  async function generateFlashcards() {
    const nb = state.activeNotebook;
    if (!nb || state.nbBusy.flashcards) return;
    if (!Array.isArray(nb.sources) || !nb.sources.length) {
      toast('warn', 'Önce kaynak ekle', 'Flashcard üretmek için deftere en az bir kaynak ekle.');
      switchNbTab('sources');
      return;
    }
    const base = aiOptions(state.provider, state.model);
    if (!base) {
      toast('warn', 'Özel CLI komutu boş', 'AI Bağlantıları penceresinden komutu gir.');
      openProviders();
      return;
    }
    D.nbFcError.hidden = true;
    state.nbBusy.flashcards = true;
    setRunBusy(D.nbFcGenBtn, true);
    D.nbFcLoading.hidden = false;
    D.nbFcEmpty.hidden = true;
    startNbTimer('flashcards', D.nbFcElapsed);

    const nbId = nb.id;
    const count = Number(D.nbFcCount.value) || 8;
    const r = await api(`/api/notebooks/${encodeURIComponent(nbId)}/flashcards`, { method: 'POST', body: { ...base, count } });
    state.nbBusy.flashcards = false;
    stopNbTimer('flashcards');
    D.nbFcLoading.hidden = true;
    setRunBusy(D.nbFcGenBtn, false);

    if (!r.ok || !Array.isArray(r.flashcards)) {
      D.nbFcError.hidden = false;
      D.nbFcError.textContent = r.error || 'Flashcard üretilemedi.';
      renderNbFlashcards();
      return;
    }
    notifyFallback(r);
    if (state.activeNotebook && state.activeNotebook.id === nbId) {
      state.activeNotebook.flashcards = r.flashcards;
      state.nbFcIndex = 0;
      state.nbFcFlipped = false;
      state.nbFcDone = false;
      state.nbFcFilter = 'all';
      syncActiveNotebookIntoList();
      renderActiveNotebook();
      D.nbFcMeta.textContent = [`${r.flashcards.length} kart`, providerLabel(r.provider_used), r.elapsed_ms ? fmtMs(r.elapsed_ms) : ''].filter(Boolean).join(' · ');
    }
    toast('success', `${r.flashcards.length} flashcard hazır`, providerLabel(r.provider_used), { timeout: 3000 });
  }

  /* ---------- Notebooks · Source-Grounded Chat ---------- */
  function normalizeNbChat(raw) {
    if (!Array.isArray(raw)) return [];
    const out = [];
    for (const item of raw) {
      if (!item || typeof item !== 'object') continue;
      if (item.role) {
        out.push({
          role: item.role === 'user' ? 'user' : 'assistant',
          content: String(item.content ?? item.text ?? item.message ?? ''),
          provider_used: item.provider_used || '',
          created_at: item.created_at || item.ts || item.timestamp || '',
        });
      } else if (item.user || item.assistant) {
        if (item.user) out.push({ role: 'user', content: String(item.user) });
        if (item.assistant) out.push({ role: 'assistant', content: String(item.assistant), provider_used: item.provider_used || '' });
      }
    }
    return out;
  }

  function renderNbChat(pendingMsg = null) {
    const nb = state.activeNotebook;
    if (!nb) return;
    const msgs = normalizeNbChat(nb.chat);
    if (pendingMsg) {
      msgs.push({ role: 'user', content: pendingMsg });
      msgs.push({ role: 'assistant', content: '_Kaynaklar inceleniyor…_', pending: true });
    }
    D.nbTabChatCount.textContent = String(normalizeNbChat(nb.chat).length);
    if (!msgs.length) {
      D.nbChatMessages.replaceChildren(D.nbChatEmpty);
      D.nbChatEmpty.hidden = false;
      return;
    }
    D.nbChatEmpty.hidden = true;
    D.nbChatMessages.replaceChildren(...msgs.map((m) => {
      const body = h('div', { class: 'md' });
      if (m.role === 'user') body.textContent = m.content;
      else renderMarkdown(body, m.content || '_Boş yanıt._');
      const metaText = m.role === 'user'
        ? 'Sen'
        : (m.pending ? `${providerLabel(state.provider)} düşünüyor…` : [providerLabel(m.provider_used || 'AI'), m.created_at ? new Date(m.created_at).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }) : ''].filter(Boolean).join(' · '));
      return h('div', { class: `nb-msg ${m.role}` },
        h('div', { class: 'nb-msg-meta mono' }, metaText),
        body);
    }));
    requestAnimationFrame(() => { D.nbChatMessages.scrollTop = D.nbChatMessages.scrollHeight; });
  }

  async function sendNotebookChat(promptOverride = null) {
    const nb = state.activeNotebook;
    if (!nb || state.nbBusy.chat) return;
    if (!Array.isArray(nb.sources) || !nb.sources.length) {
      toast('warn', 'Önce kaynak ekle', 'Kaynakla sohbet etmek için deftere en az bir kaynak ekle.');
      switchNbTab('sources');
      return;
    }
    const message = (promptOverride !== null ? promptOverride : D.nbChatInput.value).trim();
    if (!message) return;
    const base = aiOptions(state.provider, state.model);
    if (!base) {
      toast('warn', 'Özel CLI komutu boş', 'AI Bağlantıları penceresinden komutu gir.');
      openProviders();
      return;
    }
    if (promptOverride === null) D.nbChatInput.value = '';
    state.nbBusy.chat = true;
    setRunBusy(D.nbChatSendBtn, true);
    D.nbChatInput.disabled = true;
    renderNbChat(message);

    const nbId = nb.id;
    const r = await api(`/api/notebooks/${encodeURIComponent(nbId)}/chat`, { method: 'POST', body: { ...base, message } });
    state.nbBusy.chat = false;
    setRunBusy(D.nbChatSendBtn, false);
    D.nbChatInput.disabled = false;

    if (!r.ok) {
      toast('error', 'Yanıt alınamadı', r.error || '');
      if (state.activeNotebook && state.activeNotebook.id === nbId) renderNbChat();
      D.nbChatInput.focus();
      return;
    }
    notifyFallback(r);
    if (state.activeNotebook && state.activeNotebook.id === nbId) {
      if (Array.isArray(r.chat)) {
        state.activeNotebook.chat = r.chat;
      } else {
        const cur = Array.isArray(state.activeNotebook.chat) ? state.activeNotebook.chat : [];
        cur.push({ role: 'user', content: message, created_at: new Date().toISOString() });
        cur.push({ role: 'assistant', content: r.reply || '', provider_used: r.provider_used || '', created_at: new Date().toISOString() });
        state.activeNotebook.chat = cur;
      }
      syncActiveNotebookIntoList();
      renderNbChat();
    }
    D.nbChatInput.focus();
  }

  /* ---------- Google NotebookLM Import Modal ---------- */
  function openNlmModal() {
    D.nlmManualError.hidden = true;
    D.nlmManualTitle.value = '';
    D.nlmManualText.value = '';
    resetNlmTakeoutUi();
    openModal('nlmModal');
    loadNlmCloud();
  }

  async function loadNlmCloud() {
    D.nlmCloudRefreshBtn.disabled = true;
    D.nlmCloudBadge.textContent = 'Kontrol ediliyor…';
    D.nlmCloudBadge.className = 'tag tag-muted';
    D.nlmCloudReason.textContent = '';
    D.nlmCloudList.replaceChildren();
    D.nlmSetupSteps.hidden = true;

    const r = await api('/api/notebooklm/cloud');
    D.nlmCloudRefreshBtn.disabled = false;
    if (!r.ok) {
      D.nlmCloudBadge.textContent = 'Bağlantı Hatası';
      D.nlmCloudBadge.className = 'tag tag-red';
      D.nlmCloudReason.textContent = r.error || 'NotebookLM bulut durumu alınamadı.';
      return;
    }
    const acctParts = [];
    if (r.account) acctParts.push(`Hesap: ${r.account}`);
    if (r.project) acctParts.push(`Proje: ${r.project}`);
    if (r.gcloud_available === false) acctParts.push('gcloud CLI bulunamadı');
    const acctLine = acctParts.join(' · ');
    const withAcct = (txt) => (acctLine ? `${acctLine}. ${txt}` : txt);
    if (r.enterprise_blocked) {
      D.nlmCloudBadge.textContent = 'Hesap Bağlı · Enterprise Yok';
      D.nlmCloudBadge.className = 'tag tag-amber';
      D.nlmCloudReason.textContent = withAcct(r.reason || 'Google hesabı bağlı, ancak bu projede NotebookLM Enterprise API etkin değil. Kişisel Gmail defterleri için yukarıdaki Google Takeout (.zip) içe aktarımını kullan.');
      renderNlmSetupSteps(r.setup_steps);
      return;
    }
    if (r.connected) {
      D.nlmCloudBadge.textContent = r.project ? `Bağlı · ${r.project}` : 'Bağlı';
      D.nlmCloudBadge.className = 'tag tag-green';
      D.nlmCloudReason.textContent = withAcct(r.reason || 'Google NotebookLM bulut defterleri listelendi.');
      const items = Array.isArray(r.notebooks) ? r.notebooks : [];
      if (!items.length) {
        D.nlmCloudList.replaceChildren(h('div', { class: 'muted small' }, 'Bu projede içe aktarılacak bulut defteri bulunamadı.'));
      } else {
        D.nlmCloudList.replaceChildren(...items.map((item) => {
          const title = item.title || item.displayName || item.name || 'NotebookLM Defteri';
          const nameId = item.name || item.id || item.notebook_id || title;
          const btn = h('button', { class: 'btn btn-secondary btn-sm', type: 'button' }, icon('upload'), 'İçe Aktar');
          btn.addEventListener('click', () => importNlmCloudNotebook(nameId, title, btn));
          return h('div', { class: 'nlm-cloud-item' },
            h('div', { class: 'nlm-cloud-item-info' },
              h('strong', { title }, title),
              h('span', { class: 'muted small mono' }, nameId)),
            btn);
        }));
      }
    } else {
      const partial = Boolean(r.account || r.project);
      D.nlmCloudBadge.textContent = partial ? (r.account ? 'Hesap Var · API Bağlı Değil' : 'Proje Var · Token Yok') : 'Bağlı Değil';
      D.nlmCloudBadge.className = 'tag tag-amber';
      D.nlmCloudReason.textContent = withAcct(r.reason || 'Bulut erişimi için Google Cloud Project ID ve OAuth token / gcloud oturumu gerekir.');
      renderNlmSetupSteps(r.setup_steps);
    }
  }

  function renderNlmSetupSteps(rawSteps) {
    const steps = Array.isArray(rawSteps) ? rawSteps.filter(Boolean) : [];
    if (!steps.length) return;
    D.nlmSetupSteps.hidden = false;
    D.nlmSetupSteps.replaceChildren(...steps.map((st) => {
      const li = h('li');
      appendInline(li, String(st));
      return li;
    }));
  }

  /* ---------- NotebookLM · Google Takeout (.zip) bulk import ---------- */
  let nlmTakeoutBusy = false;

  function resetNlmTakeoutUi() {
    D.nlmTakeoutError.hidden = true;
    D.nlmTakeoutError.textContent = '';
    D.nlmTakeoutStatus.textContent = '';
    D.nlmTakeoutInput.value = '';
    D.nlmTakeoutDrop.classList.remove('drag', 'busy');
  }

  function showNlmTakeoutError(msg) {
    D.nlmTakeoutError.hidden = !msg;
    D.nlmTakeoutError.textContent = msg || '';
  }

  async function importNlmTakeoutFile(file) {
    if (nlmTakeoutBusy || !file) return;
    const name = String(file.name || '');
    if (!/\.zip$/i.test(name)) {
      showNlmTakeoutError('Yalnızca Google Takeout\'tan indirilen NotebookLM .zip arşivi yüklenebilir.');
      D.nlmTakeoutInput.value = '';
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      showNlmTakeoutError(`Arşiv 150 MB sınırını aşıyor (${fmtBytes(file.size)}). Takeout'u daha küçük parçalara bölerek indir.`);
      D.nlmTakeoutInput.value = '';
      return;
    }
    showNlmTakeoutError('');
    nlmTakeoutBusy = true;
    D.nlmTakeoutBtn.disabled = true;
    D.nlmTakeoutDrop.classList.add('busy');
    D.nlmTakeoutStatus.textContent = 'Arşiv analiz ediliyor ve defterler oluşturuluyor…';
    let r;
    try {
      r = await uploadFileAutoGzip('/api/notebooklm/import-takeout', file);
    } finally {
      nlmTakeoutBusy = false;
      D.nlmTakeoutBtn.disabled = false;
      D.nlmTakeoutDrop.classList.remove('busy');
      D.nlmTakeoutInput.value = '';
    }
    if (!r || !r.ok) {
      D.nlmTakeoutStatus.textContent = '';
      showNlmTakeoutError((r && r.error) || 'Takeout arşivi içe aktarılamadı.');
      return;
    }
    const list = Array.isArray(r.notebooks) ? r.notebooks : [];
    const firstId = list.length && list[0] ? (list[0].id || null) : null;
    const imported = Number(r.imported_count) || list.length || 1;
    const skipped = Number(r.skipped_count) || 0;
    D.nlmTakeoutStatus.textContent = '';
    if (state.view !== 'notebooks') showView('notebooks');
    await loadNotebooks({ selectId: firstId });
    if (firstId) await selectNotebook(firstId);
    closeModal('nlmModal');
    toast('success', `${imported} NotebookLM defteri içe aktarıldı`,
      skipped ? `${skipped} öğe atlandı (boş veya desteklenmeyen).` : name, { timeout: 4200 });
  }

  async function importNlmCloudNotebook(cloudName, title, btn) {
    setRunBusy(btn, true);
    const r = await api('/api/notebooklm/import', { method: 'POST', body: { cloud_notebook_name: cloudName, title } });
    setRunBusy(btn, false);
    if (!r.ok || !r.notebook) {
      toast('error', 'İçe aktarılamadı', r.error || '');
      return;
    }
    closeModal('nlmModal');
    toast('success', 'NotebookLM defteri aktarıldı', r.notebook.title || title, { timeout: 3500 });
    state.activeNotebook = r.notebook;
    state.activeNotebookId = r.notebook.id;
    LS.set(K.activeNotebook, r.notebook.id);
    if (state.view !== 'notebooks') showView('notebooks');
    await loadNotebooks({ selectId: r.notebook.id });
  }

  async function submitNlmManual(e) {
    if (e) e.preventDefault();
    const title = D.nlmManualTitle.value.trim() || 'NotebookLM İçe Aktarım';
    const exportedText = D.nlmManualText.value.trim();
    if (exportedText.length < 20) {
      D.nlmManualError.hidden = false;
      D.nlmManualError.textContent = 'Lütfen NotebookLM\'den kopyaladığın metni yapıştır (en az 20 karakter).';
      D.nlmManualText.focus();
      return;
    }
    D.nlmManualError.hidden = true;
    setRunBusy(D.nlmManualSubmitBtn, true);
    const r = await api('/api/notebooklm/import', { method: 'POST', body: { title, exported_text: exportedText } });
    setRunBusy(D.nlmManualSubmitBtn, false);
    if (!r.ok || !r.notebook) {
      D.nlmManualError.hidden = false;
      D.nlmManualError.textContent = r.error || 'İçe aktarılamadı.';
      return;
    }
    closeModal('nlmModal');
    toast('success', 'Defter oluşturuldu', r.notebook.title || title, { timeout: 3200 });
    state.activeNotebook = r.notebook;
    state.activeNotebookId = r.notebook.id;
    LS.set(K.activeNotebook, r.notebook.id);
    if (state.view !== 'notebooks') showView('notebooks');
    await loadNotebooks({ selectId: r.notebook.id });
  }

  function onNotebooksKeydown(e) {
    if (state.view !== 'notebooks' || state.modalStack.length || drawerOpen()) return false;
    if (state.nbTab !== 'flashcards') return false;
    if (e.ctrlKey || e.metaKey || e.altKey) return false;
    const t = e.target;
    if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return false;
    if (!visibleNbFlashcards().length) return false;
    // Kartın kendi keydown dinleyicisi Space/Enter'ı zaten işler (çift çevirme olmasın).
    if (t === D.nbFcCard && (e.code === 'Space' || e.key === ' ' || e.key === 'Enter')) return false;

    if (!state.nbFcDone && state.nbFcFlipped && !e.shiftKey && (e.key === '1' || e.key === '2' || e.key === '3')) {
      e.preventDefault();
      setFlashcardConfidence(e.key === '1' ? 'hard' : e.key === '2' ? 'medium' : 'easy');
      return true;
    }
    if (e.code === 'Space' || e.key === ' ') {
      if (t && t.closest && t.closest('button')) return false;
      if (state.nbFcDone) return false;
      e.preventDefault();
      flipFlashcard();
      return true;
    }
    if (e.key === 'ArrowLeft') { e.preventDefault(); stepFlashcard(-1); return true; }
    if (e.key === 'ArrowRight') { e.preventDefault(); stepFlashcard(1); return true; }
    return false;
  }

  /* ------------------------------------------------------------------ *
   * v3.1 · Pomodoro Focus Timer
   * ------------------------------------------------------------------ */
  function playChime() {
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      const now = ctx.currentTime;
      const notes = [523.25, 659.25];
      notes.forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, now + i * 0.2);
        gain.gain.setValueAtTime(0.0001, now + i * 0.2);
        gain.gain.exponentialRampToValueAtTime(0.16, now + i * 0.2 + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.2 + 0.42);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(now + i * 0.2);
        osc.stop(now + i * 0.2 + 0.45);
      });
      setTimeout(() => { try { ctx.close(); } catch { /* ignore */ } }, 1200);
    } catch { /* ignore audio restrictions */ }
  }

  function savePomodoroState() {
    LS.setJSON(K.pomodoro, state.pomodoro);
  }

  // Sunucu deseni: [A-Za-z0-9_-]{8,64}. http:// LAN'da crypto.randomUUID yoktur → getRandomValues.
  function makeSessionId() {
    try {
      if (window.crypto && typeof window.crypto.randomUUID === 'function') return window.crypto.randomUUID();
    } catch { /* insecure context */ }
    try {
      const bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      return `pomo_${Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')}`;
    } catch { /* very old browser */ }
    return `pomo_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 12)}`;
  }

  function validSessionId(v) {
    return typeof v === 'string' && /^[A-Za-z0-9_-]{8,64}$/.test(v);
  }

  function setPomodoroPopover(open) {
    state.pomoOpen = !!open;
    D.pomodoroPopover.hidden = !state.pomoOpen;
    D.pomodoroPill.setAttribute('aria-expanded', state.pomoOpen ? 'true' : 'false');
  }

  function renderPomodoro() {
    const p = state.pomodoro;
    D.pomodoroTime.textContent = fmtClock(p.remainingSec);
    D.pomodoroPill.setAttribute('aria-label',
      `Pomodoro zamanlayıcı: ${p.isBreak ? 'mola' : 'odak'}, ${fmtClock(p.remainingSec)} ${p.running ? 'çalışıyor' : 'durdu'}`);
    D.pomodoroPill.classList.toggle('is-running', !!p.running);
    D.pomodoroPill.classList.toggle('is-break', !!p.isBreak);
    D.pomodoroDot.className = `status-dot ${p.running ? (p.isBreak ? 'warn' : 'ok') : 'off'}`;
    D.pomoModeLabel.textContent = p.isBreak
      ? 'Mola Zamanı'
      : (p.modeMins >= 50 ? 'Derin Odak Seansı' : 'Odak Seansı');
    D.pomoToggleBtn.textContent = p.running ? 'Duraklat' : 'Başlat';
    $$('.pomo-preset', D.pomodoroPopover).forEach((btn) => {
      const m = Number(btn.dataset.mins);
      btn.setAttribute('aria-checked', m === p.modeMins ? 'true' : 'false');
    });
  }

  async function completePomodoro() {
    clearInterval(state.pomoTimer);
    state.pomoTimer = null;
    const mins = Number(state.pomodoro.modeMins) || 25;
    const wasBreak = !!state.pomodoro.isBreak;
    const prevEnd = Number(state.pomodoro.endTs) || Date.now();
    // Eski kayıtlarda sessionId yok: bitiş zamanından deterministik id → sekmeler arası tekilleşir.
    const sessionId = validSessionId(state.pomodoro.sessionId) ? state.pomodoro.sessionId : `pomo_legacy_${Math.round(prevEnd)}`;
    state.pomodoro.running = false;
    state.pomodoro.endTs = null;
    state.pomodoro.sessionId = null;
    state.pomodoro.remainingSec = mins * 60;
    savePomodoroState();
    renderPomodoro();
    playChime();

    if (wasBreak) {
      toast('info', 'Mola tamamlandı!', 'Yeni bir odak seansına hazırsın.', { timeout: 4500 });
      return;
    }
    toast('celebrate', `Odak seansı tamamlandı! +${mins} dk Analiz'e eklendi`, '', { timeout: 5500 });
    const r = await api('/api/analytics/focus', { method: 'POST', body: { minutes: mins, session_id: sessionId } });
    if (r.ok && r.analytics) {
      state.analytics = r.analytics;
      if (state.view === 'analytics') renderAnalytics(r.analytics);
    } else if (state.view === 'analytics') {
      loadAnalytics();
    }
  }

  function tickPomodoro() {
    const p = state.pomodoro;
    if (!p.running || !p.endTs) {
      clearInterval(state.pomoTimer);
      state.pomoTimer = null;
      return;
    }
    const rem = Math.max(0, Math.ceil((p.endTs - Date.now()) / 1000));
    p.remainingSec = rem;
    renderPomodoro();
    if (rem <= 0) completePomodoro();
  }

  function startPomodoroLoop() {
    clearInterval(state.pomoTimer);
    state.pomoTimer = setInterval(tickPomodoro, 1000);
  }

  function selectPomodoroPreset(mins) {
    const m = Number(mins) || 25;
    clearInterval(state.pomoTimer);
    state.pomoTimer = null;
    state.pomodoro = {
      modeMins: m,
      isBreak: m <= 5,
      remainingSec: m * 60,
      running: false,
      endTs: null,
      sessionId: null,
    };
    savePomodoroState();
    renderPomodoro();
  }

  function togglePomodoro() {
    const p = state.pomodoro;
    if (p.running) {
      const rem = p.endTs ? Math.max(1, Math.ceil((p.endTs - Date.now()) / 1000)) : p.remainingSec;
      clearInterval(state.pomoTimer);
      state.pomoTimer = null;
      p.running = false;
      p.endTs = null;
      p.remainingSec = rem;
    } else {
      const sec = p.remainingSec > 0 ? p.remainingSec : (p.modeMins || 25) * 60;
      p.remainingSec = sec;
      p.running = true;
      p.endTs = Date.now() + sec * 1000;
      // Duraklat/devam aynı seansı sürdürür; yeni seans yeni id alır.
      if (!p.isBreak && !validSessionId(p.sessionId)) p.sessionId = makeSessionId();
      startPomodoroLoop();
    }
    savePomodoroState();
    renderPomodoro();
  }

  function resetPomodoro() {
    clearInterval(state.pomoTimer);
    state.pomoTimer = null;
    state.pomodoro.running = false;
    state.pomodoro.endTs = null;
    state.pomodoro.sessionId = null;
    state.pomodoro.remainingSec = (state.pomodoro.modeMins || 25) * 60;
    savePomodoroState();
    renderPomodoro();
  }

  function initPomodoro() {
    const saved = LS.getJSON(K.pomodoro);
    if (saved && typeof saved === 'object') {
      const modeMins = [5, 25, 50].includes(Number(saved.modeMins)) ? Number(saved.modeMins) : 25;
      const isBreak = typeof saved.isBreak === 'boolean' ? saved.isBreak : modeMins <= 5;
      let remainingSec = Number.isFinite(Number(saved.remainingSec)) ? Math.max(0, Math.floor(Number(saved.remainingSec))) : modeMins * 60;
      let running = !!saved.running;
      let endTs = Number(saved.endTs) || null;
      const sessionId = validSessionId(saved.sessionId) ? saved.sessionId : null;
      let missedFocus = false;
      if (running && endTs) {
        const left = Math.ceil((endTs - Date.now()) / 1000);
        if (left > 0) {
          remainingSec = left;
        } else if (!isBreak) {
          // Odak seansı sekme kapalıyken bitti: dakikaları kaybetme, şimdi kaydet.
          // (Aynı session_id ile sunucu çoklu sekmeyi tekilleştirir.)
          missedFocus = true;
        } else {
          running = false;
          endTs = null;
          remainingSec = modeMins * 60;
        }
      } else {
        running = false;
        endTs = null;
      }
      state.pomodoro = { modeMins, isBreak, remainingSec: missedFocus ? 0 : remainingSec, running, endTs, sessionId: running ? sessionId : null };
      if (missedFocus) {
        completePomodoro();
        return;
      }
      savePomodoroState();
    }
    renderPomodoro();
    if (state.pomodoro.running) startPomodoroLoop();
  }

  /* ------------------------------------------------------------------ *
   * v3.1 · Analytics View (#analyticsView)
   * ------------------------------------------------------------------ */
  function extractWeakTopicNames(data) {
    const raw = Array.isArray(data && data.weak_topics) ? data.weak_topics : [];
    const out = [];
    for (const item of raw) {
      const name = typeof item === 'string' ? item.trim() : String((item && item.topic) || '').trim();
      if (name && !out.includes(name)) out.push(name);
    }
    return out;
  }

  async function loadAnalytics() {
    if (state.analyticsLoading) return;
    state.analyticsLoading = true;
    D.analyticsRefreshBtn.disabled = true;
    const r = await api('/api/analytics');
    state.analyticsLoading = false;
    D.analyticsRefreshBtn.disabled = false;
    if (!r.ok) {
      D.analyticsChart.setAttribute('aria-label', 'Son 7 gün grafiği yüklenemedi.');
      D.analyticsChart.replaceChildren(h('div', { class: 'callout callout-error' }, r.error || 'Analiz verileri alınamadı.'));
      return;
    }
    state.analytics = r;
    renderAnalytics(r);
  }

  function renderAnalytics(data) {
    if (!data || typeof data !== 'object') return;
    const streak = Number(data.streak_days) || 0;
    const today = data.today || {};
    const totals = data.totals || {};

    D.statStreak.textContent = `${fmtNum(streak)} gün`;
    D.statStreakSub.textContent = Number(today.solved) > 0
      ? `Bugün ${fmtNum(today.solved)} soru çözüldü`
      : 'Bugün henüz çözüm yok';

    const acc = Math.round(Number(totals.accuracy_pct) || 0);
    D.statAccuracy.textContent = `%${acc}`;
    D.statAccuracySub.textContent = `${fmtNum(totals.solved || 0)} / ${fmtNum(totals.attempted || 0)} denenen (${fmtNum(totals.questions || 0)} toplam)`;

    D.statFocusMins.textContent = `${fmtNum(totals.focus_minutes_total || 0)} dk`;
    D.statFocusSub.textContent = `Bugün ${fmtNum(today.focus_minutes || 0)} dk`;

    const fcMastered = Number(totals.flashcards_mastered) || 0;
    const fcTotal = Number(totals.flashcards_total) || 0;
    D.statFlashcards.textContent = `${fmtNum(fcMastered)}/${fmtNum(fcTotal)}`;
    D.statFlashcardsSub.textContent = `${fmtNum(totals.notebooks || 0)} defter · ${fmtNum(totals.packs || 0)} paket`;

    // 7-day bar chart
    const days = Array.isArray(data.last_7_days) ? data.last_7_days : [];
    if (!days.length) {
      D.analyticsChart.setAttribute('aria-label', 'Son 7 gün: henüz aktivite verisi yok.');
      D.analyticsChart.replaceChildren(h('div', { class: 'muted small' }, 'Henüz 7 günlük aktivite verisi yok.'));
    } else {
      const sumSolved = days.reduce((a, d) => a + (Number(d.solved) || 0), 0);
      const sumFocus = days.reduce((a, d) => a + (Number(d.focus_minutes) || 0), 0);
      const perDay = days.map((d) => `${d.label || d.date || '—'}: ${Number(d.solved) || 0} soru, ${Number(d.focus_minutes) || 0} dk`).join('; ');
      D.analyticsChart.setAttribute('aria-label', `Son 7 gün: toplam ${sumSolved} soru çözüldü, ${sumFocus} dakika odak. ${perDay}.`);
      const maxSolved = Math.max(1, ...days.map((d) => Number(d.solved) || 0));
      D.analyticsChart.replaceChildren(...days.map((d) => {
        const solved = Number(d.solved) || 0;
        const attempts = Number(d.attempts) || 0;
        const focus = Number(d.focus_minutes) || 0;
        const pct = solved > 0 ? Math.max(10, Math.round((solved / maxSolved) * 100)) : 4;
        const tip = `${d.date || d.label || ''}: ${solved} çözüldü, ${attempts} deneme, ${focus} dk odak`;
        return h('div', { class: 'chart-col', title: tip },
          h('span', { class: 'chart-val mono' }, solved > 0 ? String(solved) : '0'),
          h('div', { class: 'chart-bar-wrap' },
            h('div', { class: `chart-bar${solved === 0 ? ' is-empty' : ''}`, style: `height:${pct}%` })),
          h('span', { class: 'chart-day' }, d.label || (d.date ? d.date.slice(5) : '—')),
          h('span', { class: 'chart-focus mono' }, `${focus}dk`));
      }));
    }

    // Weak topics box
    const weakList = Array.isArray(data.weak_topics) ? data.weak_topics : [];
    const weakNames = extractWeakTopicNames(data);
    const attempted = Number(totals.attempted) || 0;
    const weakPackId = typeof data.primary_weak_pack_id === 'string' ? data.primary_weak_pack_id : '';
    const weakIds = Array.isArray(data.primary_weak_question_ids)
      ? data.primary_weak_question_ids.filter((x) => typeof x === 'string' && x)
      : [];
    if (!weakNames.length) {
      // Zayıf konu yokken "telafi üret" yanıltıcı; ilk kez gelen kullanıcıya hazır quiz öner.
      D.analyticsRemedialBtn.hidden = true;
      D.analyticsPracticeWeakBtn.hidden = true;
      if (attempted === 0) {
        D.analyticsWeakDesc.textContent = 'Henüz soru çözmedin. Hazır Python quiz\'iyle başla, zayıf konuların burada belirsin.';
        D.analyticsWeakTags.replaceChildren(h('span', { class: 'tag tag-muted' }, icon('clock'), 'Henüz veri yok'));
        D.analyticsQuickQuizBtn.hidden = false;
      } else {
        D.analyticsWeakDesc.textContent = 'Tebrikler! Çözdüğün sorularda zayıf olarak işaretlenen bir konu yok.';
        D.analyticsWeakTags.replaceChildren(h('span', { class: 'tag tag-green' }, icon('check'), 'Zayıf konu tespit edilmedi'));
        D.analyticsQuickQuizBtn.hidden = true;
      }
    } else {
      D.analyticsQuickQuizBtn.hidden = true;
      D.analyticsRemedialBtn.hidden = false;
      const canPractice = !!weakPackId && weakIds.length > 0 && !!packMeta(weakPackId);
      D.analyticsPracticeWeakBtn.hidden = !canPractice;
      D.analyticsPracticeWeakBtn.dataset.packId = canPractice ? weakPackId : '';
      state.analyticsWeakIds = canPractice ? weakIds : [];
      if (canPractice) {
        D.analyticsPracticeWeakBtn.replaceChildren(icon('target'), `Zayıf Soruları Hemen Çöz (${weakIds.length})`);
      }
      D.analyticsWeakDesc.textContent = 'İsabet oranı düşük konular belirlendi. Tek tıkla bu konulara odaklanan telafi sınavı hazırlayabilirsin.';
      D.analyticsWeakTags.replaceChildren(...weakList.slice(0, 8).map((item) => {
        const name = typeof item === 'string' ? item : String(item.topic || '').trim();
        const wpct = typeof item === 'object' && item.accuracy_pct != null ? ` %${Math.round(Number(item.accuracy_pct))}` : '';
        return h('span', { class: 'tag tag-red' }, `${name}${wpct}`);
      }));
      D.analyticsRemedialBtn.replaceChildren(icon('spark'), 'Zayıf Konulardan AI Telafi Üret');
    }

    // Topic mastery map
    const topics = Array.isArray(data.topics) ? data.topics : [];
    if (!topics.length) {
      D.analyticsTopics.replaceChildren(h('div', { class: 'muted small' }, 'Henüz konu verisi yok. Paketlerdeki soruları çözdükçe konu hakimiyeti haritan dolacak.'));
      return;
    }
    D.analyticsTopics.replaceChildren(...topics.map((t) => {
      const solved = Number(t.solved) || 0;
      const attempted = Number(t.attempted) || 0;
      const total = Number(t.total) || 0;
      const pct = attempted > 0 ? clamp(Math.round(Number(t.accuracy_pct) || 0), 0, 100) : 0;
      const barCls = attempted === 0 ? 'bar-idle' : pct >= 80 ? 'bar-high' : pct >= 50 ? 'bar-mid' : 'bar-low';
      const tagCls = attempted === 0 ? 'tag-muted' : pct >= 80 ? 'tag-green' : pct >= 50 ? 'tag-amber' : 'tag-red';
      return h('div', { class: 'topic-row' },
        h('div', { class: 'topic-info' },
          h('span', { class: 'topic-name', title: t.topic || '' }, t.topic || 'Genel'),
          h('span', { class: 'topic-sub mono' }, `${solved}/${attempted} çözülen · ${total} soru`)),
        h('div', { class: 'topic-bar' },
          h('span', { class: barCls, style: `width:${attempted > 0 ? Math.max(pct, 4) : 0}%` })),
        h('span', { class: `tag ${tagCls} mono` }, attempted > 0 ? `%${pct}` : 'Denenmedi'));
    }));
  }

  function practiceWeakFromAnalytics() {
    const packId = D.analyticsPracticeWeakBtn.dataset.packId || '';
    const ids = Array.isArray(state.analyticsWeakIds) ? state.analyticsWeakIds.slice() : [];
    if (!packId || !ids.length) {
      toast('warn', 'Zayıf soru bulunamadı', 'Analitiği yenileyip tekrar dene.');
      return;
    }
    openPack(packId, { ids, fresh: true });
  }

  function startQuickQuiz() {
    const pack = packMeta(QUICK_QUIZ_PACK_ID) || state.packs.find((p) => p.builtin) || null;
    if (!pack) {
      toast('warn', 'Hazır quiz bulunamadı', 'Paket listesi yüklenemedi; sayfayı yenileyip tekrar dene.');
      return;
    }
    openPack(pack.id, { fresh: true });
  }

  function startRemedialFromAnalytics() {
    const weakNames = extractWeakTopicNames(state.analytics);
    showView('studio');
    renderPackGrid();
    D.genAdvanced.open = true;
    if (weakNames.length) {
      const focus = weakNames.slice(0, 8);
      D.genFocus.value = focus.join(', ');
      D.genTitle.value = 'Telafi Sınavı';
      if (!D.sourceText.value.trim()) {
        D.sourceText.value = `# Telafi konuları\n\n${focus.map((n) => `- ${n}`).join('\n')}\n`;
        updateSourceMeta();
      }
      toast('info', 'Telafi ayarları hazırlandı', `Odak konular: ${weakNames.slice(0, 4).join(', ')}. Ders notunu seçip "Testi Hazırla"ya bas.`, { timeout: 5000 });
    } else {
      D.genFocus.value = '';
      D.genTitle.value = 'Hızlı Karma Sınav';
      toast('info', 'Hızlı sınav hazır', 'Notunu seçip "Testi Hazırla"ya bas.', { timeout: 3600 });
    }
    D.generateForm.scrollIntoView({ behavior: 'smooth', block: 'start' });
    if (!D.sourceText.value.trim()) D.sourceText.focus({ preventScroll: true });
    else D.genSubmitBtn.focus({ preventScroll: true });
  }

  /* ------------------------------------------------------------------ *
   * Event wiring
   * ------------------------------------------------------------------ */
  function bindEvents() {
    // top bar
    D.brandHome.addEventListener('click', goStudio);
    D.navStudioBtn.addEventListener('click', goStudio);
    D.navNotebooksBtn.addEventListener('click', goNotebooks);
    D.navAnalyticsBtn.addEventListener('click', goAnalytics);
    D.providersPill.addEventListener('click', () => openProviders());
    D.cheatsheetBtn.addEventListener('click', () => (drawerOpen() ? closeCheatsheet() : openCheatsheet()));

    // pomodoro
    D.pomodoroPill.addEventListener('click', (e) => {
      e.stopPropagation();
      setPomodoroPopover(!state.pomoOpen);
    });
    D.pomodoroPopover.addEventListener('click', (e) => e.stopPropagation());
    $$('.pomo-preset', D.pomodoroPopover).forEach((btn) => {
      btn.addEventListener('click', () => selectPomodoroPreset(btn.dataset.mins));
    });
    D.pomoToggleBtn.addEventListener('click', togglePomodoro);
    D.pomoResetBtn.addEventListener('click', resetPomodoro);
    document.addEventListener('click', (e) => {
      if (state.pomoOpen && !D.pomodoroPopover.contains(e.target) && !D.pomodoroPill.contains(e.target)) {
        setPomodoroPopover(false);
      }
    });

    // player header + footer
    D.backToStudioBtn.addEventListener('click', goStudio);
    D.flagBtn.addEventListener('click', toggleCurrentFlag);
    D.examToggle.addEventListener('click', toggleExam);
    D.finishTestBtn.addEventListener('click', () => finishTest());
    D.prevQBtn.addEventListener('click', () => gotoRelative(-1));
    D.nextQBtn.addEventListener('click', () => gotoRelative(1));

    // MCQ stage
    D.mcqPrimaryBtn.addEventListener('click', mcqPrimary);
    D.mcqCoachBtn.addEventListener('click', askMcqCoach);
    D.mcqHint.addEventListener('toggle', () => {
      if (examActive() && D.mcqHint.open) D.mcqHint.open = false;
    });

    // code stage · problem pane
    D.copySolutionBtn.addEventListener('click', () => {
      const q = currentQuestion();
      if (q && q.solution_code && !examActive()) copyText(q.solution_code);
    });
    D.solutionAccordion.addEventListener('toggle', () => {
      if (examActive() && D.solutionAccordion.open) D.solutionAccordion.open = false;
    });
    D.hintAccordion.addEventListener('toggle', () => {
      if (examActive() && D.hintAccordion.open) D.hintAccordion.open = false;
    });
    $$('[data-coach-mode]', D.coachBox).forEach((b) => b.addEventListener('click', () => askCoach(b.dataset.coachMode)));
    D.coachClose.addEventListener('click', () => { state.coachToken++; D.coachOutput.hidden = true; });
    D.coachProvider.addEventListener('click', openProviders);

    // editor
    ta.addEventListener('input', onEditorInput);
    ta.addEventListener('keydown', onEditorKeydown);
    ta.addEventListener('blur', () => { state.editorEscArmed = false; });
    ta.addEventListener('scroll', syncScroll, { passive: true });
    document.addEventListener('selectionchange', () => {
      if (document.activeElement === ta) updateActiveLine();
    });
    ta.addEventListener('click', updateActiveLine);
    D.resetCodeBtn.addEventListener('click', resetCode);
    D.runScratchBtn.addEventListener('click', runScratch);
    D.runTestsBtn.addEventListener('click', runTests);

    // console
    D.tabTests.addEventListener('click', () => switchTab('tests'));
    D.tabScratch.addEventListener('click', () => switchTab('scratch'));
    D.scratchRunBtn.addEventListener('click', runScratch);
    D.scratchExtra.addEventListener('keydown', (e) => {
      if (e.isComposing) return;
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || e.shiftKey)) { e.preventDefault(); runScratch(); }
      else if (e.key === 'Tab' && !e.shiftKey && !e.ctrlKey) {
        e.preventDefault();
        const s = D.scratchExtra.selectionStart;
        D.scratchExtra.setRangeText('    ', s, D.scratchExtra.selectionEnd, 'end');
      }
    });

    // splitters
    initSplitter(D.splitX, 'x');
    initSplitter(D.splitY, 'y');

    // modals (generic)
    $$('[data-close]').forEach((b) => b.addEventListener('click', () => closeModal(b.dataset.close)));
    $$('.modal-backdrop').forEach((bd) => {
      let downOnBackdrop = false;
      bd.addEventListener('pointerdown', (e) => { downOnBackdrop = e.target === bd; });
      bd.addEventListener('click', (e) => {
        if (e.target === bd && downOnBackdrop) closeModal(bd.id);
        downOnBackdrop = false;
      });
    });
    D.lanAuthForm.addEventListener('submit', submitLanAuth);
    D.lanAuthForgetBtn.addEventListener('click', () => {
      forgetLanToken();
      D.lanAuthTokenInput.value = '';
      D.lanAuthRemember.checked = false;
      setLanAuthMsg('Kayıtlı erişim kodu bu cihazdan silindi.', 'info');
      D.lanAuthTokenInput.focus();
    });
    D.confirmOk.addEventListener('click', confirmAccept);
    D.confirmCancel.addEventListener('click', () => closeModal('confirmModal'));

    // studio · generate form
    D.generateForm.addEventListener('submit', submitGenerate);
    D.genCancelBtn.addEventListener('click', () => { if (state.genBusy && state.genAbort) state.genAbort.abort(); });
    D.genOpenProviders.addEventListener('click', openProviders);
    $$('.chip[data-subject]', D.subjectChips).forEach((c) => c.addEventListener('click', () => { if (!state.genBusy) setGenSubject(c.dataset.subject); }));
    $$('.mode-card[data-mode]', D.modeCards).forEach((c) => c.addEventListener('click', () => { if (!state.genBusy) setGenMode(c.dataset.mode); }));
    $$('.chip[data-count]', D.countChips).forEach((c) => c.addEventListener('click', () => { if (!state.genBusy) setGenCount(c.dataset.count); }));
    $$('.chip[data-diff]', D.diffChips).forEach((c) => c.addEventListener('click', () => { if (!state.genBusy) setGenDiff(c.dataset.diff); }));
    D.sourceClearBtn.addEventListener('click', clearSource);
    D.sourceText.addEventListener('input', () => { updateSourceMeta(); if (!D.genError.hidden) showGenError(''); });
    D.dropZone.addEventListener('click', (e) => { if (!state.genBusy && e.target !== D.fileInput) D.fileInput.click(); });
    D.dropZone.addEventListener('keydown', (e) => {
      if (state.genBusy) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); D.fileInput.click(); }
    });
    D.fileInput.addEventListener('change', () => { const f = D.fileInput.files && D.fileInput.files[0]; if (f) handleFile(f); });
    ['dragenter', 'dragover'].forEach((ev) => D.dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = state.genBusy ? 'none' : 'copy';
      if (!state.genBusy) D.dropZone.classList.add('drag');
    }));
    ['dragleave', 'dragend'].forEach((ev) => D.dropZone.addEventListener(ev, (e) => {
      if (!D.dropZone.contains(e.relatedTarget)) D.dropZone.classList.remove('drag');
    }));
    D.dropZone.addEventListener('drop', (e) => {
      e.preventDefault();
      e.stopPropagation();
      D.dropZone.classList.remove('drag');
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) handleFile(f);
    });
    // Dropping a file anywhere else must not navigate away; on Studio or Notebooks it loads the file.
    window.addEventListener('dragover', (e) => e.preventDefault());
    window.addEventListener('drop', (e) => {
      e.preventDefault();
      const files = e.dataTransfer && e.dataTransfer.files;
      if (!files || !files.length) return;
      if (D.nlmModal && !D.nlmModal.hidden) return; // NotebookLM modalı açıkken yalnız Takeout alanı dosya alır
      if (state.view === 'studio') handleFile(files[0]);
      else if (state.view === 'notebooks' && state.activeNotebook) addNotebookFiles(files);
    });

    // studio · pack grid + compress & import tools
    $$('.tab[data-filter]', D.packFilters).forEach((t) => t.addEventListener('click', () => setPackFilter(t.dataset.filter)));
    D.compressShareBtn.addEventListener('click', () => { if (!state.compressBusy) D.compressFileInput.click(); });
    D.nbCompressShareBtn.addEventListener('click', () => { if (!state.compressBusy) D.compressFileInput.click(); });
    D.compressFileInput.addEventListener('change', () => {
      const f = D.compressFileInput.files && D.compressFileInput.files[0];
      if (f) compressAndShareFile(f);
    });
    D.importBundleBtn.addEventListener('click', () => { if (!state.importBusy) D.importBundleInput.click(); });
    D.importBundleInput.addEventListener('change', () => {
      const f = D.importBundleInput.files && D.importBundleInput.files[0];
      if (f) importBundleFile(f);
    });

    // notebooks view
    D.nbNewBtn.addEventListener('click', () => showNewNotebookForm(D.nbNewForm.hidden));
    D.nbEmptyNewBtn.addEventListener('click', () => showNewNotebookForm(true));
    D.nbNewCancelBtn.addEventListener('click', () => showNewNotebookForm(false));
    D.nbNewForm.addEventListener('submit', submitNewNotebook);
    D.nbImportNlmBtn.addEventListener('click', openNlmModal);
    D.nbEmptyNlmBtn.addEventListener('click', openNlmModal);
    D.nbExportBtn.addEventListener('click', () => {
      const nb = state.activeNotebook;
      if (nb && nb.id) downloadUrl(`/api/export/notebook/${encodeURIComponent(nb.id)}`, `${nb.id}.lunax.zip`);
    });
    D.nbDeleteBtn.addEventListener('click', deleteActiveNotebook);
    D.nbGeneratePackBtn.addEventListener('click', generateNotebookPack);
    D.nbPackGenBtn.addEventListener('click', generateNotebookPack);
    D.nbPackCancelBtn.addEventListener('click', () => { if (state.nbBusy.pack && state.nbPackAbort) state.nbPackAbort.abort(); });
    D.nbPackSubject.addEventListener('change', () => {
      const s = D.nbPackSubject.value;
      if ((s === 'math' || s === 'science' || s === 'verbal') && D.nbPackMode.value !== 'mcq') {
        D.nbPackMode.value = 'mcq';
      }
    });

    [D.nbTabSources, D.nbTabGuide, D.nbTabFlashcards, D.nbTabChat].forEach((tabBtn) => {
      tabBtn.addEventListener('click', () => switchNbTab(tabBtn.dataset.nbTab));
    });

    // notebooks · sources dropzone, URL, text
    D.nbDropZone.addEventListener('click', (e) => { if (!state.nbBusy.source && e.target !== D.nbFileInput) D.nbFileInput.click(); });
    D.nbDropZone.addEventListener('keydown', (e) => {
      if (state.nbBusy.source) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); D.nbFileInput.click(); }
    });
    D.nbFileInput.addEventListener('change', () => {
      if (D.nbFileInput.files && D.nbFileInput.files.length) addNotebookFiles(D.nbFileInput.files);
    });
    ['dragenter', 'dragover'].forEach((ev) => D.nbDropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = state.nbBusy.source ? 'none' : 'copy';
      if (!state.nbBusy.source) D.nbDropZone.classList.add('drag');
    }));
    ['dragleave', 'dragend'].forEach((ev) => D.nbDropZone.addEventListener(ev, (e) => {
      if (!D.nbDropZone.contains(e.relatedTarget)) D.nbDropZone.classList.remove('drag');
    }));
    D.nbDropZone.addEventListener('drop', (e) => {
      e.preventDefault();
      e.stopPropagation();
      D.nbDropZone.classList.remove('drag');
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) addNotebookFiles(e.dataTransfer.files);
    });
    D.nbUrlForm.addEventListener('submit', addNotebookUrl);
    D.nbTextForm.addEventListener('submit', addNotebookText);

    // notebooks · study guide
    D.nbGuideGenBtn.addEventListener('click', generateStudyGuide);
    D.nbGuideCopyBtn.addEventListener('click', () => {
      const md = studyGuideMarkdown(state.activeNotebook);
      if (md) copyText(md);
    });

    // notebooks · flashcards
    D.nbFcGenBtn.addEventListener('click', generateFlashcards);
    $$('[data-fc-filter]', D.nbFcFilters).forEach((btn) => {
      btn.addEventListener('click', () => setNbFcFilter(btn.dataset.fcFilter));
    });
    D.nbFcCard.addEventListener('click', flipFlashcard);
    D.nbFcCard.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ' || e.code === 'Space') {
        e.preventDefault();
        e.stopPropagation(); // global onNotebooksKeydown ikinci kez çevirmesin
        if (!e.repeat) flipFlashcard();
      }
    });
    D.nbFcRestartBtn.addEventListener('click', restartFlashcardDeck);
    D.nbFcHardOnlyBtn.addEventListener('click', () => {
      setNbFcFilter('hard');
      if (!D.nbFcDeck.hidden) D.nbFcCard.focus({ preventScroll: true });
    });
    D.nbFcDueBtn.addEventListener('click', () => {
      setNbFcFilter('due');
      if (!D.nbFcDeck.hidden) D.nbFcCard.focus({ preventScroll: true });
    });
    D.nbFcResetSrsBtn.addEventListener('click', resetFlashcardSrs);
    D.nbFcPrevBtn.addEventListener('click', () => stepFlashcard(-1));
    D.nbFcNextBtn.addEventListener('click', () => stepFlashcard(1));
    D.fcHardBtn.addEventListener('click', () => setFlashcardConfidence('hard'));
    D.fcMedBtn.addEventListener('click', () => setFlashcardConfidence('medium'));
    D.fcEasyBtn.addEventListener('click', () => setFlashcardConfidence('easy'));

    // analytics view
    D.analyticsRefreshBtn.addEventListener('click', loadAnalytics);
    D.analyticsRemedialBtn.addEventListener('click', startRemedialFromAnalytics);
    D.analyticsPracticeWeakBtn.addEventListener('click', practiceWeakFromAnalytics);
    D.analyticsQuickQuizBtn.addEventListener('click', startQuickQuiz);

    // notebooks · chat
    $$('[data-nb-prompt]', D.nbChatStarters).forEach((b) => {
      b.addEventListener('click', () => sendNotebookChat(b.dataset.nbPrompt));
    });
    D.nbChatForm.addEventListener('submit', (e) => { e.preventDefault(); sendNotebookChat(); });
    D.nbChatInput.addEventListener('keydown', (e) => {
      if (e.isComposing) return;
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendNotebookChat();
      }
    });

    // notebooklm import modal
    D.nlmCloudRefreshBtn.addEventListener('click', loadNlmCloud);
    D.nlmOpenCredsBtn.addEventListener('click', () => {
      closeModal('nlmModal');
      openProviders({ focusCred: 'credGcpProject' });
    });
    D.nlmManualForm.addEventListener('submit', submitNlmManual);
    D.nlmTakeoutBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      if (!nlmTakeoutBusy) D.nlmTakeoutInput.click();
    });
    D.nlmTakeoutInput.addEventListener('click', (e) => e.stopPropagation());
    D.nlmTakeoutInput.addEventListener('change', () => {
      const f = D.nlmTakeoutInput.files && D.nlmTakeoutInput.files[0];
      if (f) importNlmTakeoutFile(f);
    });
    D.nlmTakeoutDrop.addEventListener('click', (e) => {
      if (nlmTakeoutBusy || e.target.closest('button, input')) return;
      D.nlmTakeoutInput.click();
    });
    D.nlmTakeoutDrop.addEventListener('keydown', (e) => {
      if (nlmTakeoutBusy || e.target !== D.nlmTakeoutDrop) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); D.nlmTakeoutInput.click(); }
    });
    ['dragenter', 'dragover'].forEach((ev) => D.nlmTakeoutDrop.addEventListener(ev, (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = nlmTakeoutBusy ? 'none' : 'copy';
      if (!nlmTakeoutBusy) D.nlmTakeoutDrop.classList.add('drag');
    }));
    ['dragleave', 'dragend'].forEach((ev) => D.nlmTakeoutDrop.addEventListener(ev, (e) => {
      if (!D.nlmTakeoutDrop.contains(e.relatedTarget)) D.nlmTakeoutDrop.classList.remove('drag');
    }));
    D.nlmTakeoutDrop.addEventListener('drop', (e) => {
      e.preventDefault();
      e.stopPropagation();
      D.nlmTakeoutDrop.classList.remove('drag');
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) importNlmTakeoutFile(f);
    });

    // results
    D.resRetryWrongBtn.addEventListener('click', retryWrong);
    D.resRetryFlaggedBtn.addEventListener('click', retryFlagged);
    D.playerFullPackBtn.addEventListener('click', () => {
      if (state.packId) openPack(state.packId, { fresh: false });
    });
    D.importConfirmCancel.addEventListener('click', () => closeModal('importConfirmModal'));
    D.importConfirmOk.addEventListener('click', confirmPendingImport);
    D.resAiWeakBtn.addEventListener('click', aiFromWeak);
    D.resRestartBtn.addEventListener('click', restartPack);
    D.resStudioBtn.addEventListener('click', goStudio);

    // providers modal + credentials + LAN
    D.providersRefreshBtn.addEventListener('click', () => { loadProviders(); loadCredentials(); loadNetworkInfo(); });
    D.credentialsForm.addEventListener('submit', saveCredentials);
    D.credGeminiClear.addEventListener('click', () => clearCredentialField('gemini_api_key', 'Gemini API Key'));
    D.credAnthropicClear.addEventListener('click', () => clearCredentialField('anthropic_api_key', 'Claude API Key'));
    D.credOpenaiClear.addEventListener('click', () => clearCredentialField('openai_api_key', 'OpenAI API Key'));
    D.credGcpClear.addEventListener('click', () => clearCredentialField('google_cloud_project', 'Google Cloud Project ID'));
    D.credNlmClear.addEventListener('click', () => clearCredentialField('notebooklm_oauth_token', 'NotebookLM OAuth Token'));
    D.customCommandInput.addEventListener('input', () => {
      state.customCommand = D.customCommandInput.value;
      LS.set(K.customCommand, state.customCommand);
      renderGenProviderPills();
    });
    D.defaultModelInput.addEventListener('input', () => {
      state.model = D.defaultModelInput.value.trim();
      LS.set(K.model, state.model);
      renderGenProviderPills();
    });

    // drawer
    D.cheatsheetClose.addEventListener('click', closeCheatsheet);
    D.drawerBackdrop.addEventListener('click', closeCheatsheet);
    D.cheatsheetRefresh.addEventListener('click', loadCheatsheet);

    // global keys
    document.addEventListener('keydown', (e) => {
      if (e.isComposing) return;
      if (e.key === 'Escape') {
        const top = state.modalStack[state.modalStack.length - 1];
        if (top) { e.preventDefault(); closeModal(top); return; }
        if (state.pomoOpen) { e.preventDefault(); setPomodoroPopover(false); return; }
        if (drawerOpen()) { e.preventDefault(); closeCheatsheet(); }
        return;
      }
      if (state.modalStack.length) return;
      if (state.view === 'notebooks') {
        onNotebooksKeydown(e);
        return;
      }
      if (state.view !== 'player') return;
      if (drawerOpen()) return; // Hızlı Özet açıkken arka planda test/gezinme tetiklenmesin
      const mod = e.ctrlKey || e.metaKey;
      const q = currentQuestion();
      if (e.key === 'Enter' && mod && e.target !== ta && e.target !== D.scratchExtra) {
        if (q && qType(q) === 'code') { e.preventDefault(); runTests(); }
        return;
      }
      if (e.altKey && !mod && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
        e.preventDefault();
        gotoRelative(e.key === 'ArrowUp' ? -1 : 1);
        return;
      }
      onMcqKeydown(e);
    });

    window.addEventListener('hashchange', () => {
      const v = window.location.hash.replace(/^#/, '').split('&')[0].toLowerCase();
      if (v) openDeepLinkView(v);
    });

    window.addEventListener('beforeunload', flushSaveOnUnload);
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'hidden') flushSave();
    });
  }

  /* ------------------------------------------------------------------ *
   * v3.2 · 401 "Erişim Kodu" modalı (LAN istemcileri)
   * ------------------------------------------------------------------ */
  function setLanAuthMsg(text, kind = 'info') {
    D.lanAuthMsg.textContent = text || '';
    D.lanAuthMsg.hidden = !text;
    D.lanAuthMsg.className = `callout ${kind === 'error' ? 'callout-error' : 'callout-info'} lan-auth-msg`;
  }

  function handleLanUnauthorized(code) {
    if (!D.lanAuthModal) return;
    if (!D.lanAuthModal.hidden) return; // aynı anda gelen 401'ler → tek modal
    // Kullanıcı az önce kapattıysa her istekte tekrar açıp rahatsız etme.
    if (state.lanAuthOpenedAt && Date.now() - state.lanAuthOpenedAt < 8000) return;
    state.lanAuthOpenedAt = Date.now();
    const had = !!getLanToken();
    const invalid = code === 'lan_token_invalid' || (had && code !== 'lan_token_required');
    setLanAuthMsg(invalid
      ? 'Kayıtlı erişim kodu geçersiz ya da değişmiş. Yeni kodu gir.'
      : 'Bu cihazdan bağlanmak için erişim kodu gerekiyor.', invalid ? 'error' : 'info');
    D.lanAuthTokenInput.value = '';
    D.lanAuthRemember.checked = hasPersistedLanToken();
    D.lanAuthForgetBtn.hidden = !had;
    openModal('lanAuthModal');
  }

  function submitLanAuth(e) {
    if (e) e.preventDefault();
    const raw = D.lanAuthTokenInput.value.trim();
    // Kullanıcı tüm linki yapıştırdıysa (…#token=XYZ) yalnız kodu al.
    const m = raw.match(/[#&?]token=([^&#\s]+)/i);
    let token = m ? m[1] : raw;
    try { token = decodeURIComponent(token); } catch { /* keep raw */ }
    token = token.trim();
    if (!token) {
      setLanAuthMsg('Erişim kodunu yapıştır.', 'error');
      D.lanAuthTokenInput.focus();
      return;
    }
    setLanToken(token, D.lanAuthRemember.checked);
    D.lanAuthConnectBtn.disabled = true;
    closeModal('lanAuthModal', { force: true });
    toast('success', 'Erişim kodu kaydedildi', 'Sayfa yenileniyor…', { timeout: 1500 });
    setTimeout(() => window.location.reload(), 350);
  }

  function openDeepLinkView(v) {
    if (v === 'notebooks' || v === 'defterler') goNotebooks();
    else if (v === 'analytics' || v === 'analiz') goAnalytics();
    else if (v === 'ide' || v === 'studio' || v === 'studyo') goStudio();
  }

  /* ------------------------------------------------------------------ *
   * Boot
   * ------------------------------------------------------------------ */
  async function checkHealth() {
    const r = await api('/api/health');
    if (r.ok) {
      D.appVersion.textContent = r.version ? `v${r.version}` : '';
    } else {
      toast('error', 'Sunucu yanıt vermiyor', r.error || 'Lunax Note sunucusunu başlatıp sayfayı yenile.', { timeout: 0 });
    }
  }

  async function init() {
    applyLayout();
    bindEvents();
    switchTab('tests');
    resetTestView();
    setSaveStatus('idle');
    updateProvidersPill();
    renderEditor();
    setGenSubject(state.genSubject, { autoSwitchMode: false });
    setGenMode(state.genMode);
    setGenCount(state.genCount);
    setGenDiff(state.genDiff);
    updateSourceMeta();
    initPomodoro();
    showView('studio');

    let savedExam = LS.getJSON(K.exam);
    if (!(savedExam && savedExam.packId && Number(savedExam.startedAt) && Number(savedExam.durationMs))) savedExam = null;

    checkHealth();
    loadProviders();
    loadPresets();
    loadNotebooks();

    const ok = await loadPacks();
    if (!ok) return;
    if (savedExam && packMeta(savedExam.packId)) {
      const opened = await openPack(savedExam.packId);
      if (opened) {
        state.exam = { solved: {}, tried: {}, answers: {}, ...savedExam };
        state.session = { packId: savedExam.packId, ids: null, startedAt: Number(savedExam.startedAt) };
        applyExamUI();
        startExamTimer();
        toast('info', 'Sınav sürüyor', `"${savedExam.packTitle || 'Paket'}" sınavına kaldığın yerden devam ediyorsun.`, { timeout: 4000 });
      }
    } else {
      if (savedExam) LS.del(K.exam);
      if (INITIAL_HASH_VIEW) openDeepLinkView(INITIAL_HASH_VIEW);
    }
    prefetchPackDetails();
  }

  init();
})();
