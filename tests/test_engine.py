"""Offline tests of the memory, the checks on replies, and what happens when Gemini fails.
Run:  python tests/test_engine.py      (no network, no keys pressed, your memory is not touched)"""
import hashlib, http.client, http.server, io, json, os, sys, tempfile, threading, time, unittest
sys.dont_write_bytecode = True
os.environ['REWRITE_STATE'] = STATE = tempfile.mkdtemp(prefix='rw-test-')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine as e
import app
import update
e.log.disabled = True

NOTES = [dict(id='names', title='Names', use='all', text='Northwind, SP Cedar = Star Park Cedar Mall, Nova Harbor, Paylane.'),
         dict(id='people', title='People', use='style', text='Management (Karim, Ada): short.')]
GOOD = (200, {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': 'Fixed text.'}]}}]})
err = lambda code, msg='', **more: (code, {'error': {'message': msg, **more}})


def memory(recent=(), **more):
    path = tempfile.mktemp(dir=STATE)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'on': True, 'around': False, 'notes': NOTES, 'recent': list(recent), **more}, f)
    return e.Memory(path)


class AI:
    """Scripted replies; remembers what was asked."""
    def __init__(self, *replies): self.replies, self.systems, self.turns = list(replies), [], []
    def ask(self, system, turns, models=None, think='minimal', avoid=''):
        self.systems.append(system); self.turns.append(turns)
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


def run(oid, src, *replies, mem=None, **k):
    w = e.Writer(mem or memory(), AI(*replies))
    return w.run(e.BY_ID.get(oid) or e.CUSTOM, src, 'olk.exe', **k), w.ai


class Prompts(unittest.TestCase):
    """Option 1. Each reply here is one Gemini could send; the bad ones must not reach the user."""
    def ask(self, src, *replies, mem=None):
        w = e.Writer(mem or memory(), AI(*replies))
        try: return w.run(e.BY_ID['prompt'], src, 'claude.exe'), w.ai
        except e.Problem as p: return p, w.ai

    def refused(self, src, bad, good):
        out, ai = self.ask(src, bad, good)
        self.assertEqual(out, good); self.assertEqual(len(ai.systems), 2)
        self.assertIn('not good enough', ai.systems[1])

    def test_good_reply_passes_first_time(self):
        out, ai = self.ask('fix the 2 buttons but dont touch the logo', "Fix the 2 buttons, but don't touch the logo.")
        self.assertEqual((out, len(ai.systems)), ("Fix the 2 buttons, but don't touch the logo.", 1))

    def test_lost_dont(self):
        self.refused('clean the folder but dont delete the old reports', 'Clean the folder and delete the old reports.', "Clean the folder, but don't delete the old reports.")

    def test_lost_dont_before_a_word_that_ends_in_nt(self):
        self.refused('dont send the file to the client', 'Send the file to the client.', "Don't send the file to the client.")
        self.assertTrue(e.shifted("Don't send the payment to the client.", 'Send the payment to the client.'))
        self.assertEqual(e.shifted("Don't send it.", 'It cant be sent.'), [])

    def test_one_of_two_donts_lost(self):
        self.refused('fix it but dont push it and dont touch the logo', "Fix it, but don't push it.", "Fix it, but don't push it and don't touch the logo.")

    def test_lost_dont_in_arabic(self):
        self.refused('رتب الملفات بس لا تحذف شي', 'رتب الملفات واحذف شي.', 'رتب الملفات، بس لا تحذف شي.')

    def test_changed_or_lost_number(self):
        self.refused('send it to 25 people before 8', 'Send it to 35 people before 8.', 'Send it to 25 people before 8.')
        self.refused('make 3 versions of the page', 'Make versions of the page.', 'Make 3 versions of the page.')

    def test_invented_requirements(self):
        self.refused('make a page for the staff rota', 'Create a comprehensive, user-friendly page for the staff rota. Ensure it is responsive, secure, fast, accessible and easy to maintain, with filters, search, export and a clear layout.', 'Make a page for the staff rota.')
        self.refused('make a page for the staff rota', 'You are an expert designer. Make a page for the staff rota.', 'Make a page for the staff rota.')

    def test_should_is_not_must(self):
        self.refused('the button should be on the left', 'The button must be on the left.', 'The button should be on the left.')

    def test_only_and_doubt_stay(self):
        self.refused('check only the payment part', 'Check the payment part.', 'Check only the payment part.')
        self.refused('maybe the cable is broken check it', 'The cable is broken. Check it.', 'Maybe the cable is broken. Check it.')

    def test_question_stays_a_question(self):
        self.refused('why is it slow on the phone ?', 'Fix the slow speed on the phone.', 'Why is it slow on the phone?')

    def test_answer_instead_of_prompt(self):
        self.refused('whats a webhook', 'A webhook is a way for one program to tell another that something happened, by sending a small message to an address the other one listens to, as soon as it happens.', "What's a webhook?")

    def test_exact_things(self):
        self.refused('/code-review only the payment part', 'Run /code-review on only the payment part.', '/code-review only the payment part.')
        self.refused('rename load_user in users.py', 'Rename loadUser in users.py.', 'Rename load_user in users.py.')
        self.refused('open https://a.com/x?id=7 and check it', 'Open https://a.com/x and check it.', 'Open https://a.com/x?id=7 and check it.')

    def test_name_from_memory(self):
        self.refused('check if the cards synced', 'Check if the Paylane cards synced.', 'Check if the cards synced.')

    def test_arabic_word_swapped(self):
        self.refused('انا مب فني فاشرح لي', 'أنا لست تقنياً، فاشرح لي.', 'أنا مب فني، فاشرح لي.')
        self.assertEqual(self.ask('ابي صفحه للموظفين و قولي ليش', 'أبي صفحة للموظفين، وقولي ليش.')[1].systems.__len__(), 1)

    def test_i_want_in_dialect(self):
        self.assertEqual(self.ask('ابغى صفحه للموظفين', 'أبا صفحة للموظفين.')[0], 'أبغى صفحة للموظفين.')
        self.assertEqual(e.keep_greeting('زرت ابا محمد', 'زرت أبا محمد'), 'زرت أبا محمد')

    LOG = 'why this error\nTraceback (most recent call last):\n  File "a.py", line 3\n    x = [1, 2\nSyntaxEror: bad  input'

    def test_pasted_lines_come_back_untouched(self):
        out, ai = self.ask(self.LOG, 'Why does this error happen?\n[[2-5]]')
        self.assertEqual(out, 'Why does this error happen?\n\n' + self.LOG.split('\n', 1)[1])
        self.assertIn('2| Traceback', ai.turns[0][0])

    def test_pasted_lines_that_do_not_exist(self):
        good = 'Why does this error happen?\n[[2-5]]'
        self.assertIn('SyntaxEror', self.ask(self.LOG, 'Why this error?\n[[2-9]]', good)[0])

    def test_pasted_lines_inside_a_sentence(self):
        self.assertTrue(self.ask(self.LOG, 'Why does [[2-5]] happen?', 'Why does this happen?\n[[2-5]]')[0].startswith('Why does this happen?\n\nTraceback'))

    def test_code_keeps_its_fence(self):
        src = 'make this faster\n```python\nfor x in y:\n    go(x)\n```'
        self.assertEqual(self.ask(src, 'Make this faster.\n[[3-4]]')[0], 'Make this faster.\n\n```python\nfor x in y:\n    go(x)\n```')

    def test_nothing_safe_leaves_the_text_alone(self):
        out, ai = self.ask('clean the folder but dont delete the reports', 'Clean the folder and delete the reports.')
        self.assertIsInstance(out, e.Problem); self.assertEqual(len(ai.systems), 3); self.assertIn('left as it is', str(out))
        self.assertIn('stay close to the writer', ai.systems[2])

    def test_small_doubt_twice_gives_the_better_one(self):
        out, ai = self.ask('check only the first page', 'Check comprehensively the page.', 'Check the first page.')
        self.assertEqual((out, len(ai.systems)), ('Check the first page.', 2))

    def test_what_goes_along(self):
        m = memory(); m.data['notes'].append(dict(id='prompts', title='AI', use='prompt', text='Projects (Atlas).'))
        ai = self.ask('fix it too', 'Fix it too.', mem=m)[1]
        for part, there in (('Northwind', True), ('Projects (Atlas)', True), ('Karim', False)): (self.assertIn if there else self.assertNotIn)(part, ai.systems[0])
        self.assertNotIn('Projects', run('rewrite', 'helo there my friend', 'Hello there, my friend', mem=m)[1].systems[0])


class WhichRowEnterPicks(unittest.TestCase):
    def test_ai_apps(self):
        for exe, title, ai in (('claude.exe', 'Claude', True), ('chrome.exe', 'ChatGPT - Google Chrome', True), ('msedge.exe', 'Trip - Claude - Microsoft Edge', True),
                               ('chrome.exe', 'Inbox - Gmail - Google Chrome', False), ('olk.exe', 'Claude invoice - Outlook', False), ('winword.exe', 'ChatGPT notes - Word', False)):
            self.assertEqual(app.is_ai(exe, title), ai, title)


