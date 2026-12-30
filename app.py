"""ReDrafted: select text anywhere, press Ctrl+Space (or the shortcut you chose), pick what to do with it.

Nothing happens until the shortcut is pressed. Start: app.py --open. Stop: app.py --quit, or Exit in the tray menu.
Four threads: the window (pywebview, main), the shortcut and tray (hear), the hands that read and paste (work), and one per request to the AI."""
import ctypes, json, logging, logging.handlers, os, queue, re, subprocess, sys, tempfile, threading, time
from ctypes import wintypes as w

import webview

import engine
import fill
import keyfile
import mail
import translate
import update
import win
import words
from engine import HERE, HINTS, STATE, BY_ID, CUSTOM, OPTIONS, PROVIDERS, WRITE, Gemini, Memory, NoKey, Problem, Writer, arabic_share, mine, plain
from uia import UIA
from win import CTRL, Clipboard, ClipboardBusy, u
from words import Text, known, say, shown

NAME, CLASS, BORN = 'ReDrafted', 'ReDrafted', time.time()
TASK = mine and mine.TASK                                # without a task it starts at sign-in and restarts itself
GET_KEY = dict(gemini='https://aistudio.google.com/apikey', groq='https://console.groq.com/keys', openrouter='https://openrouter.ai/settings/keys')
# What the page offers next to a key that is out, and where that leads.
FIX = {('gemini', 'cap'): (say('Raise cap'), 'https://aistudio.google.com/spend'), ('groq', 'cap'): (say('Billing'), 'https://console.groq.com/settings/billing'),
       ('openrouter', 'cap'): (say('Add credit'), 'https://openrouter.ai/settings/credits'), ('openrouter', 'privacy'): (say('Allow'), 'https://openrouter.ai/settings/privacy')}
STOP = os.path.join(STATE, 'STOP')
WIDTH = dict(popup=304, result=480, memory=420, key=420, start=420, update=420, fill=420)
# Here Ctrl+C may stop a program and a pasted line may run as a command: read what is selected, never press a key.
HANDS_OFF = {'mintty.exe', 'putty.exe', 'code.exe', 'windowsterminal.exe', 'openconsole.exe', 'conhost.exe', 'cmd.exe', 'powershell.exe', 'pwsh.exe'}
# Here "AI prompt" is the one Enter picks. A web chat that is named after its subject only cannot be recognised; key 1 works everywhere.
AI_APPS = {'claude.exe', 'chatgpt.exe', 'copilot.exe', 'm365copilot.exe', 'perplexity.exe', 'codex.exe'}
BROWSERS = mail.BROWSERS
AI_PAGE = re.compile(r'\b(?:Claude|ChatGPT|Gemini|Copilot|Perplexity|DeepSeek|Grok|AI Studio|NotebookLM)\b')
log = logging.getLogger('rewrite')


SHORT = dict(refused=say('Refused, needs a new key'), cap=say('Spending cap reached'), day=say("Today's limit used up"), privacy=say('Free models not allowed yet'))


def is_ai(exe, title):
    return exe in AI_APPS or exe in BROWSERS and bool(AI_PAGE.search(title))


LETTER = re.compile(r"""^\s*(?:(?:hi|hello|hey|dear|good\s+(?:morning|afternoon|evening))\s+(?!claude|chatgpt|chat|gemini|copilot|so\b|can\b|i\b|there\b|the\b)\w+(?:\s+\w+)?\s*[,\n]|dear\s|\w+(?:[ ]\w+){0,2}[,،][ \t]*\n|السلام\s+عليكم|عزيز[يت]|مرحبا|الأخ|الاخ|الأستاذ|الاستاذ)
                    |\n\s*(?:(?:best|kind|warm)\s+)?(?:regards|sincerely|مع\s+(?:التحية|تحيات\w*)|تحياتي)""", re.I | re.X)


def start_over():
    """Something is stuck or broken. With the task, ending is enough. Without it, start a fresh copy, but not again and again."""
    tries = int(os.environ.get('REWRITE_TRY', 0)) + 1 if time.time() - BORN < 600 else 1
    if not TASK and tries <= 3:
        subprocess.Popen([sys.executable, os.path.abspath(__file__)], env={**os.environ, 'REWRITE_TRY': str(tries)}, creationflags=0x08000000)
    elif not TASK:
        u.MessageBoxW(None, shown(say('ReDrafted cannot start on this PC.\n\nThe reason is in {path}', path=os.path.join(STATE, 'rewrite.log'))), NAME, 0x30 | (0x180000 if words.lang in words.RTL else 0))
    os._exit(3)


def without_markdown(s):
    """A result as it should arrive in another program. A table becomes columns separated by tabs."""
    out = []
    for l in s.split('\n'):
        if l.count('|') > 1 and l.strip().startswith('|'):
            if not re.fullmatch(r'[\s|:-]+', l):
                out.append('\t'.join(c.strip() for c in l.strip().strip('|').split('|')))
        else:
            out.append(re.sub(r'^(\s*)[-*]\s+', r'\1• ', re.sub(r'^#{1,6}\s+', '', l)))
    return re.sub(r'\*\*([^*\n]+)\*\*|`([^`\n]+)`', lambda m: m[1] or m[2], '\n'.join(out))


