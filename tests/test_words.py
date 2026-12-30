"""Offline tests of the app in Arabic: nothing people see may be left in English, and nothing they or an AI wrote may be touched.
Run:  python tests/test_words.py"""
import ast, glob, html.parser, json, os, pickle, re, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import e, memory
import app, fill, update, win, words
from words import AR, Text, known, say, shown

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = {'ReDrafted', 'Mosallamy', 'Enter', 'Gemini', 'Groq', 'OpenRouter', '×', '1', '2', '3', 'العربية'}      # the same in both languages


def read(*path):
    with open(os.path.join(ROOT, *path), encoding='utf-8') as f: return f.read()


def python_texts():
    out = set()
    for p in glob.glob(os.path.join(ROOT, '*.py')):
        for n in ast.walk(ast.parse(read(p))):
            if isinstance(n, ast.Call) and getattr(n.func, 'id', getattr(n.func, 'attr', '')) == 'say' and n.args:
                parts = [n.args[0]]
                while parts:
                    x = parts.pop()
                    if isinstance(x, ast.IfExp): parts += [x.body, x.orelse]
                    elif isinstance(x, ast.Constant): out.add(x.value)
                    elif not isinstance(x, (ast.Name, ast.Subscript, ast.Attribute)): raise AssertionError(f'{p}:{n.lineno}: say() needs whole texts')
    return out


def page_texts():
    """What is inside t(...) in the page's code, and the texts and labels of the page itself."""
    s, out = read('ui', 'app.js'), set()
    for m in re.finditer(r'(?<![\w.$])t\((?=[^)])', s):
        i, depth = m.end(), 1
        while depth and s[i] != ',' or depth > 1:
            if s[i] in '\'"':
                q, j = s[i], i + 1
                while s[j] != q: j += 1 + (s[j] == '\\')
                if re.search(r'[A-Z ]', s[i + 1:j]): out.add(s[i + 1:j].replace("\\'", "'"))
                i = j
            depth += {'(': 1, ')': -1}.get(s[i], 0); i += 1
            if not depth: break
    class Page(html.parser.HTMLParser):
        quiet = False
        def handle_starttag(self, tag, attrs):
            self.quiet = tag in ('title', 'script')
            out.update(v for k, v in attrs if k in ('placeholder', 'aria-label'))
        def handle_data(self, d): d.strip() and not self.quiet and out.add(' '.join(d.split()))
    Page().feed(read('ui', 'index.html'))
    return out - KEEP


class Table(unittest.TestCase):
    def test_everything_has_its_arabic_and_nothing_is_left_over(self):
        used = python_texts() | page_texts() | setup_texts()
        self.assertEqual(sorted(used - AR.keys()), []); self.assertEqual(sorted(AR.keys() - used), [])

    def test_the_arabic_is_arabic_and_keeps_the_fields(self):
        for en, ar in AR.items():
            if en.strip(): self.assertRegex(ar, '[ء-ي]', en)
            fields = lambda s: sorted(set(re.findall(r'\{\w+\}', s)) - ({'{n}'} if en.count('line') and 'واحد' in AR[en] else set()))
            self.assertEqual(fields(en), fields(ar), en); self.assertNotRegex(ar, '[٠-٩?,;]', en)
            for name in re.findall(r'Ctrl|Shift|Alt\+F4|Gemini|Groq|OpenRouter|ChatGPT|Claude|ReDrafted|REDRAFTED MEMORY|END|Windows', en): self.assertIn(name, ar)

    def test_no_message_is_forgotten(self):
        """Every Problem shown to the user goes through say()."""
        for p in ('app.py', 'engine.py', 'fill.py', 'update.py'):
            self.assertEqual(re.findall(r'(?:Problem|NoKey|Busy)\(f?[\'"].*', read(p)), [], p)
        self.assertEqual(re.findall(r'ValueError\(f?[\'"].*', read('win.py')), [])

    def test_no_text_is_forgotten_in_the_page(self):
        s = re.sub(r'(?m)//.*$', '', read('ui', 'app.js'))
        s = re.sub(r'\bt\([^\n]*', '', re.sub(r"lang === 'ar' \? 'English' : 'العربية'", '', s))      # what is inside t() is checked above
        loose = re.findall(r"(?:textContent|placeholder) = [^;\n]*?['`]([A-Z][^'`]*)|(?:status|snote|knote|fnote|uline)\(['`]([^'`]+)", s)
        self.assertEqual(loose, [])