class MemoryIsUsed(unittest.TestCase):
    def test_goes_along_with_every_rewrite(self):
        old = dict(at=time.time(), app='olk.exe', option='Rewrite', text='Kindly confirm the padding delivery for the climbing wall.')
        _, ai = run('rewrite', 'is the climbing wall delivery ok', 'Is the climbing wall delivery OK?', mem=memory([old]))
        for part in ('Northwind', 'Management (Karim, Ada)', 'Kindly confirm the padding delivery'):
            self.assertIn(part, ai.systems[0])

    def test_proofreading_gets_names_only(self):
        _, ai = run('proofread', 'helo there my friend', 'Hello there, my friend')
        self.assertIn('Northwind', ai.systems[0]); self.assertNotIn('Karim', ai.systems[0])

    def test_off_means_off(self):
        _, ai = run('rewrite', 'helo there my friend', 'Hello there, my friend', mem=memory(on=False))
        self.assertNotIn('Northwind', ai.systems[0])

    def test_unrelated_rewrites_stay_out(self):
        m, now = memory(), time.time()
        m.data['recent'] = [dict(at=now, app='olk.exe', text='The coffee machine needs a filter.'), dict(at=now - 9999, app='olk.exe', text='Send the climbing wall invoice today please.'),
                            dict(at=now, app='word', text='Please send this with the best regards team.')]
        self.assertEqual(m.related('where is the climbing wall padding', 'olk.exe'), ['Send the climbing wall invoice today please.'])
        self.assertEqual(m.related('please send this today with regards', 'olk.exe'), [])

    def test_text_around_only_when_given(self):
        self.assertNotIn('<around>', run('rewrite', 'helo there my friend', 'Hello there, my friend')[1].systems[0])
        self.assertIn('<around>From: Sam', run('rewrite', 'helo there my friend', 'Hello there, my friend', around='From: Sam')[1].systems[0])


class MemoryNeverLeaks(unittest.TestCase):
    def test_taken_name_is_thrown_away(self):
        out, ai = run('rewrite', 'the machine are late', 'Hi Karim, the machine is late.', 'The machine is late.')
        self.assertEqual(out, 'The machine is late.'); self.assertIn('Karim', ai.systems[1].split('not in the text')[-1])

    def test_last_try_has_no_memory(self):
        out, ai = run('rewrite', 'the machine are late', 'Karim, it is late.', 'Ada, it is late.', 'The machine is late.')
        self.assertEqual(out, 'The machine is late.'); self.assertNotIn('Northwind', ai.systems[2])

    def test_added(self):
        n = memory().names()
        for src, out, taken in (('hi karem it is late', 'Hi Karim, it is late.', False), ('the slide in sp cedar', 'The slide at Star Park Cedar Mall', False),
                                ('the nova machine', 'The Nova Harbor machine', True), ('in نوفا هاربر', 'في Nova Harbor', True), ('moved to 25 december', 'Moved to 25 December 2024.', True),
                                ('meet at 11', 'Meet at 11:00.', False), ('it is 13800 sar', 'It is SAR 13,800.00.', False), ('twenty five machines', '25 machines', False),
                                ('about 5k sar', 'About SAR 5,000', False), ('in the hall', 'In the hall at 10', True)):
            with self.subTest(src): self.assertEqual(bool(e.added(src, out, n)), taken)

    def test_no_usable_reply_leaves_text_alone(self):
        with self.assertRaises(e.Problem): run('rewrite', 'we sold 1250 today', 'We sold 1520 today.')


class Replies(unittest.TestCase):
    def test_facts_survive(self):
        for src, out, good in (('we sold 1245300 SAR', 'We sold SAR 1,245,300.', True), ('we sold 1,245,300 SAR', 'We sold 1,254,300 SAR.', False), ('at 10.30 tomorow', 'At 10:30 tomorrow.', True),
                               ('الايراد ١٢٥٠ ريال', 'الإيراد 1250 ريال', True), ('see https://a.com/b?x=1 its good', "See https://a.com/b. It's good.", False),
                               ('send it to omar@example.com plz', 'Please send it to omar@example.com.', True), ('hello how is you', 'مرحبا كيف حالك', False), ('hello how is you', '', False)):
            with self.subTest(src): self.assertEqual(e.sane(e.BY_ID['rewrite'], src, out), good)

    def test_paragraphs_stay(self):
        self.assertEqual(run('rewrite', 'one thing are here\n\ntwo things is here', 'One thing is here and two things are here.', 'One thing is here.', 'Two things are here.')[0],
                         'One thing is here.\n\nTwo things are here.')

    def test_greeting_and_sign_off(self):
        self.assertEqual(run('rewrite', 'السلام عليكم امس شيكنا', 'وعليكم السلام، أمس شيكنا')[0], 'السلام عليكم، أمس شيكنا')
        self.assertEqual(run('rewrite', 'send me the file today', 'Send me the file today.\n\nBest regards,')[0], 'Send me the file today.')
        self.assertIn('Regards', run('rewrite', 'send me the file today\n\nregards', 'Send me the file today.\n\nRegards')[0])

    def test_digits_stay_as_typed(self):
        self.assertEqual(run('proofread', 'امس كان فيه 3 موظفين', 'أمس كان فيه ٣ موظفين')[0], 'أمس كان فيه 3 موظفين')
        self.assertEqual(run('proofread', 'امس كان فيه ٣ موظفين', 'أمس كان فيه ٣ موظفين')[0], 'أمس كان فيه ٣ موظفين')

    def test_custom_may_translate(self):
        self.assertEqual(run('custom', 'good morning', 'صباح الخير', change='translate to Arabic')[0], 'صباح الخير')

    def test_too_much_or_nothing(self):
        for t in ('', '  \n ', 'x' * 20000):
            with self.assertRaises(e.Problem): run('rewrite', t, 'x')