def html_table(s):
    """The first table in a result, in the form Word, Outlook and Excel paste as a real table."""
    rows = [[c.strip() for c in l.strip().strip('|').split('|')] for l in s.split('\n') if l.strip().startswith('|') and not re.fullmatch(r'[\s|:-]+', l)]
    if len(rows) < 2 or any(l.strip() and not l.strip().startswith('|') for l in s.split('\n')):
        return None
    safe = lambda c: re.sub(r'\*\*|`', '', c).replace('&', '&amp;').replace('<', '&lt;')
    body = ''.join('<tr>' + ''.join(f'<{t}>{safe(c)}</{t}>' for c in r) + '</tr>' for r, t in zip(rows, ['th'] + ['td'] * len(rows)))
    start = '<html><body><!--StartFragment-->'
    frag = ('<table border="1" cellspacing="0" cellpadding="6" style="border-collapse:collapse;font-family:Calibri,Arial,sans-serif;font-size:11pt">' + body + '</table>').encode()
    head = 'Version:0.9\r\nStartHTML:{:010}\r\nEndHTML:{:010}\r\nStartFragment:{:010}\r\nEndFragment:{:010}\r\n'
    n = len(head.format(0, 0, 0, 0))
    a, b, end = n + len(start), n + len(start) + len(frag), b'<!--EndFragment--></body></html>'
    return head.format(n, b + len(end), a, b).encode() + start.encode() + frag + end + b'\0'


class Api:
    """What the page may ask for. pywebview shows every public name here to the page, and nothing else."""
    def __init__(self, app): self._app = app
    def pick(self, option, change, other=False): self._app.jobs.put((self._app.pick, self._app.turn, str(option), str(change), bool(other)))
    def follow(self, request): self._app.jobs.put((self._app.follow, self._app.turn, str(request)))
    def insert(self): self._app.jobs.put((self._app.insert, self._app.turn))
    def copy(self): return self._app.copy()
    def close(self): self._app.close()
    def open_memory(self): self._app.jobs.put((self._app.open_memory,))
    def switch_(self, name, on): self._app.jobs.put((self._app.switch, str(name), bool(on)))
    def save_note(self, note, text): self._app.jobs.put((self._app.save_note, str(note), str(text)))
    def add_note(self, text): self._app.jobs.put((self._app.add_note, str(text)))
    def open_fill(self): self._app.jobs.put((self._app.open_fill,))
    def copy_prompt(self): return self._app.clip.put_text(fill.ASK, private=False)
    def read_answer(self): self._app.jobs.put((self._app.read_answer, self._app.turn))
    def save_fill(self, picked): self._app.jobs.put((self._app.save_fill, self._app.turn, [int(i) for i in picked]))
    def undo_fill(self): self._app.jobs.put((self._app.undo_fill,))
    def clear_recent(self): self._app.jobs.put((self._app.clear_recent,))
    def get_key(self, who): GET_KEY.get(str(who)) and os.startfile(GET_KEY[str(who)])
    def fix_key(self, tail): self._app.fix_key(str(tail))
    def open_key(self): self._app.jobs.put((self._app.open_key,))
    def remove_key(self, tail): self._app.jobs.put((self._app.remove_key, self._app.turn, str(tail)))
    def paste_key(self): return keyfile.clean(self._app.clip.text())
    def update(self): self._app.jobs.put((self._app.update, self._app.turn))
    def get_update(self): os.startfile(update.PAGE)
    def set_language(self, name): self._app.jobs.put((self._app.set_language, str(name), self._app.turn))
    def open_start(self): self._app.jobs.put((self._app.open_start,))
    def set_shortcut(self, name): self._app.jobs.put((self._app.set_shortcut, self._app.turn, str(name)))
    def save_key(self, key): self._app.jobs.put((self._app.save_key, self._app.turn, str(key)))


