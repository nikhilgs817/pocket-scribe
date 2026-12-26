'use strict';
// Pocket Scribe's page. No build step: `S` is the state, `part()` redraws only what changed, `A` holds every action.
(() => {
const $ = (q, r = document) => r.querySelector(q), $$ = (q, r = document) => [...r.querySelectorAll(q)], byId = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
const root = $('#app'), live = $('#live'), calm = matchMedia('(prefers-reduced-motion:reduce)'), dark = matchMedia('(prefers-color-scheme:dark)');
const keep = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem('ps-' + k)); localStorage.setItem('ps-' + k, JSON.stringify(v)); } catch { return null; } };
async function api(url, method = 'GET', body) {
  let r; try { r = await fetch(url, { method, ...(body === undefined ? {} : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }) }); } catch { throw new Error('Pocket Scribe isn\'t answering. Is it still running?'); }
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'That didn\'t work (' + r.status + ').'); return j;
}
const S = {
  L: null, D: {}, cur: keep('cur') || '', page: 'rec', tab: 'doc', t: 0, rate: 1, theme: keep('theme') || 'system', thin: !!keep('thin'), list: true, icon: null, beat: null, find: false, q: '', hits: null, menu: null,
  ask: false, asking: null, edit: null, again: false, toast: null, big: null, flip: null, hidden: false, set: 'ai', open: null, bins: false, days: null, run: {}, done: {}, tq: '', rq: '',
  src: 'screen', mic: keep('mic') || '', mics: [], starting: false, up: null, inbox: null, left: [], o: {}, h: null, hub: null, prov: null, keyof: null, opt: {}, tests: {}, gone: '', says: ''
};