class ReallyRewritten(unittest.TestCase):
    """Rewrite, Friendly and Professional must change the wording. A model likes to give the same text back."""
    MAIL = 'Kindly check these primary designs for the new cafe and share your comments on what to improve.'
    NEW = 'Please review the first designs for the new cafe and tell us what you would improve.'

    def test_nearly_the_same_is_asked_again(self):
        for oid in ('rewrite', 'friendly', 'professional'):
            new = self.NEW.replace('Please review', 'Could you review') if oid == 'friendly' else self.NEW
            out, ai = run(oid, self.MAIL, self.MAIL.replace('primary', 'preliminary'), new)
            self.assertEqual((out, len(ai.systems)), (new, 2)); self.assertIn('nearly the same', ai.systems[1])

    def test_proofread_may_change_nothing(self):
        self.assertEqual(len(run('proofread', self.MAIL, self.MAIL)[1].systems), 1)

    def test_a_word_in_a_foreign_script_is_asked_again(self):
        """Some free models drop a Russian or Chinese word into Arabic."""
        src, bad, good = 'شيك على النسخة حق امس اذا ما اشتغلت شغلها مره ثانيه', 'شيك على резерв النسخة حق أمس، وإذا ما اشتغلت شغلها مرة ثانية.', 'شيك على النسخة حق أمس، وإذا ما اشتغلت شغلها مرة ثانية.'
        for oid in ('prompt', 'proofread'):
            out, ai = run(oid, src, bad, good); self.assertEqual(out, good); self.assertIn('резерв', ai.systems[1])
        with self.assertRaises(e.Problem): run('prompt', src, bad, bad, bad)

    def test_a_foreign_script_the_writer_used_may_stay(self):
        src = 'please ask the supplier what резерв means in the contract'
        self.assertEqual(len(run('proofread', src, 'Please ask the supplier what резерв means in the contract.')[1].systems), 1)

    def test_a_short_text_may_stay(self):
        self.assertEqual(len(run('rewrite', 'see you on sunday', 'See you on Sunday.')[1].systems), 1)

    def test_same_every_time_gives_the_most_changed_safe_one(self):
        a, b = self.MAIL.replace('primary', 'first'), self.MAIL.replace('Kindly check', 'Please check')
        self.assertIn(run('rewrite', self.MAIL, self.MAIL, a, b)[0], (a, b))
        self.assertEqual(run('rewrite', self.MAIL, a, '', '')[0], a)

    def test_lost_limit_or_day_is_asked_again(self):
        src, good = 'please send the invoices before thursday but dont send the old ones to the bank', "Send the invoices before Thursday, but don't send the bank the old ones."
        for bad in ('Send the invoices soon and do not include the old ones for the bank.', 'Send the invoices before Thursday, with the old ones for the bank.'):
            self.assertEqual(run('rewrite', src, bad, good)[0], good)

    def test_invented_hurry_is_asked_again(self):
        good = 'Could you send us the new price list for the games?'
        self.assertEqual(run('rewrite', 'can you send to us the price list of the games the new one', 'Send us the new price list for the games as soon as possible.', good)[0], good)
        self.assertEqual(run('rewrite', 'نامل منكم ارسال عرض السعر الخاص بالالعاب الجديده', 'نأمل إرسال عرض سعر الألعاب الجديدة في أسرع وقت.', 'نرجو إرسال عرض سعر الألعاب الجديدة.')[0], 'نرجو إرسال عرض سعر الألعاب الجديدة.')

    def test_own_last_rewrite_is_not_the_example(self):
        now, other = time.time(), 'The designs for the new cafe are with the printer.'
        m = memory([dict(at=now, app='olk.exe', text=self.MAIL), dict(at=now, app='olk.exe', text='Hi Omar,\n\n' + self.MAIL), dict(at=now, app='olk.exe', text=other)])
        self.assertEqual(m.related(self.MAIL, 'olk.exe'), [other])

    def test_arabic_word_for_english(self):
        self.assertEqual(e.keep_greeting('بالعربي و الانجليزي', 'بالعربي والإنكليزي'), 'بالعربي والإنجليزي')

    def test_prompt_message_does_not_come_back_twice(self):
        src = 'Hi Sam,\n\nkindly check the designs and tell me what to improve.\nthey go to the printer today\n\nRegards'
        good = 'Hi Sam,\n\nCheck the designs and tell me what to improve. They go to the printer today.\n\nRegards'
        w = e.Writer(memory(), AI('Check the designs and tell me what to improve.\n[[1-6]]', good)); self.assertEqual(w.run(e.BY_ID['prompt'], src), good)

    def test_prompt_greeting_stays(self):
        good = 'السلام عليكم، أبغى أعرف كيف أربط الطابعة.'
        w = e.Writer(memory(), AI('أبغى أعرف كيف أربط الطابعة.', good)); self.assertEqual(w.run(e.BY_ID['prompt'], 'السلام عليكم ابغى اعرف كيف اربط الطابعه'), good)

    def test_prompt_clear_message_is_not_asked_again(self):
        for src in ('Compare the 2 offers and tell me which one is better. Price is not everything.', 'رتب الملفات حسب التاريخ في المجلد الجديد وبعدها أرسل لي قائمة فيها كل الملفات القديمة اللي لقيتها مكررة وحجم كل ملف منها'):
            w = e.Writer(memory(), AI(src)); w.run(e.BY_ID['prompt'], src); self.assertEqual(len(w.ai.systems), 1)

    def test_short_form_stays_short(self):
        for src, out, want in (('the designs for the NOVA J.V. are ready', 'The Nova Jade Valley designs are ready.', 'The Nova J.V. designs are ready.'), ('the AC is off', 'The Air Conditioning is off.', 'The AC is off.'),
                               ('the JV and Jade Valley', 'Jade Valley and the JV', 'Jade Valley and the JV'), ('ask Jack Varley', 'Ask Jack Varley.', 'Ask Jack Varley.')):
            self.assertEqual(e.keep_short(src, out), want)

    def test_line_keeps_its_ending(self):
        self.assertEqual(e.keep_endings('hi Omar,\n\nsend me the file.', 'Hi Omar\n\nCould you send me the file'), 'Hi Omar,\n\nCould you send me the file?')
        self.assertEqual(e.keep_endings('send me the file.\nthanks', 'Send me the file\nThanks'), 'Send me the file.\nThanks')
        self.assertEqual(e.keep_endings('one.\ntwo.', 'One and two'), 'One and two')

    def test_prompt_polite_request_may_become_an_instruction(self):
        src = "The app is not working well, it barely changes the sentences. Could you check what's wrong?"
        new = "Check what's wrong with the app: it barely changes the sentences."
        w = e.Writer(memory(), AI(new)); self.assertEqual(w.run(e.BY_ID['prompt'], src), new); self.assertEqual(len(w.ai.systems), 1)

    def test_prompt_complaint_does_not_excuse_a_lost_dont(self):
        hard, soft = e.prompts.problems("the app is not working well , fix it but dont touch the logo", 'Fix the app, it works badly. Change the logo.')
        self.assertTrue(hard)

    def test_prompt_nearly_the_same_is_asked_again(self):
        src = 'i was thinking that the page for the staff is a bit slow when they open it in the morning so can you look at it'
        new = 'The staff page is a bit slow when they open it in the morning, I think. Look at it.'
        w = e.Writer(memory(), AI(src.capitalize() + '.', new)); self.assertEqual(w.run(e.BY_ID['prompt'], src), new)
        self.assertIn('nearly the same', w.ai.systems[1])

    def test_prompt_small_doubt_beats_the_careful_try(self):
        src, near = 'fix the login page on the phone but dont touch the logo and check only the first page', "Fix the phone login page and check the first page. Don't touch the logo."
        w = e.Writer(memory(), AI('Fix the login page and the logo.', near, src)); self.assertEqual(w.run(e.BY_ID['prompt'], src), near)


class Pasting(unittest.TestCase):
    TABLE = '| Site | Sold |\n| :--- | ---: |\n| **SP Cedar** | 80 |\n| A & <b> | 5 |'

    def test_without_markdown(self):
        self.assertEqual(app.without_markdown('## Points\n- **One** thing\n* two `x`\n1. three\na * b * c'), 'Points\n• One thing\n• two x\n1. three\na * b * c')
        self.assertEqual(app.without_markdown(self.TABLE), 'Site\tSold\nSP Cedar\t80\nA & <b>\t5')

    def test_table_offsets(self):
        raw = app.html_table(self.TABLE)
        at = {k: int(v) for k, v in __import__('re').findall(r'(\w+):(\d{10})', raw.decode())}
        frag = raw[at['StartFragment']:at['EndFragment']].decode()
        self.assertTrue(frag.startswith('<table') and frag.endswith('</table>') and raw[at['StartHTML']:].startswith(b'<html>') and raw[:at['EndHTML']].endswith(b'</html>'))
        self.assertIn('<td>A &amp; &lt;b></td>', frag)
        self.assertIsNone(app.html_table('Here it is:\n' + self.TABLE))


class MemoryFile(unittest.TestCase):
    def test_keeps_the_last_20(self):
        m = memory()
        for i in range(30): m.remember(f'text {i}', 'olk.exe', 'Rewrite')
        self.assertEqual([len(e.Memory(m.path).data['recent']), m.data['recent'][0]['text']], [20, 'text 10'])

    def test_damaged_file_uses_the_backup(self):
        m = memory(); m.save(); m.save()
        for bad in ('', '{"on": tr', '[]', '{"notes": 5}', '\x00\x00'):
            with open(m.path, 'w') as f: f.write(bad)
            self.assertEqual(len(e.Memory(m.path).data['notes']), 3, bad)      # and the box for languages

    def test_missing_file_still_works(self):
        self.assertEqual(run('rewrite', 'helo there my friend', 'Hello there, my friend', mem=e.Memory(os.path.join(STATE, 'none.json')))[0], 'Hello there, my friend')


class FilledFromTheirAI(unittest.TestCase):
    LINES = [dict(box='names', text='Zed'), dict(box='names', text='ACT = Acme Trading'), dict(box='style', text='Short'), dict(box='style', text='Request first'), dict(box='people', text='Tom: brief')]

    def test_the_arabic_box_becomes_languages(self):
        m = memory(); m.data['notes'] = [dict(id='arabic', title='Arabic', use='style', text='Formal.'), dict(id='prompts', title='AI', use='prompt', text='')]; m.save()
        for _ in range(2):
            m = e.Memory(m.path); self.assertEqual([(n['id'], n['title'], n['text']) for n in m.data['notes']], [('languages', 'Languages', 'Arabic: Formal.'), ('prompts', 'AI', '')]); m.save()

    def test_a_memory_without_it_gets_a_blank_one(self):
        m = memory(); m.data['notes'] = [n for n in m.data['notes'] if n['id'] != 'languages'] + [dict(id='prompts', title='AI', use='prompt', text='x')]; m.save()
        self.assertEqual([n['id'] for n in e.Memory(m.path).data['notes']], ['names', 'people', 'languages', 'prompts'])

    def test_lines_go_behind_what_is_there(self):
        m = memory(); self.assertEqual(m.add(self.LINES), 5); at = {n['id']: n['text'] for n in e.Memory(m.path).data['notes']}
        self.assertEqual(at['names'], NOTES[0]['text'] + '\nZed, ACT = Acme Trading'); self.assertEqual(at['people'], NOTES[1]['text'] + '\nTom: brief'); self.assertEqual(at['style'], 'Short\nRequest first')
        self.assertEqual({'Zed', 'Acme', 'Trading', 'Northwind'} - m.names().keys(), set()); self.assertIn('Request first', m.context(e.BY_ID['rewrite'], 'x', ''))

    def test_undo_brings_back_the_notes_only(self):
        m = memory(); before = [dict(n) for n in m.data['notes']]; m.add(self.LINES); m.data['shortcut'] = 'F9'; m.remember('text', 'a', 'Rewrite')
        self.assertTrue(m.undo()); again = e.Memory(m.path); self.assertEqual(again.data['notes'], before)
        self.assertEqual((again.data['shortcut'], len(again.data['recent'])), ('F9', 1)); self.assertFalse(m.undo())

    def test_an_edit_ends_undo(self):
        m = memory(); m.add(self.LINES); m.change('people', next(n['text'] for n in m.data['notes'] if n['id'] == 'people')); self.assertIsNotNone(m.before)      # only looked at
        m.change('people', 'Mine'); self.assertFalse(m.undo()); self.assertIn('Mine', str(e.Memory(m.path).data['notes']))

    def test_adding_nothing_changes_nothing(self):
        m = memory(); m.add(self.LINES); m.add([]); self.assertEqual(m.last, 5); self.assertIsNotNone(m.before)

    def test_small_words_in_a_name_are_not_names(self):
        m = memory(); m.add([dict(box='names', text='The Acme Group')]); self.assertNotIn('The', m.names()); self.assertIn('Acme', m.names())


