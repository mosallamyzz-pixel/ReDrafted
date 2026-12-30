document.fonts.forEach(f => f.load());       // now, not when a page first needs them: that page would be measured with the wrong letters
// The views. Python calls show() and failed(); everything else goes to Python through pywebview.api.
const $ = id => document.getElementById(id), api = () => window.pywebview.api;
let texts = {};
// A text in the language of the user. Values that are not Arabic get a mark on each side, or "Ctrl + E" would be shown back to front.
function t(s, d = {}) {
  const ar = document.dir === 'rtl', aside = v => ar && /[A-Za-z]/.test(v) && !/[\u0621-\u064a]/.test(v) ? `\u200e${v}\u200e` : v;
  return (texts[s] || s).replace(/\{(\w+)\}/g, (m, k) => k in d ? aside(String(d[k])) : m);
}
// The texts that are written in the page itself. The first time it keeps the English, so the language can change while it runs.
const fixed = [];
function speak(lang, table) {
  texts = table; document.documentElement.lang = lang; document.dir = lang === 'ar' ? 'rtl' : 'ltr';
  if (!fixed.length) {
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) { const n = walk.currentNode, s = n.data.trim(); if (s && n.parentElement.tagName !== 'SCRIPT') fixed.push([s, v => { n.data = v; }]); }
    for (const el of document.querySelectorAll('[placeholder], [aria-label]')) for (const a of ['placeholder', 'aria-label']) if (el.hasAttribute(a)) fixed.push([el.getAttribute(a), v => el.setAttribute(a, v)]);
  }
  for (const [s, put] of fixed) put(t(s));
  for (const b of document.querySelectorAll('.lang')) { b.firstChild.textContent = lang === 'ar' ? 'English' : 'العربية'; b.onclick = () => { flush(); api().set_language(lang === 'ar' ? 'en' : 'ar'); }; }
  for (const el of document.querySelectorAll('input[dir]')) { way(el); el.addEventListener('input', () => way(el)); }
}
// What is typed decides the direction, but an empty box has only its hint, and that is in the language of the page.
function way(el) { el.dir = el.value.trim() ? 'auto' : document.dir || 'ltr'; }
let view = '', at = 1, busy = false, writing = false, options = [], around = false, memoryOn = true, slow = 0, into = '', swap = false;

function show(name, d) {
  view = name;
  for (const s of document.querySelectorAll('section')) s.hidden = s.id !== name;
  ({ popup, result, memory, key, start, update, fill })[name](d);
  return tall();
}

// How high a page is. Where the screen is too small for it, the list on it gets shorter, so what comes after the list stays in sight.
const lists = { result: 'rtext', key: 'keys', update: 'unotes', fill: 'flines', memory: 'notes' };
function tall(name = view) {
  const high = () => Math.ceil($(name).getBoundingClientRect().height), list = lists[name] && $(lists[name]);
  if (list) {
    list.style.maxHeight = '';
    const over = high() - (screen.availHeight - 16);
    if (over > 0) list.style.maxHeight = Math.max(90, list.getBoundingClientRect().height - over) + 'px';
  }
  return high();
}