// ---------- small pieces
const line = (d, w = 2.2) => `<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const swap = (id, L, on) => `<span class="swap" id="${id}">${L.map(i => `<i class="${i === on ? 'on' : ''}" data-i="${i}">${I[i]}</i>`).join('')}</span>`;
const turn = (id, on) => { const w = byId(id); if (!w) return; w.classList.add('turn'); for (const i of w.children) i.classList.toggle('on', i.dataset.i === on); };
const I = {
  fold: line('<rect x="3" y="4" width="18" height="16" rx="4"/><path d="M9 4v16M16.500 9.500L14 12l2.500 2.500"/>'), x: line('<path d="M6 6l12 12M18 6L6 18"/>', 2.4), plus: line('<path d="M12 5v14M5 12h14"/>', 2.8),
  moon: line('<path d="M20 14.500A8.500 8.500 0 0 1 9.500 4a8.500 8.500 0 1 0 10.500 10.500z"/>'), sun: line('<circle cx="12" cy="12" r="4.200"/><path d="M12 2.500v2M12 19.500v2M2.500 12h2M19.500 12h2M5.300 5.300l1.400 1.400M17.300 17.300l1.400 1.400M5.300 18.700l1.400-1.400M17.300 6.700l1.400-1.400"/>'),
  lens: line('<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21"/>', 2.4), tick: line('<path d="M5 12.500l4.600 4.600L19 7.500"/>', 3.2), down: line('<path d="M6 9.500l6 6 6-6"/>', 3), more: line('<path d="M5 12h.01M12 12h.01M19 12h.01"/>', 4),
  chat: line('<path d="M4 5.500h16v11H11l-4.500 3.500v-3.500H4z"/>'), phone: line('<rect x="6.500" y="2.500" width="11" height="19" rx="3"/><path d="M10.500 18.500h3"/>'), back: line('<path d="M14.500 5l-7 7 7 7"/>', 2.6), up: line('<path d="M12 16V4M7 9l5-5 5 5M4 16v4h16v-4"/>', 2.4),
  clock: line('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.500 2"/>'), box: line('<path d="M4 8h16v12H4zM3 4h18v4H3zM10 12h4"/>'), again: line('<path d="M20 11a8 8 0 1 0-2 6.500M20 5v6h-6"/>'), doc: line('<path d="M6 3h8l4 4v14H6zM9 12h6M9 16h6"/>'), cal: line('<rect x="4" y="5" width="16" height="15" rx="3"/><path d="M4 10h16M8 3v4M16 3v4"/>'),
  bin: line('<path d="M4 7h16M9 7V4.500h6V7M6.500 7l1 13h9l1-13"/>'), spark: line('<path d="M12 3l2 6.500L20.500 12 14 14.500 12 21l-2-6.500L3.500 12 10 9.500z"/>'), mic: line('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.500 11.500a6.500 6.500 0 0 0 13 0M12 18v3"/>'), look: line('<circle cx="12" cy="12" r="9"/><path d="M12 3v18M12 8h8M12 13h8.500M12 18h5"/>'),
  drive: line('<path d="M8.500 4h7L22 15.500 18.500 20h-13L2 15.500z"/><path d="M8.500 4l7 11.500M2 15.500h20"/>', 1.9), eye: line('<path d="M3 12s3.500-6 9-6 9 6 9 6-3.500 6-9 6-9-6-9-6Z"/><circle cx="12" cy="12" r="2.500"/>'), copy: line('<rect x="8" y="8" width="12" height="12" rx="3"/><path d="M16 8V4H4v12h4"/>'),
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.200c0-1 1-1.500 1.800-1l9.700 6.700c.7.500.7 1.600 0 2.100l-9.700 6.700c-.8.600-1.800 0-1.800-.9z"/></svg>', pause: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="4.500" width="4.500" height="15" rx="1.600"/><rect x="13.500" y="4.500" width="4.500" height="15" rx="1.600"/></svg>', cam: line('<rect x="3" y="6" width="12" height="12" rx="3"/><path d="M15 10.500l6-3.500v10l-6-3.500"/>'), pc: line('<rect x="3" y="4" width="18" height="12" rx="2.500"/><path d="M8.500 20h7M12 16v4"/>')
};
const go = (what, ...v) => `data-do="${what}"` + v.map((x, i) => ` data-${'abc'[i]}="${esc(x)}"`).join('');
const btn = (label, what, id, cls = '', icon = '') => `<button class="btn ${cls}" id="${id}" ${what}>${icon}<span>${label}</span></button>`;
const swi = (id, on, label, what) => `<button class="sw ${S.flip === id ? 'flip' : ''}" id="sw-${id}" role="switch" aria-checked="${!!on}" aria-label="${esc(label)}" ${what}></button>`;
const sw = (k, label) => swi(k, S.o[k], label, go('sw', k));
const pills = (k, L, label, now = S.o[k], act = 'pill') => `<div class="pills" role="group" aria-label="${esc(label)}">${L.map(([v, t], i) => `<button id="p-${k}${i}" aria-pressed="${String(now) === String(v)}" ${go(act, k, v)}>${t}</button>`).join('')}</div>`;
const sel = (id, L, v, set) => `<select class="txt" id="${id}" ${set ? `data-set="${set}"` : ''}>${L.map(([k, t]) => `<option value="${esc(k)}" ${k === v ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>`;
const fact = (b, p, ctl = '') => `<li><span><b>${b}</b>${p}</span>${ctl}</li>`;
const mm = s => String(s || 0).split(':').reduce((a, v) => a * 60 + +v, 0);
const clock = t => { t = Math.max(0, Math.floor(t || 0)); const h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60; return (h ? h + ':' : '') + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0'); };
const mins = s => { const m = Math.max(1, Math.round(s / 60)); return m > 59 ? `${Math.floor(m / 60)} h ${m % 60} min` : m + ' min'; };
const many = (n, one, more) => `${n} ${n === 1 ? one : more || one + 's'}`;
const size = n => { for (const u of ['bytes', 'KB', 'MB']) { if (n < 1000) return Math.round(n) + ' ' + u; n /= 1000; } return n.toFixed(1) + ' GB'; };
const hour = d => d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
const day = sec => { const d = new Date(sec * 1000), n = new Date(), k = Math.round((new Date(n.getFullYear(), n.getMonth(), n.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / 864e5); return k === 0 ? 'Today' : k === -1 ? 'Tomorrow' : k === 1 ? 'Yesterday' : k > 1 && k < 7 ? d.toLocaleDateString([], { weekday: 'long' }) : d.toLocaleDateString([], { month: 'short', day: 'numeric', ...(d.getFullYear() === n.getFullYear() ? {} : { year: 'numeric' }) }); };
const when = sec => `${day(sec)}, ${hour(new Date(sec * 1000))}`;
const at = hm => { const [h, m] = hm.split(':'); return hour(new Date(2000, 0, 1, h, m)); };
const seed = id => { let h = 7; for (const c of id) h = (h * 31 + c.charCodeAt()) >>> 0; return () => ((h = (h * 1103515245 + 12345) >>> 0) >>> 8 & 1023) / 1023; };
const deco = (id, n, k = 100) => { const r = seed(id); let e = .5; return barsOf(Array.from({ length: n }, () => { e = Math.min(1, Math.max(.2, e + (r() - .5) * .5)); return (.18 + .82 * e * (.45 + .55 * r())) * k; })); };
const barsOf = L => L.map((h, i) => `<i style="--h:${Math.max(6, Math.round(h))}%;--n:${i}"></i>`).join('');
const tile = s => { const p = s.peaks; return `<span class="wv ${s.st === 'working' ? 'w' : s.st !== 'ready' ? 'n' : ''}" aria-hidden="true">${p ? barsOf([12, 37, 62, 87, 112, 137].map(i => Math.max(...p.slice(i - 6, i + 6)) * .72)) : deco(s.id, 6, 72)}</span>`; };
const aiOn = () => S.o.llm_provider && S.o.llm_provider !== 'none', aiBad = () => aiOn() && S.h && !S.h.ollama;
const AI = { none: 'No AI', ollama: 'Ollama', openai: 'The model server', anthropic: 'Anthropic', chatgpt: 'OpenAI', gemini: 'Gemini', bridge: 'AI Bridge' }, COMPANY = [['anthropic', 'Anthropic'], ['chatgpt', 'OpenAI'], ['gemini', 'Gemini']];

// ---------- the recordings, in the shape the page draws
const heart = s => `<button class="heart ${S.beat === s.id ? 'now' : ''}" id="love" aria-pressed="${!!s.loved}" aria-label="Favourite: stays at the top, and clean-up keeps its video" title="Favourite: stays at the top, and clean-up keeps its video" ${go('love')}><svg viewBox="0 0 24 24" aria-hidden="true"><clipPath id="hc"><path d="M12 20.500S3.500 15.600 3.500 9.400A4.600 4.600 0 0 1 12 7a4.600 4.600 0 0 1 8.500 2.400C20.500 15.600 12 20.500 12 20.500z"/></clipPath><g clip-path="url(#hc)"><path class="l" d="M-4 6q4-3 8 0t8 0 8 0 8 0 8 0 8 0 8 0V40H-4z"/></g><path class="o" d="M12 20.500S3.500 15.600 3.500 9.400A4.600 4.600 0 0 1 12 7a4.600 4.600 0 0 1 8.500 2.400C20.500 15.600 12 20.500 12 20.500z"/>${[[-9, -8], [0, -12], [9, -8], [-11, 2], [11, 2]].map(([x, y]) => `<circle class="d" cx="${12 + x / 2}" cy="${9 + y / 3}" r="1.500" style="--x:${x}px;--y:${y}px"/>`).join('')}</svg></button>`;
const NAMES = ['Audio', 'Transcript', 'Screenshots', 'Summary', 'KT document', 'Invite'];
const DOING = ['Reading the sound', 'Writing down what was said', 'Finding screen changes', 'Writing the summary', 'Writing the KT document', 'Finishing up'];
const total = s => (s.step + s.part) / 6;
function shape(m) {
  const st = ['waiting', 'cancelled'].includes(m.status) ? 'waiting' : m.status === 'error' ? 'stopped' : m.status !== 'ready' || m.outputs === 'queued' || ['queued', 'running'].includes(m.runbook?.state) ? 'working' : 'ready';
  return Object.assign(m, { st, len: m.duration || 0, audio: m.has_video === false || !!(m.webcam_kind === 'audio'), fresh: st === 'ready' && m.seen === false, video: !!m.bytes, stamp: [st, m.stages.frames, m.stages.captions, m.stages.summary, m.runbook?.state, m.runbook?.updated, m.invite?.state, m.invite?.updated].join() });
}
const cur = () => S.L?.find(s => s.id === S.cur), det = s => S.D[s.id] || {};
const url = (s, p = '') => `/api/sessions/${s.id}${p}`;
async function load(s) {
  const d = S.D[s.id] ||= {}, stamp = s.stamp; if (d.stamp === stamp || d.busy) return; d.busy = true;
  try {
    const [tr, fr, su, rb, iv, ch] = await Promise.all(['/transcript', '/frames', '/summary', '/runbook', '/invite', '/chat'].map(p => api(url(s, p))));
    Object.assign(d, { stamp, text: tr.segments || [], frames: fr, sum: su, prev: rb.has_previous, inv: iv.invite, chat: ch, ready: true });
    if (!(S.edit !== null && S.cur === s.id)) setDoc(d, rb.text);
    if (!s.peaks) api(url(s)).then(m => { if (m.peaks) { s.peaks = m.peaks; draw(); } }).catch(() => {});
  } catch (e) { d.err = e.message; } finally { d.busy = false; }
  if (S.cur === s.id) draw();
}
// the document is one text file; the page shows it by its ## headings
function setDoc(d, text) {
  const out = [{ h: '', b: [] }]; let code = false;
  for (const l of (text || '').split('\n')) { if (/^\s*```/.test(l)) code = !code; if (!code && /^## /.test(l)) out.push({ h: l.slice(3).trim(), b: [] }); else out.at(-1).b.push(l); }
  d.head = out.shift().b.join('\n').trim(); d.doc = out.map(x => [x.h, x.b.join('\n').trim()]);
  if (!d.doc.length && d.head) { d.doc = [['', d.head]]; d.head = ''; }
}
const docText = d => (d.head ? d.head + '\n\n' : '') + d.doc.map(([h, b]) => (h ? `## ${h}\n\n` : '') + b).join('\n\n') + '\n';
const shotsOf = d => (d.frames || []).filter(f => !f.hidden && f.kind !== 'webcam'), leftOut = d => (d.frames || []).filter(f => f.hidden || f.kind === 'webcam');
const chaps = d => (d.sum?.chapters || []).map(c => ({ t: mm(c.start), title: c.title, sum: c.summary || '' }));
const img = (s, f, alt = '') => `<img src="${url(s, '/frames/' + f.id + '.jpg')}" alt="${esc(alt || f.caption || 'Screenshot at ' + clock(f.t))}" loading="lazy">`;

// ---------- written text: Markdown from the AI is untrusted, so raw HTML is shown as text and only web links work
const mk = new marked.Marked({ gfm: true, breaks: false, renderer: {
  html: t => esc(t.text), image: t => esc(t.text),
  link(t) { const x = this.parser.parseInline(t.tokens); return /^(https?:|mailto:)/i.test(t.href) ? `<a href="${esc(t.href)}" target="_blank" rel="noopener noreferrer">${x}</a>` : x; }
} });
const TC = /\[((?:\d{1,2}:)?\d{1,3}:\d\d)(?:\s*[-–]\s*(?:\d{1,2}:)?\d{1,3}:\d\d)?\]/g;
const times = html => html.replace(TC, (_, t) => `<button class="tc" ${go('seek', mm(t))} aria-label="Play from ${t}">${t}</button>`);
const inl = t => times(mk.parseInline(String(t)));
function md(text, s) {
  let figs = ''; const F = s ? det(s).frames || [] : [];
  const body = String(text).replace(/^[ \t]*!\[([^\]]*)\]\(frame:(F\d+)\)[ \t]*$/gm, (_, cap, id) => { const f = F.find(x => x.id === id); if (f) figs += `<figure><button ${go('big', id, cap)} aria-label="Enlarge: ${esc(cap)}">${img(s, f, cap)}</button><figcaption>${esc(cap)}</figcaption></figure>`; return ''; });
  return `<div class="md ${figs ? 'f' : ''}"><div>${times(mk.parse(body))}</div>${figs ? `<div>${figs}</div>` : ''}</div>`;
}

// ---------- sidebar
function item(s) {
  const f = S.q.trim() ? S.hits?.[s.id] : {}; if (!f) return '';
  let sub;
  if (f.text) { const q = S.q.trim().toLowerCase().replace(/\s+/g, ' '), i = f.text.toLowerCase().indexOf(q), a = Math.max(0, i - 18); sub = `<small>${clock(f.t)} ${a ? '…' : ''}${esc(f.text.slice(a, i))}<mark>${esc(f.text.slice(i, i + q.length))}</mark>${esc(f.text.slice(i + q.length, i + q.length + 26))}</small>`; }
  else sub = s.st === 'working' ? `<small class="w">${s.status === 'queued' ? 'Waiting its turn' : DOING[s.step]}</small><span class="pb"><i style="transform:scaleX(${total(s).toFixed(3)})"></i></span>` : s.st === 'waiting' ? '<small class="n">Ready to process</small>' : s.st === 'stopped' ? `<small class="n">Stopped: ${esc((s.error || 'something went wrong').slice(0, 60))}</small>` : `<small>${when(s.created)}, ${mins(s.len)}</small>`;
  const on = S.page === 'rec' && S.cur === s.id;
  return `<li><button class="it ${on ? 'sel' : ''}" id="r-${s.id}" ${go('open', s.id, f.text ? f.t : '')} ${on ? 'aria-current="true"' : ''} title="${esc(s.title)}">${tile(s)}<span class="grow"><b>${esc(s.title)}</b>${sub}</span>${s.fresh && !f.text ? '<span class="new">New</span>' : ''}</button></li>`;
}
const usesPhone = () => !!(S.o.phone_recordings_folder || S.L?.some(s => s.origin === 'phone')), driveOff = () => S.h && !S.h.drive_ok;
function rail() {
  if (!S.L) return `<div class="scroll load"><ul>${[1, 2, 3, 4, 5].map(() => `<li class="it"><span class="wv sk"></span><span class="grow"><b class="sk">Loading the title</b><small class="sk">Loading</small></span></li>`).join('')}</ul></div>`;
  const G = [['Needs you', s => s.st === 'waiting' || s.st === 'stopped'], ['Working', s => s.st === 'working'], ['Favourites', s => s.st === 'ready' && s.loved], ['Ready', s => s.st === 'ready' && !s.loved]];
  const body = G.map(([n, f]) => { const h = S.L.filter(f).map(item).join(''); return h && `<h2>${n}</h2><ul>${h}</ul>`; }).join(''), off = driveOff(), lost = off && usesPhone();
  return `${btn('Add a recording', go('page', 'add'), 'addb', S.page === 'add' ? '' : 'go', I.plus)}
  <div class="scroll">${body || (S.q.trim() ? (S.hits ? `<div class="empty"><p>Nothing was said or named “${esc(S.q.trim())}”.</p></div>` : '') : '<div class="empty"><p>Your recordings show up here.</p></div>')}</div>
  <div class="phone">${lost ? '<i class="st warn" style="margin-inline:13px"></i>' : I.phone}<span class="grow"><b>${lost ? 'Drive folder not found' : 'From your phone'}</b><small>${lost ? 'Phone recordings can\'t arrive' : off ? `<button class="lnk" id="phset" ${go('set', 'phone')}>Set it up</button>` : S.o.auto_process_phone ? 'New ones start by themselves' : 'New ones wait for you'}</small></span>${off ? '' : sw('auto_process_phone', 'Start new phone recordings by themselves')}</div>
  <button class="it fold" id="fold" ${go('fold')} aria-label="${S.thin ? 'Unfold the list' : 'Fold the list'}">${I.fold}<span>Fold to waves</span></button>`;
}

// ---------- one recording
const N = 150;
function band(s) {
  const work = s.st === 'working' || s.st === 'stopped', d = det(s), more = `<button class="btn" id="mor" ${go('menu', 'more')} aria-label="More">${I.more}</button>`;
  const acts = s.st === 'ready' ? `${heart(s)}${aiOn() ? btn('Ask', go('ask'), 'askb', '', I.chat) : ''}${btn('Export', go('menu', 'export'), 'exp', '', I.up)}${more}` : s.st === 'working' ? btn('Stop', go('stop'), 'stop') : more;
  const w = `<div class="wave ${work ? 'work' : ''}" id="wave" ${work ? '' : `role="slider" tabindex="0" aria-label="Position in the recording" aria-valuemin="0" aria-valuemax="${Math.round(s.len)}" aria-valuenow="0"`}><div class="bars">${barsOf(s.peaks || Array(N).fill(24))}</div>${work ? '' : chaps(d).slice(1).map(c => `<span class="cm" style="left:${Math.min(100, c.t / (s.len || 1) * 100)}%"></span>`).join('') + '<span class="hd2" id="head2"></span>'}</div>`;
  const meta = [when(s.created), s.len ? mins(s.len) : '', s.origin === 'phone' ? 'From your phone' : s.source === 'webcam' ? 'Recorded on this PC' : 'From this PC', s.bytes ? size(s.bytes) : s.video_gone ? 'Video cleaned up' : ''].filter(Boolean).join(', ');
  return `<div class="hd"><button class="btn back" id="back" ${go('back')} aria-label="Back to the list">${I.back}</button><div class="grow"><h1 id="ttl" contenteditable="plaintext-only" spellcheck="false" role="textbox" aria-label="Title, click to rename">${esc(s.title)}</h1><p>${meta}${s.video_goes ? `. The video goes on ${day(s.video_goes)}. <button class="lnk" id="kv" ${go('keepvideo')}>Keep it</button>` : ''}</p></div><div class="acts">${acts}</div></div>
  <div class="tl">${work ? '<span class="time" id="pct"></span>' : `<button class="play" id="play" ${go('play')} aria-label="Play" ${s.video ? '' : 'disabled'}>${swap('plai', ['play', 'pause'], 'play')}</button>`}${w}<span class="time" id="clk">${work ? '' : `<b>${clock(S.t)}</b> <span>${clock(s.len)}</span>`}</span>
  ${work ? `<ol class="steps">${NAMES.map((n, i) => `<li class="${i < s.step ? 'd' : i === s.step && s.st === 'working' ? 'r' : ''}"><i>${i < s.step ? I.tick : ''}</i><span>${n}</span></li>`).join('')}</ol>` : ''}</div>`;
}
function under(s) {
  if (s.st === 'working') return '<p class="small" style="padding:0 6px">You can close this window. It carries on by itself and shows New when it\'s done.</p>';
  if (s.st === 'stopped') { const L = NAMES.slice(0, s.step); return `<p class="small" style="padding:0 6px">${L.length ? esc(L.join(', ').replace(/, ([^,]*)$/, ' and $1')) + (L.length > 1 ? ' are' : ' is') + ' done.' : ''}</p>`; }
  if (s.st === 'waiting') return `<p class="small" style="padding:0 6px">${esc(s.status === 'cancelled' ? 'You stopped it' : s.why || 'Added just now')}. Play it to check it's the right one.</p>`;
  return `<div class="tools">${s.audio || !s.video ? '' : btn('Keep this picture', go('capture'), 'cap')}${s.video ? `<button class="btn num" id="rate" ${go('rate')} aria-label="Playback speed">${S.rate}x</button>` : ''}</div>
  <div class="chl">${chaps(det(s)).map((c, i) => `<button data-ch="${i}" ${go('seek', c.t)}><time>${clock(c.t)}</time><b>${esc(c.title)}</b><small>${esc(c.sum)}</small></button>`).join('')}</div>`;
}
const TABS = s => [['doc', 'KT document'], ['sum', 'Summary'], ['txt', 'Transcript'], ...(s.audio ? [] : [['shots', 'Screenshots', shotsOf(det(s)).length]]), ['inv', 'Invite'], ['cla', 'For Claude']];
const noAi = what => `<div class="empty"><h2>No ${what} yet</h2><p>${aiOn() ? 'The transcript is ready, so it can be written now.' : 'An AI writes it from the transcript. Choose one in Settings: a model on your PC, your own API key or AI Bridge.'}</p>`;
const V = {
  doc: s => { const d = det(s), bad = s.runbook?.state === 'error' ? `<p class="err">${esc(s.runbook.error)}</p>` : '';
    if (!d.doc.length) return `${noAi('KT document')}${bad}${aiOn() ? btn(bad ? 'Try again' : 'Write the document', go('rewrite'), 'rew', 'go') : btn('Choose an AI', go('set', 'ai'), 'cai', 'go')}</div>`;
    return `${bad}${S.again ? `<div class="edit2 rule" id="againp" data-ask><label class="lab" for="how">What should change?</label><textarea class="txt" id="how" placeholder="For the on-call team. Focus on the renewal steps and the way back."></textarea><div class="acts">${btn('Write it again', go('rewrite'), 'rew', 'go')}${btn('Cancel', go('again'), 'noag')}</div><p class="small">You can go back to this version afterwards.</p></div>` : `<div class="bar2"><p>Click a section to change it. Saved as you type.</p><span class="grow"></span>${d.prev ? btn('Previous version', go('prev'), 'prv') : ''}${btn('Copy', go('copy', 'doc'), 'cpd', '', I.copy)}${aiOn() ? btn('Write again', go('again'), 'ag', '', I.again) : ''}</div>`}
    ${d.doc.map(([h, b], i) => S.edit === i ? `<div class="sec edit2"><label class="lab" for="edt">${esc(h || 'Document')}</label><textarea class="txt" id="edt" rows="${Math.min(22, b.split('\n').length + 3)}">${esc(b)}</textarea><div class="acts">${btn('Done', go('edit', -1), 'edd', 'go')}</div></div>` : `<div class="sec" ${go('edit', i)}><h2>${esc(h)}</h2>${md(b, s)}<button class="btn ed" id="ed${i}" ${go('edit', i)} aria-label="Edit ${esc(h || 'the document')}">Edit</button></div>`).join('')}`; },
  sum: s => { const x = det(s).sum || {}, box = (t, L) => L?.length ? `<section><h2>${t}</h2><ul class="lst">${L.map(p => `<li>${inl(p)}</li>`).join('')}</ul></section>` : ''; if (!x.summary) return `${noAi('summary')}${aiOn() ? btn('Write the summary', go('redo', 'summary'), 'wsum', 'go') : btn('Choose an AI', go('set', 'ai'), 'cai', 'go')}</div>`; return `${String(x.summary).split(/\n\s*\n/).map(p => `<p class="sum">${inl(p)}</p>`).join('<br>')}<div class="g2">${box('Key points', x.key_points)}${box('To do', x.action_items)}${box('Still open', x.open_questions)}${x.systems?.length ? `<section><h2>Systems</h2><p>${x.systems.map(esc).join(', ')}</p></section>` : ''}</div>`; },
  txt: s => { const d = det(s), C = chaps(d), q = S.tq.trim(), re = q && new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'); let c = 0; const n = re ? d.text.reduce((a, l) => a + (l.text.match(re) || []).length, 0) : 0;
    return `<div class="bar2"><input class="txt" id="tq" style="width:min(260px,100%)" placeholder="Find in this recording" aria-label="Find in this recording" value="${esc(S.tq)}">${n ? `<input class="txt" id="rq" style="width:min(200px,100%)" placeholder="Replace with" aria-label="Replace with" value="${esc(S.rq)}">${btn(`Replace ${n}`, go('replace'), 'rpl')}` : `<span class="line">${swi('follow', keep('follow') !== false, 'Follow the playback', go('follow'))} Follow</span>`}<span class="grow"></span><p>Click a line to correct it</p></div><div class="tx" id="tx">${d.text.map((l, i) => { let h = ''; while (c < C.length && C[c].t <= l.start + .5) h = `<h3>${esc(C[c++].title)}</h3>`; return `${h}<p data-l="${i}"><span><button class="tc" ${go('seek', l.start)} aria-label="Play from ${clock(l.start)}">${clock(l.start)}</button></span><span contenteditable="plaintext-only" spellcheck="false" role="textbox" aria-label="Line at ${clock(l.start)}" data-line="${i}">${re ? esc(l.text).replace(new RegExp(esc(q).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), m => `<mark>${m}</mark>`) : esc(l.text)}</span></p>`; }).join('')}</div>`; },
  shots: s => { const d = det(s), H = leftOut(d), L = [...shotsOf(d), ...(S.hidden ? H : [])]; return `<div class="bar2"><p>One picture each time the screen changed</p><span class="grow"></span>${H.length ? `<button class="lnk" id="hid" ${go('hidden')}>${S.hidden ? 'Hide' : 'Show'} ${H.length} left out</button>` : ''}${s.video ? btn('Find more', go('more'), 'fm') : ''}</div>${L.length ? `<div class="shots">${L.map(f => { const h = f.hidden || f.kind === 'webcam'; return `<div class="shot ${h ? 'dim' : ''}"><figure><button ${go('big', f.id, '')} aria-label="Enlarge: ${esc(f.caption)}">${img(s, f)}</button></figure><p contenteditable="plaintext-only" spellcheck="false" role="textbox" aria-label="Description" data-cap="${f.id}">${esc(f.caption)}</p><div class="act"><button class="tc" ${go('seek', f.t)}>${clock(f.t)}</button><button class="lnk" id="lo-${f.id}" ${go('leave', f.id, h ? '' : 1)}>${h ? 'Put back' : 'Leave out'}</button></div></div>`; }).join('')}</div>` : '<div class="empty"><h2>No screenshots</h2><p>The screen didn\'t change enough to keep one. Play the recording and press Keep this picture.</p></div>'}`; },
  inv: s => { const v = det(s).inv, st = s.invite || {}; if (['queued', 'running'].includes(st.state)) return '<div class="wait"><span>Drafting the invite</span></div>'; if (!v) return `<div class="empty"><h2>No follow-up meeting yet</h2><p>${aiOn() ? 'Pocket Scribe can write an invite from the open questions and the to-do list.' : 'An AI writes it from the open questions and the to-do list.'}</p>${st.state === 'error' ? `<p class="err">${esc(st.error)}</p>` : ''}${aiOn() ? btn('Write an invite', go('invite'), 'inw', 'go') : btn('Choose an AI', go('set', 'ai'), 'cai', 'go')}</div>`;
    const side = (t, L) => L?.length ? `<section class="rule"><h2>${t}</h2><ul class="lst">${L.map(x => `<li>${esc(x)}</li>`).join('')}</ul></section>` : '';
    return `<div class="split"><div class="stack"><label class="fld"><span>Subject</span><input class="txt" id="i-subject" value="${esc(v.subject)}"></label><div class="f3"><label class="fld"><span>Day</span><input class="txt" type="date" id="i-day" value="${esc(v.day || '')}"></label><label class="fld"><span>Start</span><input class="txt" type="time" id="i-time" value="${esc(v.time || '10:00')}"></label><label class="fld"><span>Minutes</span><input class="txt" type="number" min="5" step="5" id="i-duration_minutes" value="${esc(v.duration_minutes || 30)}"></label></div><label class="fld"><span>Message</span><textarea class="txt" id="i-body" rows="12">${esc(v.body)}</textarea></label><div class="acts">${btn('Add to calendar', go('get', 'invite.ics'), 'ics', 'go', I.cal)}${btn('Copy invite', go('copy', 'inv'), 'cpi', '', I.copy)}${aiOn() ? btn('Write again', go('invite'), 'inw', '', I.again) : ''}</div></div><div class="stack">${side('Who to invite', v.attendees)}${side('Ask them to bring', v.prepare)}</div></div>`; },
  cla: s => { const d = det(s); return `<div class="split"><div class="stack"><label class="fld"><span>What should Claude build from this?</span><textarea class="txt" id="goal" rows="5" placeholder="A script that does these steps, with a dry run.">${esc(s.bundle_goal)}</textarea><small>It goes at the top of the brief. Leave it empty and Claude asks you.</small></label><div class="acts">${btn('Copy the brief', go('copy', 'brief'), 'cpb', 'go', I.copy)}${btn('Save everything as a zip', go('get', 'bundle.zip'), 'zip')}</div></div><section class="rule" style="align-self:start"><h2>What Claude gets</h2><ul class="facts">${fact('Brief', 'Your goal and how to work')}${d.doc.length ? fact('KT document', many(d.doc.length, 'section')) : ''}${fact('Transcript', 'With times')}${s.audio ? '' : fact('Screenshots', many(S.o.bundle_skip_webcam ? shotsOf(d).length : d.frames.filter(f => !f.hidden).length, 'picture') + (S.o.bundle_skip_webcam ? ', no webcam shots' : ''))}</ul></section></div>`; }
};
const SUGGEST = ['Walk me through the steps', 'What could go wrong?', 'What was left unclear?'];
function askPanel(s, over) {
  const c = det(s).chat || [], p = S.asking?.id === s.id ? S.asking : null, sug = (S.h?.demo && DEMOQ[s.demo] || SUGGEST).filter(q => !c.some(m => m.content === q) && p?.q !== q);
  const row = (q, a) => `<div class="me">${esc(q)}</div><div class="bot">${a}</div>`; let h = '';
  for (const m of c) h += m.role === 'user' ? `<div class="me">${esc(m.content)}</div>` : `<div class="bot">${md(m.content, s)}</div>`;
  if (p) h += row(p.q, p.err ? `<p class="err">${esc(p.err)}</p>` : p.a ? md(p.a, s) : '<span class="dots" aria-label="Reading"><i></i><i></i><i></i></span>');
  return `<div class="hd" style="flex-wrap:nowrap"><h2 class="grow">Ask this recording</h2>${c.length && !p ? `<button class="lnk" id="askc" ${go('clear')}>Clear</button>` : ''}${over ? `<button class="ico" id="askx" ${go('ask')} aria-label="Close">${I.x}</button>` : ''}</div><div class="chat" id="chat">${h || '<p class="small">Answers come only from what was said and shown. Each one links to the moment.</p>'}${p && !p.err ? '' : sug.map((q, i) => `<button class="sug1" id="q${i}" ${go('q', q)}>${esc(q)}</button>`).join('')}</div><form class="askf" id="askf"><input class="txt" id="askq" placeholder="Your question" aria-label="Your question" autocomplete="off">${btn('Ask', 'type="submit"', 'asks', 'go')}</form>`;
}
const DEMOQ = { tls: ['Walk me through the nginx steps', 'What could go wrong?', 'What was left unclear?'], jen: ['Why did uploads fail?'], ven: ['When would it arrive?'], pat: ['Which server needs a reboot?'], fw: ['What changes?'], bak: ['How long did it take?'] };
const LANGS = [['auto', 'Detect by itself'], ['en', 'English'], ['hi', 'Hindi'], ['te', 'Telugu'], ['ta', 'Tamil'], ['es', 'Spanish'], ['fr', 'French'], ['de', 'German'], ['pt', 'Portuguese'], ['zh', 'Chinese'], ['ja', 'Japanese'], ['ar', 'Arabic']], AMOUNT = [['low', 'Fewer'], ['medium', 'Normal'], ['high', 'More']];
function options(s) {
  const o = S.opt[s.id] ||= { language: s.options?.language || S.o.language, frame_sensitivity: s.options?.frame_sensitivity || S.o.frame_sensitivity, vocabulary: s.options?.vocabulary ?? S.o.vocabulary };
  return `<div class="stack"><div class="f3"><label class="fld"><span>Language</span>${sel('o-language', LANGS, o.language)}</label></div>${s.audio ? '' : `<div class="fld"><span>Screenshots</span>${pills('frame_sensitivity', AMOUNT, 'Screenshots', o.frame_sensitivity, 'opt')}</div>`}<label class="fld"><span>Names and terms to listen for</span><input class="txt" id="o-vocabulary" value="${esc(o.vocabulary)}" placeholder="nginx, F5, Arjun"><small>Helps with spelling. Leave it empty if unsure.</small></label></div>`;
}
const said = s => (det(s).text || []).map(l => `<p><span><span class="tc">${clock(l.start)}</span></span><span>${esc(l.text)}</span></p>`).join('');
function guess(s) { const k = S.L.filter(x => x.took && x.len).slice(0, 5); if (!k.length || !s.len) return 'You can close the window while it works.'; return `About ${many(Math.max(1, Math.round(k.reduce((a, x) => a + x.took / x.len, 0) / k.length * s.len / 60)), 'minute')}, going by your last recordings.`; }
function out(s) {
  const d = det(s);
  if (s.st === 'working') return `<div class="view" id="view"><div class="wait"><span id="doing">${s.status === 'queued' ? 'Waiting for the recording before it' : DOING[s.step]}</span></div><div class="tx" id="tx"></div></div>`;
  if (s.st === 'stopped') return `<div class="view" id="view"><h2>It stopped at ${['the sound', 'the transcript', 'the screenshots', 'the summary', 'the document', 'the invite'][s.step]}</h2><p class="err" style="margin:6px 0">${esc(s.error)}</p><p style="margin:6px 0 16px;max-width:64ch">${s.step ? 'What is done is safe, so nothing is done twice when you carry on.' : 'You can try again, or start over with another file.'}</p><div class="acts">${btn('Carry on', go('start'), 'res', 'go')}${s.step > 2 ? btn('Choose another AI', go('set', 'ai'), 'oth') : ''}</div><div class="tx" style="margin-top:20px">${said(s)}</div></div>`;
  if (s.st === 'waiting') return `<div class="view" id="view"><div class="hd" style="margin-bottom:18px"><div class="grow"><h2>Ready when you are</h2><p>${guess(s)}</p></div>${btn('Process it', go('start'), 'pro', 'go')}</div>${options(s)}</div>`;
  if (!TABS(s).some(t => t[0] === S.tab)) S.tab = 'doc';
  return `<nav class="tabs" aria-label="What came out"><i class="lens"></i>${TABS(s).map(([k, t, n]) => `<button id="t-${k}" ${go('tab', k)} ${S.tab === k ? 'aria-current="page"' : ''}>${t}${n ? `<span>${n}</span>` : ''}</button>`).join('')}</nav><div class="view" id="view">${!d.ready ? (d.err ? `<p class="err">${esc(d.err)}</p>` : [70, 92, 84, 60].map(w => `<p class="sk" style="width:${w}%;margin-bottom:12px">Loading</p>`).join('')) : V[S.tab](s)}</div>`;
}
const V0 = {
  empty: () => `<div class="addg"><section class="drop" id="drop"><div class="bg" aria-hidden="true">${deco('drop', 46)}</div><i class="logo loop" style="width:88px;height:88px;border-radius:24px"></i><h1>Drop your first recording here</h1><p>A video or sound file of a call. You get the transcript${aiOn() ? ', screenshots, a KT document and a follow-up invite' : ' and screenshots, and with an AI also a KT document and a follow-up invite'}.</p><div class="acts">${btn('Choose a file', go('file'), 'file', 'go')}${aiOn() ? '' : btn('Choose an AI', go('set', 'ai'), 'cai')}</div></section><section class="pane box"><h2>Or record it on your phone</h2><ul class="facts">${fact('1. Record', 'Open Pocket Scribe on the phone and press the red button')}${fact('2. Name it', 'The phone sends it through your Google Drive')}${fact('3. Read it', 'It shows up here and starts by itself')}</ul>${btn('Record on this PC', go('page', 'add'), 'rpc')}</section></div>`,
  load: () => `<div class="grid sess load"><section class="band"><div class="hd"><div class="grow"><h1 class="fix">Opening your recordings</h1><p>One moment</p></div></div><div class="tl"><span></span><div class="wave"><div class="bars">${deco('load', N)}</div></div></div></section><section class="pane box">${[70, 92, 84, 60].map(w => `<p class="sk" style="width:${w}%">Loading</p>`).join('')}</section></div>`
};

// ---------- add a recording
const REC = window.Recorder.state;
function add() {
  const SRC = { screen: 'This screen', cam: 'Webcam', mic: 'Sound only' }, off = driveOff(), checked = S.hub?.phone?.checked, wait = (S.inbox?.recordings || []).filter(r => !r.sessionId);
  return `<div class="addg"><section class="drop" id="drop"><div class="bg" aria-hidden="true">${deco('drop', 46)}</div>${S.up ? `<h1>Copying it in</h1><p>${esc(S.up.name)}</p><div class="upb"><i id="upi"></i></div>` : `<h1>Drop a recording here</h1><p>Video or sound: MP4, MKV, MOV, WEBM, MP3, M4A or WAV. You can drop it anywhere in the window.</p>${btn('Choose a file', go('file'), 'file', 'go')}<form class="path" id="pathf"><input class="txt" id="path" placeholder="Or paste a file's path" aria-label="Path of a file" autocomplete="off">${btn('Add', 'type="submit"', 'pathb')}</form>`}</section>
  <section class="pane box"><div class="hd"><h2>Record on this PC</h2></div>${REC.on || REC.saving ? `<div class="pic" id="recpic"></div><div class="rec"><i class="dot"></i><span id="recclk">00:00</span></div><div class="lvl real" id="lvl" aria-hidden="true">${barsOf(Array(40).fill(6))}</div><p class="small" id="recsay">Saved every two seconds, so closing the window loses nothing.</p>${REC.saving ? '<div class="wait"><span>Saving</span></div>' : `<div class="acts">${btn('Stop and use it', go('recstop'), 'recs', 'go')}<button class="btn hold" id="recx" data-hold="recdrop"><span>Hold to discard</span><i>${I.tick}Discarded</i></button></div>`}`
    : `<div class="pills" role="group" aria-label="What to record">${Object.entries(SRC).map(([k, t]) => `<button id="s-${k}" aria-pressed="${S.src === k}" ${go('src', k)}>${t}</button>`).join('')}</div><p>${{ screen: 'Records the call on this screen with its sound and your microphone. Sharpest screenshots.', cam: 'Records the webcam and microphone, for a talk in the room.', mic: 'Records the microphone only. The smallest file.' }[S.src]}</p>${S.mics.length > 1 ? `<label class="fld"><span>Microphone</span>${sel('mic', S.mics, S.mic)}</label>` : ''}${S.src === 'screen' ? '<p class="small">The browser asks which screen. Turn on "Also share system audio" there to hear the others.</p>' : ''}<p class="small">Tell the others that you're recording.</p>${S.starting ? `<button class="btn go prog" disabled aria-label="Starting"><span>Start recording</span></button>` : btn('Start recording', go('recgo'), 'recgo', 'go')}`}
  ${S.left.length && !REC.on ? `<ul class="rows">${S.left.map(r => `<li><span><b>Unfinished recording</b>${when(r.started)}, ${size(r.bytes)}</span>${btn('Use it', go('leftgo', r.id), 'lg-' + r.id)}<button class="btn hold" id="lx-${r.id}" data-hold="leftdrop" data-a="${r.id}"><span>Hold to delete</span><i>${I.tick}Deleted</i></button></li>`).join('')}</ul>` : ''}</section>
  <section class="pane box wide"><div class="hd"><span class="wv" aria-hidden="true">${I.phone}</span><div class="grow"><h2>From your phone</h2><p>${off ? 'Record there, and it arrives through your Google Drive. The folder isn\'t set up on this PC yet.' : `Record there, and it arrives through your Google Drive.${checked ? ` Last checked ${Math.max(0, Math.round(Date.now() / 60000 - checked / 60)) || 'less than 1'} min ago.` : ''}`}</p></div>${off ? btn('Set it up', go('set', 'phone'), 'chk') : runBtn('pick', 'Check now')}</div>
  ${wait.length ? `<ul class="rows">${wait.slice(0, 6).map(r => `<li><span><b>${esc(r.title)}</b>${when(Date.parse(r.startedAt) / 1000)}, ${mins(r.durationMs / 1000)}</span>${r.state === 'syncing' ? '<small>Still syncing</small>' : btn('Get it', go('phoneget', r.id), 'pg-' + r.id)}</li>`).join('')}</ul>` : ''}</section></div>`;
}

// ---------- Automation Hub
const runBtn = (k, label = 'Run now') => S.run[k] || S.hub?.jobs[k]?.running ? `<button class="btn prog run2" disabled aria-label="Working"><span>${label}</span></button>` : S.done[k] ? `<button class="btn tickb run2" disabled aria-label="Done">${I.tick}</button>` : btn(label, go('run', k), 'run-' + k, 'run2');
const JI = { pick: 'phone', retry: 'spark', backup: 'box', test: 'eye', update: 'again', trash: 'bin', videos: 'cam', leftovers: 'copy', log: 'look', doc: 'doc', invite: 'cal', drive: 'drive', carry: 'play', start: 'play' };
const JOBS = [['On a schedule', ['pick', 'retry', 'backup', 'test', 'update', 'trash', 'videos', 'leftovers', 'log']], ['When a recording needs it', ['doc', 'invite', 'drive', 'carry']], ['When Windows starts', ['start']]];
const SHORT = { backup: 'Backup', test: 'Backup test', trash: 'Trash', videos: 'Old videos', leftovers: 'Leftovers', update: 'Update' };
function dayLine(h) {
  const now = new Date(), mid = new Date(now.getFullYear(), now.getMonth(), now.getDate()) / 1000, x = t => (t - mid) / 86400 * 100, M = [], phone = [];
  for (const [k, j] of Object.entries(h.jobs)) for (const r of j.history) if (r.at >= mid) { if (k === 'pick') phone.push(r); else if (SHORT[k]) M.push({ p: x(r.at), t: SHORT[k] + (r.ok ? ', ' : ' failed, ') + hour(new Date(r.at * 1000)), c: '' }); }
  if (phone.length) M.push({ p: x(phone[0].at), t: phone.length + ' from the phone', c: '' });
  for (const k in SHORT) { const n = h.jobs[k].next; if (n && x(n) < 100) M.push({ p: x(n), t: SHORT[k] + ', ' + hour(new Date(n * 1000)), c: 'o' }); }
  M.push({ p: x(now / 1000), t: 'Now', c: 'now' }); M.sort((a, b) => a.p - b.p);
  let low = -99, high = -99; const gap = 14000 / Math.max(300, byId('main').clientWidth - 60);
  return `<div class="hubday" role="img" aria-label="Today's jobs on a line from midnight to midnight"><div class="ax"><i style="width:${x(now / 1000).toFixed(1)}%"></i></div>${M.map(m => { const p = Math.min(100 - gap / 2, Math.max(gap / 2, m.p)), row = p - low > gap ? 'low' : p - high > gap ? 'high' : ''; if (row === 'low') low = p; if (row === 'high') high = p; return `<b class="${m.c}" style="left:${m.p}%"></b>${row ? `<span class="${row === 'high' ? 'u' : ''}" style="left:${p}%">${esc(m.t)}</span>` : ''}`; }).join('')}</div>`;
}
function hub() {
  const h = S.hub; if (!h) return V0.load().replace('Opening your recordings', 'Opening the Automation Hub');
  const J = h.jobs, mid = new Date().setHours(0, 0, 0, 0) / 1000, failed = j => j.history[0]?.ok === false, wrong = j => j.missed || failed(j), bad = Object.values(J).filter(wrong), any = Object.values(J).some(j => j.history[0]?.at >= mid);
  const small = v => v.replace(/^(Today|Yesterday)/, x => x.toLowerCase()), every = s => s < 60 ? `Every ${s} s` : `Every ${s / 60} min`, time = k => ({ pick: () => every(h.phone.every), retry: () => 'Every 2 min', update: () => 'Every Sunday, ' + at(J.update.time), test: () => 'First night of the month, ' + at(J.test.time), carry: () => 'When Pocket Scribe starts', start: () => 'When you sign in' })[k]?.() || (J[k].time ? 'Every day, ' + at(J[k].time) : 'After each recording');
  const ago = t => { const m = Math.round(Date.now() / 60000 - t / 60); return m < 1 ? 'less than a minute ago' : m < 60 ? `${m} min ago` : small(when(t)); };
  const last = j => { const r = j.history[0], ok = j.ok ? small(when(j.ok)) : ''; return j.missed ? `Didn't run${j.due ? `. It was due ${small(when(j.due))}` : ''}. ${ok ? `Last worked ${ok}` : 'It never worked yet'}` : !r ? j.ok ? `Last looked ${ago(j.ok)}, nothing to do` : j.time ? 'Hasn\'t run yet' : 'Not needed yet' : !r.ok ? `Failed ${small(when(r.at))}: ${esc(r.text.replace(/\.$/, ''))}. ${ok ? `Last worked ${ok}` : 'It never worked yet'}` : `Worked ${small(when(r.at))}: ${esc(r.text)}${j.ok - r.at > 5 ? `. Last looked ${ago(j.ok)}` : ''}`; };
  const days = S.days ?? h.videos.days, step = `<div class="step"><button class="ico" id="dm" ${go('days', -30)} aria-label="Fewer days">−</button><output class="num">after ${days} days</output><button class="ico" id="dp" ${go('days', 30)} aria-label="More days">+</button></div>`;
  const look = k => { const R = S.look?.job === k && S.look; if (!R) return '<div class="hist"><div class="wait at"><span>Looking, nothing is deleted</span></div></div>'; const n = R.groups.reduce((a, g) => a + g.count, 0);
    return `<div class="hist look" id="asked"><p class="at"><b>${n ? `It would delete ${many(n, 'file')} now, ${size(R.groups.reduce((a, g) => a + g.bytes, 0))}` : 'It would delete nothing now'}</b></p>${k === 'videos' ? `<div class="at">${step}<span>Each one is marked a week before it goes.</span></div>` : ''}<ul class="rows at">${R.groups.map(g => `<li><span><b>${esc(g.name)}</b>${esc(g.about)}${g.examples.length ? `<small>${g.examples.map(esc).join(', ')}${g.count > g.examples.length ? ` and ${g.count - g.examples.length} more` : ''}</small>` : ''}</span><span class="num">${g.count ? `${g.count}, ${size(g.bytes)}` : 'None'}</span></li>`).join('')}</ul><div class="at acts">${btn('Turn it on', go('rule', k, 1), 'rul', 'go')}${btn('Leave it off', go('hist', k), 'rux')}</div></div>`; };
  const row = k => { const j = J[k], open = S.open === k, ask = j.reviewed === false; return `<div class="job ${j.on ? '' : 'off'}"><div class="jr">${swi('j-' + k, j.on, j.name, go('jobsw', k))}<span class="ji">${I[JI[k]]}</span><div><b>${esc(j.name)}</b><p>${esc(j.about)}</p></div><div class="last ${wrong(j) ? 'bad' : ''}"><span class="tm">${I.clock}${j.on ? time(k) : ask ? 'Off until you have seen what it deletes' : 'Off'}</span>${ask ? '' : `<span>${last(j)}</span>`}</div>${ask ? btn('Review', go('look', k), 'look-' + k, 'run2') : runBtn(k)}${ask ? '<span class="more"></span>' : `<button class="lnk dt more" id="h-${k}" ${go('hist', k)} aria-expanded="${open}">History ${I.down}</button>`}</div>${!open ? '' : ask ? look(k) : `<div class="hist">${j.time ? `<label class="at">Time <input class="txt hm" type="time" id="jt-${k}" data-job="${k}" value="${j.time}"></label>` : ''}${k === 'videos' ? `<div class="at">${step}${days !== h.videos.days ? btn('Save', go('rule', k, 1), 'ruls', 'go') : ''}</div>` : ''}${j.history.slice(0, 12).map(r => `<time>${when(r.at)}</time><span class="${r.ok ? '' : 'err'}">${esc(r.text)}</span>`).join('') || '<span class="at">Nothing yet</span>'}</div>`}</div>`; };
  const sp = h.space, all = sp.media + sp.pictures + sp.text, share = n => Math.max(2, Math.round(n / (all || 1) * 100)), T = h.trash, W = h.to_send, mine = (k, name, text, ctl) => fact(name, `${text}<small>${J[k].ok ? `Last done ${small(when(J[k].ok))}` : 'Not done yet'}</small>`, ctl), going = label => `<button class="btn prog" disabled aria-label="Working"><span>${label}</span></button>`;
  return `<div class="grid plain"><section class="band"><div class="hd"><div class="grow"><h1 class="fix">${bad.length ? `${many(bad.length, 'job')} ${bad.length === 1 ? 'needs' : 'need'} a look` : any ? 'Everything worked today' : 'Nothing has run yet today'}</h1><p>${bad.length ? bad.map(j => esc(j.name)).join(', ') : h.next ? `Next: ${esc(h.next.name.toLowerCase())}, ${when(h.next.at).replace(/^Today, /, 'at ')}` : 'Nothing is planned'}</p></div></div>${dayLine(h)}</section>
  <div class="body side hubg"><section class="pane box"><div class="hd"><h2>What it does by itself</h2><p>Command Center shows the same jobs</p></div>${JOBS.filter(([, L]) => L.some(k => J[k])).map(([name, L]) => `<h3 class="jh">${name}</h3><div class="jobs">${L.filter(k => J[k]).map(row).join('')}</div>`).join('')}</section>
  <div class="stack"><section class="pane box"><h2>Started by you</h2><ul class="facts">${mine('send', 'Follow-up invite', W.length ? `${many(W.length, 'invite')} ${W.length === 1 ? 'is' : 'are'} waiting for you to send. Next: ${esc(W[0].title)}` : 'No invite is waiting', W.length ? btn('Open', go('sendit', W[0].id), 'snd', 'go') : '')}${mine('restore', 'Restore a backup', h.backups.length ? 'Pick a night to go back to' : 'There is no backup yet', !h.backups.length ? '' : S.run.restore ? going('Choose') : btn('Choose', go('menu', 'restore'), 'rsb'))}${mine('restart', 'Restart', 'Recordings carry on after it', S.run.restart ? going('Restart') : btn('Restart', go('restart'), 'rst'))}${mine('reset', 'Reset settings', 'Backs up first. Recordings, keys and the AI stay', S.run.reset ? going('Reset') : btn('Reset', go('run', 'reset'), 'rse'))}</ul></section>
  <section class="pane box"><div><h2>Space</h2><p class="big" style="margin-top:6px">${size(all)}</p></div><div class="disk" role="img" aria-label="Videos ${size(sp.media)}, screenshots ${size(sp.pictures)}, text and backups ${size(sp.text)}"><i style="--c:var(--c1);flex:${share(sp.media)}"></i><i style="--c:var(--c2);flex:${share(sp.pictures)}"></i><i style="--c:var(--c3);flex:${share(sp.text)}"></i></div><ul class="parts" style="flex:none"><li style="--c:var(--c1)"><i></i>Videos and sound<b>${size(sp.media)}</b></li><li style="--c:var(--c2)"><i></i>Screenshots<b>${size(sp.pictures)}</b></li><li style="--c:var(--c3)"><i></i>Text, settings and backups<b>${size(sp.text)}</b></li></ul>
  <ul class="facts">${fact('Trash', T.length ? `${many(T.length, 'recording')}, deleted after 30 days` : 'Empty', T.length ? `<button class="lnk" id="trs" ${go('bins')} aria-expanded="${S.bins}">${S.bins ? 'Hide' : 'Show'}</button><button class="btn hold" id="trh" data-hold="trash"><span>Hold to empty</span><i>${I.tick}Emptied</i></button>` : '')}${S.bins && T.length ? `<li class="wrap"><ul class="rows">${T.map(m => `<li><span><b>${esc(m.title)}</b>Deleted ${when(m.trashed).toLowerCase()}</span>${btn('Put back', go('untrash', m.id), 'ut-' + m.id)}</li>`).join('')}</ul></li>` : ''}</ul></section></div></div></div>`;
}

// ---------- settings
const SETS = [['ai', 'AI', I.spark], ['made', 'What it makes', I.doc], ['speech', 'Speech', I.mic], ['phone', 'Phone and Drive', I.phone], ['look', 'Look', I.look]];
const fld = (label, k, help = '', more = '') => `<label class="fld"><span>${label}</span><input class="txt" id="f-${k}" data-set="${k}" value="${esc(S.o[k])}" ${more}>${help ? `<small>${help}</small>` : ''}</label>`;
const area = (label, k, rows, help = '', reset = '') => `<div class="fld"><label class="lab" for="f-${k}">${label}</label><textarea class="txt" id="f-${k}" data-set="${k}" rows="${rows}">${esc(S.o[k])}</textarea>${help || reset ? `<small>${help} ${reset ? `<button class="lnk" id="d-${k}" ${go('default', k)}>Back to the original</button>` : ''}</small>` : ''}</div>`;
const adv = html => `<details class="adv" id="adv-${S.set}"><summary>Advanced ${I.down}</summary><div>${html}</div></details>`;
const T = {
  ai: () => {
    const now = S.o.llm_provider, kind = { ollama: 'local', openai: 'local', anthropic: 'key', chatgpt: 'key', gemini: 'key' }[now] || now, p = S.prov || kind, who = S.keyof || (kind === 'key' ? now : 'anthropic'), name = AI[who], has = S.o[who + '_key_set'], saved = p === kind && (p !== 'key' || who === now), models = saved && S.h?.models || [];
    const O = [['none', 'No AI', 'Transcript and screenshots only'], ['local', 'A model on my PC', 'Ollama, LM Studio or vLLM'], ['key', 'My own API key', 'Anthropic, OpenAI or Gemini'], ['bridge', 'AI Bridge', 'If you run it already']];
    const state = !saved || p === 'none' ? '' : !S.h ? '<p class="note">Looking for it</p>' : S.h.ollama ? `<p class="line"><i class="st good"></i>${p === 'bridge' ? 'AI Bridge is running. It chooses the model.' : `${name && p === 'key' ? name : AI[now]} answers.`}</p>` : `<p class="note warn"><b>It doesn't answer.</b> ${esc(S.h.ollama_error)}</p>`;
    return `<h2>Who writes the documents?</h2><div class="pick">${O.map(([k, t, d]) => `<button id="ai-${k}" aria-pressed="${p === k}" ${go('prov', k)}><b>${t}</b>${d}</button>`).join('')}</div>
    ${p === 'none' ? '<p class="note">You still get the transcript, screenshots and search. The summary, KT document, invite and Ask are off until you choose an AI.</p>' : ''}
    ${p === 'local' ? `<div class="fld"><span>Program</span>${pills('llm_provider', [['ollama', 'Ollama'], ['openai', 'LM Studio or vLLM']], 'Program')}</div>${now === 'openai' ? fld('Address', 'openai_url', 'Nothing leaves your own computers.') : fld('Address', 'ollama_url', 'Nothing leaves your own computers.')}` : ''}
    ${p === 'key' ? `<div class="fld"><span>Company</span>${pills('keyof', COMPANY, 'Company', who, 'keyof')}</div><form class="fld" id="keyf"><label class="lab" for="ak">${name} API key</label><div class="line"><input class="txt grow" type="password" id="ak" placeholder="${has ? 'A key is saved. Paste a new one to replace it' : 'Paste the key'}" autocomplete="off">${btn(has && who !== now ? 'Use it' : 'Save', 'type="submit"', 'aks', 'go')}</div><small>Kept in this computer's credential store. Never shown again.${has ? ` <button type="button" class="lnk" id="akx" ${go('nokey', who)}>Remove the key</button>` : ''}</small></form><p class="note warn">Transcripts and screenshots are sent to ${name} to write the documents, and it bills your account.</p>` : ''}
    ${state}${p === 'bridge' && !models.length && saved ? fld('Address', 'bridge_url') : ''}
    ${models.length ? `<div>${[['Documents', 'The KT document', 'writer_model'], ['Quick answers', 'Summary, invite and Ask', 'assistant_model'], ['Pictures', p === 'bridge' ? 'AI Bridge takes text only' : 'Describes the screenshots', 'vision_model']].map(([a, b, k]) => `<div class="mrow"><div><b>${a}</b>${b}</div>${sel('f-' + k, [...models.map(m => [m.name, m.name]), ...(S.o[k] && !models.some(m => m.name === S.o[k]) ? [[S.o[k], S.o[k] + ' (not found)']] : []), ['', 'None']], S.o[k], k)}${S.run[k] ? '<button class="btn prog" disabled aria-label="Testing"><span>Test</span></button>' : S.done[k] ? `<button class="btn tickb" disabled aria-label="It answered">${I.tick}</button>` : btn('Test', go('test', k), 'te-' + k)}</div>`).join('')}</div>` : ''}
    ${p === 'none' ? '' : adv(`<div class="fld"><span>Thinking before the KT document</span>${pills('writer_reasoning', [['low', 'Quick'], ['medium', 'Balanced'], ['high', 'Thorough']], 'Thinking')}</div>${fld('Most text at once, in tokens', 'max_context', 'Longer recordings are read in parts.', 'type="number" min="4096" step="1024"')}${now === 'openai' ? `<form class="fld" id="lkey"><label class="lab" for="lk">Key of the model server, if it needs one</label><div class="line"><input class="txt grow" type="password" id="lk" autocomplete="off" placeholder="${S.o.openai_key_set ? 'A key is saved' : ''}">${btn('Save', 'type="submit"', 'lks')}</div></form>` : ''}`)}`;
  },
  made: () => `<h2>After every recording</h2><ul class="facts" style="flex:none">${fact('KT document', 'Written from the transcript and screenshots', sw('auto_kt_doc', 'KT document'))}${fact('Follow-up invite', 'From the to-do list and open questions', sw('auto_invite', 'Follow-up invite'))}${fact('Describe screenshots', 'So you can search for what was on screen', sw('describe_frames', 'Describe screenshots'))}${fact('No webcam shots for Claude', 'Leaves faces out of the zip', sw('bundle_skip_webcam', 'No webcam shots for Claude'))}</ul><div class="fld"><span>Screenshots to keep</span>${pills('frame_sensitivity', AMOUNT, 'Screenshots to keep')}</div><div class="fld"><span>Invite length</span>${pills('invite_duration', [15, 30, 45, 60].map(n => [n, n + ' min']), 'Invite length')}</div>${area('Sections of the KT document', 'runbook_template', 12, 'Each ## line is a section. The text under it says what belongs there.', 1)}${adv(`${fld('Most screenshots for one recording', 'max_frames', '', 'type="number" min="10" max="500"')}${area('How to write the invite', 'invite_instructions', 4, '', 1)}${area('The brief for Claude', 'claude_brief', 10, '{goal} is replaced with what you want built.', 1)}`)}`,
  speech: () => `<h2>Turning speech into text</h2><p>This always happens on this PC, whichever AI you choose.</p><div class="fld"><span>Runs on</span>${pills('asr_engine', [['faster-whisper', 'This PC (CPU)'], ['whisper.cpp', 'Graphics card']], 'Runs on')}</div>${S.o.asr_engine === 'whisper.cpp' ? `<p class="note">The graphics card needs whisper.cpp. Give the path of the program and of its model file.</p>${fld('Program', 'whispercpp_exe', '', 'placeholder="C:\\tools\\whisper.cpp\\whisper-cli.exe"')}${fld('Model file', 'whispercpp_model', '', 'placeholder="C:\\tools\\whisper.cpp\\ggml-large-v3-turbo.bin"')}` : `<div class="fld"><span>Prefer</span>${pills('whisper_model', [['large-v3-turbo', 'Faster'], ['large-v3', 'More accurate'], ['distil-large-v3.5', 'English only']], 'Prefer')}</div>`}<label class="fld"><span>Language</span>${sel('f-language', LANGS, S.o.language, 'language')}</label>${area('Names and terms to listen for', 'vocabulary', 3)}${adv(fld('Processor threads', 'whisper_threads', '0 chooses by itself.', 'type="number" min="0" max="64"') + fld('Search width', 'whisper_beam', 'Higher is slower and a little more accurate.', 'type="number" min="1" max="10"'))}`,
  phone: () => `<h2>From phone to PC</h2><form class="fld" id="folf"><label class="lab" for="fol">Pocket Scribe folder in Google Drive</label><div class="line"><input class="txt grow" id="fol" value="${esc(S.o.phone_recordings_folder || S.h?.drive_folder || '')}" placeholder="G:\\My Drive\\Pocket Scribe">${btn('Save', 'type="submit"', 'fols')}</div><small>${driveOff() ? 'Not found. Open Google Drive for desktop and sign in, or paste the folder here.' : S.o.phone_recordings_folder ? 'This folder is used. Empty it to look by itself.' : 'Found by itself.'}</small></form><ul class="facts" style="flex:none">${fact('Start new recordings by themselves', 'As soon as Drive has them', sw('auto_process_phone', 'Start new recordings by themselves'))}${fact('Copy results back to Drive', 'So you can open them on the phone', sw('drive_outputs', 'Copy results back to Drive'))}</ul><div class="fld"><span>Look for new ones every</span>${pills('phone_poll_seconds', [[30, '30 s'], [60, '1 min'], [300, '5 min']], 'Look for new ones every')}</div>`,
  look: () => `<h2>Look</h2><div class="fld"><span>Theme</span>${pills('theme', [['light', 'Light'], ['dark', 'Dark'], ['system', 'Same as this PC']], 'Theme', S.theme, 'themep')}</div><ul class="facts" style="flex:none">${fact('Animations', 'Also off when this PC asks for less motion', sw('animations', 'Animations'))}${fact('Pocket Scribe ' + esc(S.h?.version || ''), 'Stop it until you open it again', btn('Stop', go('quit'), 'quit'))}</ul>`
};
const settings = () => `<div class="setg"><nav class="pane setn" aria-label="Settings">${SETS.map(([k, t, i]) => `<button id="se-${k}" ${go('set', k)} ${S.set === k ? 'aria-current="page"' : ''}>${i}${t}</button>`).join('')}</nav><section class="pane box" style="gap:20px;padding:24px">${T[S.set]()}</section></div>`;

// ---------- drawing: a part is only replaced when it changed
const drawn = {};
// `flip` and `now` start an animation once, so they don't count as a change: the next draw must not cut it short
const once = h => h.replace(/(class="(?:sw|heart) )(?:flip|now)"/g, '$1"');
function part(id, html, keepTop) { const b = byId(id); if (!b || (drawn[id] === once(html) && b.childNodes.length)) return false; const v = keepTop && b.querySelector('#view'), a = b.scrollTop, c = v ? v.scrollTop : 0, open = $$('details[open]', b).map(d => d.id); drawn[id] = once(html); b.innerHTML = html; for (const d of open) { const e = byId(d); if (e) e.open = true; } if (keepTop) { b.scrollTop = a; const w = b.querySelector('#view'); if (w) w.scrollTop = c; } return true; }
const glide = (box, was) => { const c = box && $('[aria-current]', box), l = box && $('.lens', box); if (!l) return; if (was) { l.style.transform = was[0]; l.style.width = was[1]; l.offsetWidth; } if (c) { l.style.transform = `translateX(${c.offsetLeft}px)`; l.style.width = c.offsetWidth + 'px'; if (box.scrollWidth > box.clientWidth) box.scrollLeft = c.offsetLeft - 40; } };
const lensOf = q => { const l = $(q + ' .lens'); return l && l.style.width ? [l.style.transform, l.style.width] : null; };
// while something on the page needs a yes, a light stays on it and everything else steps back
const light = document.createElement('div'); light.className = 'spot'; root.append(light);
function spot() {
  const e = byId('asked')?.closest('.job') || $('[data-ask]'), m = byId('main'); light.classList.toggle('on', !!e); if (!e) return;
  const q = e.getBoundingClientRect(), o = root.getBoundingClientRect(), r = m.getBoundingClientRect(), y = Math.max(q.top, r.top), h = Math.min(q.bottom, r.bottom) - y;
  Object.assign(light.style, { left: q.left - o.left - 4 + 'px', top: y - o.top - 4 + 'px', width: q.width + 8 + 'px', height: Math.max(0, h) + 8 + 'px' });
}
let place = '', viewKey = '';
// a page is revealed the first time it is seen, and is simply there every time after
const seen = new Set(), first = k => !seen.has(k) && !!seen.add(k);
const theme = () => S.theme === 'system' ? (dark.matches ? 'dark' : 'light') : S.theme;
// someone is typing in this part: a refresh from the server waits until they are done
const typing = box => { const f = document.activeElement; return f && box?.contains(f) && (f.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(f.tagName)); };
function alertBar(s) {
  if (S.gone) return `<div class="pane alert" role="alert"><i class="st bad"></i><p><b>Pocket Scribe stopped answering.</b> ${esc(S.gone)}</p></div>`;
  if (S.page !== 'rec') return '';
  if (aiBad()) return `<div class="pane alert" role="alert"><i class="st bad"></i><p><b>${esc(AI[S.o.llm_provider])} isn't answering.</b> Transcripts and screenshots still work. Summaries, documents and Ask wait for it.</p>${btn('Try again', go('retry'), 'tra')}${btn('Choose another AI', go('set', 'ai'), 'cha')}</div>`;
  if (driveOff() && usesPhone()) return `<div class="pane alert" role="alert"><i class="st warn"></i><p><b>Pocket Scribe can't find its Google Drive folder.</b> Open Google Drive for desktop, or choose the folder.</p>${btn('Choose the folder', go('set', 'phone'), 'chf')}</div>`;
  return '';
}
function draw(auto) {
  root.dataset.t = theme(); root.classList.toggle('calm', S.o.animations === false);
  byId('shell').className = 'shell' + (S.thin ? ' thin' : '') + (S.list ? ' list' : '');
  const a = document.activeElement, focus = a?.id, s = S.page === 'rec' ? cur() : null, typed = a && /^(INPUT|TEXTAREA)$/.test(a.tagName) && a.type !== 'time' && a.type !== 'date' && a.type !== 'number' && [a.selectionStart, a.selectionEnd, a.value];
  const navs = [['rec', 'Recordings'], ['hub', 'Automation Hub'], ['set', 'Settings']], nl = lensOf('.nav'), on = S.page === 'add' ? 'rec' : S.page, ai = !S.h ? ['off', 'Looking for the AI'] : aiBad() ? ['bad', 'AI not answering'] : aiOn() ? ['good', 'AI ready'] : ['off', 'No AI'];
  if (part('hdr', `<div class="brand"><i class="logo once" id="lg"></i><em>Pocket Scribe</em></div><nav class="nav" aria-label="Main"><i class="lens"></i>${navs.map(([k, t]) => `<button id="n-${k}" ${go('page', k)} ${on === k ? 'aria-current="page"' : ''}>${t}</button>`).join('')}</nav><span class="grow"></span>${REC.on && S.page !== 'add' ? `<button class="ai" id="recgoing" ${go('page', 'add')}><i class="dot"></i><span>Recording</span></button>` : ''}<button class="ai" id="aib" ${go('set', 'ai')} aria-label="${ai[1]}"><i class="st ${ai[0]}"></i><span>${ai[1]}</span></button><div class="find ${S.find ? 'open' : ''}" role="search"><button id="fnd" ${go('find')} aria-label="Search everything that was said" aria-expanded="${S.find}">${I.lens}</button><input id="q" placeholder="Search what was said" aria-label="Search what was said" autocomplete="off"></div><button class="ico" id="thm" ${go('theme', theme() === 'dark' ? 'light' : 'dark')} aria-label="${theme() === 'dark' ? 'Light' : 'Dark'} theme">${swap('thmi', ['sun', 'moon'], S.icon || (theme() === 'dark' ? 'sun' : 'moon'))}</button>`)) { byId('q').value = S.q; glide($('.nav'), nl); }
  if (S.icon) { S.icon = null; byId('thmi').offsetWidth; turn('thmi', theme() === 'dark' ? 'sun' : 'moon'); }
  const top = $('.rail .scroll')?.scrollTop || 0; if (part('rail', rail()) && $('.rail .scroll')) $('.rail .scroll').scrollTop = top;

  const main = byId('main'), here = S.page + (S.page === 'rec' ? (s?.id || 'none') + (s?.st || '') + !S.L : S.page === 'set' ? S.set : ''), moved = here !== place, bar = alertBar(s), tl = lensOf('.tabs');
  if (s) {
    const wide = s.st === 'ready' && aiOn() && main.clientWidth >= 1508, frame = here + wide;
    if (main.dataset.f !== frame) {
      main.dataset.f = frame; for (const k of ['main', 'alerts', 'band', 'under', 'out', 'askp']) delete drawn[k];
      main.innerHTML = `<div id="alerts"></div><div class="grid sess"><section class="band" id="band"></section><div class="cols m ${s.st === 'ready' ? 'a' : ''}"><section class="pane media" id="media"><div class="pic" id="pic"></div><div id="under" style="display:contents"></div></section><section class="pane out" id="out"></section>${wide ? '<section class="pane askp" id="askp" aria-label="Ask this recording"></section>' : ''}</div></div>`;
      if (player.id !== s.id) player.open(s); player.show(s);
    }
    if (part('alerts', bar)) $('.sess').style.height = bar ? `calc(100% - ${byId('alerts').offsetHeight}px)` : '';
    if (!typing(byId('band'))) part('band', band(s));
    part('under', under(s));
    const vk = here + S.tab, o = byId('out');
    if (!(auto && typing(o))) { if (part('out', out(s), vk === viewKey)) { glide($('.tabs'), moved ? null : tl); fed = 0; if (vk !== viewKey && first('tab' + S.tab)) byId('view')?.classList.add('in'); } viewKey = vk; }
    if (moved) { if (first('wave')) $('.wave')?.classList.add('enter'); main.scrollTop = 0; }
    if (wide) chatPart('askp', askPanel(s));
    if (!player.el.poster && det(s).frames?.[0] && player.id === s.id) player.el.poster = url(s, '/frames/' + det(s).frames[0].id + '.jpg');
    paint(true);
  } else {
    delete main.dataset.f;
    const page = S.page === 'rec' ? (S.L ? V0.empty() : V0.load()) : S.page === 'add' ? add() : S.page === 'hub' ? hub() : settings();
    if (!(auto && typing(main)) && part('main', bar + page, !moved) && moved) main.scrollTop = 0;
    if (S.page === 'add' && REC.on) recView();
    if (moved && (S.page !== 'hub' || S.hub) && first(S.page)) { main.classList.add('enter'); setTimeout(() => main.classList.remove('enter'), 900); }
  }
  place = here;
  const pop = S.ask && s?.st === 'ready' && aiOn() && !$('.cols .askp');
  if (pop !== !!byId('askover')) { byId('over').innerHTML = pop ? '<div class="veil" data-do="ask"></div><section class="pane askp over" id="askover" role="dialog" aria-label="Ask this recording"></section>' : ''; delete drawn.askover; }
  if (pop) chatPart('askover', askPanel(s, 1));
  part('pop', (S.big && s ? picture(s) : '') + (S.menu ? menu(s) : '') + (S.toast ? `<div class="toast ${S.toast.bad ? 'bad' : ''}">${S.toast.ok ? `<i class="tk">${I.tick}</i>` : ''}<span>${esc(S.toast.text)}</span>${S.toast.undo ? `<button id="undo" ${go('undo')}>Undo</button>` : ''}</div>` : ''));
  if (S.menu) { const m = $('.menu'), b = byId(S.menu.at); if (!b) { S.menu = null; return draw(); } const r = b.getBoundingClientRect(), R = root.getBoundingClientRect(), x = Math.min(Math.max(10, r.right - R.left - 268), R.width - 278), y = r.bottom - R.top + 8, up = y + m.offsetHeight > R.height; m.style.left = x + 'px'; m.style.top = (up ? Math.max(10, r.top - R.top - m.offsetHeight - 8) : y) + 'px'; m.style.transformOrigin = `${r.left - R.left + r.width / 2 - x}px ${up ? '100%' : '0'}`; if (!m.contains(document.activeElement)) $('button', m).focus({ preventScroll: true }); }
  else if (focus && document.activeElement?.id !== focus) { const f = byId(focus); if (f) { if (typed && f.value !== undefined) f.value = typed[2]; f.focus({ preventScroll: true }); if (typed && typed[0] != null) f.setSelectionRange(typed[0], typed[1]); } }
  S.flip = S.beat = null; spot();
}
function chatPart(id, html) { const c = byId('chat'), low = !c || c.scrollHeight - c.scrollTop - c.clientHeight < 60, v = byId('askq')?.value; if (part(id, html)) { if (v) byId('askq').value = v; if (low) byId('chat').scrollTop = 1e6; } }
function picture(s) {
  const f = det(s).frames?.find(x => x.id === S.big[0]); if (!f) return ''; const h = f.hidden || f.kind === 'webcam';
  return `<div class="box3" role="dialog" aria-label="Picture"><figure><img src="${url(s, '/frames/' + f.id + '.jpg')}" alt="${esc(f.caption)}"><figcaption>${esc(S.big[1] || f.caption || 'No description yet')}</figcaption><div class="acts">${btn('Close', go('big', ''), 'bigx', 'go')}${btn('Play from here', go('seek', f.t), 'bigp')}${S.o.vision_model && aiOn() ? (S.run.shot ? '<button class="btn prog" disabled aria-label="Looking"><span>Describe it</span></button>' : btn('Describe it', go('describe', f.id), 'bigd')) : ''}${det(s).doc.length ? btn('Put in the document', go('insert', f.id), 'bigi') : ''}${btn(h ? 'Put back' : 'Leave out', go('leave', f.id, h ? '' : 1), 'bigl')}<button class="btn hold" id="bigk" data-hold="delshot" data-a="${f.id}"><span>Hold to delete</span><i>${I.tick}Deleted</i></button></div></figure></div>`;
}
function menu(s) {
  const d = s && det(s), doc = d?.doc?.length, k = S.menu.k;
  const L = k === 'export' ? [...(doc ? [['copydoc', 'Copy the document', ''], ['get', 'KT document', 'Word', 'runbook.docx'], ['get', 'KT document', 'PDF', 'runbook.pdf']] : []), ['get', 'Transcript', 'Word', 'transcript.docx'], ['get', 'Everything for Claude', 'zip', 'bundle.zip'], ...(S.h?.drive_ok ? [['todrive', 'Copy all to Google Drive', '']] : []), 0, ['formats', 'Other formats', '']]
    : k === 'formats' ? [...(doc ? [['get', 'KT document', 'Markdown', 'runbook.md']] : []), ['get', 'Transcript', 'plain text', 'transcript.txt'], ['get', 'Subtitles', '.srt', 'transcript.srt'], ...(d.inv ? [['get', 'Invite', 'calendar file', 'invite.ics']] : [])]
    : k === 'restore' ? S.hub.backups.map(b => ['restore', day(b.made), hour(new Date(b.made * 1000)), b.name]) : [...(s.st === 'ready' && s.video ? [['redo', 'Start over', 'keeps your title', 'audio']] : []), ['orig', 'Show the file', ''], ...(s.drive?.path ? [['opendrive', 'Show the Drive copy', '']] : []), 0, ['del', 'Move to trash', '']];
  return `<div class="menu" role="menu">${L.map((x, i) => x ? `<button role="menuitem" id="m${i}" ${go(x[0], x[3] ?? '')}>${x[1]}<small>${x[2]}</small></button>` : '<hr>').join('')}</div>`;
}

// ---------- the player: one element that lives as long as the page, so redrawing never stops it
const player = {
  id: '', el: Object.assign(document.createElement('video'), { preload: 'metadata', playsInline: true }),
  open(s) { this.el.pause(); this.id = s.id; S.t = 0; if (s.video) this.el.src = url(s, '/video'); else this.el.removeAttribute('src'); },
  show(s) { const p = byId('pic'), v = this.el; if (!v.src && s.video) v.src = url(s, '/video'); p.innerHTML = ''; v.hidden = s.audio || !s.video; p.append(v); if (s.audio) p.insertAdjacentHTML('beforeend', `<div class="aud">${deco(s.id, 21, 60)}</div>`); else if (!s.video) p.insertAdjacentHTML('beforeend', '<div id="still" style="height:100%"></div>' + (s.video_gone ? '<span class="gonebar">The video was cleaned up</span>' : '')); if (det(s).frames?.[0]) v.poster = url(s, '/frames/' + det(s).frames[0].id + '.jpg'); else v.removeAttribute('poster'); v.playbackRate = S.rate; if (S.t) v.currentTime = S.t; },
  get on() { return !this.el.paused && !this.el.ended; }
};
player.el.addEventListener('play', () => { paint(); (function roll() { if (player.on) { S.t = player.el.currentTime; paint(); requestAnimationFrame(roll); } })(); });
for (const e of ['pause', 'ended']) player.el.addEventListener(e, () => paint());
player.el.addEventListener('click', () => A.play());
const move = t => { const s = cur(); if (!s) return; S.t = Math.min(s.len || 1e9, Math.max(0, t)); if (player.el.src) player.el.currentTime = S.t; paint(); };

// ---------- the moving parts, painted without redrawing the page
let fed = 0, painted = '';
function paint(fresh) {
  const s = cur(); if (S.page !== 'rec' || !s) return;
  const B = $$('#wave .bars i'); if (!B.length) return;
  if (s.st === 'working' || s.st === 'stopped') {
    const f = total(s), a = f * N, going = s.st === 'working';
    B.forEach((b, i) => { const c = i < a - 2 ? 'p' : going && Math.abs(i - a) <= 4 ? 'near' : ''; if (b.className !== c) b.className = c; });
    byId('pct').textContent = Math.round(f * 100) + '%';
    const tx = byId('tx'), L = det(s).text || []; if (going && tx) { if (fed > L.length) { fed = 0; tx.innerHTML = ''; } const first = !fed; for (; fed < L.length; fed++) tx.insertAdjacentHTML('beforeend', `<p class="${first || fresh ? '' : 'add'}"><span><span class="tc">${clock(L[fed].start)}</span></span><span>${esc(L[fed].text)}</span></p>`); }
    const p = byId('pic'), F = det(s).frames?.[0]; if (p && !p.querySelector('img') && !s.audio) { if (F) { player.el.hidden = true; p.insertAdjacentHTML('beforeend', img(s, F)); } }
    return;
  }
  const on = player.on, f = S.t / (s.len || 1), a = f * N;
  B.forEach((b, i) => { const c = (i < a ? 'p' : '') + (on && Math.abs(i - a) <= 4 ? ' near' : ''); if (b.className !== c) b.className = c; });
  byId('head2').style.left = `calc(${Math.min(100, f * 100).toFixed(2)}% - 1px)`; const sec = clock(S.t), w = byId('wave');
  if (fresh || painted !== sec + on) { painted = sec + on;
    w.setAttribute('aria-valuenow', Math.round(S.t)); w.setAttribute('aria-valuetext', sec); $('#clk b').textContent = sec;
    const p = byId('play'), want = on ? 'Pause' : 'Play'; if (p.getAttribute('aria-label') !== want) { p.setAttribute('aria-label', want); turn('plai', on ? 'pause' : 'play'); }
    byId('media')?.classList.toggle('going', on);
    let c = -1; chaps(det(s)).forEach((x, i) => { if (x.t <= S.t + .5) c = i; }); $$('[data-ch]').forEach(b => b.classList.toggle('now', +b.dataset.ch === c));
    const still = byId('still'); if (still) { const F = (det(s).frames || []).filter(x => x.t <= S.t + 1).at(-1) || det(s).frames?.[0], h = F ? img(s, F) : ''; if (still.innerHTML !== h) still.innerHTML = h; }
    if (S.tab === 'txt' && s.st === 'ready') { let n = -1; (det(s).text || []).forEach((l, i) => { if (l.start <= S.t + .5) n = i; }); const old = $('#tx p.now'), now = $(`#tx p[data-l="${n}"]`); if (old !== now) { old?.classList.remove('now'); now?.classList.add('now'); if (now && (on || S.jump) && keep('follow') !== false) { const v = byId('view'); v.scrollTo({ top: v.scrollTop + now.getBoundingClientRect().top - v.getBoundingClientRect().top - v.clientHeight / 3, behavior: calm.matches || S.jump ? 'auto' : 'smooth' }); } } S.jump = false; }
  }
}
function recView() { const p = byId('recpic'); if (!p || p.firstChild) return; if (REC.kind === 'mic') p.innerHTML = `<div class="aud">${deco('mic', 21, 60)}</div>`; else { const v = Object.assign(document.createElement('video'), { muted: true, autoplay: true, playsInline: true, srcObject: REC.stream }); p.append(v); } }
setInterval(() => {
  if (!REC.on) return; const c = byId('recclk'); if (!c) return; c.textContent = clock((Date.now() - REC.began) / 1000); byId('recsay').textContent = REC.fails > 2 ? 'Can\'t reach Pocket Scribe. Still trying, and nothing is lost yet.' : 'Saved every two seconds, so closing the window loses nothing.';
  const L = Recorder.levels(40); $$('#lvl i').forEach((b, i) => { b.style.setProperty('--h', Math.max(6, L[i] * 100) + '%'); });
}, 90);

let tt; function toast(text, o = {}) { S.toast = { text, ...o }; live.textContent = text; clearTimeout(tt); if (!o.stay) tt = setTimeout(() => { S.toast = null; draw(1); }, o.undo ? 8000 : o.bad ? 7000 : 3800); draw(1); }
const oops = e => toast(e.message || String(e), { bad: 1 });

// ---------- news from the server
let beat = 0, busyNow = false;
async function pull() {
  const L = (await api('/api/sessions')).map(shape), was = Object.fromEntries((S.L || []).map(s => [s.id, s]));
  for (const s of L) { const w = was[s.id]; if (w?.st === 'working' && s.st === 'ready' && s.seen === false) { const l = byId('lg'); if (l) { l.classList.remove('once'); l.offsetWidth; l.classList.add('once'); } if (S.cur === s.id && S.page === 'rec') { S.tab = 'doc'; api(url(s), 'PATCH', { seen: true }).catch(() => {}); s.fresh = false; s.seen = true; } toast(`“${s.title}” is ready`, { ok: 1 }); } if (w?.peaks && !s.peaks) s.peaks = w.peaks; }
  S.L = L; busyNow = L.some(s => s.busy); if (S.gone) { S.gone = ''; }
  if (!cur()) S.cur = (L.find(s => s.st === 'ready') || L[0] || {}).id || '';
  const s = cur(); if (s) { load(s); if (s.st === 'working' && s.step === 1) api(url(s, '/transcript')).then(t => { det(s).text = t.segments || []; paint(); }).catch(() => {}); }
}
async function health(fresh) { S.h = await api('/api/health' + (fresh ? '?fresh=true' : '')); if (!saving.size) S.o = S.h.settings; }
async function hubNews() { S.hub = await api('/api/hub'); }
async function tick() {
  beat++;
  try {
    if (busyNow || beat % 4 === 0) await pull();
    if (beat % 12 === 0) await health();
    if ((S.page === 'hub' || S.page === 'add') && beat % 2 === 0) await hubNews();
    if (S.page === 'add' && beat % 6 === 0) await inbox();
    draw(1);
  } catch (e) { if (!S.restarting && beat % 3 === 0 && !document.hidden) { S.gone = e.message; draw(1); } }
  setTimeout(tick, document.hidden ? 6000 : 1500);
}
const inbox = async () => { [S.inbox, S.left] = await Promise.all([api('/api/phone-recordings'), api('/api/webcam/leftovers')]); if (REC.on) S.left = S.left.filter(r => r.id !== REC.id); };
const mics = async () => { try { const L = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'audioinput' && d.deviceId && d.label); S.mics = [['', 'The usual one'], ...L.filter(d => d.deviceId !== 'default').map(d => [d.deviceId, d.label])]; } catch { S.mics = []; } };

// ---------- saving: what is typed is saved after a short pause
const saving = new Map();
function later(key, fn, ms = 600) { clearTimeout(saving.get(key)?.t); saving.set(key, { fn, t: setTimeout(() => flush(key), ms) }); }
async function flush(key) { const j = saving.get(key); if (!j) return; clearTimeout(j.t); saving.delete(key); try { await j.fn(); } catch (e) { oops(e); } }
const flushAll = () => Promise.all([...saving.keys()].map(flush));
addEventListener('beforeunload', e => { if (saving.size) { flushAll(); e.preventDefault(); } });
const set = async (o, look) => { Object.assign(S.o, o); draw(); S.o = await api('/api/settings', 'PUT', o); if (look) { S.h = null; draw(); await health(true); } draw(1); };
const edited = (s, v) => { const d = det(s); d.doc[S.edit][1] = v; later('doc' + s.id, async () => { await api(url(s, '/runbook'), 'PUT', { text: docText(d) }); }); };

// ---------- one job, from the button to its result
async function job(k, args, say) {
  S.run[k] = 1; draw();
  try {
    const { run } = await api(`/api/hub/${k}/run`, 'POST', args ? { args } : {}); let r;
    do { await new Promise(f => setTimeout(f, 500)); r = await api('/api/hub/runs/' + run); } while (r.state === 'running');
    if (r.state !== 'ok') throw new Error(r.message.replace(/^\w+: /, ''));
    S.done[k] = 1; setTimeout(() => { delete S.done[k]; draw(1); }, 1400); if (say) toast(say === true ? r.result : say, { ok: 1 });
    return r.result;
  } catch (e) { oops(e); } finally { delete S.run[k]; await Promise.all([hubNews(), pull()]).catch(() => {}); draw(1); }
}
async function comeBack(text) {
  S.restarting = true; toast(text, { stay: 1 }); await new Promise(f => setTimeout(f, 2500));
  for (let i = 0; i < 120; i++) { try { await api('/api/version'); location.reload(); return; } catch { await new Promise(f => setTimeout(f, 1000)); } }
  S.restarting = false; S.gone = 'It didn\'t come back within two minutes. Start it again from its shortcut.'; draw();
}
const copy = async (text, html) => { try { if (html && window.ClipboardItem) await navigator.clipboard.write([new ClipboardItem({ 'text/plain': new Blob([text], { type: 'text/plain' }), 'text/html': new Blob([html], { type: 'text/html' }) })]); else await navigator.clipboard.writeText(text); toast('Copied', { ok: 1 }); } catch { toast('The browser blocked copying here', { bad: 1 }); } };
const show = m => { const s = shape({ busy: false, step: 0, part: 0, bytes: 1, ...m }); if (!S.L.some(x => x.id === s.id)) S.L.unshift(s); Object.assign(S, { cur: s.id, page: 'rec', t: 0, list: false, ask: false }); keep('cur', s.id); };
async function opened(m) { show(m); await pull(); draw(); }
function upload(file) {
  if (S.up) return toast('One at a time. The first is still being copied.');
  S.up = { name: file.name }; S.page = 'add'; S.list = false; draw();
  const x = new XMLHttpRequest(); x.open('POST', '/api/sessions/upload?filename=' + encodeURIComponent(file.name)); x.setRequestHeader('Content-Type', 'application/octet-stream');
  x.upload.onprogress = e => { const b = byId('upi'); if (b) b.style.transform = `scaleX(${e.loaded / e.total})`; };
  x.onloadend = () => { S.up = null; let j = {}; try { j = JSON.parse(x.responseText); } catch {} if (x.status === 200) opened(j).catch(oops); else { draw(); oops(new Error(j.detail || 'The file couldn\'t be copied.')); } };
  x.send(file);
}
async function question(q) {
  const s = cur(), d = det(s); if (S.asking && !S.asking.err) return; const p = S.asking = { id: s.id, q, a: '' }; draw();
  try {
    const r = await fetch(url(s, '/chat'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: q }) }); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || 'No answer');
    const rd = r.body.getReader(), dec = new TextDecoder(); let buf = '', seen = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; buf += dec.decode(value, { stream: true }); const L = buf.split('\n'); buf = L.pop(); for (const l of L) if (l) { const m = JSON.parse(l); if (m.t === 'content') p.a += m.d; if (m.t === 'error') throw new Error(m.d); } if (Date.now() - seen > 120) { seen = Date.now(); draw(1); } }
    d.chat = await api(url(s, '/chat')); S.asking = null;
  } catch (e) { p.err = e.message; }
  draw(1);
}

const A = {
  page: async k => { player.el.pause(); await flushAll(); S.page = k; S.ask = false; S.list = k === 'rec' && !!S.L?.length; draw(); if (k === 'hub') { S.days = null; await hubNews(); } if (k === 'add') { await Promise.all([inbox(), hubNews(), mics()]); } },
  open: async (id, t) => { await flushAll(); const s = S.L.find(x => x.id === id); if (S.cur !== id) Object.assign(S, { edit: null, again: false, tq: '', rq: '', tab: 'doc', hidden: false }); Object.assign(S, { cur: id, page: 'rec', list: false }); keep('cur', id); if (s.fresh) { s.fresh = false; s.seen = true; api(url(s), 'PATCH', { seen: true }).catch(() => {}); } draw(); await load(s); if (t !== '') { S.tab = 'txt'; S.tq = S.q.trim(); S.jump = true; draw(); move(+t); } },
  back: () => { S.list = true; player.el.pause(); }, fold: () => { S.thin = !S.thin; keep('thin', S.thin); }, theme: k => { S.icon = theme() === 'dark' ? 'sun' : 'moon'; S.theme = k; keep('theme', k); }, themep: (_, k) => { S.theme = k; keep('theme', k); },
  tab: async k => { await flushAll(); S.tab = k; S.edit = null; S.again = false; }, play: () => { const v = player.el, s = cur(); if (!v.src || !s?.video) return 1; if (v.paused) { if (v.ended || S.t >= s.len - .2) move(0); v.play().catch(() => toast('This browser can\'t play this kind of file. Processing it still works.', { bad: 1 })); } else v.pause(); return 1; },
  seek: t => { const s = cur(); S.big = null; move(+t); if (s.video && s.st !== 'working') player.el.play().catch(() => {}); }, rate: () => { const R = [1, 1.25, 1.5, 2, .75]; S.rate = R[(R.indexOf(S.rate) + 1) % 5]; player.el.playbackRate = S.rate; },
  capture: async () => { const s = cur(), d = det(s), t = S.t, f = await api(url(s, '/frames/capture'), 'POST', { t, caption: 'Kept by you' }); d.frames.push(f); d.frames.sort((a, b) => a.t - b.t); toast(`Kept the picture at ${clock(t)}`, { ok: 1, undo: async () => { await api(url(s, '/frames/' + f.id), 'DELETE'); d.frames = d.frames.filter(x => x !== f); } }); },
  edit: async i => { await flushAll(); S.edit = +i < 0 ? null : +i; draw(); byId('edt')?.focus({ preventScroll: true }); }, again: () => { S.again = !S.again; S.edit = null; draw(); byId('how')?.focus({ preventScroll: true }); },
  rewrite: async () => { const s = cur(), how = byId('how')?.value.trim() || ''; await flushAll(); await api(url(s, '/runbook/generate'), 'POST', { instructions: how }); S.again = false; S.edit = null; await pull(); },
  prev: async () => { const s = cur(); await flushAll(); setDoc(det(s), (await api(url(s, '/runbook/restore'), 'POST', {})).text); S.edit = null; toast('Swapped to the other version', { ok: 1 }); },
  hidden: () => { S.hidden = !S.hidden; }, leave: async (id, on) => { const s = cur(), f = det(s).frames.find(x => x.id === id), was = { hidden: f.hidden, kind: f.kind }, now = on ? { hidden: true } : { hidden: false, kind: 'screen' }; await api(url(s, '/frames/' + id), 'PATCH', now); Object.assign(f, now); S.big = null; toast(on ? 'Left out of the zip for Claude' : 'It\'s back', { undo: async () => { await api(url(s, '/frames/' + id), 'PATCH', was); Object.assign(f, was); } }); },
  delshot: async id => { const s = cur(); await api(url(s, '/frames/' + id), 'DELETE'); det(s).frames = det(s).frames.filter(f => f.id !== id); S.big = null; },
  describe: async id => { const s = cur(); S.run.shot = 1; draw(); try { Object.assign(det(s).frames.find(f => f.id === id), await api(url(s, `/frames/${id}/describe`), 'POST', {})); S.big = [id, '']; } finally { delete S.run.shot; } },
  insert: async id => { const s = cur(), d = det(s), f = d.frames.find(x => x.id === id), i = S.edit ?? d.doc.length - 1; const old = d.doc[i][1]; d.doc[i][1] = old + `\n\n![${(f.caption || 'Screenshot').replace(/[[\]]/g, '')}](frame:${id})`; await api(url(s, '/runbook'), 'PUT', { text: docText(d) }); S.big = null; S.tab = 'doc'; toast(`Added to “${d.doc[i][0] || 'the document'}”`, { ok: 1, undo: async () => { d.doc[i][1] = old; await api(url(s, '/runbook'), 'PUT', { text: docText(d) }); } }); },
  more: async () => { const s = cur(), now = s.options?.frame_sensitivity || S.o.frame_sensitivity; await api(url(s, '/resume'), 'POST', { redo: 'frames', options: { frame_sensitivity: now === 'low' ? 'medium' : 'high' } }); await pull(); toast('Looking for smaller changes too'); },
  redo: async k => { const s = cur(); player.el.pause(); await flushAll(); await api(url(s, '/resume'), 'POST', { redo: k }); await pull(); },
  invite: async () => { const s = cur(); await api(url(s, '/invite/generate'), 'POST', {}); await pull(); }, keepvideo: async () => { await api(url(cur()), 'PATCH', { keep_video: true }); await pull(); toast('The video stays', { ok: 1 }); },
  ask: () => { if ($('.cols .askp')) { byId('askq').focus({ preventScroll: true }); return 1; } S.ask = !S.ask; draw(); byId('askq')?.focus({ preventScroll: true }); return 1; }, q: q => { question(q); return 1; }, clear: async () => { const s = cur(), d = det(s); await api(url(s, '/chat'), 'DELETE'); d.chat = []; S.asking = null; },
  start: async () => { const s = cur(); player.el.pause(); await api(url(s, '/resume'), 'POST', s.st === 'waiting' ? { options: S.opt[s.id] } : {}); await pull(); }, stop: async () => { const s = cur(); await api(url(s, '/cancel'), 'POST', {}); toast('Stopping'); await pull(); },
  opt: (k, v) => { S.opt[S.cur][k] = v; }, retry: async () => { S.h = null; draw(); await health(true); }, replace: async () => { const s = cur(), find = S.tq.trim(), rq = S.rq; const { count } = await api(url(s, '/transcript/replace'), 'POST', { find, replace: rq }); det(s).text = (await api(url(s, '/transcript'))).segments; S.tq = rq; S.rq = ''; toast(`Changed in ${many(count, 'place')}`, { ok: 1 }); draw(); const q = byId('tq'); if (q) q.value = rq; },
  follow: () => { keep('follow', keep('follow') === false); S.flip = 'follow'; },
  file: () => { const i = document.createElement('input'); i.type = 'file'; i.accept = 'video/*,audio/*,.mkv'; i.onchange = () => i.files[0] && upload(i.files[0]); i.click(); return 1; },
  src: k => { S.src = k; }, recgo: async () => { S.starting = true; draw(); try { player.el.pause(); REC.lost = () => { toast('The recording was cut off. What was recorded is saved.'); A.recstop().catch(oops); }; await Recorder.start(S.src, S.mic); await mics(); draw(); byId('recpic')?.closest('.pane').scrollIntoView({ block: 'nearest', behavior: calm.matches || S.o.animations === false ? 'auto' : 'smooth' }); } finally { S.starting = false; } },
  recstop: async () => { const p = Recorder.stop(); draw(); try { await opened(await p); } catch (e) { await inbox().catch(() => {}); throw e; } }, recdrop: async () => { await Recorder.discard(); toast('Recording discarded'); },
  leftgo: async id => { await opened(await api(`/api/webcam/${id}/finish`, 'POST', {})); }, leftdrop: async id => { await api('/api/webcam/' + id, 'DELETE'); await inbox(); },
  phoneget: async id => { await opened(await api(`/api/phone-recordings/${id}/process`, 'POST', {})); },
  hist: k => { S.open = S.open === k ? null : k; }, run: async k => { const r = await job(k, null, k === 'reset' || (k === 'pick' && S.page === 'add') || k === 'update' ? true : ''); if (k === 'update' && r?.startsWith('Installing')) comeBack('Updating Pocket Scribe'); if (k === 'reset' && r) await health(true); if (k === 'pick') await inbox().catch(() => {}); },
  restart: async () => { await flushAll(); if (REC.on) return toast('Stop the recording first.'); const r = await job('restart'); if (r) comeBack('Restarting Pocket Scribe'); }, restore: async name => { const r = await job('restore', { backup: name }, true); if (r) { S.D = {}; await health(true); await pull(); } },
  look: async k => { if (S.open === k) { S.open = null; return; } S.look = null; S.open = k; draw(); S.look = { job: k, ...await api(`/api/hub/${k}/review`) }; }, sendit: async id => { await A.open(id, ''); S.tab = 'inv'; },
  jobsw: async k => { if (S.hub.jobs[k].reviewed === false) return A.look(k); S.flip = 'j-' + k; const on = !S.hub.jobs[k].on; S.hub.jobs[k].on = on; draw(); S.hub = await api('/api/hub/' + k, 'PUT', { on }); await health(); }, days: async d => { S.days = Math.min(365, Math.max(30, (S.days ?? S.hub.videos.days) + +d)); if (!S.hub.jobs.videos.reviewed) S.look = { job: 'videos', ...await api('/api/hub/videos/review?days=' + S.days) }; },
  rule: async (k, on) => { const days = S.days ?? S.hub.videos.days; S.hub = await api('/api/hub/' + k, 'PUT', { on: !!on, days }); S.days = null; S.open = null; toast(k === 'videos' ? `Videos older than ${days} days go, a week after they are marked` : 'Leftovers go every night', { ok: 1 }); },
  bins: () => { S.bins = !S.bins; }, trash: async () => { await api('/api/trash', 'DELETE'); S.bins = false; await hubNews(); }, untrash: async id => { await api(`/api/trash/${id}/restore`, 'POST', {}); await Promise.all([hubNews(), pull()]); toast('It\'s back in the list', { ok: 1 }); },
  sw: async k => { S.flip = k; await set({ [k]: !S.o[k] }); if (S.hub) await hubNews(); }, pill: async (k, v) => { const o = { [k]: typeof S.o[k] === 'number' ? +v : v }; if (k === 'whisper_model') Object.assign(o, { whisper_beam: 5 }); await set(o, k === 'llm_provider'); },
  prov: async k => { S.prov = k; if (k === 'none' || k === 'bridge') { await set({ llm_provider: k }, true); S.prov = null; } else if (k === 'local' && !['ollama', 'openai'].includes(S.o.llm_provider)) { await set({ llm_provider: 'ollama' }, true); S.prov = null; } },
  keyof: async (_, v) => { S.keyof = v; }, nokey: async k => { await set({ [k + '_key']: '', ...(S.o.llm_provider === k ? { llm_provider: 'none' } : {}) }, true); toast('The key is removed', { ok: 1 }); },
  test: async k => { if (!S.o[k]) return toast('Choose a model first.'); S.run[k] = 1; draw(); try { const r = await api('/api/settings/test-model', 'POST', { model: S.o[k] }); S.done[k] = 1; setTimeout(() => { delete S.done[k]; draw(1); }, 1600); toast(`It answered in ${r.seconds} s`, { ok: 1 }); } finally { delete S.run[k]; } },
  default: async k => { const d = await api('/api/settings/default-template'), old = S.o[k]; await set({ [k]: d[k] }); toast('Back to the original', { ok: 1, undo: () => set({ [k]: old }) }); },
  set: async k => { player.el.pause(); await flushAll(); Object.assign(S, { page: 'set', set: k, list: false, prov: null, keyof: null, ask: false }); }, quit: async () => { await flushAll(); await api('/api/quit', 'POST', {}); S.quit = 1; document.body.innerHTML = '<div class="app" data-t="' + theme() + '" style="height:100vh"><div class="stop"><i class="logo" style="background-image:none"></i><h1>Pocket Scribe has stopped</h1><p>Open it again from its shortcut.</p></div></div>'; return 1; },
  find: () => { S.find = !S.find; if (S.find) { S.thin = false; S.list = true; if (S.page !== 'rec') S.page = 'rec'; draw(); byId('q').focus({ preventScroll: true }); return 1; } S.q = ''; S.hits = null; byId('q').value = ''; },
  formats: () => { S.menu = { k: 'formats', at: 'exp' }; draw(); return 1; }, love: async () => { const s = cur(); s.loved = !s.loved; if (s.loved) S.beat = s.id; draw(); try { await api(url(s), 'PATCH', { loved: s.loved }); } catch (e) { s.loved = !s.loved; throw e; } await pull(); },
  menu: k => { S.menu = S.menu ? null : { k, at: { export: 'exp', more: 'mor', restore: 'rsb' }[k] }; }, copydoc: () => A.copy('doc'),
  get: async f => { const s = cur(); await flushAll(); const r = await fetch(url(s, '/export/' + f)); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || 'The file couldn\'t be made.'); const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = /filename\*?="?([^";]+)/.exec(r.headers.get('content-disposition') || '')?.[1] || f; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); toast('Saved in your downloads', { ok: 1 }); },
  todrive: async () => { await api(url(cur(), '/drive'), 'POST', {}); toast('Copying to Google Drive'); await pull(); }, orig: async () => { const r = await api(url(cur(), '/reveal'), 'POST', {}); if (!r.opened) toast(r.path, { undo: 0 }); }, opendrive: () => api(url(cur(), '/drive/open'), 'POST', {}).then(r => { if (!/Win/.test(navigator.userAgent)) toast(r.path); }),
  del: async () => { const s = cur(); player.el.pause(); player.el.removeAttribute('src'); player.el.load(); player.id = ''; await flushAll(); await api(url(s), 'DELETE'); S.cur = ''; await pull(); toast(`“${s.title}” is in the trash`, { undo: async () => { await api(`/api/trash/${s.id}/restore`, 'POST', {}); S.cur = s.id; await pull(); } }); },
  copy: async w => { const s = cur(), d = det(s); await flushAll(); if (w === 'doc') { const t = docText(d).replace(/^[ \t]*!\[[^\]]*\]\(frame:F\d+\)[ \t]*\n?/gm, ''); await copy(t, mk.parse(t)); } else if (w === 'inv') { await copy(`Subject: ${d.inv.subject}\n\n${d.inv.body}`); api(url(s), 'PATCH', { invite_taken: true }).catch(() => {}); } else await copy((await api(url(s, '/bundle'))).brief + (d.doc.length ? '\n\n' + docText(d).replace(/^[ \t]*!\[[^\]]*\]\(frame:F\d+\)[ \t]*\n?/gm, '') : '')); return 1; },
  big: (k, c) => { S.big = k ? [k, c] : null; }, undo: async () => { const u = S.toast.undo; S.toast = null; await u(); }
};
async function act(k, a, b) { try { if (!(await A[k](a ?? '', b ?? ''))) draw(); } catch (e) { oops(e); draw(1); } }
// Every press is answered at once. If the work takes longer than a blink, the button says it is on it.
function press(b, k, a, v) {
  if (GROW[k] && moving() && document.startViewTransition) return grow(b, k, () => act(k, a, v));
  const id = b.id, slow = setTimeout(() => { const n = id ? byId(id) : b; if (n?.classList.contains('btn') && !n.disabled) n.classList.add('asked'); }, 120);
  act(k, a, v).finally(() => { clearTimeout(slow); (id ? byId(id) : b)?.classList.remove('asked'); });
}
// What was pressed grows into what it opens. Only for things opened now and then: the list, the tabs and the keyboard switch at once.
const moving = () => !calm.matches && S.o.animations !== false, GROW = { big: '.box3 img', ask: '#askover' };
function grow(b, k, change) {
  const back = k === 'big' ? !!S.big : S.ask, from = back ? $(GROW[k]) : b.querySelector('img') || b;
  if (from) from.style.viewTransitionName = 'grow';
  const home = back && grown?.isConnected ? grown : back && grown?.id ? byId(grown.id) : null;
  const t = document.startViewTransition(async () => { await change(); if (from) from.style.viewTransitionName = ''; const to = back ? home : $(GROW[k]); if (to) to.style.viewTransitionName = 'grow'; });
  grown = back ? null : from;
  t.ready.catch(() => {}); t.finished.finally(() => { for (const e of [from, home, $(GROW[k])]) if (e) e.style.viewTransitionName = ''; });
}
let grown = null;
document.addEventListener('click', e => {
  if (S.quit) return; const b = e.target.closest('[data-do]');
  if (S.menu && !e.target.closest('.menu') && b?.dataset.do !== 'menu') { S.menu = null; if (!b) return draw(); }
  if (S.big && e.target.classList.contains('box3')) { S.big = null; return draw(); }
  if (!b || b.disabled) return;
  if (b.classList.contains('sec') && (getSelection().toString() || e.target.closest('a'))) return;
  const { do: k, a, b: v } = b.dataset; if (k !== 'menu') S.menu = null; press(b, k, a, v);
});
document.addEventListener('submit', async e => { e.preventDefault(); const v = i => byId(i).value.trim(); try {
  if (e.target.id === 'askf') { const q = v('askq'); if (q) { byId('askq').value = ''; question(q); byId('askq')?.focus({ preventScroll: true }); } }
  if (e.target.id === 'pathf') { const p = v('path'); if (!p) return byId('path').focus({ preventScroll: true }); await opened(await api('/api/sessions/import', 'POST', { path: p })); }
  if (e.target.id === 'keyf') { const k = v('ak'), who = S.keyof || (COMPANY.some(c => c[0] === S.o.llm_provider) ? S.o.llm_provider : 'anthropic'); if (!k && !S.o[who + '_key_set']) return byId('ak').focus({ preventScroll: true }); byId('ak').value = ''; await set({ ...(k ? { [who + '_key']: k } : {}), llm_provider: who }, true); delete S.o[who + '_key']; S.prov = S.keyof = null; draw(); }
  if (e.target.id === 'lkey') { const k = v('lk'); byId('lk').value = ''; await set({ openai_key: k }, true); toast(k ? 'Saved' : 'The key is removed', { ok: 1 }); }
  if (e.target.id === 'folf') { await api('/api/phone-recordings/folder', 'PUT', { folder: v('fol') }); await health(true); byId('fol')?.blur(); toast('Saved', { ok: 1 }); }
} catch (x) { oops(x); } });
let find;
document.addEventListener('input', e => { const x = e.target, i = x.id, s = cur(), v = x.value;
  if (i === 'q') { S.q = v; clearTimeout(find); if (!v.trim()) { S.hits = null; draw(); } else find = setTimeout(async () => { try { S.hits = await api('/api/search?q=' + encodeURIComponent(v.trim())); } catch (y) { oops(y); } if (S.q === v) draw(); }, 180); }
  else if (i === 'edt') edited(s, v); else if (i === 'tq') { S.tq = v; draw(); } else if (i === 'rq') S.rq = v;
  else if (i === 'goal') { s.bundle_goal = v; later('goal' + s.id, () => api(url(s), 'PATCH', { bundle_goal: v })); }
  else if (/^i-/.test(i)) { const k = i.slice(2), d = det(s); if (k !== 'subject' && k !== 'body' && !v) return; d.inv[k] = v; later('inv' + k + s.id, () => api(url(s, '/invite'), 'PUT', { [k]: v })); }
  else if (/^o-/.test(i)) S.opt[s.id][i.slice(2)] = v;
  else if (x.dataset.set && x.tagName !== 'SELECT') { const k = x.dataset.set, val = x.type === 'number' ? +v : v; if (x.type === 'number' && (v === '' || !x.checkValidity())) return; S.o[k] = val; later('set' + k, async () => { S.o = { ...await api('/api/settings', 'PUT', { [k]: val }) }; if (/_url$/.test(k)) { await health(true); draw(1); } }); }
});
document.addEventListener('change', e => { const x = e.target; if (x.id === 'mic') { S.mic = x.value; keep('mic', x.value); } if (x.tagName === 'SELECT' && x.dataset.set) { x.blur(); set({ [x.dataset.set]: x.value }).catch(oops); } if (x.dataset.job && x.value) api('/api/hub/' + x.dataset.job, 'PUT', { time: x.value }).then(h => { S.hub = h; toast('Time changed', { ok: 1 }); }).catch(oops); });
document.addEventListener('focusout', async e => { const s = cur(), x = e.target, t = x.textContent?.trim(); if (!s || !x.isContentEditable) return; try {
  if (x.id === 'ttl') { if (t && t !== s.title) { s.title = t; await api(url(s), 'PATCH', { title: t }); toast('Renamed', { ok: 1 }); } else x.textContent = s.title; }
  if (x.dataset.cap) { const f = det(s).frames.find(y => y.id === x.dataset.cap); if (f && t !== f.caption) { f.caption = t; await api(url(s, '/frames/' + f.id), 'PATCH', { caption: t }); toast('Saved', { ok: 1 }); } }
  if (x.dataset.line !== undefined) { const l = det(s).text[x.dataset.line]; if (t && t !== l.text) { l.text = t; await api(url(s, '/transcript/segment'), 'PUT', { id: l.id, text: t }); toast('Correction saved', { ok: 1 }); } else if (!t) x.textContent = l.text; }
} catch (y) { oops(y); } });
document.addEventListener('keydown', e => {
  const x = e.target;
  if (e.key === 'Escape') { if (S.big) S.big = null; else if (S.menu) { const i = S.menu.at; S.menu = null; draw(); byId(i)?.focus({ preventScroll: true }); return; } else if (S.ask) S.ask = false; else if (S.edit !== null) return act('edit', -1); else if (S.find) A.find(); else return; draw(); return; }
  if (e.key === 'Enter' && x.isContentEditable) { e.preventDefault(); x.blur(); }
  if (S.menu && /Arrow(Up|Down)/.test(e.key)) { e.preventDefault(); const L = $$('.menu button'), i = L.indexOf(document.activeElement); L[(i + (e.key === 'ArrowDown' ? 1 : -1) + L.length) % L.length].focus({ preventScroll: true }); }
  if (x.id === 'wave' && /Arrow(Left|Right)|^ $/.test(e.key)) { e.preventDefault(); if (e.key === ' ') A.play(); else move(S.t + (e.key === 'ArrowRight' ? 5 : -5)); }
  if (x.dataset?.hold && (e.key === 'Enter' || e.key === ' ') && !e.repeat && !held) { e.preventDefault(); hold(x); }
});
// the wave is the timeline: press or drag anywhere on it
let drag = null, mag = null, held;
const point = e => { const r = byId('wave').getBoundingClientRect(); move(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * cur().len); };
// press and hold for what can't be undone
const letGo = () => { if (held) { clearTimeout(held.t); held.b.classList.remove('down'); held = null; } };
const hold = b => { b.classList.add('down'); held = { b, t: setTimeout(() => { held = null; b.classList.remove('down'); b.classList.add('done'); setTimeout(() => act(b.dataset.hold, b.dataset.a), 750); }, 1100) }; };
document.addEventListener('pointerdown', e => { const w = e.target.closest('#wave[role]'); if (w) { drag = 1; w.setPointerCapture?.(e.pointerId); point(e); } const h = e.target.closest('[data-hold]'); if (h && !held) hold(h); });
document.addEventListener('pointermove', e => { if (drag && byId('wave')) point(e); if (e.pointerType === 'mouse' && !calm.matches && S.o.animations !== false) { const g = e.target.closest?.('.btn.go'); if (mag && mag !== g) mag.style.translate = ''; mag = g; if (g) { const r = g.getBoundingClientRect(); g.style.translate = `${((e.clientX - r.left) / r.width - .5) * 8}px ${((e.clientY - r.top) / r.height - .5) * 6}px`; } } });
for (const x of ['pointerup', 'pointercancel']) document.addEventListener(x, () => { drag = null; letGo(); });
document.addEventListener('keyup', letGo);
for (const x of ['dragover', 'dragleave', 'drop']) document.addEventListener(x, e => { if (!e.dataTransfer?.types.includes('Files')) return; e.preventDefault(); $('.drop')?.classList.toggle('over', x === 'dragover'); if (x === 'dragover' && S.page !== 'add' && S.L?.length) { S.page = 'add'; S.list = false; draw(); } if (x === 'drop' && e.dataTransfer.files[0]) upload(e.dataTransfer.files[0]); });
// cards lean with the speed of the scroll, and straighten when it stops
let lastTop = 0, lastTime = 0, still;
document.addEventListener('scroll', e => {
  spot(); const m = e.target; if (!moving() || !(m.id === 'main' || m.id === 'view') || m.scrollTop === lastTop) return;
  const now = performance.now(), v = (m.scrollTop - lastTop) / Math.max(8, Math.min(50, now - lastTime)); lastTop = m.scrollTop; lastTime = now;
  m.classList.add('tilt'); m.classList.remove('rest'); m.style.setProperty('--lean', Math.max(-6, Math.min(6, -v * 3)).toFixed(2) + 'deg');
  clearTimeout(still); still = setTimeout(() => { m.classList.add('rest'); still = setTimeout(() => m.classList.remove('tilt', 'rest'), 460); }, 70);
}, { capture: true, passive: true });
// past its end a page gives a little and springs back
let pull2 = 0, spring;
document.addEventListener('wheel', e => {
  if (!moving() || e.ctrlKey || !e.deltaY) return;
  let box = e.target.closest?.('#view,#main,.rail .scroll,.chat'); while (box && box.scrollHeight <= box.clientHeight + 1 && box.id === 'view') box = box.parentElement.closest('#main');
  if (!box || !(e.deltaY < 0 ? box.scrollTop <= 0 : box.scrollTop + box.clientHeight >= box.scrollHeight - 1)) return;
  pull2 += (Math.sign(e.deltaY) * 40 - pull2) * Math.min(.3, Math.abs(e.deltaY) / 400);
  const L = [...box.children]; for (const c of L) { c.style.transition = 'translate .08s linear'; c.style.translate = `0 ${-pull2}px`; }
  clearTimeout(spring); spring = setTimeout(() => { pull2 = 0; for (const c of L) { c.style.transition = 'translate .5s cubic-bezier(.3,1.5,.5,1)'; c.style.translate = ''; setTimeout(() => { c.style.transition = ''; }, 520); } }, 90);
}, { passive: true });
let wide = 0; new ResizeObserver(() => { const w = root.clientWidth; if (Math.abs(w - wide) > 30) { wide = w; draw(1); glide($('.nav')); glide($('.tabs')); } }).observe(root);
document.fonts?.ready.then(() => { glide($('.nav')); glide($('.tabs')); }); dark.addEventListener('change', () => draw(1));
draw();
(async () => {
  try { S.o = await api('/api/settings'); await pull(); S.list = !!S.L.length; } catch (e) { S.gone = e.message; }
  const to = async () => { const id = /^#invite=([\w-]+)$/.exec(location.hash)?.[1]; if (!id || !S.L?.some(s => s.id === id)) return; history.replaceState(null, '', location.pathname); await A.sendit(id); draw(); };
  await to(); addEventListener('hashchange', to);
  draw(); health().then(() => draw(1)).catch(() => {}); setTimeout(tick, 1500);
})();
window.PS = { S, draw, player };
})();