class TheKey(unittest.TestCase):
    def test_saved_key_is_encrypted_and_comes_back(self):
        path = os.path.join(STATE, 'k'); e.keyfile.save(path, 'AIzaTEST-only_1234567890abcdefghijkl')
        self.assertEqual(e.keyfile.load(path), 'AIzaTEST-only_1234567890abcdefghijkl')
        with open(path, 'rb') as f: self.assertNotIn(b'AIzaTEST', f.read())
        with open(path, 'wb') as f: f.write(b'damaged')
        self.assertEqual((e.keyfile.load(path), e.keyfile.load(path + 'none')), ('', ''))

    def test_only_a_key_is_taken_from_the_clipboard(self):
        self.assertEqual(e.keyfile.clean(' "AIzaTEST-only_1234567890abcdefghijkl"\r\n'), 'AIzaTEST-only_1234567890abcdefghijkl')
        for t in ('', None, 'my private note about the salary review', 'https://aistudio.google.com/apikey?project=12345678901234', 'short'): self.assertEqual(e.keyfile.clean(t), '')

    def test_no_key(self):
        real, e.mine, file, e.KEY_FILE = e.mine, None, e.KEY_FILE, os.path.join(STATE, 'none')
        try:
            with self.assertRaises(e.NoKey): e.Gemini().ask('', ['x'])
        finally: e.mine, e.KEY_FILE = real, file

    def test_checking_a_key(self):
        def check(*replies):
            g, left = e.Gemini(), list(replies); g.post = lambda *a: left.pop(0) if len(left) > 1 else left[0]
            return g.check('AIzaTEST')
        self.assertIsNone(check(GOOD)); self.assertIsNone(check(err(429, 'quota'))); self.assertIsNone(check(err(503)))
        with self.assertRaises(e.NoKey): check(err(400, 'API key not valid. Please pass a valid API key.'))
        with self.assertRaises(e.NoKey) as p: check(err(403, 'Your API key was reported as leaked.'))
        self.assertIn('leaked', str(p.exception))
        with self.assertRaises(e.Problem) as p: check(err(400, 'User location is not supported for the API use.'))
        self.assertIn('country', str(p.exception)); self.assertNotIsInstance(p.exception, e.NoKey)

    def test_a_new_memory_is_blank_but_works(self):
        m = e.Memory(os.path.join(STATE, 'new.json'))
        self.assertEqual([n['text'] for n in m.data['notes']], [''] * 5); self.assertEqual(m.context(e.BY_ID['rewrite'], 'x', ''), '')
        m.data['notes'][0]['text'] = 'Zed'; self.assertEqual(e.Memory(os.path.join(STATE, 'new2.json')).data['notes'][0]['text'], '')


CAP = err(429, 'Your project has exceeded its monthly spending cap. Please go to AI Studio at https://aistudio.google.com/spend to manage it.')
DAY = err(429, 'You exceeded your current quota', details=[{'violations': [{'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier'}]}])
BAD = err(400, 'API key expired. Please renew the API key.')


class SeveralKeys(unittest.TestCase):
    """When one key is out, the next one takes over."""
    def ai(self, answer, keys=('AAAA1111', 'BBBB2222')):
        """answer(model, key) gives the reply."""
        g = e.Gemini(); g.keys, g.asked, g.told = list(keys), [], []
        def post(model, key, system, turns, end):
            g.asked.append((model, key[0])); return answer(model, key[0])
        g.post, g.tell = post, g.told.append
        return g

    def test_next_key_takes_over_with_the_same_model(self):
        for bad in (CAP, DAY, BAD, err(429, 'per minute'), err(403, 'Your API key was reported as leaked.')):
            g = self.ai(lambda m, k: bad if k == 'A' else GOOD)
            self.assertEqual(g.ask('', ['x'], ['m1', 'm2']), 'Fixed text.'); self.assertEqual(g.asked, [('m1', 'A'), ('m1', 'B')])

    def test_the_first_key_is_used_while_it_works(self):
        g = self.ai(lambda m, k: GOOD)
        for _ in range(3): g.ask('', ['x'], ['m1'])
        self.assertEqual(g.asked, [('m1', 'A')] * 3); self.assertEqual(g.told, [])

    def test_a_key_that_is_out_goes_last_and_comes_back(self):
        now = {'A': CAP, 'B': GOOD}; g = self.ai(lambda m, k: now[k])
        g.ask('', ['x'], ['m1']); g.ask('', ['x'], ['m1']); self.assertEqual(g.asked, [('m1', 'A'), ('m1', 'B'), ('m1', 'B')])
        now.update(A=GOOD, B=CAP); g.ask('', ['x'], ['m1']); g.ask('', ['x'], ['m1'])      # the cap was raised, and now the other one is out
        self.assertEqual(g.asked[3:], [('m1', 'B'), ('m1', 'A'), ('m1', 'A')])

    def test_a_busy_model_is_not_tried_with_every_key(self):
        g = self.ai(lambda m, k: err(503) if m == 'm1' else GOOD); g.ask('', ['x'], ['m1', 'm2'])
        self.assertEqual(g.asked, [('m1', 'A'), ('m2', 'A')])

    def test_warned_once_and_told_which_key(self):
        g = self.ai(lambda m, k: CAP if k == 'A' else GOOD)
        for _ in range(3): g.trouble.clear(); g.ask('', ['x'], ['m1'])
        self.assertEqual(len(g.told), 1); self.assertIn('Key 1', g.told[0]); self.assertIn('1111', g.told[0]); self.assertIn('spending cap', g.told[0]); self.assertNotIn('AAAA1111', g.told[0])

    def test_a_limit_per_minute_is_no_warning(self):
        g = self.ai(lambda m, k: err(429, 'per minute') if k == 'A' else GOOD); g.ask('', ['x'], ['m1']); self.assertEqual((g.told, g.trouble), ([], {}))

    def test_a_day_limit_warns_when_no_model_is_left_on_that_key(self):
        g = self.ai(lambda m, k: DAY if k == 'A' else GOOD)
        g.ask('', ['x'], ['m1', 'm2']); self.assertEqual(g.told, [])
        g.rest['m1'] = time.time() + 60; g.ask('', ['x'], ['m1', 'm2']); self.assertEqual(len(g.told), 1); self.assertIn('today', g.told[0])

    def test_all_keys_out_opens_the_page_and_says_why(self):
        g = self.ai(lambda m, k: CAP)
        with self.assertRaises(e.NoKey) as p: g.ask('', ['x'], ['m1', 'm2'])
        self.assertIn('None of your 2 keys', str(p.exception)); self.assertEqual(g.asked, [('m1', 'A'), ('m1', 'B')]); self.assertEqual(g.told, [])
        g = self.ai(lambda m, k: CAP, ['AAAA1111'])
        with self.assertRaises(e.NoKey) as p: g.ask('', ['x'], ['m1', 'm2'])
        self.assertIn('spending cap', str(p.exception)); self.assertEqual(len(g.asked), 1)

    def test_a_new_key_of_a_capped_project_is_not_taken(self):
        g = e.Gemini(); g.post = lambda *a: CAP
        with self.assertRaises(e.NoKey) as p: g.check('AAAA1111')
        self.assertIn('another project', str(p.exception))

    def test_look_finds_out_how_each_key_is(self):
        g = self.ai(lambda m, k: CAP if k == 'A' else GOOD); g.trouble['BBBB2222'] = dict(kind='refused', why='')
        for k in g.keys: g.look(k)
        self.assertEqual([(s['tail'], s['kind']) for s in g.states()], [('1111', 'cap'), ('2222', 'use')]); self.assertEqual(g.told, [])

    def test_keys_are_saved_together_and_an_old_file_still_works(self):
        real, e.KEY_FILE = e.KEY_FILE, os.path.join(STATE, 'keys')
        try:
            e.keyfile.save(e.KEY_FILE, 'AAAA1111'); g = e.Gemini(); g.load_keys(); self.assertEqual(g.keys, ['AAAA1111'])
            g.save_keys(['AAAA1111', 'BBBB2222', 'AAAA1111']); h = e.Gemini(); h.load_keys(); self.assertEqual((g.keys, h.keys), (['AAAA1111', 'BBBB2222'],) * 2)
        finally: e.KEY_FILE = real

    def test_a_removed_key_is_forgotten(self):
        real, e.KEY_FILE = e.KEY_FILE, os.path.join(STATE, 'keys2')
        try: g = self.ai(lambda m, k: CAP if k == 'A' else GOOD); g.ask('', ['x'], ['m1']); g.save_keys(['BBBB2222']); self.assertEqual((g.keys, g.trouble), (['BBBB2222'], {}))
        finally: e.KEY_FILE = real