// ---- the popup. stay: only the language changed, so what was typed and chosen stays.
function popup(d) {
  const was = d.stay ? { at, swap, typed: $('ask').value } : { swap: false, typed: '' };
  clearTimeout(slow); busy = false; writing = d.empty; around = d.around; memoryOn = d.memory; options = d.options; into = d.into; swap = was.swap;
  at = was.at ?? Math.max(0, options.findIndex(o => o.id === d.last));
  $('popup').classList.remove('busy');
  $('ask').value = was.typed; way($('ask')); $('ask').readOnly = false;
  $('ask').placeholder = t(writing ? 'Say what to write' : 'Or say what to change');
  $('empty').hidden = !writing || !!d.status; $('rows').hidden = writing;
  status(d.status || '', d.bad);
  let nth = 0;                     // a row with a key of its own does not count, so 1 to 9 and 0 stay where they are
  for (const o of options) o.digit = o.key ? '' : String(++nth % 10);
  $('rows').replaceChildren(...options.map((o, i) => {
    const b = document.createElement('button'), n = document.createElement('b'), s = document.createElement('small');
    n.textContent = o.digit || o.key.replace(/^Shift./, '\u200e⇧'); b.append(n, o.name, s); b.tabIndex = -1;
    b.className = 'row' + (i && (o.window !== options[i - 1].window || options[i - 1].id === 'deep') ? ' split' : '');
    b.onclick = () => pick(i); b.onmousemove = () => mark(i);
    return b;
  }));
  $('keyline').hidden = !d.keys; $('keyline').querySelector('span').textContent = d.keys || '';
  mark(at); switches();
}
function mark(i) { if (busy) return; at = i; [...$('rows').children].forEach((r, k) => r.classList.toggle('at', k === i)); }
function status(t, bad) { $('status').textContent = t; $('status').classList.toggle('bad', !!bad); }
function switches() {
  $('around').querySelector('i').classList.toggle('on', around);
  $('around').querySelector('span').textContent = t(around ? 'Read the text around it: on' : 'Read the text around it: off');
  $('memdot').classList.toggle('on', memoryOn); $('memtext').textContent = t(memoryOn ? 'Memory: on' : 'Memory: off');
  $('into').hidden = writing; $('into').querySelector('i').classList.toggle('on', swap);
  $('into').querySelector('span').textContent = into === 'en' ? t(swap ? 'Answer in English instead: on' : 'Answer in English instead: off') : t(swap ? 'Answer in Arabic instead: on' : 'Answer in Arabic instead: off');
  options.forEach((o, i) => { const r = $('rows').children[i]; if (r) r.querySelector('small').textContent = swap && follows(o) ? t(into === 'en' ? 'in English' : 'in Arabic') : o.hint; });
}
const follows = o => o.id !== 'prompt' && o.id !== 'deep' && o.id !== 'translate';
function pick(i, change = '') {
  if (busy) return;
  if (!change) mark(i);
  busy = true; $('popup').classList.add('busy'); $('ask').readOnly = true;
  status(t(writing ? 'Writing…' : change ? 'Changing it…' : options[i].window ? 'Reading it…' : options[i].id === 'prompt' ? 'Making it clearer…' : options[i].id === 'deep' ? 'Going deeper…' : options[i].id === 'translate' ? 'Translating…' : 'Rewriting…'));
  clearTimeout(slow); slow = setTimeout(() => { if (busy && view === 'popup') status(t('It is slow right now. Still trying…')); }, 5000);
  api().pick(change ? (writing ? 'write' : 'custom') : options[i].id, change, swap);
}
$('into').onclick = () => { swap = !swap; switches(); $('ask').focus(); };
$('around').onclick = () => { around = !around; switches(); api().switch_('around', around); $('ask').focus(); };
$('openmem').onclick = () => api().open_memory();
$('openkeys').onclick = () => api().open_key();

document.addEventListener('keydown', e => {
  if (view === 'start' && recording) return record(e);
  if (e.key === 'Escape') { e.preventDefault(); return close_(); }
  if (view !== 'popup' || busy || e.isComposing) return;
  const typed = $('ask').value.trim(), digit = /^(?:Digit|Numpad)([0-9])$/.exec(e.code), row = digit ? options.findIndex(o => e.shiftKey ? o.key === 'Shift+' + digit[1] : o.digit === digit[1]) : -1;
  if (e.key === 'Enter' && document.activeElement.closest('footer')) return;
  if (e.key === 'Enter') { e.preventDefault(); if (typed) pick(at, typed); else if (!writing) pick(at); }
  else if (writing) return;
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); mark((at + (e.key === 'ArrowDown' ? 1 : options.length - 1)) % options.length); }
  else if (row >= 0 && !typed && !e.ctrlKey && !e.altKey) { e.preventDefault(); pick(row); }
});
function close_() { recording = false; clearTimeout(waiting); flush(); api().close(); }
for (const x of document.querySelectorAll('.x')) x.onclick = close_;

