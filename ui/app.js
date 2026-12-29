document.fonts.forEach(f => f.load());       // now, not when a page first needs them: that page would be measured with the wrong letters
// The views. Python calls show() and failed(); everything else goes to Python through pywebview.api.
const $ = id => document.getElementById(id), api = () => window.pywebview.api;
let view = '', at = 1, busy = false, writing = false, options = [], around = false, memoryOn = true, slow = 0;

function show(name, d) {
  view = name;
  for (const s of document.querySelectorAll('section')) s.hidden = s.id !== name;
  ({ popup, result, memory, key, start, update, fill })[name](d);
  return Math.ceil($(name).getBoundingClientRect().height);
}

// ---- the popup
function popup(d) {
  clearTimeout(slow); busy = false; writing = d.empty; around = d.around; memoryOn = d.memory; options = d.options;
  at = Math.max(0, options.findIndex(o => o.id === d.last));
  $('popup').classList.remove('busy');
  $('ask').value = ''; $('ask').readOnly = false;
  $('ask').placeholder = writing ? 'Say what to write' : 'Or say what to change';
  $('empty').hidden = !writing || !!d.status; $('rows').hidden = writing;
  status(d.status || '', d.bad);
  $('rows').replaceChildren(...options.map((o, i) => {
    const b = document.createElement('button'), n = document.createElement('b');
    n.textContent = i + 1; b.append(n, o.name); b.tabIndex = -1;
    if (o.hint) { const s = document.createElement('small'); s.textContent = o.hint; b.append(s); }
    b.className = 'row' + ((o.window && !(options[i - 1] || {}).window) || (options[i - 1] || {}).id === 'prompt' ? ' split' : '');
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
  $('around').querySelector('span').textContent = 'Read the text around it: ' + (around ? 'on' : 'off');
  $('memdot').classList.toggle('on', memoryOn); $('memtext').textContent = 'Memory: ' + (memoryOn ? 'on' : 'off');
}
function pick(i, change = '') {
  if (busy) return;
  if (!change) mark(i);
  busy = true; $('popup').classList.add('busy'); $('ask').readOnly = true;
  status(writing ? 'Writing…' : change ? 'Changing it…' : options[i].window ? 'Reading it…' : options[i].id === 'prompt' ? 'Making it clearer…' : 'Rewriting…');
  clearTimeout(slow); slow = setTimeout(() => { if (busy && view === 'popup') status('It is slow right now. Still trying…'); }, 5000);
  api().pick(change ? (writing ? 'write' : 'custom') : options[i].id, change);
}
$('around').onclick = () => { around = !around; switches(); api().switch_('around', around); $('ask').focus(); };
$('openmem').onclick = () => api().open_memory();
$('openkeys').onclick = () => api().open_key();

document.addEventListener('keydown', e => {
  if (view === 'start' && recording) return record(e);
  if (e.key === 'Escape') { e.preventDefault(); return close_(); }
  if (view !== 'popup' || busy || e.isComposing) return;
  const typed = $('ask').value.trim(), digit = /^(?:Digit|Numpad)([1-9])$/.exec(e.code);
  if (e.key === 'Enter' && document.activeElement.closest('footer')) return;
  if (e.key === 'Enter') { e.preventDefault(); if (typed) pick(at, typed); else if (!writing) pick(at); }
  else if (writing) return;
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); mark((at + (e.key === 'ArrowDown' ? 1 : options.length - 1)) % options.length); }
  else if (digit && !typed && !e.shiftKey && !e.ctrlKey && !e.altKey && options[digit[1] - 1]) { e.preventDefault(); pick(digit[1] - 1); }
});
function close_() { recording = false; clearTimeout(waiting); flush(); api().close(); }
for (const x of document.querySelectorAll('.x')) x.onclick = close_;

// ---- a result
function result(d) {
  busy = false;
  $('rtitle').textContent = d.title + '.'; $('rnote').textContent = d.note || '';
  $('rtext').replaceChildren(...blocks(d.text)); $('rtext').dir = d.rtl ? 'rtl' : 'ltr'; $('rtext').scrollTop = 0;
  $('copy').textContent = 'Copy'; $('insert').hidden = !d.insert; $('insert').textContent = d.replaces ? 'Replace' : 'Insert';
  $('follow').value = ''; $('follow').disabled = false;
}
$('copy').onclick = async () => { $('copy').textContent = await api().copy() ? 'Copied' : 'Try again'; };
$('insert').onclick = () => api().insert();
$('more').onsubmit = e => {
  e.preventDefault(); const t = $('follow').value.trim();
  if (!t || busy) return;
  busy = true; $('follow').disabled = true; $('rnote').textContent = 'Changing it…'; api().follow(t);
};
function failed(t) {
  busy = false;
  if (view === 'popup') { $('popup').classList.remove('busy'); $('ask').readOnly = false; status(t, true); }
  else if (view === 'key') { knote(t, true); $('ksave').disabled = $('kin').disabled = false; $('kin').select(); }
  else { $('rnote').textContent = t; $('follow').disabled = false; }
  return Math.ceil($(view).getBoundingClientRect().height);
}

// Markdown to elements. Text only ever goes in as text, never as HTML.
function inline(el, s) {
  for (const p of s.split(/(\*\*[^*]+\*\*|`[^`]+`|(?<![\w*])\*[^*\s][^*]*\*(?![\w*]))/)) {
    const m = /^(\*\*|`|\*)(.+)\1$/s.exec(p);
    if (!m) { el.append(p); continue; }
    const t = document.createElement({ '**': 'b', '`': 'code', '*': 'i' }[m[1]]); t.textContent = m[2]; el.append(t);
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
      const t = document.createElement('table'), row = (tag, l) => { const r = t.insertRow(); cells(l).forEach(c => r.append(make(tag, c))); };
      row('th', l); i += 2;
      while (i < lines.length && lines[i].includes('|')) row('td', lines[i++]);
      i--; out.push(t);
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
  $('ktitle').textContent = n > 1 ? 'Your keys.' : n ? 'Your key.' : 'Add your key.';
  $('kwhy').hidden = !n; keyRows(d.keys);
  $('kin').value = ''; $('kin').disabled = $('ksave').disabled = false; $('ksave').textContent = 'Paste';
  knote(d.note || '', !!d.note && !d.good);
}
function keyRows(keys) {
  $('keys').replaceChildren(...keys.map((k, i) => {
    const row = document.createElement('div'), n = document.createElement('b'), t = document.createElement('span'), s = document.createElement('small'), act = document.createElement('div');
    const link = (name, does) => { const b = document.createElement('button'), x = document.createElement('span'); b.className = 'textlink'; x.textContent = name; b.append(x); b.setAttribute('aria-label', `${name}, key ${i + 1}`); b.onclick = () => { if (!busy) does(); }; act.append(b); };
    row.className = 'step'; n.textContent = i + 1; t.textContent = `${k.name}, ends in ${k.tail}`; s.textContent = k.text; s.className = k.bad ? 'bad' : ''; t.append(s);
    if (k.fix) link(k.fix, () => api().fix_key(k.tail));
    if (keys.length > 1) link('Remove', () => api().remove_key(k.tail));
    row.append(n, t, act); return row;
  }));
  return Math.ceil($('key').getBoundingClientRect().height);
}
function knote(t, bad) { $('knote').textContent = t; $('knote').classList.toggle('bad', !!bad); }
for (const b of $('kopen').children) b.onclick = () => api().get_key(b.dataset.who);
$('kin').oninput = () => { $('ksave').textContent = $('kin').value.trim() ? 'Save' : 'Paste'; };
$('kform').onsubmit = async e => {
  e.preventDefault();
  if (busy) return;
  const k = $('kin').value.trim() || await api().paste_key();
  if (!k) return knote('No key copied yet. Copy it first, then press Paste.', true);
  $('kin').value = k; $('ksave').textContent = 'Save'; busy = true; $('kin').disabled = $('ksave').disabled = true;
  knote('Checking it…'); api().save_key(k);
};

// ---- the page to try the shortcut. Another program can take the keys without Windows noticing, so only a press that arrives counts.
let recording = false, waiting = 0, combo = '', held = true;
function start(d) {
  busy = false; $('stitle').textContent = d.first ? 'Ready. Try it once.' : 'Your shortcut.';
  $('sfirst').hidden = $('smem').hidden = !d.first; $('sfirst').lastElementChild.hidden = d.keep;
  held = d.hot; combo = d.shortcut; now();
}
function now() { return held ? tryIt(combo) : refused(`Another program is using ${combo}. Choose another one.`, combo, false); }
function snote(t, how = '') { $('snote').textContent = t; $('snote').className = how; return Math.ceil($('start').getBoundingClientRect().height); }
function keysAre(name) { recording = false; clearTimeout(waiting); combo = name; $('skeys').textContent = name.replaceAll('+', ' + '); $('schange').firstChild.textContent = 'Change'; }
function tryIt(name) {
  keysAre(name);
  waiting = setTimeout(() => snote('If you pressed it and nothing changed here, another program is taking it. Choose Change and pick another one.', 'bad'), 10000);
  return snote('Press it now, to see if it gets here.');
}
function chosen(name) { held = true; return tryIt(name); }
function heard() { keysAre(combo); return snote('It works.', 'ok'); }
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
  clearTimeout(waiting); recording = true; $('skeys').textContent = '…'; $('schange').firstChild.textContent = 'Cancel'; $('schange').blur();
  snote('Press the keys you want, for example Ctrl + Shift + E.');
  waiting = setTimeout(() => snote('Nothing yet. If you pressed something, another program is taking it. Try a different one.', 'bad'), 10000);
};
$('sdone').onclick = close_; $('smem').onclick = () => api().open_fill();

// ---- the page for a new version
let updated = false;
function update(d) {
  const offer = d.state === 'offer'; updated = d.state === 'done';
  $('utitle').textContent = offer ? `ReDrafted ${d.version} is out.` : updated ? `Updated to ${d.version}.` : 'The update did not finish.';
  $('unotes').replaceChildren(...d.notes.map(t => { const li = document.createElement('li'); li.textContent = t; return li; })); $('unotes').hidden = !d.notes.length;
  uline(offer ? `You have ${d.have}. Your keys, notes and shortcut stay as they are.` : updated ? 'Your keys, notes and shortcut are as you left them.' : `${d.why} You still have ${d.have}.`, d.state === 'failed');
  $('uyes').textContent = offer ? 'Update' : updated ? 'Done' : 'Try again'; $('uyes').disabled = false; $('ulater').hidden = updated; $('usite').hidden = d.state !== 'failed';
}
function uline(t, bad) { $('uline').textContent = t; $('uline').classList.toggle('bad', !!bad); return Math.ceil($('update').getBoundingClientRect().height); }
function progress(p) { if (p < 0) { $('ulater').hidden = true; uline('Installing. ReDrafted closes and comes back by itself.'); } else uline(`Downloading… ${p}%`); }
function notUpdated(why) { $('uyes').disabled = false; $('uyes').textContent = 'Try again'; $('ulater').hidden = $('usite').hidden = false; return uline(why, true); }
$('uyes').onclick = () => { if (updated) return close_(); $('uyes').disabled = true; $('usite').hidden = true; uline('Downloading…'); api().update(); };
$('ulater').onclick = close_; $('usite').onclick = () => api().get_update();

// ---- the page to fill the memory from the user's own AI. The lines come from outside, so they only ever go in as text.
function fill(d) {
  const asks = !d.lines; busy = false;
  $('ftitle').textContent = asks ? 'Let your AI fill it in.' : 'What should it keep?';
  $('fsteps').hidden = $('fsmall').hidden = !asks; $('flines').hidden = $('fact').hidden = asks; $('fcopy').textContent = 'Copy prompt';
  $('flines').replaceChildren(); $('flines').scrollTop = 0;
  let box = '', list;
  for (const [i, x] of (d.lines || []).entries()) {
    if (x.title !== box) { const g = document.createElement('div'), b = document.createElement('b'); box = x.title; g.className = 'note'; b.textContent = box; g.append(b); list = g; $('flines').append(g); }
    const l = document.createElement('label'), c = document.createElement('input'), t = document.createElement('span');
    c.type = 'checkbox'; c.checked = !x.why; c.value = i; c.onchange = picked; t.textContent = x.text; t.dir = 'auto'; l.append(c, t);
    if (x.why) { const s = document.createElement('small'); s.textContent = x.why; l.append(s); }
    list.append(l);
  }
  fnote(asks ? '' : d.empty.length ? 'Nothing found for: ' + d.empty.join(', ') + '.' : '');
  if (!asks) picked();
}
const ticked = () => [...$('flines').querySelectorAll('input:checked')].map(c => +c.value);
function picked() { const n = ticked().length; $('fsave').textContent = n ? `Add ${n} ${n === 1 ? 'line' : 'lines'}` : 'Add'; $('fsave').disabled = !n; }
function fnote(t, bad) { $('fnote').textContent = t; $('fnote').classList.toggle('bad', !!bad); return Math.ceil($('fill').getBoundingClientRect().height); }
$('fcopy').onclick = async () => { const ok = await api().copy_prompt(); $('fcopy').textContent = ok ? 'Copied' : 'Try again'; fnote(''); };
$('fpaste').onclick = () => api().read_answer();
document.addEventListener('paste', e => { if (view === 'fill' && !$('fsteps').hidden) { e.preventDefault(); api().read_answer(); } });
$('fsave').onclick = () => { $('fsave').disabled = true; api().save_fill(ticked()); };
$('fback').onclick = $('fhand').onclick = () => api().open_memory();

// ---- the memory page
function memory(d) {
  memoryOn = d.on; filled(d.filled);
  $('notes').replaceChildren(...d.notes.map(n => {
    const box = document.createElement('div'), b = document.createElement('b'), t = document.createElement('textarea');
    box.className = 'note'; b.textContent = n.title; t.value = t.saved = n.text; t.dataset.id = n.id; t.dir = 'auto'; t.rows = 1; t.spellcheck = false; t.placeholder = n.hint || '';
    t.setAttribute('aria-label', n.title); t.oninput = () => grow(t); t.onblur = () => save(t);
    box.append(b, t); return box;
  }));
  document.querySelectorAll('#notes textarea').forEach(grow);
  keeping = d.keep; kept = d.recent; recentRow();
  $('clear').hidden = !d.recent; $('addtext').value = '';
  $('notes').scrollTop = d.added ? 1e6 : 0;
  memorySwitch();
}
let keeping = false, kept = 0;
function recentRow() {
  $('keep').firstChild.textContent = keeping ? 'Turn off' : 'Turn on';
  $('recent').textContent = !keeping ? (kept ? `Off. ${kept} from before are still on this PC, but not used.` : 'Off, so nothing is kept. Turn it on to keep your last 20 on this PC, so new ones match your wording. They are saved as plain text.')
    : kept ? `${kept} kept on this PC. Only related ones go along with a rewrite.` : 'None yet. They are added as you rewrite.';
}
$('keep').onclick = () => { flush(); keeping = !keeping; recentRow(); api().switch_('keep', keeping); };
function filled(n) {
  $('fillrow').firstChild.textContent = n ? `${n} ${n === 1 ? 'line' : 'lines'} added from your AI.` : 'Your own AI may know this already.';
  $('undofill').hidden = !n; $('openfill').firstChild.textContent = n ? 'Fill again' : 'Fill it from your AI';
}
$('openfill').onclick = () => { flush(); api().open_fill(); };
$('undofill').onclick = () => api().undo_fill();
function grow(t) { t.style.height = 'auto'; t.style.height = t.scrollHeight + 'px'; }
function save(t) { if (t.value !== t.saved) { t.saved = t.value; filled(0); api().save_note(t.dataset.id, t.value); } }
function flush() { document.querySelectorAll('#notes textarea').forEach(save); }
function memorySwitch() { $('memswitch').querySelector('i').classList.toggle('on', memoryOn); $('memswitch').querySelector('span').textContent = memoryOn ? 'Used in every rewrite. Click to turn it off.' : 'Off. Click to use it in rewrites again.'; }
$('memswitch').onclick = () => { memoryOn = !memoryOn; memorySwitch(); api().switch_('on', memoryOn); };
$('clear').onclick = () => { flush(); api().clear_recent(); };
$('add').onsubmit = e => { e.preventDefault(); const t = $('addtext').value.trim(); if (t) { flush(); api().add_note(t); } };
function ready(name) { const el = { popup: 'ask', result: 'rtext', memory: 'addtext', key: 'kin', start: 'sbox', update: 'uyes', fill: $('fsteps').hidden ? 'fsave' : 'fcopy' }[name]; $(el).focus({ preventScroll: true }); return true; }