GEM, GROQ, OPEN = 'AIzaGEM1', 'gsk_GROQ2', 'sk-or-v1-OPEN3'


class OtherProviders(unittest.TestCase):
    """Groq and OpenRouter step in for Gemini."""
    def ai(self, answer, keys=(OPEN, GROQ, GEM)):
        g = e.Gemini(); g.keys, g.asked, g.told = list(keys), [], []
        def post(model, key, *x): g.asked.append((e.provider(key), model)); return answer(e.provider(key), model)
        g.post, g.tell = post, g.told.append
        return g

    def test_a_key_shows_whose_it_is(self):
        for key, who in ((GEM, 'gemini'), ('AQ.Ab8RN6', 'gemini'), (GROQ, 'groq'), (OPEN, 'openrouter'), ('sk-ant-api03-x', None), ('sk-proj-x', None), ('hf_x', None), ('xai-x', None)):
            self.assertEqual(e.provider(key), who)

    def test_a_key_of_someone_else_is_never_sent(self):
        g = e.Gemini(); g.post = lambda *a: self.fail('sent')
        with self.assertRaises(e.Problem) as p: g.check('sk-ant-api03-' + 'x' * 40)
        self.assertIn('Groq', str(p.exception))

    def test_order(self):
        g = self.ai(lambda who, m: err(503))
        with self.assertRaises(e.Busy): g.ask('', ['x'])
        who = [w for w, _ in g.asked]
        self.assertEqual(who[:3], ['gemini', 'gemini', 'groq']); self.assertEqual(who[-1], 'openrouter')
        self.assertLess(max(i for i, w in enumerate(who) if w == 'groq'), min(i for i, w in enumerate(who) if w == 'openrouter'))

    def test_groq_goes_last_for_arabic(self):
        """It turns dialect into formal Arabic; the free models on OpenRouter kept it word for word."""
        g = self.ai(lambda who, m: err(503))
        with self.assertRaises(e.Busy): g.ask('', ['<text>شباب لا تنسون الاجتماع بكره</text>'])
        who = [w for w, _ in g.asked]; self.assertEqual(list(dict.fromkeys(who)), ['gemini', 'openrouter', 'groq'])

    def test_small_room_on_groq(self):
        """Qwen may write 1000 tokens a minute there: ask for less, or leave it out for a long text."""
        g = e.Gemini(); path, body = g.written('groq', 'qwen/qwen3.8-27b', '', ['x' * 400], 'minimal'); self.assertLessEqual(body['max_tokens'], 1000)
        self.assertEqual(g.post('qwen/qwen3.8-27b', GROQ, '', ['x' * 5000], time.time() + 5)[0], 413)
        g = self.ai(lambda who, m: err(429, 'Request too large for model on output tokens per minute (OTPM): Limit 1000') if who == 'groq' else GOOD, [GROQ, OPEN]); g.ask('', ['x']); self.assertEqual(g.rest, {})

    def test_odd_spaces_and_hyphens_are_made_plain(self):
        self.assertEqual(e.Gemini.read('groq', 200, {'choices': [{'finish_reason': 'stop', 'message': {'content': '14\u202fJanuary, follow\u2011up'}}]})[1]['candidates'][0]['content']['parts'][0]['text'], '14 January, follow-up')

    def test_openrouter_only_uses_what_is_free(self):
        self.assertTrue(all(m.endswith(':free') or m == 'openrouter/free' for m in e.PROVIDERS['openrouter']['models']))

    def test_groq_takes_over_and_says_so(self):
        g = self.ai(lambda who, m: CAP if who == 'gemini' else GOOD); self.assertEqual(g.ask('', ['x']), 'Fixed text.')
        self.assertEqual([w for w, _ in g.asked], ['gemini', 'groq']); self.assertIn('Key 2 (Groq, ends in ROQ2) took over', g.told[0])

    def test_day_limits_in_their_words(self):
        groq = err(429, 'Rate limit reached for model `openai/gpt-oss-120b` on requests per day (RPD): Limit 100, Used 100')
        g = self.ai(lambda who, m: groq, [GROQ])
        with self.assertRaises(e.NoKey) as p: g.ask('', ['x'])
        self.assertIn('today', str(p.exception)); self.assertEqual(len(g.asked), len(e.PROVIDERS['groq']['models']))      # counted per model
        g = self.ai(lambda who, m: err(429, 'Rate limit exceeded: free-models-per-day'), [OPEN])
        with self.assertRaises(e.NoKey): g.ask('', ['x'])
        self.assertEqual(len(g.asked), 1)                                                                                 # counted for all of them together
        first = next(iter(e.PROVIDERS['openrouter']['models']))
        g = self.ai(lambda who, m: err(429, m + ' is temporarily rate-limited upstream') if m == first else GOOD, [OPEN]); g.ask('', ['x']); self.assertEqual((len(g.asked), g.trouble), (2, {}))

    def test_openrouter_out_of_credit_or_free_models_not_allowed(self):
        for bad, kind in ((err(402, 'Insufficient credits'), 'cap'), (err(404, 'No endpoints found matching your data policy (Free model training)'), 'privacy')):
            g = self.ai(lambda who, m: bad, [OPEN])
            with self.assertRaises(e.NoKey): g.ask('', ['x'])
            self.assertEqual((g.trouble[OPEN]['kind'], len(g.asked)), (kind, 1))

    def test_one_model_that_is_not_allowed_does_not_end_the_key(self):
        g = self.ai(lambda who, m: err(403, 'The model is blocked at the project level') if '120b' in m else GOOD, [GROQ]); g.ask('', ['x']); self.assertEqual((len(g.asked), g.trouble), (2, {}))

    def test_too_long_for_one_model_is_no_reason_to_rest_it(self):
        g = self.ai(lambda who, m: err(413, 'Request too large') if who == 'groq' else GOOD, [GROQ, OPEN]); g.ask('', ['x']); self.assertEqual(g.rest, {})

    def test_one_provider_that_cannot_be_reached_or_used_here(self):
        def gone(who, m):
            if who == 'gemini': raise e.Problem('cannot be reached')
            return GOOD
        g = self.ai(gone); self.assertEqual(g.ask('', ['x']), 'Fixed text.'); self.assertEqual([w for w, _ in g.asked], ['gemini', 'groq'])
        g = self.ai(lambda who, m: err(400, 'User location is not supported for the API use.') if who == 'gemini' else GOOD); g.ask('', ['x']); self.assertEqual([w for w, _ in g.asked], ['gemini', 'groq'])

    def test_what_is_sent_and_read(self):
        seen = {}
        class Conn:
            sock = type('S', (), {'settimeout': lambda *a: None})()
            def __init__(self, host, timeout): self.host = host
            def connect(self): pass
            def close(self): pass
            def request(self, how, path, body, headers): seen.update(host=self.host, path=path, body=json.loads(body), headers=headers)
            def getresponse(self): return type('R', (), {'status': 200, 'read': lambda s: json.dumps(self.reply).encode()})()
        real, e.http.client.HTTPSConnection = e.http.client.HTTPSConnection, Conn; self.addCleanup(setattr, e.http.client, 'HTTPSConnection', real)
        for key, host, path in ((GROQ, 'api.groq.com', '/openai/v1/chat/completions'), (OPEN, 'openrouter.ai', '/api/v1/chat/completions')):
            g = e.Gemini(); g.keys = [key]; Conn.reply = {'choices': [{'finish_reason': 'stop', 'message': {'content': '<think>hm</think>Fixed.', 'reasoning': 'secret'}}]}
            self.assertEqual(g.ask('Rules', ['a', 'b', 'c']), 'Fixed.')
            self.assertEqual((seen['host'], seen['path'], seen['headers']['Authorization']), (host, path, 'Bearer ' + key))
            self.assertEqual([m['role'] for m in seen['body']['messages']], ['system', 'user', 'assistant', 'user'])
            Conn.reply = {'choices': [{'finish_reason': 'length', 'message': {'content': 'Half a sen'}}]}; self.assertEqual(g.ask('', ['x']), '')
            Conn.reply = {'error': {'code': 402, 'message': 'Insufficient credits'}}          # it may come with status 200
            with self.assertRaises(e.NoKey): g.ask('', ['x'])