// ---- a result
function result(d) {
  busy = false;
  $('rtitle').textContent = d.title + '.'; $('rnote').textContent = d.note || '';
  $('rtext').replaceChildren(...blocks(d.text)); $('rtext').dir = d.rtl ? 'rtl' : 'ltr'; $('rtext').scrollTop = 0;
  $('copy').textContent = t('Copy'); $('insert').hidden = !d.insert; $('insert').textContent = t(d.replaces ? 'Replace' : 'Insert');
  $('follow').value = ''; way($('follow')); $('follow').disabled = false;
}
$('copy').onclick = async () => { $('copy').textContent = t(await api().copy() ? 'Copied' : 'Try again'); };
$('insert').onclick = () => api().insert();
$('more').onsubmit = e => {
  e.preventDefault(); const ask = $('follow').value.trim();
  if (!ask || busy) return;
  busy = true; $('follow').disabled = true; $('rnote').textContent = t('Changing it…'); api().follow(ask);
};
function failed(why) {
  busy = false;
  if (view === 'popup') { $('popup').classList.remove('busy'); $('ask').readOnly = false; status(why, true); }
  else if (view === 'key') { knote(why, true); $('ksave').disabled = $('kin').disabled = false; $('kin').select(); }
  else { $('rnote').textContent = why; $('follow').disabled = false; }
  return tall();
}

// Markdown to elements. Text only ever goes in as text, never as HTML.
function inline(el, s) {
  for (const p of s.split(/(\*\*[^*]+\*\*|`[^`]+`|(?<![\w*])\*[^*\s][^*]*\*(?![\w*]))/)) {
    const m = /^(\*\*|`|\*)(.+)\1$/s.exec(p);
    if (!m) { el.append(p); continue; }
    const x = document.createElement({ '**': 'b', '`': 'code', '*': 'i' }[m[1]]); x.textContent = m[2]; el.append(x);
  }
  return el;
}
const make = (tag, s) => inline(document.createElement(tag), s);
function blocks(text) {
  const out = [], lines = text.split('\n'), cells = l => l.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim());
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i], item = /^\s*(?:[-*•]|(\d+)[.)])\s+(.*)/.exec(l);
    if (!l.trim()) continue;
    if (l.includes('|') && /^[\s|:-]+$/.test(lines[i + 1] || '') && lines[i + 1].includes('-')) {
      const grid = document.createElement('table'), row = (tag, l) => { const r = grid.insertRow(); cells(l).forEach(c => r.append(make(tag, c))); };
      row('th', l); i += 2;
      while (i < lines.length && lines[i].includes('|')) row('td', lines[i++]);
      i--; out.push(grid);
    } else if (item) {
      const tag = item[1] ? 'OL' : 'UL', last = out[out.length - 1];
      const list = last && last.tagName === tag ? last : out[out.push(document.createElement(tag)) - 1];
      list.append(make('li', item[2]));
    } else if (/^#{1,6}\s/.test(l)) out.push(make('h3', l.replace(/^#+\s*/, '')));
    else {
      const p = make('p', l);
      while (lines[i + 1] && lines[i + 1].trim() && !/^\s*([-*•]|\d+[.)])\s|^#|\|/.test(lines[i + 1])) { p.append(document.createElement('br')); inline(p, lines[++i]); }
      out.push(p);
    }
  }
  return out;
}