class Saying(unittest.TestCase):
    def setUp(self): words.use('ar')
    def tearDown(self): words.use('en')

    def test_english_until_it_is_shown(self):
        x = say('Key {n} is added. It steps in when another one stops.', n=2)
        self.assertEqual(f'{x}', 'Key 2 is added. It steps in when another one stops.'); self.assertEqual(json.dumps(say('Names')), '"Names"'); self.assertIn('المفتاح 2', shown(x))
        words.use('en'); self.assertEqual(shown(x), x); self.assertIs(type(shown(x)), str)

    def test_through_an_exception(self):
        try: raise e.Problem(say('Add a key first.'))
        except e.Problem as p: self.assertEqual(shown(str(p)), AR['Add a key first.'])

    def test_put_together(self):
        x = say('Your key ') + say("has used up today's limit.") + say(' Add another key, or try again tomorrow.')
        self.assertEqual(x, "Your key has used up today's limit. Add another key, or try again tomorrow."); self.assertNotRegex(shown(x), '[A-Za-z]')
        self.assertEqual(shown(say('Key {n}: {what}', n=1, what=say('Spending cap reached'))), 'المفتاح 1: بلغ حد الإنفاق')

    def test_latin_values_keep_their_order(self):
        self.assertIn('\u200eCtrl + Shift + E\u200e', shown(say('Another program is using {combo}. Choose another one.', combo='Ctrl + Shift + E')))

    def test_what_people_wrote_is_left_alone(self):
        d = dict(text='Names', list=['Memory', say('Memory')], n=3)
        self.assertEqual(shown(d), dict(text='Names', list=['Memory', 'الذاكرة'], n=3))
        self.assertEqual(shown(known('Names')), 'الأسماء'); self.assertEqual(shown(known('My own box')), 'My own box')

    def test_the_ai_never_gets_the_arabic(self):
        m = memory(); self.assertIn('Names:', m.context(e.BY_ID['rewrite'], 'x', 'a')); m.save(); self.assertNotIn('الأسماء', open(m.path, encoding='utf-8').read())
        m = e.Memory(m.path + '.none'); m.data['notes'][0]['text'] = 'Zed'; self.assertTrue(m.context(e.BY_ID['rewrite'], 'x', 'a').startswith('Names:'))


class Choice(unittest.TestCase):
    def tearDown(self): words.use('en')
    def test_follows_windows_until_somebody_chooses(self):
        self.assertIn(words.windows(), words.LANGS); self.assertEqual(words.use(''), words.windows()); self.assertEqual(words.use('xx'), words.windows()); self.assertEqual(words.use('ar'), 'ar')

    def test_it_is_remembered(self):
        m = memory(); self.assertEqual(m.data['lang'], ''); m.data['lang'] = 'ar'; m.save(); self.assertEqual(e.Memory(m.path).data['lang'], 'ar')
        self.assertEqual(memory(lang='klingon').data['lang'], ''); self.assertEqual(e.Memory(m.path + '.none').data['lang'], '')


class Notes(unittest.TestCase):
    BODY = '**What is new**\n- Translate.\n- Faster.\n\n**الجديد**\n- **ترجمة**.\n- أسرع.\n\n**Install**\n- No.'
    def test_arabic_update_notes(self):
        self.assertEqual(update.bullets(self.BODY), ['Translate.', 'Faster.']); self.assertEqual(update.bullets(self.BODY, 'ar'), ['ترجمة.', 'أسرع.'])
        self.assertEqual(update.bullets('**What is new**\n- Only English.', 'ar'), ['Only English.'])