class App:
    def __init__(self):
        self.jobs, self.memory = queue.Queue(), Memory()
        self.writer = Writer(self.memory)
        self.writer.ai.tell = lambda text: self.jobs.put((self.warn, text))
        self.checking = set()                            # keys that are being tried and did not answer yet
        self.form = self.hwnd = None                     # our window; the hidden one for the shortcut and tray
        self.view, self.turn, self.thinking = '', 0, False    # turn goes up when a popup opens or closes: older answers are dropped
        self.target, self.exe, self.element, self.pattern = None, '', None, None
        self.mail = None                                 # in an email program: whether the greeting and the closing are missing
        self.text = self.seen = ''                       # the selected text; the same as Windows describes it
        self.page = {}                                   # what the popup was opened with
        self.editable, self.option, self.turns = False, None, []
        self.ai = False                                  # the popup was opened in an AI app
        self.beat = self.job = 0
        self.news, self.updating = None, False           # a newer version, as update.read() gives it
        self.first = False                               # the page for the shortcut is the one after the first key
        self.into = ''                                   # the language the answer must be in: 'en', 'ar', or '' for that of the text
        self.offered = []                                # the lines from the user's own AI that are on the page now
        words.use(self.memory.data['lang'])
        self.combo = self.memory.data['shortcut']
        try:
            self.keys = win.shortcut(self.combo)
        except ValueError:
            self.combo, self.keys = 'Ctrl+Space', win.shortcut('Ctrl+Space')
        self.working = self.hot = self.icon = self.quitting = False

    # ---- the window

    def js(self, name, *args):
        return self.window.evaluate_js(f"{name}({', '.join(json.dumps(shown(a)) for a in args)})")

    def show(self, view, data, near_pointer=False, quiet=False):
        """quiet: by the clock, and the keyboard stays where it is."""
        height = self.js('show', view, data)
        self.size(view, height, near_pointer, quiet)
        self.view = view
        if quiet:
            return u.ShowWindow(self.form, 4)
        if not u.IsWindowVisible(self.form):
            self.window.show()
        win.bring(self.form)
        self.on_window_thread(self.window.native.browser.webview.Focus)
        self.js('ready', view)

    def size(self, view, height, near_pointer=False, by_the_clock=False):
        k = u.GetDpiForWindow(self.form) / 96
        width, height = round(WIDTH[view] * k), round(height * k)
        r = w.RECT()
        u.GetWindowRect(self.form, ctypes.byref(r))
        x, y = win.by_the_clock(width, height) if by_the_clock else win.beside_pointer(width, height) if near_pointer else win.on_screen(r.left, r.top, width, height)
        u.SetWindowPos(self.form, None, x, y, width, height, 0x14)    # keep the order, do not activate

    def on_window_thread(self, call):
        from System import Action
        self.window.native.Invoke(Action(lambda: (call(), None)[1]))

    def close(self):
        """Close the popup. A rewrite that is still running is dropped, and the text stays as it was."""
        self.turn += 1
        self.view = ''
        self.thinking = False
        self.window.hide()

    # ---- reading the selection (work thread)

    def open(self):
        hwnd, exe = win.front()
        if hwnd == self.form and self.view == 'start':   # pressed to try it: this is the only proof that it gets here
            log.info('%s works', self.combo)
            return self.js('heard')
        if hwnd == self.form:                            # the shortcut again: put it away
            return self.close()
        if self.view:
            self.close()
        if not self.has_key():
            return self.open_key()
        self.turn += 1
        self.target, self.exe, self.text, self.seen, self.editable = hwnd, exe, '', '', False
        self.element = self.pattern = None
        if not win.released(self.keys[1]):
            return
        password, status, sel = False, '', None
        try:
            self.element = self.uia.element()
            self.pattern, password, _ = self.uia.focused(self.element)
            sel = self.uia.selection(self.pattern) if self.pattern and not password else None
            self.seen = sel.text() if sel else ''
            if not sel:                                  # Excel, for one: it cannot say later what is selected either
                self.pattern = None
        except OSError as e:
            log.info('%s does not describe its text: %s', exe, e)
        if password:
            status = say('This is a password box, so nothing is read here.')
            self.element = None                          # nor anything around it
        elif exe in HANDS_OFF:
            self.text = self.seen
        elif self.seen or not sel:
            try:
                self.text = self.copied() or self.seen
            except ClipboardBusy:
                self.text = self.seen
            self.editable = not (sel and self.read_only(sel)) and not (exe == 'excel.exe' and '\t' in self.text)
        else:                                            # only a cursor
            self.editable = not self.read_only(sel)
        empty = not self.text.strip()
        if sel and self.editable and not empty and not status and self.varies(sel):
            status = say('Bold, italic or underline in it will be lost.')
        title = win.title(hwnd)
        into, self.ai, self.mail = translate.other(self.text), is_ai(exe, title), self.missing(sel) if self.editable and not empty and mail.is_mail(exe, title) else None
        self.page = dict(empty=empty, into=into, status=status, bad=bool(status), around=self.memory.data['around'], memory=self.memory.data['on'], keys=self.key_trouble(), last='prompt' if self.ai else 'rewrite',
                         options=[dict(id=o['id'], name=o['name'], hint=(say('to English') if into == 'en' else say('to Arabic')) if o.get('into') else say('as an email') if o.get('reword') and self.mail and self.mail[0] else o.get('hint', ''), window=bool(o.get('window')), key=o.get('key', '')) for o in OPTIONS])
        self.show('popup', self.page, near_pointer=True)
        log.info('opened in %s, %d characters%s', exe, len(self.text), '' if self.editable else ', read only')
        threading.Thread(target=self.connect, args=(self.writer.ai,), daemon=True).start()

    @staticmethod
    def connect(ai):
        """Connect while the user is choosing."""
        try:
            ai.warm()
        except OSError:
            pass                                         # the request itself says so if it cannot connect either

    def missing(self, sel):
        """What the selected part of an email needs to be whole. Looked at here only, nothing of it is sent."""
        before = after = field = ''
        try:
            field = self.uia.name(self.element) if self.element else ''
            before, after = self.uia.sides(self.pattern, sel) if sel and self.pattern else ('', '')
        except OSError as e:
            log.info('could not read what is before and after the text: %s', e)
        return mail.missing(self.text, before, after, field)

    @staticmethod
    def varies(sel):
        try:
            return sel.mixed()
        except OSError:
            return False

    @staticmethod
    def read_only(sel):
        try:
            return sel.readonly()
        except OSError:
            return False

    def copied(self):
        """The selected text by Ctrl+C: Windows' own description of it leaves out blank lines in browsers."""
        saved = self.clip.save()
        before = u.GetClipboardSequenceNumber()
        try:
            return self.clip.copy(0.4)
        finally:
            if u.GetClipboardSequenceNumber() != before:
                self.clip.put(saved)

    # ---- doing what was picked (work thread)

    def pick(self, turn, option, change, other=False):
        if turn != self.turn or self.thinking:
            return
        if option == 'rewrite' and self.ai and self.editable and not other and not LETTER.search(self.text):
            log.info('Rewrite in an AI app, so as a prompt')    # what is typed there is for the AI, unless it is a letter
            option = 'prompt'
        self.option = {'custom': CUSTOM, 'write': WRITE}.get(option) or BY_ID[option]
        if self.option is WRITE:
            self.text_in, change = change, ''
        else:
            self.text_in = self.text
        self.into = translate.other(self.text) if self.option.get('into') or other and self.option is not WRITE and not self.option.get('prompt') else ''
        doing, into, text, exe, element = self.option, self.into, self.text_in, self.exe, self.element if self.memory.data['around'] else None

        letter = self.mail if doing.get('reword') else None

        def ask(writer):
            around = ''
            if element:
                try:
                    around = self.uia.around(element)
                except OSError as e:
                    log.info('could not read around the text: %s', e)
            return writer.run(doing, text, exe, around, change, into, letter)
        self.think(ask, self.picked)

    def think(self, ask, then):
        """Ask the AI on a thread of its own, so the popup can be closed or opened again meanwhile."""
        turn, writer, began = self.turn, self.writer, time.time()
        self.thinking = True

        def run():
            out = trouble = None
            refused = False
            try:
                out = ask(writer)
            except Problem as e:
                trouble, refused = str(e), isinstance(e, NoKey)
            except Exception:
                log.exception('rewriting')
                trouble = say('Something went wrong, so your text was left as it is. Try again.')
            self.jobs.put((self.answered, turn, out, trouble, refused, then, time.time() - began))
        threading.Thread(target=run, daemon=True).start()

    def answered(self, turn, out, trouble, refused, then, took):
        if turn != self.turn:
            return log.info('answer dropped, the popup was closed')
        self.thinking = False
        log.info('%s%s, %.1fs%s', self.option['name'], '' if self.view == 'key' else f' in {self.exe}', took, f': {trouble}' if trouble else '')
        if refused and self.view != 'key':
            return self.open_key(trouble)
        if trouble:
            self.page.update(status=trouble, bad=True)
            return self.size(self.view, self.js('failed', trouble))
        then(out)

    def picked(self, out):
        if not self.option.get('window'):
            if self.editable:
                self.close()
                if self.paste(out):
                    return self.remember(out)
                return self.result(out, say('The selected text changed, so nothing was replaced.'))
            self.remember(out)
            return self.result(out, say("This text can't be edited here, so nothing was replaced."))
        if self.option is WRITE:
            self.remember(out)
        self.result(out)

    def remember(self, out):
        if self.memory.data['on'] and self.memory.data['keep'] and not self.option.get('prompt'):    # how he talks to an AI should not colour an email
            self.memory.remember(out, self.exe, self.option['name'])

    def result(self, out, note=''):
        self.turns = [*self.turns, out] if self.view == 'result' else [out]
        title = {'custom': say('Changed text'), 'write': say('New text')}.get(self.option['id'], self.option['name'])
        self.show('result', dict(title=title, note=note, text=out, rtl=arabic_share(out) > 0.5,
                                 insert=self.editable and not note, replaces=bool(self.text.strip())))

    def follow(self, turn, request):
        if turn != self.turn or self.thinking or not self.turns:
            return
        self.turns = self.turns + [request]
        turns = self.turns

        def then(out):
            self.result(out)
        self.think(lambda writer: writer.follow_up(self.option, self.text_in, turns, self.exe, self.into), then)

    def copy(self):
        return self.view == 'result' and self.put(self.turns[-1 if len(self.turns) % 2 else -2], private=False)

    def put(self, text, private=True):
        table = html_table(text) if self.option.get('window') else None
        out = without_markdown(text) if self.option.get('window') else text
        if not table:
            return self.clip.put_text(out, private)
        return self.clip.put([(self.clip.TEXT, (out.replace('\n', '\r\n') + '\0').encode('utf-16-le')), (self.clip.html, table)])

    def insert(self, turn):
        if turn != self.turn or self.view != 'result':
            return
        out = self.turns[-1 if len(self.turns) % 2 else -2]
        self.close()
        if not self.paste(out):
            self.result(out, say('The place it came from changed. Use Copy, then paste it where you want it.'))

    def paste(self, new):
        """Replace the selected text, keeping the blank space around it, then give the clipboard back. False: nothing was touched."""
        if not win.bring(self.target) or not win.released(self.keys[1]) or not self.still_selected():
            return False
        old = self.text
        lead, tail = old[:len(old) - len(old.lstrip())], old[len(old.rstrip()):] if old.strip() else ''
        try:
            saved = self.clip.save()
        except ClipboardBusy:
            return False
        if not self.put(lead + new + tail):
            return False
        seq = u.GetClipboardSequenceNumber()
        win.press((CTRL, ord('V')))
        time.sleep(0.3)                                  # let the program read the clipboard first
        if self.seen.strip() and plain(new) != plain(old) and self.still_selected(0):
            log.info('the paste did not arrive, trying once more')
            win.press((CTRL, ord('V')))
        time.sleep(0.25)
        if u.GetClipboardSequenceNumber() == seq:
            self.clip.put(saved)
        return True

    def still_selected(self, wait=0.6):
        """The same text is still selected. A program that does not describe its text gets the benefit of the doubt."""
        if not self.pattern:
            return True
        end = time.time() + wait
        while True:
            try:
                now = self.uia.selection(self.pattern)
                if now and now.text() == self.seen:
                    return True
            except OSError:
                return False
            if time.time() > end:
                return False
            time.sleep(0.03)

    # ---- the page for the key (work thread)

    def has_key(self):
        try:
            self.writer.ai.keys or self.writer.ai.load_keys()
        except NoKey:
            return False
        return True

    def key_trouble(self):
        """For the popup: which key is out, or ''."""
        out = [say('Key {n}: {what}', n=i, what=Text(SHORT[s['kind']].lower(), SHORT[s['kind']].ar)) for i, s in enumerate(self.writer.ai.states(), 1) if s['kind'] in SHORT]
        return out[0] if len(out) == 1 else say('{n} keys need a look', n=len(out)) if out else ''

    def open_key(self, note='', good=False):
        self.turn += 1
        have, ai, turn = self.has_key(), self.writer.ai, self.turn
        self.checking = set(ai.keys) if have else set()  # what was true an hour ago may have changed: try each now
        self.show('key', dict(keys=self.key_rows(), note=note, good=good), near_pointer=not self.view)
        for key in list(self.checking):
            threading.Thread(target=lambda key=key: (ai.look(key), self.jobs.put((self.looked, turn, key))), daemon=True).start()

    def key_rows(self):
        ai = self.writer.ai
        return [dict(tail=s['tail'], name=PROVIDERS[s['who']]['name'], fix=FIX.get((s['who'], s['kind']), ('',))[0], bad=s['kind'] in SHORT,
                     text=SHORT.get(s['kind']) or (say('Checking…') if key in self.checking else say('In use') if s['kind'] == 'use' else say('Ready to step in'))) for key, s in zip(ai.keys, ai.states())]

    def fix_key(self, tail):
        for s in self.writer.ai.states():
            if s['tail'] == tail and (s['who'], s['kind']) in FIX:
                return os.startfile(FIX[s['who'], s['kind']][1])

    def looked(self, turn, key):
        if turn == self.turn and self.view == 'key':
            self.checking.discard(key)
            self.size('key', self.js('keyRows', self.key_rows()))

    def remove_key(self, turn, tail):
        ai = self.writer.ai
        keys = [k for k in ai.keys if k[-4:] != tail]
        if turn == self.turn and self.view == 'key' and not self.thinking and keys and len(keys) == len(ai.keys) - 1:
            ai.save_keys(keys)
            self.open_key(say('Removed from this PC.'), good=True)

    def warn(self, text):
        """A Windows notification: a key is out and another one took over. A click on it opens the page for the keys."""
        n = win.NOTIFYICON(size=ctypes.sizeof(win.NOTIFYICON), hwnd=self.hwnd, id=1, flags=0x10, iflags=2)
        n.title, n.info = shown(say('A key needs a look')), shown(text)[:255]
        win.shell.Shell_NotifyIconW(1, ctypes.byref(n))

    def save_key(self, turn, key):
        if turn != self.turn or self.thinking or self.view != 'key':
            return
        key, self.option = keyfile.clean(key), dict(id='key', name=say('New key'))

        def check(_):
            if not key:
                raise Problem(say('That does not look like a key. A key is one long line of letters and numbers, without spaces.'))
            if key in self.writer.ai.keys:
                raise Problem(say('This key is already here.'))
            Gemini().check(key)

        def then(_):
            ai, first = self.writer.ai, not self.writer.ai.keys
            ai.save_keys([*ai.keys, key])
            if first:
                return self.open_start(first=True)
            self.open_key(say('Key {n} is added. It steps in when another one stops.', n=len(ai.keys)), good=True)
        self.think(check, then)

    # ---- the page to try the shortcut and change it (work thread)

    def open_start(self, first=False):
        self.turn += 1
        self.first = first
        self.show('start', dict(first=first, shortcut=self.combo, hot=self.hot, keep=self.memory.data['keep']), near_pointer=not self.view)

    def set_shortcut(self, turn, name):
        """Windows accepts a shortcut even when another program swallows the keys, so the page asks for a press afterwards."""
        if turn != self.turn or self.view != 'start':
            return
        old = self.combo, self.keys
        try:
            self.combo, self.keys = name, win.shortcut(name)
            if not self.rebind():
                raise ValueError(say('Another program already uses {name}. Choose another one.', name=name))
        except ValueError as e:
            self.combo, self.keys = old
            self.rebind()
            return self.size('start', self.js('refused', str(e), self.combo, self.hot))
        self.memory.data['shortcut'] = name
        self.memory.save()
        log.info('shortcut is now %s', name)
        self.tray(1)
        self.size('start', self.js('chosen', name))

    def register(self):
        return bool(u.RegisterHotKey(self.hwnd, 1, self.keys[0] | 0x4000, self.keys[1]))

    def rebind(self):
        """Let go of the old shortcut and take the new one. Only the thread of the hidden window can do that."""
        return bool(u.SendMessageW(self.hwnd, 0x8002, 0, 0))

    # ---- the language (work thread)

    def speak(self):
        """Give the page its texts. English is what is written in it."""
        self.js('speak', words.lang, words.AR if words.lang == 'ar' else {})

    def set_language(self, name, turn=None):
        """turn: of the page it was clicked on. The popup and the memory page stay as they are, in the other language."""
        if name not in words.LANGS:
            return
        self.memory.data['lang'] = words.use(name)
        self.memory.save()
        log.info('language is now %s', name)
        self.speak()
        self.tray(1)
        if turn not in (None, self.turn) or self.view == 'popup' and self.thinking:
            return                                       # closed since the click, or a rewrite is running
        {'start': lambda: self.open_start(first=self.first), 'key': self.open_key, 'memory': lambda: self.open_memory(stay=True),
         'popup': lambda: self.show('popup', {**self.page, 'stay': True, 'around': self.memory.data['around'], 'memory': self.memory.data['on']})}.get(self.view, self.open_main)()

    # ---- the memory page (work thread)

    def open_main(self):
        """The tray icon, or the Start menu while the app is running."""
        self.open_memory() if self.has_key() else self.open_key()

    def open_memory(self, added=False, stay=False):
        self.turn += 1
        d = self.memory.data
        self.show('memory', dict(on=d['on'], keep=d['keep'], notes=[{**n, 'title': known(n['title']), 'hint': HINTS.get(n['id'], '')} for n in d['notes']], recent=len(d['recent']), added=added, stay=stay, filled=self.memory.last if self.memory.before is not None else 0), near_pointer=not self.view)

    def switch(self, name, on):
        if name in ('on', 'around', 'keep'):
            self.memory.data[name] = on
            self.memory.save()

    def save_note(self, note, text):
        self.memory.change(note, text)

    def add_note(self, text):
        self.memory.before = None                        # Undo would take this line away too
        notes = self.memory.data['notes']
        mine = next((n for n in notes if n['id'] == 'added'), None)
        if mine:
            mine['text'] += '\n' + text.strip()
        else:
            notes.append(dict(id='added', title=say('Added by you'), use='any', text=text.strip()))
        self.memory.save()
        self.open_memory(added=True)

    # ---- the page to fill it from the user's own AI (work thread)

    def open_fill(self):
        self.turn += 1
        self.offered = []
        self.show('fill', dict(lines=None), near_pointer=not self.view)

    def read_answer(self, turn):
        if turn != self.turn or self.view != 'fill':
            return
        titles = {n['id']: n['title'] for n in engine.BLANK}
        try:
            found = fill.read(self.clip.text())
            lines = fill.offer(found, self.memory.data['notes'])
            if not lines:
                raise Problem(say('Everything in this answer is already in your memory.'))
        except Problem as e:
            log.info('the answer of their AI was not used')
            return self.size('fill', self.js('fnote', str(e), True))
        log.info('the answer of their AI has %d new lines, %d of them without a tick', len(lines), sum(bool(x['why']) for x in lines))
        self.turn += 1
        self.offered = lines
        self.show('fill', dict(lines=[{**x, 'title': titles[x['box']]} for x in lines], empty=[titles[b] for b, _ in fill.BOXES if not found[b]]))

    def save_fill(self, turn, picked):
        """The page sends numbers, never text: only what was read from the answer can be added."""
        lines = [x for i, x in enumerate(self.offered) if i in picked]
        if turn != self.turn or self.view != 'fill' or not lines:
            return
        self.offered = []
        log.info('%d lines added to the memory', self.memory.add(lines))
        self.open_memory()

    def undo_fill(self):
        self.memory.undo()
        self.open_memory()

    def clear_recent(self):
        self.memory.data['recent'] = []
        self.memory.save()
        if os.path.exists(self.memory.path + '.bak'):    # the backup still holds them
            self.memory.save()
        self.open_memory()

    # ---- new versions (work thread, except for news)

    def look_for_news(self):
        """A minute after the start, then once a day. On a thread of its own."""
        due = time.time() + 60
        while True:
            time.sleep(20)
            if time.time() >= due:
                due = time.time() + 86400
                update.tidy()
                try:
                    self.news = update.latest()
                except Exception as e:                   # no connection, or GitHub is busy
                    log.info('could not look for a new version: %s', e)
                    due = time.time() + 3600
            if self.news:
                self.jobs.put((self.offer,))

    def offer(self, asked=False):
        """Show what is new. Unasked, it waits for a quiet moment, and for three days after Later."""
        if not self.news or self.updating or not asked and (self.view or update.put_off(self.news['version']) or not win.free()):
            return
        self.turn += 1
        update.note(later=[self.news['version'], time.time()])       # closing it any way is the same as Later
        self.show('update', dict(state='offer', version=self.news['version'], have=update.VERSION, notes=self.news['arabic' if words.lang == 'ar' and self.news.get('arabic') else 'notes']), quiet=not asked)

    def update(self, turn):
        if turn != self.turn or self.view != 'update' or self.updating:
            return
        self.updating = True

        def run():
            info, path, trouble = self.news, None, None
            try:
                info = info or update.latest()
                if not info:
                    raise Problem(say('There is no newer version right now.'))
                path = update.download(info, lambda percent: self.jobs.put((self.progress, turn, percent)), lambda: turn != self.turn)
            except Problem as e:
                trouble = str(e)
            except Exception:
                log.exception('updating')
                trouble = say('The download did not work. Check your connection, then try again.')
            self.jobs.put((self.fetched, turn, info, path, trouble))
        threading.Thread(target=run, daemon=True).start()

    def progress(self, turn, percent):
        if turn == self.turn:
            self.js('progress', percent)

    def fetched(self, turn, info, path, trouble):
        if turn != self.turn or trouble:                 # closed meanwhile, or it did not work
            self.updating = False
            return self.not_updated(trouble) if turn == self.turn else None
        self.js('progress', -1)
        log.info('installing %s', info['version'])
        try:
            setup = update.install(path, info['version'])
        except OSError as e:
            log.info('the setup did not start: %s', e)
            self.updating = False
            update.note(went=None)
            return self.not_updated(say('Windows did not let the setup start.'))

        def wait():                                      # when it works, this program is closed before it ends
            if setup and setup.wait():
                self.jobs.put((self.gave_up, turn))
        threading.Thread(target=wait, daemon=True).start()

    def gave_up(self, turn):
        self.updating = False
        update.note(went=None)
        if turn == self.turn:
            self.not_updated(update.reason())

    def not_updated(self, why):
        self.size('update', self.js('notUpdated', why))

    def after_update(self):
        """The first start after an update says how it went."""
        went = update.noted().get('went')
        if not went:
            return
        update.note(went=None)
        done = not update.newer(went, update.VERSION)
        log.info('updated to %s' if done else 'the update to %s did not finish', went)
        self.turn += 1
        self.show('update', dict(state='done' if done else 'failed', version=went, have=update.VERSION, notes=[], why='' if done else update.reason()), quiet=True)

    # ---- running it

    def work(self):
        self.uia = UIA()
        while True:
            job, *args = self.jobs.get()
            self.job, self.working = self.job + 1, True
            try:
                job(*args)
            except Exception:
                if not self.quitting:                    # the page is gone by then
                    log.exception('in %s', getattr(job, '__name__', job))
            self.working = False

    def tip(self):
        return Text(NAME, NAME) + (say('\nSelect text, then {combo}', combo=self.combo) if self.hot else say('\nAnother program is using {combo}', combo=self.combo))

    def tray(self, action):
        n = win.NOTIFYICON(size=ctypes.sizeof(win.NOTIFYICON), hwnd=self.hwnd, id=1, flags=7, cb=0x8001, icon=self.picture)
        n.tip = shown(self.tip())
        return win.shell.Shell_NotifyIconW(action, ctypes.byref(n))

    def items(self):
        news = [(5, say('Update to {version}', version=self.news['version'])), (0, None)] if self.news else []
        return news + [(1, say('Memory')), (3, say('Keys')), (4, say('Shortcut')), (6, 'English' if words.lang == 'ar' else 'العربية'), (0, None), (2, say('Exit (stays off until you open it again)'))]

    def menu(self):
        m, pt = u.CreatePopupMenu(), w.POINT()
        for number, name in self.items():
            u.AppendMenuW(m, 0 if name else 0x800, number, shown(name))
        u.GetCursorPos(ctypes.byref(pt))
        u.SetForegroundWindow(self.hwnd)
        pick = u.TrackPopupMenu(m, 0x100 | 0x20 | (0x8000 if words.lang in words.RTL else 0), pt.x, pt.y, 0, self.hwnd, None)
        u.DestroyMenu(m)
        if pick == 1:
            self.jobs.put((self.open_memory,))
        elif pick == 3:
            self.jobs.put((self.open_key,))
        elif pick == 4:
            self.jobs.put((self.open_start,))
        elif pick == 5:
            self.jobs.put((self.offer, True))
        elif pick == 6:
            self.jobs.put((self.set_language, 'en' if words.lang == 'ar' else 'ar'))
        elif pick == 2:
            open(STOP, 'w').close()
            self.quit()

    def tick(self):
        self.beat += 1
        if self.view == 'popup' and u.IsWindowVisible(self.form):
            front = u.GetForegroundWindow()
            self.away = self.away + 1 if front and front != self.form else 0
            if self.away >= 2:                           # a click somewhere else
                self.view = ''
                threading.Thread(target=self.close, daemon=True).start()
        else:
            self.away = 0
        if self.beat % 20 == 0:                          # put back anything Windows or another program took away
            had = self.hot
            self.hot = self.hot or self.register()
            if self.hot != had:
                log.info('%s ready', self.combo)
                self.tray(1)
            self.icon = self.icon or bool(self.tray(0) or self.tray(1))

    def proc(self, hwnd, msg, wp, lp):
        try:
            if msg == 0x113:
                self.tick()
                return 0
            if msg == 0x312:
                self.jobs.put((self.open,))
                return 0
            if msg == 0x8002:
                u.UnregisterHotKey(self.hwnd, 1)
                self.hot = self.register()
                return int(self.hot)
            if msg == 0x8001:
                if lp == 0x202:
                    self.jobs.put((self.open_main,))
                elif lp == 0x405:                        # a click on the notification
                    self.jobs.put((self.open_key,))
                elif lp == 0x205:
                    self.menu()
                return 0
            if msg == self.taskbar:                      # Explorer restarted: put the icon back
                self.icon = bool(self.tray(0))
            elif msg == 0x10:
                self.quit()
                return 0
        except Exception:
            log.exception('window message %#x', msg)
        return u.DefWindowProcW(hwnd, msg, wp, lp)

    def hear(self, ready):
        """The hidden window that receives the shortcut and the tray icon's clicks."""
        self.away, self.taskbar = 0, u.RegisterWindowMessageW('TaskbarCreated')
        self._proc = win.WNDPROC(self.proc)              # keep a reference, Windows calls it
        wc = win.WNDCLASS(proc=self._proc, inst=win.k32.GetModuleHandleW(None), name=CLASS)
        u.RegisterClassW(ctypes.byref(wc))
        self.hwnd = u.CreateWindowExW(0, CLASS, NAME, 0, 0, 0, 0, 0, None, None, wc.inst, None)
        self.clip = Clipboard(self.hwnd)
        self.picture = u.LoadImageW(None, os.path.join(HERE, 'ui', 'mark.ico'), 1, 0, 0, 0x50)
        self.hot = self.register()
        self.icon = bool(self.tray(0))
        u.SetTimer(self.hwnd, 1, 100, None)
        ready.set()
        msg = w.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u.DispatchMessageW(ctypes.byref(msg))

    def watch(self, every=5):
        """If any part freezes, end the program and start a fresh one."""
        beat = job = None
        frozen = stuck = hung = 0                        # counted in our own steps, so a sleeping PC does not count
        while True:
            time.sleep(every)
            frozen = frozen + 1 if self.beat == beat else 0
            stuck = stuck + 1 if self.working and self.job == job else 0
            hung = hung + 1 if u.IsHungAppWindow(self.form) else 0
            beat, job = self.beat, self.job
            if frozen >= 6 or stuck >= 6 or hung >= 4 or not self.hands.is_alive():
                log.error('frozen (shortcut %s, hands %s, window %s), starting over', frozen, stuck, hung)
                start_over()

    def quit(self):
        if not self.quitting:
            self.quitting = True
            self.tray(2)
            log.info('stopped')
            threading.Thread(target=self.window.destroy, daemon=True).start()
            threading.Timer(4, os._exit, (0,)).start()

    def start(self):
        """Runs once the page has loaded."""
        try:
            if not self.window.events.loaded.wait(40):
                raise TimeoutError('the page did not load')
            native = self.window.native
            self.form = native.Handle.ToInt64()
            u.SetWindowLongPtrW(self.form, -20, u.GetWindowLongPtrW(self.form, -20) & ~0x40000 | 0x80)    # not in the taskbar or Alt+Tab
            for what, value in ((33, 2), (34, 0xBDC8CF)):                                                  # round corners, --line-strong
                win.dwm.DwmSetWindowAttribute(self.form, what, ctypes.byref(ctypes.c_int(value)), 4)

            def guard():
                def closing(_, args):                    # Alt+F4 puts it away; signing out and Exit really close it
                    args.Cancel = not self.quitting and str(args.CloseReason) == 'UserClosing'
                    if args.Cancel:
                        threading.Thread(target=self.close, daemon=True).start()

                def failed(_, args):
                    log.error('the page stopped (%s), starting over', args.ProcessFailedKind)
                    start_over()
                native.FormClosing += closing
                native.browser.webview.CoreWebView2.ProcessFailed += failed
            self.on_window_thread(guard)
            self.speak()
            for _ in range(40):                          # a page is measured to size the window, so its fonts must be there
                if self.window.evaluate_js("[...document.fonts].every(f => f.status === 'loaded' || f.status === 'error')"):
                    break
                time.sleep(0.05)
            ready = threading.Event()
            threading.Thread(target=self.hear, args=(ready,), daemon=True).start()
            ready.wait(10)
            self.hands = threading.Thread(target=self.work, daemon=True)
            self.hands.start()
            threading.Thread(target=self.watch, daemon=True).start()
            log.info('started, %s %s', self.combo, 'ready' if self.hot else 'taken, will keep trying')
            if not self.has_key():
                self.jobs.put((self.open_key,))
            elif update.installed():
                self.jobs.put((self.after_update,))
            if update.installed():
                threading.Thread(target=self.look_for_news, daemon=True).start()
        except Exception:
            log.exception('could not start')
            start_over()

    def run(self):
        webview.settings['DRAG_REGION_DIRECT_TARGET_ONLY'] = True
        page = 'file:///' + os.path.join(HERE, 'ui', 'index.html').replace('\\', '/')
        self.window = webview.create_window(NAME, page, js_api=Api(self), width=304, height=440, hidden=True, frameless=True, easy_drag=False,
                                            on_top=True, background_color='#f7f4f0', text_select=True)
        webview.start(self.start, icon=os.path.join(HERE, 'ui', 'mark.ico'), storage_path=os.path.join(tempfile.gettempdir(), CLASS))