// ---- the page for the keys
function key(d) {
  busy = false; 
  const n = d.keys.length;
  $('ktitle').textContent = t(n > 1 ? 'Your keys.' : n ? 'Your key.' : 'Add your key.');
  $('kwhy').hidden = !n; keyRows(d.keys);
  $('kin').value = ''; $('kin').disabled = $('ksave').disabled = false; $('ksave').textContent = t('Paste');
  knote(d.note || '', !!d.note && !d.good);
}
function keyRows(keys) {
  $('keys').replaceChildren(...keys.map((k, i) => {
    const row = document.createElement('div'), n = document.createElement('b'), own = document.createElement('span'), s = document.createElement('small'), act = document.createElement('div');
    const link = (name, does) => { const b = document.createElement('button'), x = document.createElement('span'); b.className = 'textlink'; x.textContent = name; b.append(x); b.setAttribute('aria-label', t('{name}, key {n}', { name, n: i + 1 })); b.onclick = () => { if (!busy) does(); }; act.append(b); };
    row.className = 'step'; n.textContent = i + 1; own.textContent = t('{name}, ends in {tail}', k); s.textContent = k.text; s.className = k.bad ? 'bad' : ''; own.append(s);
    if (k.fix) link(k.fix, () => api().fix_key(k.tail));
    if (keys.length > 1) link(t('Remove'), () => api().remove_key(k.tail));
    row.append(n, own, act); return row;
  }));
  return tall('key');
}
function knote(s, bad) { $('knote').textContent = s; $('knote').classList.toggle('bad', !!bad); }
for (const b of $('kopen').children) b.onclick = () => api().get_key(b.dataset.who);
$('kin').oninput = () => { $('ksave').textContent = t($('kin').value.trim() ? 'Save' : 'Paste'); };
$('kform').onsubmit = async e => {
  e.preventDefault();
  if (busy) return;
  const k = $('kin').value.trim() || await api().paste_key();
  if (!k) return knote(t('No key copied yet. Copy it first, then press Paste.'), true);
  $('kin').value = k; $('ksave').textContent = t('Save'); busy = true; $('kin').disabled = $('ksave').disabled = true;
  knote(t('Checking it…')); api().save_key(k);
};