class KeysPage(unittest.TestCase):
    """The page for the keys, without its window."""
    def setUp(self):
        self.real, e.KEY_FILE = e.KEY_FILE, os.path.join(STATE, 'page'); self.addCleanup(setattr, e, 'KEY_FILE', self.real)
        a = self.a = app.App(); a.shown = []
        a.show = lambda view, data, near_pointer=False: (setattr(a, 'view', view), a.shown.append(data))
        a.js = lambda name, *args: a.shown.append((name, *args)); a.size = lambda *x: None
        self.how = {'A': GOOD, 'B': GOOD, 'C': GOOD}
        a.writer.ai.post = lambda model, key, *x: self.how[key[0]]
        a.writer.ai.save_keys(['AAAA1111', 'BBBB2222'])

    def drain(self, n):
        for _ in range(n): job, *args = self.a.jobs.get(timeout=5); job(*args)

    def texts(self, rows): return [r['text'] for r in rows]

    def test_every_key_is_checked_when_the_page_opens(self):
        self.how['A'] = CAP; self.a.open_key()
        self.assertEqual(self.texts(self.a.shown[0]['keys']), ['Checking…'] * 2); self.drain(2)
        self.assertEqual(self.texts(self.a.shown[-1][1]), ['Spending cap reached', 'In use']); self.assertEqual(self.a.shown[-1][1][0]['fix'], 'Raise cap')
        self.assertEqual(self.a.key_trouble(), 'Key 1: spending cap reached'); self.assertNotIn('AAAA1111', str(self.a.shown))

    def test_the_page_shows_whose_key_it_is_and_which_one_works(self):
        self.a.writer.ai.save_keys([OPEN, GROQ, GEM]); self.a.writer.ai.trouble = {OPEN: dict(kind='privacy', why='')}
        rows = self.a.key_rows(); self.assertEqual([(r['name'], r['text'], r['fix']) for r in rows], [('OpenRouter', 'Free models not allowed yet', 'Allow'), ('Groq', 'Ready to step in', ''), ('Gemini', 'In use', '')])
        opened = []; real, app.os.startfile = app.os.startfile, opened.append; self.addCleanup(setattr, app.os, 'startfile', real)
        self.a.fix_key('PEN3'); self.a.fix_key('AIza'); self.assertEqual(opened, ['https://openrouter.ai/settings/privacy'])
        for who in ('groq', 'openrouter', 'gemini', 'evil'): app.Api(self.a).get_key(who)
        self.assertEqual(opened[1:], ['https://console.groq.com/keys', 'https://openrouter.ai/settings/keys', 'https://aistudio.google.com/apikey'])

    def test_remove(self):
        self.a.open_key(); self.a.remove_key(self.a.turn, '1111'); self.assertEqual(self.a.writer.ai.keys, ['BBBB2222'])
        self.a.remove_key(self.a.turn, '2222'); self.assertEqual(self.a.writer.ai.keys, ['BBBB2222'])      # the last one stays

    def test_a_takeover_is_announced(self):
        said = []; self.a.warn = said.append; self.how['A'] = CAP
        self.a.writer.ai.ask('', ['x']); self.drain(1)
        self.assertEqual(said, ['Key 1 (Gemini, ends in 1111) has reached the monthly spending cap of its Google project. Key 2 (Gemini, ends in 2222) took over.'])

    def test_adding_a_second_key_keeps_the_first(self):
        real, e.Gemini.check = e.Gemini.check, lambda *x: None; self.addCleanup(setattr, e.Gemini, 'check', real)
        new = 'C' * 36; self.a.open_key(); self.drain(2); self.a.save_key(self.a.turn, new); self.drain(1)
        self.assertEqual(self.a.writer.ai.keys, ['AAAA1111', 'BBBB2222', new]); self.assertIn('Key 3 is added', self.a.shown[-1]['note'])
        said = []; self.a.js = lambda name, *x: said.append((name, *x)); self.a.save_key(self.a.turn, new)
        while not said or said[-1][0] != 'failed': self.drain(1)
        self.assertIn('already here', said[-1][1])


class TheShortcut(unittest.TestCase):
    """On a new laptop another program swallowed Ctrl+Space, and the app said it was ready."""
    def setUp(self):
        a = self.a = app.App(); a.said, a.free = [], True
        a.memory.path = os.path.join(STATE, f'short-{id(self)}.json')
        a.show = lambda view, data, near_pointer=False: (setattr(a, 'view', view), a.said.append(data))
        a.js = lambda name, *args: a.said.append((name, *args)); a.size = lambda *x: None; a.tray = lambda *x: True
        a.close = lambda: a.said.append('closed')
        a.rebind = lambda: a.free

    def test_which_keys_may_be_chosen(self):
        for name, keys in (('Ctrl+Space', (2, 0x20)), ('Ctrl+Shift+E', (6, 0x45)), ('Ctrl+Alt+1', (3, 0x31)), ('F9', (0, 0x78)), ('Alt+Space', (1, 0x20))):
            self.assertEqual(app.win.shortcut(name), keys)
        for name in ('', 'E', 'Shift+E', 'Ctrl+C', 'Ctrl+V', 'Alt+F4', 'Space', 'Shift+Space', 'Ctrl', 'Ctrl+Tab', 'Win+E', 'Hyper+Ctrl+E'):
            with self.subTest(name), self.assertRaises(ValueError): app.win.shortcut(name)

    def test_a_press_on_its_page_counts_as_the_proof(self):
        self.a.open_start(); real, app.win.front = app.win.front, lambda: (self.a.form, 'x'); self.addCleanup(setattr, app.win, 'front', real)
        self.a.open(); self.assertEqual(self.a.said[-1], ('heard',)); self.assertNotIn('closed', self.a.said)
        self.a.view = 'memory'; self.a.open(); self.assertEqual(self.a.said[-1], 'closed')

    def test_a_new_one_is_kept_and_named_everywhere(self):
        self.a.open_start(); self.a.set_shortcut(self.a.turn, 'Ctrl+Shift+E')
        self.assertEqual((self.a.combo, self.a.keys), ('Ctrl+Shift+E', (6, 0x45))); self.assertIn('Ctrl+Shift+E', str(self.a.said[-1]))
        self.assertEqual(e.Memory(self.a.memory.path).data['shortcut'], 'Ctrl+Shift+E'); self.assertIn('Ctrl+Shift+E', self.a.tip())

    def test_one_that_is_taken_or_no_good_changes_nothing(self):
        self.a.open_start(); self.a.free = False; self.a.set_shortcut(self.a.turn, 'Ctrl+Shift+E')
        self.assertEqual(self.a.combo, 'Ctrl+Space'); self.assertIn('already uses', str(self.a.said[-1]))
        self.a.free = True; self.a.set_shortcut(self.a.turn, 'Ctrl+C'); self.assertEqual(self.a.combo, 'Ctrl+Space'); self.assertFalse(os.path.exists(self.a.memory.path))

    def test_a_damaged_setting_falls_back(self):
        real = e.Memory.load
        def load(m): real(m); m.data['shortcut'] = 'Ctrl+Banana'
        e.Memory.load = load; self.addCleanup(setattr, e.Memory, 'load', real)
        self.assertEqual(app.App().combo, 'Ctrl+Space')

    def test_the_first_key_leads_to_the_try_out(self):
        real, e.Gemini.check = e.Gemini.check, lambda *x: None; self.addCleanup(setattr, e.Gemini, 'check', real)
        file, e.KEY_FILE = e.KEY_FILE, os.path.join(STATE, 'first'); self.addCleanup(setattr, e, 'KEY_FILE', file)
        self.a.view = 'key'; self.a.save_key(self.a.turn, 'C' * 36); job, *args = self.a.jobs.get(timeout=5); job(*args)
        self.assertEqual(self.a.view, 'start'); self.assertTrue(self.a.said[-1]['first'])


class ThePageToFillIt(unittest.TestCase):
    ANSWER = 'REDRAFTED MEMORY\n## NAMES\n- Zed\n- Northwind\n## HOW I WRITE\n- Short\n- Salary talk is formal\n## WHO I WRITE TO\n## LANGUAGES\n## WRITING TO AI\nEND'

    def setUp(self):
        a = self.a = app.App(); a.memory = memory(); a.said = []; a.clip = self
        a.show = lambda view, data, near_pointer=False: (setattr(a, 'view', view), a.said.append(data)); a.js = lambda name, *args: a.said.append((name, *args)); a.size = lambda *x: None
        self.copied = self.ANSWER; a.open_fill(); self.before = [dict(n) for n in a.memory.data['notes']]
    def text(self): return self.copied
    def put_text(self, text, private=True): self.copied, self.private = text, private; return True
    def paste(self): self.a.read_answer(self.a.turn); return self.a.said[-1]
    def now(self): return {n['id']: n['text'] for n in e.Memory(self.a.memory.path).data['notes']}

    def test_the_prompt_is_copied_like_any_text(self):
        self.assertTrue(app.Api(self.a).copy_prompt()); self.assertEqual((self.copied, self.private), (app.fill.ASK, False))
        self.assertIn('still the prompt', self.paste()[1]); self.assertEqual(self.a.memory.data['notes'], self.before)

    def test_paste_shows_what_is_new(self):
        d = self.paste(); self.assertEqual([(x['title'], x['text'], bool(x['why'])) for x in d['lines']], [('Names', 'Zed', False), ('How you write', 'Short', False), ('How you write', 'Salary talk is formal', True)])
        self.assertEqual(d['empty'], ['Who you write to', 'Languages', 'When you write to AI']); self.assertEqual(self.a.memory.data['notes'], self.before)

    def test_only_the_ticked_lines_are_added(self):
        self.paste(); self.a.save_fill(self.a.turn, [1, 0, 0, 99, -1]); self.assertIn('Zed', self.now()['names']); self.assertEqual(self.now()['style'], 'Short')
        self.assertEqual((self.a.view, self.a.said[-1]['filled']), ('memory', 2)); self.a.undo_fill(); self.assertEqual(self.a.memory.data['notes'], self.before); self.assertEqual(self.a.said[-1]['filled'], 0)

    def test_an_old_page_or_no_tick_adds_nothing(self):
        self.paste(); self.a.save_fill(self.a.turn - 1, [0]); self.a.save_fill(self.a.turn, []); self.assertEqual(self.a.memory.data['notes'], self.before)
        self.a.open_memory(); self.a.save_fill(self.a.turn, [0]); self.a.read_answer(self.a.turn); self.assertEqual(self.a.memory.data['notes'], self.before); self.assertEqual(self.a.view, 'memory')

    def test_nothing_new_and_wrong_text(self):
        self.copied = 'REDRAFTED MEMORY\n## NAMES\n- northwind\nEND'; self.assertIn('already', self.paste()[1])
        self.copied = 'a secret note'; self.assertIn('not look like', self.paste()[1]); self.assertEqual(self.a.view, 'fill')

    def test_the_log_holds_no_line(self):
        e.log.disabled = False; self.addCleanup(setattr, e.log, 'disabled', True)
        with self.assertLogs('rewrite', 'INFO') as said: self.paste(); self.a.save_fill(self.a.turn, [0, 1])
        for word in ('Zed', 'Short', 'Salary'): self.assertNotIn(word, str(said.output))