def close_running(wait=10):
    h = u.FindWindowW(CLASS, None)
    if not h:
        return False
    u.PostMessageW(h, 0x10, 0, 0)
    while u.FindWindowW(CLASS, None) and wait > 0:
        time.sleep(0.1)
        wait -= 0.1
    time.sleep(0.5)
    return True


def main():
    if '--quit' in sys.argv:
        open(STOP, 'w').close()
        print('stopped, and it stays off until STOP is deleted' if close_running() else 'was not running')
        return
    h = u.FindWindowW(CLASS, None)
    if '--open' in sys.argv and h:                       # from the Start menu while it runs: show something
        u.PostMessageW(h, 0x8001, 0, 0x202)
        return
    if '--restart' in sys.argv or '--open' in sys.argv:
        if '--restart' in sys.argv:
            close_running()
        if os.path.exists(STOP):
            os.remove(STOP)
        for _ in range(8):                               # the task may need a moment to notice the old one ended
            if u.FindWindowW(CLASS, None):
                return
            if not TASK or subprocess.run(['schtasks', '/run', '/tn', TASK], capture_output=True, creationflags=0x08000000).returncode:
                break                                    # no task: run right here instead
            time.sleep(2)
    if os.path.exists(STOP):
        return
    if 'REWRITE_TRY' in os.environ:                      # the copy that failed needs a moment to end
        time.sleep(2)
    main.mutex = win.k32.CreateMutexW(None, False, CLASS)
    if ctypes.get_last_error() == 183:                   # already running
        return
    h = logging.handlers.RotatingFileHandler(os.path.join(STATE, 'rewrite.log'), maxBytes=300_000, backupCount=1, encoding='utf-8')
    h.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
    log.addHandler(h)
    log.setLevel(logging.INFO)
    try:
        App().run()
    except Exception:
        log.exception('could not start')
    os._exit(0)


if __name__ == '__main__':
    main()