// ---- the page to try the shortcut. Another program can take the keys without Windows noticing, so only a press that arrives counts.
let recording = false, waiting = 0, combo = '', held = true;
function start(d) {
  busy = false; $('stitle').textContent = t(d.first ? 'Ready. Try it once.' : 'Your shortcut.');
  $('sfirst').hidden = $('smem').hidden = !d.first; $('sfirst').lastElementChild.hidden = d.keep;
  held = d.hot; combo = d.shortcut; now();
}
function now() { return held ? tryIt(combo) : refused(t('Another program is using {combo}. Choose another one.', { combo }), combo, false); }
function snote(s, how = '') { $('snote').textContent = s; $('snote').className = how; return tall('start'); }
function keysAre(name) { recording = false; clearTimeout(waiting); combo = name; $('skeys').textContent = name.replaceAll('+', ' + '); $('schange').firstChild.textContent = t('Change'); }
function tryIt(name) {
  keysAre(name);
  waiting = setTimeout(() => snote(t('If you pressed it and nothing changed here, another program is taking it. Choose Change and pick another one.'), 'bad'), 10000);
  return snote(t('Press it now, to see if it gets here.'));
}
function chosen(name) { held = true; return tryIt(name); }
function heard() { keysAre(combo); return snote(t('It works.'), 'ok'); }
function refused(why, name, hot) { held = hot; keysAre(name); return snote(why, 'bad'); }
function record(e) {
  e.preventDefault(); e.stopPropagation();
  if (e.key === 'Escape') { now(); return; }
  const down = [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift'].filter(Boolean), m = /^(?:Key([A-Z])|Digit([0-9])|(Space)|(F\d+))$/.exec(e.code);
  $('skeys').textContent = [...down, m ? m[1] || m[2] || m[3] || m[4] : '…'].join(' + ');
  if (!m || e.metaKey || e.repeat) return;
  recording = false; clearTimeout(waiting); api().set_shortcut([...down, m[1] || m[2] || m[3] || m[4]].join('+'));
}
$('schange').onclick = () => {
  if (recording) { now(); return; }
  clearTimeout(waiting); recording = true; $('skeys').textContent = '…'; $('schange').firstChild.textContent = t('Cancel'); $('schange').blur();
  snote(t('Press the keys you want, for example Ctrl + Shift + E.'));
  waiting = setTimeout(() => snote(t('Nothing yet. If you pressed something, another program is taking it. Try a different one.'), 'bad'), 10000);
};
$('sdone').onclick = close_; $('smem').onclick = () => api().open_fill();

// ---- the page for a new version
let updated = false;
function update(d) {
  const offer = d.state === 'offer'; updated = d.state === 'done';
  $('utitle').textContent = t(offer ? 'ReDrafted {version} is out.' : updated ? 'Updated to {version}.' : 'The update did not finish.', d);
  $('unotes').replaceChildren(...d.notes.map(x => { const li = document.createElement('li'); li.textContent = x; return li; })); $('unotes').hidden = !d.notes.length;
  uline(t(offer ? 'You have {have}. Your keys, notes and shortcut stay as they are.' : updated ? 'Your keys, notes and shortcut are as you left them.' : '{why} You still have {have}.', d), d.state === 'failed');
  $('uyes').textContent = t(offer ? 'Update' : updated ? 'Done' : 'Try again'); $('uyes').disabled = false; $('ulater').hidden = updated; $('usite').hidden = d.state !== 'failed';
}
function uline(s, bad) { $('uline').textContent = s; $('uline').classList.toggle('bad', !!bad); return tall('update'); }
function progress(p) { if (p < 0) { $('ulater').hidden = true; uline(t('Installing. ReDrafted closes and comes back by itself.')); } else uline(t('Downloading… {n}%', { n: p })); }
function notUpdated(why) { $('uyes').disabled = false; $('uyes').textContent = t('Try again'); $('ulater').hidden = $('usite').hidden = false; return uline(why, true); }
$('uyes').onclick = () => { if (updated) return close_(); $('uyes').disabled = true; $('usite').hidden = true; uline(t('Downloading…')); api().update(); };
$('ulater').onclick = close_; $('usite').onclick = () => api().get_update();

// ---- the page to fill the memory from the user's own AI. The lines come from outside, so they only ever go in as text.
function fill(d) {
  const asks = !d.lines; busy = false;
  $('ftitle').textContent = t(asks ? 'Let your AI fill it in.' : 'What should it keep?');
  $('fsteps').hidden = $('fsmall').hidden = !asks; $('flines').hidden = $('fact').hidden = asks; $('fcopy').textContent = t('Copy prompt');
  $('flines').replaceChildren(); $('flines').scrollTop = 0;
  let box = '', list;
  for (const [i, x] of (d.lines || []).entries()) {
    if (x.title !== box) { const g = document.createElement('div'), b = document.createElement('b'); box = x.title; g.className = 'note'; b.textContent = box; g.append(b); list = g; $('flines').append(g); }
    const l = document.createElement('label'), c = document.createElement('input'), own = document.createElement('span');
    c.type = 'checkbox'; c.checked = !x.why; c.value = i; c.onchange = picked; own.textContent = x.text; own.dir = 'auto'; l.append(c, own);
    if (x.why) { const s = document.createElement('small'); s.textContent = x.why; l.append(s); }
    list.append(l);
  }
  fnote(asks ? '' : d.empty.length ? t('Nothing found for: {boxes}.', { boxes: d.empty.join(document.dir === 'rtl' ? '، ' : ', ') }) : '');
  if (!asks) picked();
}
const ticked = () => [...$('flines').querySelectorAll('input:checked')].map(c => +c.value);
function picked() { const n = ticked().length; $('fsave').textContent = t(n === 1 ? 'Add {n} line' : n ? 'Add {n} lines' : 'Add', { n }); $('fsave').disabled = !n; }
function fnote(s, bad) { $('fnote').textContent = s; $('fnote').classList.toggle('bad', !!bad); return tall('fill'); }
$('fcopy').onclick = async () => { const ok = await api().copy_prompt(); $('fcopy').textContent = t(ok ? 'Copied' : 'Try again'); fnote(''); };
$('fpaste').onclick = () => api().read_answer();
document.addEventListener('paste', e => { if (view === 'fill' && !$('fsteps').hidden) { e.preventDefault(); api().read_answer(); } });
$('fsave').onclick = () => { $('fsave').disabled = true; api().save_fill(ticked()); };
$('fback').onclick = $('fhand').onclick = () => api().open_memory();

// ---- the memory page
function memory(d) {
  const was = d.stay ? { typed: $('addtext').value, top: $('notes').scrollTop } : { typed: '', top: 0 };
  memoryOn = d.on; filled(d.filled);
  $('notes').replaceChildren(...d.notes.map(n => {
    const box = document.createElement('div'), b = document.createElement('b'), own = document.createElement('textarea');
    box.className = 'note'; b.textContent = n.title; own.value = own.saved = n.text; own.dataset.id = n.id; way(own); own.rows = 1; own.spellcheck = false; own.placeholder = n.hint || '';
    own.setAttribute('aria-label', n.title); own.oninput = () => { way(own); grow(own); }; own.onblur = () => save(own);
    box.append(b, own); return box;
  }));
  document.querySelectorAll('#notes textarea').forEach(grow);
  keeping = d.keep; kept = d.recent; recentRow();
  $('clear').hidden = !d.recent; $('addtext').value = was.typed; way($('addtext'));
  $('notes').scrollTop = d.added ? 1e6 : was.top;
  memorySwitch();
}
let keeping = false, kept = 0;
function recentRow() {
  $('keep').firstChild.textContent = t(keeping ? 'Turn off' : 'Turn on');
  $('recent').textContent = t(!keeping ? (kept ? 'Off. {n} from before are still on this PC, but not used.' : 'Off, so nothing is kept. Turn it on to keep your last 20 on this PC, so new ones match your wording. They are saved as plain text.')
    : kept ? '{n} kept on this PC. Only related ones go along with a rewrite.' : 'None yet. They are added as you rewrite.', { n: kept });
}
$('keep').onclick = () => { flush(); keeping = !keeping; recentRow(); api().switch_('keep', keeping); };
function filled(n) {
  $('fillrow').firstChild.textContent = t(n === 1 ? '{n} line added from your AI.' : n ? '{n} lines added from your AI.' : 'Your own AI may know this already.', { n });
  $('undofill').hidden = !n; $('openfill').firstChild.textContent = t(n ? 'Fill again' : 'Fill it from your AI');
}
$('openfill').onclick = () => { flush(); api().open_fill(); };
$('undofill').onclick = () => api().undo_fill();
function grow(t) { t.style.height = 'auto'; t.style.height = t.scrollHeight + 'px'; }
function save(t) { if (t.value !== t.saved) { t.saved = t.value; filled(0); api().save_note(t.dataset.id, t.value); } }
function flush() { document.querySelectorAll('#notes textarea').forEach(save); }
function memorySwitch() { $('memswitch').querySelector('i').classList.toggle('on', memoryOn); $('memswitch').querySelector('span').textContent = t(memoryOn ? 'Used in every rewrite. Click to turn it off.' : 'Off. Click to use it in rewrites again.'); }
$('memswitch').onclick = () => { memoryOn = !memoryOn; memorySwitch(); api().switch_('on', memoryOn); };
$('clear').onclick = () => { flush(); api().clear_recent(); };
$('add').onsubmit = e => { e.preventDefault(); const s = $('addtext').value.trim(); if (s) { flush(); api().add_note(s); } };
function ready(name) { const el = { popup: 'ask', result: 'rtext', memory: 'addtext', key: 'kin', start: 'sbox', update: 'uyes', fill: $('fsteps').hidden ? 'fsave' : 'fcopy' }[name]; $(el).focus({ preventScroll: true }); return true; }
