/* =====================================================================
   KodLab · Red Moon IDE — frontend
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
    sidebarCollapsed: 'kodlab.sidebarCollapsed',
    filter: 'kodlab.filter',
    code: (p, q) => `kodlab.code.${p}.${q}`,
    codePrefix: (p) => `kodlab.code.${p}.`,
  };

  const PROVIDER_IDS = ['auto', 'claude', 'gemini', 'codex', 'agy', 'custom'];
  const CLI_IDS = ['claude', 'gemini', 'codex', 'agy'];
  const PROVIDER_LABELS = {
    auto: 'Otomatik',
    claude: 'Claude CLI',
    gemini: 'Gemini CLI',
    codex: 'Codex CLI',
    agy: 'Antigravity CLI',
    custom: 'Özel CLI',
  };
  const COACH_MODE_LABELS = { hint: 'İpucu', explain_error: 'Hata açıklaması', review: 'Kod yorumu' };
  const DIFF_CLASS = { kolay: 'tag-green', orta: 'tag-amber', zor: 'tag-red' };

  const providerLabel = (id) => PROVIDER_LABELS[id] || (id ? String(id) : 'AI');

  /* ------------------------------------------------------------------ *
   * DOM references (every id here exists in index.html)
   * ------------------------------------------------------------------ */
  const D = {
    app: $('app'),
    mobileMenuBtn: $('mobileMenuBtn'),
    appVersion: $('appVersion'),
    packSelect: $('packSelect'),
    packDeleteBtn: $('packDeleteBtn'),
    globalProgress: $('globalProgress'),
    globalBar: $('globalBar'),
    globalSolved: $('globalSolved'),
    globalPoints: $('globalPoints'),
    examToggle: $('examToggle'),
    examTimer: $('examTimer'),
    examTimerText: $('examTimerText'),
    examFinishBtn: $('examFinishBtn'),
    providersPill: $('providersPill'),
    providersDot: $('providersDot'),
    providersLabel: $('providersLabel'),
    cheatsheetBtn: $('cheatsheetBtn'),
    generateBtn: $('generateBtn'),

    sidebarCount: $('sidebarCount'),
    sidebarToggle: $('sidebarToggle'),
    questionList: $('questionList'),
    prevBtn: $('prevBtn'),
    nextBtn: $('nextBtn'),
    resetPackProgressBtn: $('resetPackProgressBtn'),
    sidebarScrim: $('sidebarScrim'),

    workspace: $('workspace'),
    problemPane: $('problemPane'),
    problemEmpty: $('problemEmpty'),
    problemContent: $('problemContent'),
    problemBadges: $('problemBadges'),
    problemTitle: $('problemTitle'),
    problemPrompt: $('problemPrompt'),
    trapsBox: $('trapsBox'),
    trapsList: $('trapsList'),
    examplesBox: $('examplesBox'),
    examplesCode: $('examplesCode'),
    examLockNotice: $('examLockNotice'),
    studyAids: $('studyAids'),
    hintAccordion: $('hintAccordion'),
    hintBody: $('hintBody'),
    solutionAccordion: $('solutionAccordion'),
    solutionCode: $('solutionCode'),
    copySolutionBtn: $('copySolutionBtn'),
    coachBox: $('coachBox'),
    coachProvider: $('coachProvider'),
    coachOutput: $('coachOutput'),
    coachMeta: $('coachMeta'),
    coachClose: $('coachClose'),
    coachBody: $('coachBody'),

    splitX: $('splitX'),
    ideColumn: $('ideColumn'),
    editorPanel: $('editorPanel'),
    fileBadgeText: $('fileBadgeText'),
    saveStatus: $('saveStatus'),
    saveStatusText: $('saveStatusText'),
    resetCodeBtn: $('resetCodeBtn'),
    runScratchBtn: $('runScratchBtn'),
    runTestsBtn: $('runTestsBtn'),
    gutter: $('gutter'),
    gutterLines: $('gutterLines'),
    highlight: $('highlight'),
    highlightCode: $('highlightCode'),
    codeInput: $('codeInput'),
    splitY: $('splitY'),

    tabTests: $('tabTests'),
    tabScratch: $('tabScratch'),
    testsTabBadge: $('testsTabBadge'),
    consoleStatus: $('consoleStatus'),
    testsView: $('testsView'),
    testSummary: $('testSummary'),
    testOutput: $('testOutput'),
    scratchView: $('scratchView'),
    scratchExtra: $('scratchExtra'),
    scratchRunBtn: $('scratchRunBtn'),
    scratchOutput: $('scratchOutput'),

    generateModal: $('generateModal'),
    generateForm: $('generateForm'),
    dropZone: $('dropZone'),
    fileInput: $('fileInput'),
    presetList: $('presetList'),
    sourceText: $('sourceText'),
    sourceMeta: $('sourceMeta'),
    genProvider: $('genProvider'),
    genModel: $('genModel'),
    genCount: $('genCount'),
    genDifficulty: $('genDifficulty'),
    genTitle: $('genTitle'),
    genFocus: $('genFocus'),
    genCustomHint: $('genCustomHint'),
    genOpenProviders: $('genOpenProviders'),
    genError: $('genError'),
    genLoading: $('genLoading'),
    genElapsed: $('genElapsed'),
    genCancelBtn: $('genCancelBtn'),
    genSubmitBtn: $('genSubmitBtn'),

    providersModal: $('providersModal'),
    providersRefreshBtn: $('providersRefreshBtn'),
    defaultProviderGroup: $('defaultProviderGroup'),
    providersList: $('providersList'),
    customCommandInput: $('customCommandInput'),
    defaultModelInput: $('defaultModelInput'),

    examModal: $('examModal'),
    examPackName: $('examPackName'),
    examGrade: $('examGrade'),
    examScore: $('examScore'),
    examPercent: $('examPercent'),
    examElapsed: $('examElapsed'),
    examScoreBar: $('examScoreBar'),
    examBreakdown: $('examBreakdown'),
    examCloseBtn: $('examCloseBtn'),

    confirmModal: $('confirmModal'),
    confirmTitle: $('confirmTitle'),
    confirmText: $('confirmText'),
    confirmCancel: $('confirmCancel'),
    confirmOk: $('confirmOk'),

    drawerBackdrop: $('drawerBackdrop'),
    cheatsheetDrawer: $('cheatsheetDrawer'),
    cheatsheetTitleText: $('cheatsheetTitleText'),
    cheatsheetRefresh: $('cheatsheetRefresh'),
    cheatsheetClose: $('cheatsheetClose'),
    cheatsheetBody: $('cheatsheetBody'),
    toasts: $('toasts'),
  };

  /* ------------------------------------------------------------------ *
   * State
   * ------------------------------------------------------------------ */
  const storedProvider = LS.get(K.provider, 'auto');
  const state = {
    providers: [],
    packs: [],
    packCache: {},          // packId -> { pack, progress }
    packId: null,
    pack: null,
    progress: {},           // qid -> progress entry (same object as packCache[packId].progress)
    qid: null,
    filter: ['all', 'unsolved', 'solved'].includes(LS.get(K.filter)) ? LS.get(K.filter) : 'all',
    lastResults: {},        // `${packId}/${qid}` -> run-tests response
    provider: PROVIDER_IDS.includes(storedProvider) ? storedProvider : 'auto',
    customCommand: LS.get(K.customCommand, '') || '',
    model: LS.get(K.model, '') || '',
    exam: null,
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
  };

  const resultKey = (p, q) => `${p}/${q}`;
  const isMobile = () => window.matchMedia('(max-width: 860px)').matches;

  /* ------------------------------------------------------------------ *
   * API
   * ------------------------------------------------------------------ */
  async function api(path, { method = 'GET', body, signal, keepalive } = {}) {
    const init = { method, signal, keepalive, headers: { Accept: 'application/json' } };
    if (body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(path, init);
    } catch (err) {
      if (err && err.name === 'AbortError') return { ok: false, aborted: true, error: 'İptal edildi.' };
      return { ok: false, network: true, error: 'Sunucuya ulaşılamadı. KodLab sunucusu çalışıyor mu?' };
    }
    let data = null;
    try {
      const text = await res.text();
      data = text ? JSON.parse(text) : null;
    } catch (err) {
      if (err && err.name === 'AbortError') return { ok: false, aborted: true, error: 'İptal edildi.' };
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

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = h('textarea', { style: 'position:fixed;left:-9999px;top:0', readonly: true });
        ta.value = text;
        document.body.append(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
      }
      toast('success', 'Kopyalandı', '', { timeout: 1600 });
    } catch {
      toast('error', 'Kopyalanamadı', 'Tarayıcı panoya erişime izin vermedi.');
    }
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
    if (id === 'generateModal' && state.genBusy && !force) {
      toast('warn', 'Üretim sürüyor', 'Kapatmak için önce "İptal"e bas.');
      return;
    }
    m.hidden = true;
    state.modalStack = state.modalStack.filter((x) => x !== id);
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
    renderPackSelect();
    updateGlobalProgress();
    return true;
  }

  const refreshPacks = loadPacks;

  function packMeta(id) { return state.packs.find((p) => p.id === id) || null; }

  function renderPackSelect() {
    const sel = D.packSelect;
    sel.replaceChildren();
    const builtin = state.packs.filter((p) => p.builtin);
    const custom = state.packs.filter((p) => !p.builtin);
    const opt = (p) => h('option', { value: p.id }, `${p.title} — ${p.solved_count || 0}/${p.question_count || 0}`);
    if (builtin.length) sel.append(h('optgroup', { label: 'Hazır Paketler' }, builtin.map(opt)));
    if (custom.length) sel.append(h('optgroup', { label: 'Benim Paketlerim' }, custom.map(opt)));
    if (!state.packs.length) sel.append(h('option', { value: '' }, 'Paket yok'));
    if (state.packId && packMeta(state.packId)) sel.value = state.packId;
    updatePackControls();
  }

  function updatePackControls() {
    const meta = packMeta(state.packId);
    D.packDeleteBtn.hidden = !meta || !!meta.builtin;
    const locked = !!state.exam;
    D.packSelect.disabled = locked || !state.packs.length;
    D.packDeleteBtn.disabled = locked;
    D.resetPackProgressBtn.disabled = locked || !state.pack;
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

  async function selectPack(id, { questionId = null, force = false } = {}) {
    if (!id) return;
    if (state.exam && state.exam.packId !== id) {
      toast('warn', 'Sınav sürüyor', 'Sınav bitmeden paket değiştirilemez.');
      D.packSelect.value = state.packId || '';
      return;
    }
    await flushSave();
    const seq = ++state.selectSeq;
    let cached = state.packCache[id];
    if (!cached || force) {
      const r = await api(`/api/packs/${encodeURIComponent(id)}`);
      if (seq !== state.selectSeq) return;
      if (!r.ok || !r.pack) {
        toast('error', 'Paket açılamadı', r.error || 'Bilinmeyen hata.');
        D.packSelect.value = state.packId || '';
        return;
      }
      cached = { pack: r.pack, progress: r.progress || {} };
      state.packCache[id] = cached;
    }
    state.packId = id;
    state.pack = cached.pack;
    state.progress = cached.progress;
    LS.set(K.activePack, id);
    D.packSelect.value = id;
    updatePackControls();
    updateGlobalProgress();

    const qs = questions();
    let qid = questionId || LS.get(K.activeQ(id));
    if (!qs.some((q) => q.id === qid)) {
      const firstOpen = qs.find((q) => !(state.progress[q.id] && state.progress[q.id].passed));
      qid = (firstOpen || qs[0] || {}).id || null;
    }
    state.qid = null;
    renderQuestionList();
    if (qid) selectQuestion(qid, { scroll: true });
    else showEmptyProblem('Bu pakette soru yok.');
  }

  async function deleteCurrentPack() {
    const meta = packMeta(state.packId);
    if (!meta || meta.builtin) return;
    const ok = await confirmDialog({
      title: 'Paket silinsin mi?',
      text: `"${meta.title}" paketi kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
      okText: 'Sil',
      danger: true,
    });
    if (!ok) return;
    const id = meta.id;
    const r = await api(`/api/packs/${encodeURIComponent(id)}`, { method: 'DELETE' });
    if (!r.ok) {
      toast('error', 'Paket silinemedi', r.error);
      return;
    }
    clearLocalCode(id);
    delete state.packCache[id];
    LS.del(K.activeQ(id));
    toast('success', 'Paket silindi', meta.title);
    state.packId = null;
    await loadPacks();
    const next = state.packs[0];
    if (next) await selectPack(next.id);
    else showEmptyProblem('Henüz paket yok. "Notundan Test Üret" ile bir tane oluştur.');
  }

  function clearLocalCode(packId) {
    const prefix = K.codePrefix(packId);
    for (const k of LS.keys()) if (k.startsWith(prefix)) LS.del(k);
    for (const k of Object.keys(state.lastResults)) if (k.startsWith(packId + '/')) delete state.lastResults[k];
  }

  async function resetPackProgress() {
    if (!state.pack || state.exam) return;
    const ok = await confirmDialog({
      title: 'Paket ilerlemesi sıfırlansın mı?',
      text: `"${state.pack.title}" paketindeki tüm kayıtlı kodların, çözüldü işaretlerin ve deneme sayıların silinecek.`,
      okText: 'Sıfırla',
      danger: true,
    });
    if (!ok) return;
    const packId = state.packId;
    cancelPendingSave();
    const r = await api('/api/progress/reset', { method: 'POST', body: { pack_id: packId } });
    if (!r.ok) {
      toast('error', 'Sıfırlanamadı', r.error);
      return;
    }
    clearLocalCode(packId);
    const keepQ = state.qid;
    await selectPack(packId, { questionId: keepQ, force: true });
    await refreshPacks();
    toast('success', 'İlerleme sıfırlandı', state.pack ? state.pack.title : '');
  }

  /* ------------------------------------------------------------------ *
   * Questions / sidebar
   * ------------------------------------------------------------------ */
  function questions() { return (state.pack && Array.isArray(state.pack.questions)) ? state.pack.questions : []; }
  function currentQuestion() { return questions().find((q) => q.id === state.qid) || null; }
  function questionIndex(qid) { return questions().findIndex((q) => q.id === qid); }

  function cleanTitle(t) {
    return String(t || '').replace(/^\s*Soru\s*\d+\s*[:.\-–—)]\s*/i, '').trim() || String(t || '');
  }

  function qStatus(qid) {
    const p = state.progress[qid];
    if (p && p.passed) return 'pass';
    if (p && Number(p.attempts) > 0) return 'fail';
    return 'none';
  }

  function diffTag(d) {
    const v = String(d || '').toLowerCase();
    return h('span', { class: `tag ${DIFF_CLASS[v] || 'tag-muted'}` }, v || '—');
  }

  function renderQuestionList() {
    const list = D.questionList;
    list.replaceChildren();
    const qs = questions();
    const solved = qs.filter((q) => qStatus(q.id) === 'pass').length;
    D.sidebarCount.textContent = `${solved}/${qs.length}`;
    $$('.chip[data-filter]').forEach((c) => {
      const on = c.dataset.filter === state.filter;
      c.classList.toggle('active', on);
      c.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    let shown = 0;
    qs.forEach((q, idx) => {
      const st = qStatus(q.id);
      if (state.filter === 'solved' && st !== 'pass') return;
      if (state.filter === 'unsolved' && st === 'pass') return;
      shown++;
      const examSolved = state.exam && state.exam.packId === state.packId && state.exam.solved[q.id];
      const num = h('span', { class: 'q-num' }, st === 'pass' || examSolved ? icon('check') : String(idx + 1));
      const meta = h('div', { class: 'q-meta' },
        diffTag(q.difficulty),
        h('span', { class: 'tag tag-points' }, `${Number(q.points) || 0}p`),
        q.topic ? h('span', { class: 'q-topic' }, q.topic) : null);
      const li = h('li', {
        class: 'q-item' + (q.id === state.qid ? ' active' : ''),
        dataset: { status: examSolved ? 'pass' : st, qid: q.id },
        tabindex: '0',
        role: 'button',
        title: `${idx + 1}. ${cleanTitle(q.title)}`,
      }, num, h('div', { class: 'q-body' }, h('div', { class: 'q-title' }, cleanTitle(q.title)), meta));
      li.addEventListener('click', () => selectQuestion(q.id));
      li.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectQuestion(q.id); }
      });
      list.append(li);
    });
    if (!shown) {
      list.append(h('li', { class: 'q-empty' },
        qs.length ? (state.filter === 'solved' ? 'Henüz çözülen soru yok.' : 'Bu paketteki her soruyu çözdün.') : 'Soru yok.'));
    }
    updateNavButtons();
  }

  function updateNavButtons() {
    const i = questionIndex(state.qid);
    const n = questions().length;
    D.prevBtn.disabled = i <= 0;
    D.nextBtn.disabled = i < 0 || i >= n - 1;
  }

  function gotoRelative(delta) {
    const qs = questions();
    const i = questionIndex(state.qid);
    const j = i + delta;
    if (i < 0 || j < 0 || j >= qs.length) return;
    selectQuestion(qs[j].id, { scroll: true });
  }

  function showEmptyProblem(msg) {
    D.problemContent.hidden = true;
    D.problemEmpty.hidden = false;
    const p = D.problemEmpty.querySelector('p');
    if (p) p.textContent = msg;
    D.codeInput.disabled = true;
    setEditorValue('');
    D.fileBadgeText.textContent = 'main.py';
    D.questionList.replaceChildren();
    D.sidebarCount.textContent = '0';
  }

  function fileNameFor(q) {
    const m = String(q.starter_code || q.solution_code || '').match(/^\s*def\s+([\p{L}_][\p{L}\p{N}_]*)/mu);
    return m ? `${m[1]}.py` : 'main.py';
  }

  function selectQuestion(qid, { scroll = false } = {}) {
    const q = questions().find((x) => x.id === qid);
    if (!q) return;
    if (state.qid && state.qid !== qid) flushSave();
    state.qid = qid;
    LS.set(K.activeQ(state.packId), qid);
    state.coachToken++;

    renderProblem(q);
    loadCodeFor(q);
    restoreResult(q);

    $$('.q-item', D.questionList).forEach((li) => li.classList.toggle('active', li.dataset.qid === qid));
    if (scroll) {
      const act = D.questionList.querySelector('.q-item.active');
      if (act) act.scrollIntoView({ block: 'nearest' });
    }
    updateNavButtons();
    if (isMobile()) setSidebarOpen(false);
  }

  function renderProblem(q) {
    D.problemEmpty.hidden = true;
    D.problemContent.hidden = false;
    D.problemPane.scrollTop = 0;

    const idx = questionIndex(q.id);
    const badges = [
      h('span', { class: 'tag' }, `Soru ${idx + 1}/${questions().length}`),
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
    const locked = !!state.exam;
    D.examLockNotice.hidden = !locked;
    D.studyAids.hidden = locked;
    D.coachBox.hidden = locked;
    if (locked) {
      D.hintAccordion.open = false;
      D.solutionAccordion.open = false;
    }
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
        headers: { 'Content-Type': 'application/json' },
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

    if (e.key === 'Enter' && mod) { e.preventDefault(); runTests(); return; }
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
      } else if (state.exam) {
        btn = h('button', { class: 'btn btn-primary btn-sm', type: 'button' }, icon('flag'), 'Sınavı Bitir');
        btn.addEventListener('click', () => finishExam());
      } else {
        const unsolved = qs.find((q) => qStatus(q.id) !== 'pass');
        if (unsolved) {
          btn = h('button', { class: 'btn btn-primary btn-sm', type: 'button' }, 'Çözülmemiş Soruya Git', icon('right'));
          btn.addEventListener('click', () => selectQuestion(unsolved.id, { scroll: true }));
        }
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
    if (!q || state.running) return;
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
    renderQuestionList();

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
      renderPackSelect();
      updateGlobalProgress();
      refreshPacks();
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
   * AI providers
   * ------------------------------------------------------------------ */
  function cliProviders() { return state.providers.filter((p) => CLI_IDS.includes(p.id)); }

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
    updateProvidersPill();
    renderProvidersList();
    renderDefaultProviderGroup();
  }

  function providerStatus(p) {
    if (!p) return 'off';
    if (p.installed && p.authenticated) return 'ok';
    if (p.installed) return 'warn';
    return 'off';
  }

  function updateProvidersPill() {
    const clis = cliProviders();
    const ready = clis.filter((p) => p.installed && p.authenticated);
    const installed = clis.filter((p) => p.installed);
    D.providersDot.className = 'status-dot ' + (ready.length ? 'ok' : installed.length ? 'warn' : 'off');
    let label = providerLabel(state.provider);
    if (state.provider === 'auto' && ready.length) label = `Otomatik · ${ready[0].name || providerLabel(ready[0].id)}`;
    D.providersLabel.textContent = label;
    D.providersPill.title = ready.length
      ? `Bağlı: ${ready.map((p) => p.name || p.id).join(', ')}`
      : (state.providers.length ? 'Hazır AI CLI yok. Kurulum ve giriş için tıkla.' : 'AI CLI durumu bilinmiyor.');
    D.coachProvider.textContent = providerLabel(state.provider);
  }

  function setDefaultProvider(id) {
    if (!PROVIDER_IDS.includes(id)) return;
    state.provider = id;
    LS.set(K.provider, id);
    updateProvidersPill();
    renderDefaultProviderGroup();
    renderProvidersList();
    if (D.genProvider && !state.genBusy) { D.genProvider.value = id; updateGenCustomHint(); }
  }

  function renderDefaultProviderGroup() {
    const g = D.defaultProviderGroup;
    g.replaceChildren();
    for (const id of PROVIDER_IDS) {
      const p = state.providers.find((x) => x.id === id);
      const on = id === state.provider;
      const b = h('button', { type: 'button', role: 'radio', 'aria-checked': on ? 'true' : 'false', title: p && p.note ? p.note : '' });
      if (CLI_IDS.includes(id)) b.append(h('span', { class: `status-dot ${providerStatus(p)}` }));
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

  function renderProvidersList() {
    const list = D.providersList;
    const clis = cliProviders();
    if (!clis.length) {
      if (state.providers.length || !list.querySelector('.callout-error')) {
        list.replaceChildren(h('div', { class: 'muted small' }, 'Sağlayıcı bilgisi yok.'));
      }
      return;
    }
    const auto = state.providers.find((p) => p.id === 'auto');
    const nodes = [];
    if (auto && auto.note) nodes.push(h('p', { class: 'muted small' }, h('strong', null, 'Otomatik: '), auto.note));
    for (const p of clis) {
      const st = providerStatus(p);
      const badge = st === 'ok'
        ? h('span', { class: 'tag tag-green' }, icon('check'), 'Bağlı & Hazır')
        : st === 'warn'
          ? h('span', { class: 'tag tag-amber' }, icon('key'), 'Kurulu (Giriş Gerekli)')
          : h('span', { class: 'tag tag-muted' }, icon('x'), 'Kurulu Değil');
      const head = h('div', { class: 'provider-card-head' },
        h('strong', null, h('span', { class: `status-dot ${st}` }), p.name || providerLabel(p.id)),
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
      if (p.installed && p.login_cmd) {
        const b = h('button', { class: `btn btn-sm ${st === 'ok' ? 'btn-ghost' : 'btn-secondary'}`, type: 'button' }, icon('terminal'), 'Terminalde Giriş Aç');
        b.addEventListener('click', () => openLogin(p, b));
        actions.append(b);
      }
      if (p.id !== state.provider) {
        const b = h('button', { class: 'btn btn-sm btn-ghost', type: 'button' }, 'Varsayılan Yap');
        b.addEventListener('click', () => setDefaultProvider(p.id));
        actions.append(b);
      }
      if (actions.childNodes.length) card.append(actions);
      nodes.push(card);
    }
    list.replaceChildren(...nodes);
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

  function openProviders() {
    D.customCommandInput.value = state.customCommand;
    D.defaultModelInput.value = state.model;
    renderDefaultProviderGroup();
    renderProvidersList();
    openModal('providersModal');
    loadProviders();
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
    D.coachMeta.textContent = [providerLabel(r.provider_used), COACH_MODE_LABELS[r.mode] || COACH_MODE_LABELS[mode], fmtMs(r.elapsed_ms)].filter(Boolean).join(' · ');
    renderMarkdown(D.coachBody, r.response || '_Boş yanıt geldi._');
  }

  /* ------------------------------------------------------------------ *
   * Generate pack
   * ------------------------------------------------------------------ */
  function updateSourceMeta() {
    const n = D.sourceText.value.length;
    D.sourceMeta.textContent = `${fmtNum(n)} karakter${state.genSourceFilename ? ` · ${state.genSourceFilename}` : ''}`;
  }

  function updateGenCustomHint() {
    D.genCustomHint.hidden = D.genProvider.value !== 'custom';
  }

  function showGenError(msg) {
    D.genError.hidden = !msg;
    D.genError.textContent = msg || '';
  }

  function openGenerate() {
    if (!state.genBusy) {
      D.genProvider.value = state.provider;
      if (!D.genModel.value) D.genModel.value = state.model;
      updateGenCustomHint();
      showGenError('');
    }
    updateSourceMeta();
    openModal('generateModal');
    if (!state.presetsLoaded) loadPresets();
  }

  async function loadPresets() {
    const r = await api('/api/preset-notes');
    if (!r.ok) {
      D.presetList.replaceChildren(h('span', { class: 'muted small' }, 'Hazır notlar yüklenemedi.'));
      return;
    }
    state.presetsLoaded = true;
    const presets = Array.isArray(r.presets) ? r.presets : [];
    if (!presets.length) {
      D.presetList.replaceChildren(h('span', { class: 'muted small' }, 'Hazır not bulunamadı.'));
      return;
    }
    D.presetList.replaceChildren(...presets.map((p) => {
      const b = h('button', { class: 'preset-btn', type: 'button', title: p.filename || '' },
        icon('file'), h('span', null, p.name || p.filename || p.id),
        p.size ? h('span', { class: 'size' }, fmtBytes(p.size)) : null);
      b.addEventListener('click', () => loadPreset(p, b));
      return b;
    }));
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
    if (!D.genTitle.value.trim() && p.name) D.genTitle.placeholder = `ör. ${p.name} Provası`;
    updateSourceMeta();
    showGenError('');
    toast('success', 'Not yüklendi', `${p.name || r.filename} · ${fmtNum((r.text || '').length)} karakter`, { timeout: 2600 });
  }

  function readAsDataURL(file) {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result || ''));
      fr.onerror = () => reject(fr.error || new Error('Dosya okunamadı.'));
      fr.readAsDataURL(file);
    });
  }

  async function handleFile(file) {
    if (!file || state.genBusy) return;
    if (file.size > 20 * 1024 * 1024) {
      showGenError(`Dosya çok büyük (${fmtBytes(file.size)}). En fazla 20 MB.`);
      return;
    }
    D.dropZone.classList.add('busy');
    showGenError('');
    try {
      const dataUrl = await readAsDataURL(file);
      const comma = dataUrl.indexOf(',');
      const b64 = comma >= 0 ? dataUrl.slice(comma + 1) : dataUrl;
      const r = await api('/api/extract-file', { method: 'POST', body: { filename: file.name, content_base64: b64 } });
      if (!r.ok) {
        showGenError(r.error || 'Dosya okunamadı.');
        return;
      }
      D.sourceText.value = r.text || '';
      state.genSourceFilename = r.filename || file.name;
      updateSourceMeta();
      toast('success', 'Dosya okundu', `${r.filename || file.name} · ${fmtNum(r.chars ?? (r.text || '').length)} karakter`, { timeout: 2600 });
    } catch (err) {
      showGenError((err && err.message) || 'Dosya okunamadı.');
    } finally {
      D.dropZone.classList.remove('busy');
      D.fileInput.value = '';
    }
  }

  function setGenBusy(busy) {
    state.genBusy = busy;
    const modal = D.generateModal.querySelector('.modal');
    modal.classList.toggle('is-busy', busy);
    D.genLoading.hidden = !busy;
    D.genSubmitBtn.disabled = busy;
    D.genCancelBtn.textContent = busy ? 'İptal' : 'Vazgeç';
    D.generateBtn.classList.toggle('is-busy', false);
    $$('input, select, textarea', D.generateForm).forEach((el) => { el.disabled = busy; });
    clearInterval(state.genTimer);
    if (busy) {
      const started = Date.now();
      const tick = () => { D.genElapsed.textContent = fmtClock((Date.now() - started) / 1000).replace(/^0(\d:)/, '$1'); };
      tick();
      state.genTimer = setInterval(tick, 1000);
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
    const providerId = D.genProvider.value;
    const base = aiOptions(providerId, D.genModel.value);
    if (!base) {
      showGenError('Özel CLI seçili ama komut boş. AI Bağlantıları penceresinden komutu gir.');
      return;
    }
    const body = {
      ...base,
      source_text: text,
      num_questions: parseInt(D.genCount.value, 10) || 5,
      difficulty: D.genDifficulty.value || 'karışık',
    };
    if (state.genSourceFilename) body.source_filename = state.genSourceFilename;
    const title = D.genTitle.value.trim();
    if (title) body.title = title;
    const focus = D.genFocus.value.trim();
    if (focus) body.focus_topics = focus;

    showGenError('');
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
    closeModal('generateModal', { force: true });
    const verified = Number(r.verified_count) || 0;
    const generated = Number(r.generated_count) || verified;
    toast('success', `Paket hazır: ${r.pack.title || 'Yeni paket'}`,
      `${verified}/${generated} soru testlerle doğrulandı · ${providerLabel(r.provider_used)}${r.elapsed_ms ? ` · ${fmtMs(r.elapsed_ms)}` : ''}`,
      { timeout: 7000 });
    D.sourceText.value = '';
    D.genTitle.value = '';
    D.genFocus.value = '';
    state.genSourceFilename = '';
    updateSourceMeta();
    state.packCache[r.pack.id] = { pack: r.pack, progress: {} };
    await loadPacks();
    if (state.exam) {
      toast('info', 'Sınav sürüyor', 'Yeni paket, sınav bittikten sonra seçilebilir.');
    } else {
      await selectPack(r.pack.id, { force: true });
    }
  }

  /* ------------------------------------------------------------------ *
   * Exam mode
   * ------------------------------------------------------------------ */
  function examPackQuestions() {
    if (!state.exam) return [];
    const c = state.packCache[state.exam.packId];
    return c && Array.isArray(c.pack.questions) ? c.pack.questions : [];
  }

  async function toggleExam() {
    if (state.exam) { finishExam(); return; }
    if (!state.pack) return;
    const meta = packMeta(state.packId) || {};
    const mins = Number(state.pack.exam_minutes || meta.exam_minutes) || 40;
    const qs = questions();
    const pts = qs.reduce((a, q) => a + (Number(q.points) || 0), 0);
    const ok = await confirmDialog({
      title: 'Sınav Modu başlasın mı?',
      text: `"${state.pack.title}" için ${mins} dakikalık süre başlayacak (${qs.length} soru, ${pts} puan). İpucu, referans çözüm ve AI Koç kapanır. Puanın yalnız sınav süresince tüm testlerini geçtiğin sorulardan hesaplanır.`,
      okText: 'Sınavı Başlat',
    });
    if (!ok) return;
    await flushSave();
    state.exam = {
      packId: state.packId,
      packTitle: state.pack.title || '',
      startedAt: Date.now(),
      durationMs: mins * 60 * 1000,
      solved: {},
    };
    LS.setJSON(K.exam, state.exam);
    applyExamUI();
    startExamTimer();
    const first = qs[0];
    if (first) selectQuestion(first.id, { scroll: true });
    toast('info', 'Sınav başladı', `${mins} dakikan var. Başarılar.`);
  }

  function applyExamUI() {
    const on = !!state.exam;
    D.examToggle.setAttribute('aria-checked', on ? 'true' : 'false');
    D.examTimer.hidden = !on;
    D.examFinishBtn.hidden = !on;
    document.body.classList.toggle('exam-on', on);
    updatePackControls();
    applyExamLock();
    renderQuestionList();
    const q = currentQuestion();
    if (q) {
      // refresh badges without touching the editor
      const scroll = D.problemPane.scrollTop;
      renderProblem(q);
      D.problemPane.scrollTop = scroll;
    }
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
        finishExam({ auto: true });
      }
    };
    tick();
    state.examTimer = setInterval(tick, 1000);
  }

  function gradeFor(pct) {
    if (pct >= 90) return 'AA';
    if (pct >= 80) return 'BA';
    if (pct >= 70) return 'BB';
    if (pct >= 60) return 'CB';
    if (pct >= 50) return 'CC';
    return 'FF';
  }

  async function finishExam({ auto = false } = {}) {
    if (!state.exam) return;
    if (!auto) {
      const solvedN = Object.keys(state.exam.solved).length;
      const ok = await confirmDialog({
        title: 'Sınav bitirilsin mi?',
        text: `Şu ana kadar ${solvedN} soruyu tüm testleriyle geçtin. Bitirince sonuç tablosu açılır ve kilitler kalkar.`,
        okText: 'Sınavı Bitir',
        danger: true,
      });
      if (!ok || !state.exam) return;
    }
    await flushSave();
    const exam = state.exam;
    if (!state.packCache[exam.packId]) {
      const r = await api(`/api/packs/${encodeURIComponent(exam.packId)}`);
      if (r.ok && r.pack) state.packCache[exam.packId] = { pack: r.pack, progress: r.progress || {} };
    }
    const qs = examPackQuestions();
    const elapsed = Math.min(Date.now() - exam.startedAt, exam.durationMs);
    clearInterval(state.examTimer);
    state.exam = null;
    LS.del(K.exam);
    D.examTimer.classList.remove('warn', 'critical');
    applyExamUI();
    renderExamSummary(exam, qs, elapsed, auto);
  }

  function renderExamSummary(exam, qs, elapsedMs, auto) {
    const total = qs.reduce((a, q) => a + (Number(q.points) || 0), 0);
    const earned = qs.reduce((a, q) => a + (exam.solved[q.id] ? (Number(q.points) || 0) : 0), 0);
    const pct = total ? Math.round((earned / total) * 100) : 0;
    const grade = gradeFor(pct);
    D.examPackName.textContent = `${exam.packTitle || 'Paket'}${auto ? ' · süre doldu' : ''}`;
    D.examGrade.textContent = grade;
    D.examGrade.className = 'grade-badge ' + (pct >= 80 ? 'g-top' : pct >= 50 ? 'g-mid' : '');
    D.examScore.textContent = `${earned} / ${total}`;
    D.examPercent.textContent = `%${pct}`;
    D.examElapsed.textContent = fmtClock(elapsedMs / 1000);
    D.examScoreBar.style.width = '0%';
    requestAnimationFrame(() => requestAnimationFrame(() => { D.examScoreBar.style.width = `${pct}%`; }));
    D.examBreakdown.replaceChildren(...qs.map((q, i) => {
      const ok = !!exam.solved[q.id];
      const pts = Number(q.points) || 0;
      const b = h('button', { type: 'button', class: ok ? 'pass' : 'fail', title: 'Bu soruya git' },
        h('span', { class: 'bd-icon' }, icon(ok ? 'check' : 'x')),
        h('span', { class: 'bd-title' }, `${i + 1}. ${cleanTitle(q.title)}`),
        h('span', { class: 'bd-pts' }, `${ok ? pts : 0}/${pts}p`));
      b.addEventListener('click', async () => {
        closeModal('examModal');
        if (state.packId !== exam.packId) await selectPack(exam.packId, { questionId: q.id });
        else selectQuestion(q.id, { scroll: true });
      });
      return h('li', null, b);
    }));
    openModal('examModal');
    if (auto) toast('warn', 'Süre doldu', 'Sınav otomatik olarak bitirildi.');
  }

  /* ------------------------------------------------------------------ *
   * Layout: splitters, sidebar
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

  function setSidebarCollapsed(c) {
    D.app.classList.toggle('sidebar-collapsed', c);
    LS.set(K.sidebarCollapsed, c ? '1' : '0');
    D.sidebarToggle.setAttribute('aria-label', c ? 'Kenar çubuğunu genişlet' : 'Kenar çubuğunu daralt');
  }

  function setSidebarOpen(open) {
    D.app.classList.toggle('sidebar-open', open);
    D.sidebarScrim.hidden = !open;
  }

  /* ------------------------------------------------------------------ *
   * Event wiring
   * ------------------------------------------------------------------ */
  function bindEvents() {
    // top bar
    D.packSelect.addEventListener('change', () => selectPack(D.packSelect.value));
    D.packDeleteBtn.addEventListener('click', deleteCurrentPack);
    D.examToggle.addEventListener('click', toggleExam);
    D.examFinishBtn.addEventListener('click', () => finishExam());
    D.providersPill.addEventListener('click', openProviders);
    D.cheatsheetBtn.addEventListener('click', () => (drawerOpen() ? closeCheatsheet() : openCheatsheet()));
    D.generateBtn.addEventListener('click', openGenerate);
    D.mobileMenuBtn.addEventListener('click', () => setSidebarOpen(!D.app.classList.contains('sidebar-open')));

    // sidebar
    D.sidebarToggle.addEventListener('click', () => setSidebarCollapsed(!D.app.classList.contains('sidebar-collapsed')));
    D.sidebarScrim.addEventListener('click', () => setSidebarOpen(false));
    $$('.chip[data-filter]').forEach((c) => c.addEventListener('click', () => {
      state.filter = c.dataset.filter;
      LS.set(K.filter, state.filter);
      renderQuestionList();
    }));
    D.prevBtn.addEventListener('click', () => gotoRelative(-1));
    D.nextBtn.addEventListener('click', () => gotoRelative(1));
    D.resetPackProgressBtn.addEventListener('click', resetPackProgress);

    // problem pane
    D.copySolutionBtn.addEventListener('click', () => {
      const q = currentQuestion();
      if (q && q.solution_code && !state.exam) copyText(q.solution_code);
    });
    D.solutionAccordion.addEventListener('toggle', () => {
      if (state.exam && D.solutionAccordion.open) D.solutionAccordion.open = false;
    });
    D.hintAccordion.addEventListener('toggle', () => {
      if (state.exam && D.hintAccordion.open) D.hintAccordion.open = false;
    });
    $$('[data-coach-mode]', D.coachBox).forEach((b) => b.addEventListener('click', () => askCoach(b.dataset.coachMode)));
    D.coachClose.addEventListener('click', () => { state.coachToken++; D.coachOutput.hidden = true; });
    D.coachProvider.addEventListener('click', openProviders);

    // editor
    ta.addEventListener('input', onEditorInput);
    ta.addEventListener('keydown', onEditorKeydown);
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
    D.confirmOk.addEventListener('click', confirmAccept);
    D.confirmCancel.addEventListener('click', () => closeModal('confirmModal'));
    D.examCloseBtn.addEventListener('click', () => closeModal('examModal'));

    // generate modal
    D.generateForm.addEventListener('submit', submitGenerate);
    D.genCancelBtn.addEventListener('click', () => {
      if (state.genBusy && state.genAbort) state.genAbort.abort();
      else closeModal('generateModal');
    });
    D.genProvider.addEventListener('change', updateGenCustomHint);
    D.genOpenProviders.addEventListener('click', openProviders);
    D.sourceText.addEventListener('input', () => { updateSourceMeta(); if (!D.genError.hidden) showGenError(''); });
    D.dropZone.addEventListener('click', (e) => { if (e.target !== D.fileInput) D.fileInput.click(); });
    D.dropZone.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); D.fileInput.click(); }
    });
    D.fileInput.addEventListener('change', () => { const f = D.fileInput.files && D.fileInput.files[0]; if (f) handleFile(f); });
    ['dragenter', 'dragover'].forEach((ev) => D.dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
      D.dropZone.classList.add('drag');
    }));
    ['dragleave', 'dragend'].forEach((ev) => D.dropZone.addEventListener(ev, (e) => {
      if (!D.dropZone.contains(e.relatedTarget)) D.dropZone.classList.remove('drag');
    }));
    D.dropZone.addEventListener('drop', (e) => {
      e.preventDefault();
      D.dropZone.classList.remove('drag');
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) handleFile(f);
    });
    // Dropping a file anywhere else must not navigate away from the IDE.
    window.addEventListener('dragover', (e) => e.preventDefault());
    window.addEventListener('drop', (e) => {
      e.preventDefault();
      if (!D.generateModal.hidden && e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
    });

    // providers modal
    D.providersRefreshBtn.addEventListener('click', loadProviders);
    D.customCommandInput.addEventListener('input', () => {
      state.customCommand = D.customCommandInput.value;
      LS.set(K.customCommand, state.customCommand);
    });
    D.defaultModelInput.addEventListener('input', () => {
      state.model = D.defaultModelInput.value.trim();
      LS.set(K.model, state.model);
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
        if (drawerOpen()) { e.preventDefault(); closeCheatsheet(); return; }
        if (D.app.classList.contains('sidebar-open')) { setSidebarOpen(false); return; }
        return;
      }
      if (state.modalStack.length) return;
      const mod = e.ctrlKey || e.metaKey;
      if (e.key === 'Enter' && mod && e.target !== ta && e.target !== D.scratchExtra) {
        e.preventDefault();
        runTests();
        return;
      }
      if (e.altKey && !mod && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
        e.preventDefault();
        gotoRelative(e.key === 'ArrowUp' ? -1 : 1);
      }
    });

    window.addEventListener('beforeunload', flushSaveOnUnload);
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'hidden') flushSave();
    });
    window.addEventListener('resize', () => { if (!isMobile()) setSidebarOpen(false); });
  }

  /* ------------------------------------------------------------------ *
   * Boot
   * ------------------------------------------------------------------ */
  async function checkHealth() {
    const r = await api('/api/health');
    if (r.ok) {
      D.appVersion.textContent = r.version ? `v${r.version}` : '';
    } else {
      toast('error', 'Sunucu yanıt vermiyor', r.error || 'KodLab sunucusunu başlatıp sayfayı yenile.', { timeout: 0 });
    }
  }

  async function init() {
    applyLayout();
    setSidebarCollapsed(LS.get(K.sidebarCollapsed) === '1');
    bindEvents();
    switchTab('tests');
    resetTestView();
    setSaveStatus('idle');
    updateProvidersPill();
    renderEditor();

    const savedExam = LS.getJSON(K.exam);
    if (savedExam && savedExam.packId && Number(savedExam.startedAt) && Number(savedExam.durationMs)) {
      state.exam = { solved: {}, ...savedExam };
    }

    checkHealth();
    loadProviders();

    const ok = await loadPacks();
    if (!ok) {
      showEmptyProblem('Paketler yüklenemedi. Sunucuyu kontrol edip sayfayı yenile.');
      return;
    }
    if (!state.packs.length) {
      if (state.exam) { state.exam = null; LS.del(K.exam); }
      showEmptyProblem('Henüz paket yok. "Notundan Test Üret" ile bir tane oluştur.');
      return;
    }
    if (state.exam && !packMeta(state.exam.packId)) { state.exam = null; LS.del(K.exam); }

    const preferred = (state.exam && state.exam.packId) || LS.get(K.activePack);
    const packId = packMeta(preferred) ? preferred : state.packs[0].id;
    await selectPack(packId);

    if (state.exam) {
      applyExamUI();
      startExamTimer();
    }
    prefetchPackDetails();
  }

  init();
})();