class RecentRewrites(unittest.TestCase):
    """A new user is not surprised by a file with what they wrote."""
    def test_a_new_user_starts_without(self):
        m = e.Memory(os.path.join(STATE, 'fresh.json')); self.assertFalse(m.data['keep']); self.assertTrue(memory().data['keep'])

    def test_off_keeps_and_uses_nothing(self):
        old = dict(at=time.time(), app='olk.exe', option='Rewrite', text='Kindly confirm the padding delivery for the climbing wall.')
        self.assertNotIn('padding', run('rewrite', 'is the climbing wall delivery ok', 'Is the climbing wall delivery OK?', mem=memory([old], keep=False))[1].systems[0])
        a = app.App(); a.memory = memory(keep=False); a.option = e.BY_ID['rewrite']; a.remember('text'); self.assertEqual(a.memory.data['recent'], [])
        a.memory.data['keep'] = True; a.remember('text'); self.assertEqual(len(a.memory.data['recent']), 1)
        a.switch('keep', False); self.assertFalse(e.Memory(a.memory.path).data['keep'])


class SmallThings(unittest.TestCase):
    def test_a_digit_stays_a_digit(self):
        for src, out, want in (('dont forget the 2 invoices', 'Do not forget the two invoices.', 'Do not forget the 2 invoices.'), ('the 4 machines', 'The four machines', 'The 4 machines'),
                               ('the two machines', 'The two machines', 'The two machines'), ('2 of the two boxes', 'two of the two boxes', 'two of the two boxes'),
                               ('fix 1 thing', 'Fix one thing', 'Fix one thing'), ('2 boxes came', 'Two boxes came', 'Two boxes came')):
            with self.subTest(src): self.assertEqual(e.keep_digits(src, out), want)

    def test_the_log_line_of_a_key_has_no_gap(self):
        a = app.App(); a.option = dict(name='New key'); a.view = 'key'
        with self.assertLogs('rewrite', 'INFO') as got: e.log.disabled = False; a.answered(a.turn, None, None, False, lambda out: None, 1.0)
        e.log.disabled = True; self.assertIn('New key, 1.0s', got.output[0])


SETUP = b'MZ the new setup file' * 5000
REPO = 'https://github.com/mosallamyzz-pixel/ReDrafted/releases/download/'


def release(tag='v9.1', body='Short.\n\n**What is new**\n- **Tables** keep `bold`.\n- Faster.\n\n**Install**\n- Not this.', **asset):
    return dict(tag_name=tag, body=body, draft=False, prerelease=False, assets=[dict(dict(name='ReDrafted.Setup.exe', size=len(SETUP), digest='sha256:' + hashlib.sha256(SETUP).hexdigest(), browser_download_url=REPO + tag + '/ReDrafted.Setup.exe'), **asset)])


class Web(io.BytesIO):
    def __init__(self, data, url='https://objects.githubusercontent.com/x'): super().__init__(data); self.url = url


class NewVersions(unittest.TestCase):
    def test_only_a_newer_version_counts(self):
        for new, old, want in (('1.10', '1.9', True), ('2.0', '1.9', True), ('1.7.1', '1.7', True), ('1.7', '1.7', False), ('1.7.0', '1.7', False), ('1.6', '1.7', False)):
            with self.subTest(new=new, old=old): self.assertEqual(update.newer(new, old), want)

    def test_what_is_new_comes_from_its_own_list(self):
        found = update.read(release()); self.assertEqual((found['version'], found['notes']), ('9.1', ['Tables keep bold.', 'Faster.']))
        self.assertEqual(update.read(release(body='## What is new\r\n* One\r\n* Two\r\n'))['notes'], ['One', 'Two'])
        self.assertEqual(update.read(release(body='Only words here.\n\nMore.'))['notes'], ['Only words here.']); self.assertEqual(update.read(release(body=None))['notes'], [])

    def test_a_release_that_cannot_be_trusted_is_no_update(self):
        self.assertIsNone(update.read(release(tag='v1.0')))
        for wrong in (dict(browser_download_url='https://github.com/someone/else/releases/download/v9.1/ReDrafted.Setup.exe'), dict(browser_download_url='http://github.com/mosallamyzz-pixel/ReDrafted/releases/download/v9.1/ReDrafted.Setup.exe'),
                      dict(browser_download_url=REPO + '../../../../x/ReDrafted.Setup.exe'), dict(digest=None), dict(digest='md5:1'), dict(name='notes.txt'), dict(size=0), dict(size=10 ** 10)):
            with self.subTest(wrong): self.assertIsNone(update.read(release(**wrong)))
        for wrong in ({}, dict(message='API rate limit exceeded'), [], dict(release(), tag_name='nightly'), dict(release(), draft=True), dict(release(), prerelease=True), dict(release(), assets=[])):
            with self.subTest(str(wrong)[:40]): self.assertIsNone(update.read(wrong))

    def test_the_file_must_be_the_one_github_lists(self):
        info, seen = update.read(release()), []
        path = update.download(info, seen.append, open_=lambda *a, **k: Web(SETUP)); self.assertEqual(open(path, 'rb').read(), SETUP); self.assertEqual(seen[-1], 100)
        for bad in (SETUP[:-1] + b'!', SETUP[:-9], SETUP + b'more', b''):
            with self.subTest(len(bad)), self.assertRaises(e.Problem): update.download(info, open_=lambda *a, **k: Web(bad))
        with self.assertRaises(e.Problem): update.download(info, open_=lambda *a, **k: Web(SETUP, 'http://example.com/x'))
        update.tidy(); self.assertFalse(os.path.exists(path))

    def test_a_failed_download_says_why_in_both_languages(self):
        def offline(*a, **k): raise OSError('no connection')
        info = update.read(release())
        for open_, start in ((lambda *a, **k: Web(SETUP[:-1] + b'!'), 'The file did not arrive whole'), (lambda *a, **k: Web(SETUP, 'http://example.com/x'), 'The download led to an unsafe address'), (offline, 'The download did not work')):
            seen = []
            with self.subTest(start), self.assertRaises(e.Problem) as p: update.download(info, seen.append, open_=open_)
            why = str(p.exception); self.assertTrue(why.startswith(start), why); self.assertRegex(why.ar, '[ء-ي]'); self.assertTrue(all(type(x) is int for x in seen), seen)
        update.tidy()

    def test_closing_the_page_stops_the_download(self):
        self.assertIsNone(update.download(update.read(release()), open_=lambda *a, **k: Web(SETUP), stop=lambda: True))

    def test_the_request_says_nothing_about_the_user(self):
        asked = []
        def open_(request, timeout): asked.append(request); return Web(json.dumps(release()).encode())
        self.assertEqual(update.latest(open_)['version'], '9.1'); sent = str(asked[0].header_items()) + asked[0].full_url
        for word in (os.environ['USERNAME'], os.environ['COMPUTERNAME'], update.VERSION): self.assertNotIn(word.lower(), sent.lower().replace('mosallamyzz-pixel', ''))