class Measuring(unittest.TestCase):
    """The page tells the window how high it is."""
    read = staticmethod(lambda n: open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ui', n), encoding='utf-8').read())

    def test_nothing_changes_slowly_with_animations_off(self):
        rule = self.read('style.css').split('prefers-reduced-motion: reduce)')[1]; self.assertIn('transition: none', rule); self.assertNotIn('transition-duration', rule)

    def test_every_height_takes_the_screen_into_account(self):
        js = self.read('app.js'); self.assertEqual(js.count('getBoundingClientRect().height'), 2); self.assertIn('screen.availHeight', js)
        for i in re.findall(r": '(\w+)'", re.search(r'const lists = (.*)', js)[1]): self.assertIn(f'id="{i}"', self.read('index.html'))


class InTheApp(unittest.TestCase):
    def setUp(self):
        a = self.a = app.App(); words.use('en'); a.shown, a.asked = [], []; self.addCleanup(words.use, 'en')
        a.memory = memory(); a.writer.memory = a.memory
        a.show = lambda view, data, near_pointer=False, quiet=False: (setattr(a, 'view', view), a.shown.append((view, shown(data))))
        a.js = lambda name, *args: a.shown.append((name, *shown(args))); a.size = lambda *x: None; a.tray = lambda *x: None; a.has_key = lambda: True
        a.writer.run = lambda option, text, app, around, change, into, mail: a.asked.append((option['id'], text, change, into)) or 'x'
        a.think = lambda ask, then: ask(a.writer)

    def pick(self, text, *what): self.a.text = text; self.a.pick(self.a.turn, *what); return self.a.asked[-1]

    def test_the_switch(self):
        self.assertEqual(self.pick('ابغى الملف', 'professional', '', True), ('professional', 'ابغى الملف', '', 'en')); self.assertEqual(self.pick('Send it', 'custom', 'shorter', True)[-1], 'ar')
        self.assertEqual(self.pick('ابغى الملف', 'professional', '')[-1], ''); self.assertEqual(self.pick('ابغى الملف', 'prompt', '', True)[-1], '')
        self.assertEqual(self.pick('ابغى الملف', 'translate', '')[-1], 'en'); self.assertEqual(self.pick('Send it', 'translate', '', True)[-1], 'ar'); self.assertEqual(self.pick('', 'write', 'a note', True)[-1], '')

    def test_another_go_stays_in_that_language(self):
        self.pick('نص طويل', 'summary', '', True); seen = []; self.a.writer.follow_up = lambda *x: seen.append(x[-1]) or 'y'
        self.a.turns = ['A summary.']; self.a.view = 'result'; self.a.follow(self.a.turn, 'shorter'); self.assertEqual(seen, ['en'])

    def test_choosing_a_language(self):
        self.a.view = 'start'; self.a.open_start(first=True); self.a.set_language('ar')
        self.assertEqual((words.lang, e.Memory(self.a.memory.path).data['lang']), ('ar', 'ar')); self.assertEqual(self.a.shown[-2][:2], ('speak', 'ar')); self.assertEqual((self.a.shown[-1][0], self.a.shown[-1][1]['first']), ('start', True))
        self.assertIn('الذاكرة', [shown(n) for _, n in self.a.items()]); self.assertIn('English', [n for _, n in self.a.items()]); self.assertIn('\u200eCtrl+Space\u200e', shown(self.a.tip()))
        self.a.view = ''; self.a.set_language('en'); self.assertEqual((self.a.shown[-2], self.a.shown[-1][0]), (('speak', 'en', {}), 'memory')); self.a.set_language('klingon'); self.assertEqual(words.lang, 'en')

    def popup(self, text='Send it'):
        """Open the popup the way the shortcut does, with this text selected."""
        a = self.a; a.window = mock.Mock(); a.uia = mock.Mock(element=lambda: None, focused=lambda e: (None, False, None)); a.copied = lambda: text; a.connect = lambda ai: None; a.key_trouble = lambda: ''
        with mock.patch.multiple(app.win, front=lambda: (1, 'x.exe'), released=lambda key: True, title=lambda hwnd: ''): a.open()
        return a

    def test_the_language_in_the_popup(self):
        a = self.popup(); turn = a.turn; self.assertNotIn('stay', a.shown[-1][1]); a.switch('around', True); a.set_language('ar', turn)
        self.assertEqual(a.shown[-2][:2], ('speak', 'ar')); view, d = a.shown[-1]; self.assertEqual((view, a.view, a.turn, a.text), ('popup', 'popup', turn, 'Send it'))
        self.assertEqual((d['stay'], d['around'], d['empty'], d['into']), (True, True, False, 'ar')); self.assertIn('إعادة صياغة', [o['name'] for o in d['options']])
        a.set_language('en', turn); self.assertIn('Rewrite', [o['name'] for o in a.shown[-1][1]['options']])

    def test_an_error_stays_in_the_new_language(self):
        a = self.popup(); a.option = e.BY_ID['rewrite']; a.answered(a.turn, None, say('Something went wrong, so your text was left as it is. Try again.'), False, None, 1); a.set_language('ar', a.turn)
        d = a.shown[-1][1]; self.assertEqual((d['status'], d['bad']), (words.AR['Something went wrong, so your text was left as it is. Try again.'], True))
        self.popup(); self.assertFalse(a.shown[-1][1]['bad'])

    def test_no_page_appears_after_closing_it(self):
        a = self.popup(); turn = a.turn; a.close(); a.set_language('ar', turn); self.assertEqual((words.lang, a.shown[-1][:2], a.view), ('ar', ('speak', 'ar'), ''))

    def test_a_running_rewrite_is_left_alone(self):
        a = self.popup(); a.thinking = True; a.set_language('ar'); self.assertEqual((a.shown[-1][:2], a.view, a.thinking), (('speak', 'ar'), 'popup', True))

    def test_the_language_on_the_memory_page(self):
        a = self.a; a.open_memory(); self.assertFalse(a.shown[-1][1]['stay']); a.set_language('ar', a.turn); self.assertEqual((a.shown[-1][0], a.shown[-1][1]['stay']), ('memory', True))
        for view in ('popup', 'memory', 'key', 'start'): self.assertIn('textlink lang"', re.search(rf'<section id="{view}".*?</section>', read('ui', 'index.html'), re.S)[0], view)

    def test_the_memory_page_in_arabic(self):
        words.use('ar'); self.a.open_memory(); d = self.a.shown[-1][1]; self.assertEqual(d['notes'][0]['title'], 'الأسماء'); self.assertEqual(d['notes'][0]['text'], self.a.memory.data['notes'][0]['text'])


def setup_texts():
    """The setup window has the same table: share/build.py puts it in."""
    s = read('share', 'setup.cs')
    return {json.loads('"' + x + '"') for x in re.findall(r'(?:\bT|new Stop)\("((?:[^"\\]|\\.)*)"', s)}


if __name__ == '__main__':
    unittest.main()