class TheUpdatePage(unittest.TestCase):
    def setUp(self):
        a = self.a = app.App(); a.said, a.shown = [], []
        a.show = lambda view, data, near_pointer=False, quiet=False: (setattr(a, 'view', view), a.shown.append((view, data, quiet)))
        a.js = lambda name, *args: a.said.append((name, *args)); a.size = lambda *x: None; a.window = type('W', (), dict(hide=lambda s: None))()
        self.keep(update, 'FILE', os.path.join(STATE, f'update-{id(self)}.json')); self.keep(app.win, 'free', lambda: True); self.info = update.read(release())

    def keep(self, where, name, value): self.addCleanup(setattr, where, name, getattr(where, name)); setattr(where, name, value)

    def work(self, n=1):
        for _ in range(n): job, *args = self.a.jobs.get(timeout=5); job(*args)

    def test_it_shows_itself_without_taking_the_keyboard(self):
        self.a.news = self.info; self.a.offer(); view, data, quiet = self.a.shown[0]
        self.assertEqual((view, data['version'], data['notes'], quiet), ('update', '9.1', ['Tables keep bold.', 'Faster.'], True)); self.assertIn('Update to 9.1', [name for _, name in self.a.items()])

    def test_it_waits_for_a_better_moment(self):
        self.a.news, self.a.view = self.info, 'popup'; self.a.offer(); self.a.view = ''; self.keep(app.win, 'free', lambda: False); self.a.offer(); self.assertEqual(self.a.shown, [])
        app.win.free = lambda: True; self.a.offer(); self.assertEqual(len(self.a.shown), 1)

    def test_later_means_three_days_also_after_a_restart(self):
        self.a.news = self.info; self.a.offer(); self.a.close(); self.a.offer(); self.assertEqual(len(self.a.shown), 1)
        b = app.App(); b.show = self.a.show; b.news = self.info; b.offer(); self.assertEqual(len(self.a.shown), 1)
        now = time.time(); self.keep(update.time, 'time', lambda: now + 3 * 86400 + 5); self.a.offer(); self.assertEqual(len(self.a.shown), 2)

    def test_a_newer_version_or_the_menu_does_not_wait(self):
        self.a.news = self.info; self.a.offer(); self.a.close(); self.a.offer(asked=True); self.assertEqual((len(self.a.shown), self.a.shown[-1][2]), (2, False)); self.a.close()
        self.a.news = update.read(release('v9.2')); self.a.offer(); self.assertEqual(self.a.shown[-1][1]['version'], '9.2')

    def test_update_downloads_and_starts_the_setup(self):
        ran = []; self.a.news = self.info; self.a.offer(); self.keep(update, 'download', lambda info, say, stop: 'C:/new.exe'); self.keep(update, 'install', lambda path, version: ran.append((path, version)))
        self.a.update(self.a.turn); self.work(); self.assertEqual(ran, [('C:/new.exe', '9.1')])

    def test_a_failure_says_so_and_can_be_tried_again(self):
        self.a.news = self.info; self.a.offer(); self.keep(update, 'download', lambda *x: (_ for _ in ()).throw(e.Problem('No connection.')))
        self.a.update(self.a.turn); self.work(); self.assertEqual(self.a.said[-1], ('notUpdated', 'No connection.')); self.assertFalse(self.a.updating)

    def test_closing_it_during_the_download_installs_nothing(self):
        ran, go = [], threading.Event(); self.a.news = self.info; self.a.offer(); self.keep(update, 'download', lambda info, say, stop: go.wait(5) and None if stop() else (go.wait(5), 'x')[1]); self.keep(update, 'install', lambda *x: ran.append(x))
        self.a.update(self.a.turn); self.a.close(); go.set(); self.work(); self.assertEqual((ran, self.a.updating), ([], False))

    def test_afterwards_it_says_how_it_went_once(self):
        update.note(went=update.VERSION); self.a.after_update(); self.assertEqual(self.a.shown[-1][1]['state'], 'done'); self.a.view = ''; self.a.after_update(); self.assertEqual(len(self.a.shown), 1)
        update.note(went='99.0'); self.a.after_update(); self.assertEqual((self.a.shown[-1][1]['state'], self.a.shown[-1][1]['version']), ('failed', '99.0'))

    def test_the_reason_of_the_setup_is_found_whatever_the_temp_folder_is(self):
        path = os.path.join(STATE, 'setup.txt'); self.addCleanup(lambda: os.path.exists(path) and os.remove(path)); self.keep(update.tempfile, 'tempdir', tempfile.mkdtemp())
        with open(path, 'w', encoding='utf-8') as f: f.write('Stop: The old version could not be replaced.\r\n   at Setup.Work()')
        update.note(went='99.0'); self.a.after_update(); self.assertEqual(self.a.shown[-1][1]['why'], 'The old version could not be replaced.')

    def test_a_copy_that_was_not_installed_never_looks(self): self.assertFalse(update.installed())


class GeminiFailures(unittest.TestCase):
    def ai(self, **script):
        g = e.Gemini(); g.keys, g.asked = ['key'], []
        def post(model, key, system, turns, end):
            g.asked.append(model); v = script[model]; return v.pop(0) if len(v) > 1 else v[0]
        g.post = post
        return g

    def test_backup_takes_over_and_first_comes_back(self):
        for bad in (err(404), err(429), err(503), (500, {}), (502, {'error': None})):
            g = self.ai(m1=[bad, GOOD], m2=[GOOD])
            self.assertEqual(g.ask('', ['x'], ['m1', 'm2']), 'Fixed text.')
            g.ask('', ['x'], ['m1', 'm2']); g.rest.clear(); g.ask('', ['x'], ['m1', 'm2'])
            self.assertEqual(g.asked, ['m1', 'm2', 'm2', 'm1'])

    def test_messages(self):
        for bad, word in ((err(429), 'limit'), (err(500), 'properly'), (err(403), 'key')):
            with self.assertRaises(e.Problem) as p: self.ai(m1=[bad]).ask('', ['x'], ['m1'])
            self.assertIn(word, str(p.exception))

    def served(self, slow=4):
        """A stand-in for Gemini on this PC. A model with "slow" in its name takes that many seconds. Returns (Gemini, what was asked)."""
        asked = []

        class Server(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def log_message(self, *a): pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                model = self.path.split('/')[-1].split(':')[0]
                asked.append(model)
                if 'slow' in model: time.sleep(slow)
                out = json.dumps({'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': body['contents'][0]['parts'][0]['text'] + ' by ' + model}]}}]}).encode()
                try: self.send_response(200); self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)
                except OSError: pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Server)
        server.handle_error = lambda *a: None            # it only complains about connections we closed
        threading.Thread(target=server.serve_forever, daemon=True).start()
        real, e.http.client.HTTPSConnection = e.http.client.HTTPSConnection, lambda host, timeout: http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=timeout)
        self.addCleanup(setattr, e.http.client, 'HTTPSConnection', real)
        g = e.Gemini(); g.keys = ['key']
        return g, asked

    def test_a_model_that_hangs_is_skipped(self):
        g, _ = self.served(); g.PATIENCE = 0.3
        began = time.time()
        self.assertEqual(g.ask('', ['x'], ['slow', 'fast']), 'x by fast')
        self.assertLess(time.time() - began, 3)
        self.assertGreater(g.rest['slow'], time.time())

    def test_a_slow_model_does_not_hold_up_the_answer(self):
        g, asked = self.served(slow=8); began = time.time()
        self.assertEqual(g.ask('', ['x'], ['slow', 'fast']), 'x by fast')
        self.assertLess(time.time() - began, 4)
        began = time.time()                              # and the next one does not wait for it again
        self.assertEqual(g.ask('', ['y'], ['slow', 'fast']), 'y by fast')
        self.assertLess(time.time() - began, 1)
        self.assertEqual(asked, ['slow', 'fast', 'fast'])
        g.slow['slow'] = 0; g.ask('', ['z'], ['slow', 'fast'])
        self.assertEqual(asked[3], 'slow')               # later it gets another chance

    def test_a_slow_model_is_better_than_none(self):
        g, asked = self.served(slow=3)
        self.assertEqual(g.ask('', ['x'], ['slow']), 'x by slow')
        self.assertEqual(g.ask('', ['y'], ['slow']), 'y by slow')

    def test_the_quick_one_goes_first_when_all_were_slow(self):
        g, asked = self.served(slow=8); g.slow = {'slow1': time.time() + 99, 'slow2': time.time() + 99, 'fast': time.time() + 99}
        began = time.time()
        self.assertEqual(g.ask('', ['x'], ['slow1', 'slow2', 'fast']), 'x by fast')
        self.assertLess(time.time() - began, 4.5)
        g.ask('', ['y'], ['slow1', 'slow2', 'fast'])
        self.assertEqual(asked, ['slow1', 'slow2', 'fast', 'fast'])

    def test_answers_do_not_get_mixed_up(self):
        """The popup is closed while a request runs, and opened again: each request keeps its own answer."""
        g, _ = self.served(slow=1); got = {}
        def go(i): got[i] = g.ask('', [f'text {i}'], ['slow'])
        ts = [threading.Thread(target=go, args=(i,)) for i in range(4)]
        for t in ts: t.start(); time.sleep(0.05)
        for t in ts: t.join()
        self.assertEqual(got, {i: f'text {i} by slow' for i in range(4)})

    def test_a_connection_is_used_again(self):
        g, _ = self.served(); g.warm(); first = g.idle[g.HOST][0]
        g.ask('', ['x'], ['fast'])
        self.assertIs(g.idle[g.HOST][0], first)

    def test_no_internet(self):
        g = e.Gemini(); g.keys, g.HOST = ['key'], 'no-such-host.invalid'
        with self.assertRaises(e.Problem) as p: g.ask('', ['x'])
        self.assertIn('internet', str(p.exception))


if __name__ == '__main__':
    unittest.main()
