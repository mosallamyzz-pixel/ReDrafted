"""Offline tests of mail.py: in an email program Rewrite, Friendly and Professional give a whole email, whatever the model sends back.
Run:  python tests/test_mail.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import e, app, memory, AI
import checks, mail

SRC = 'Nora could you please send me the quote by today ? I need it to create the pr and share with finances'
BODY = 'Could you please send me the quote by today? I need it to create the PR and share it with finance.'
WHOLE = (True, True)


def run(oid, src, *replies, at=WHOLE, into=''):
    w = e.Writer(memory(), AI(*replies)); return w.run(e.BY_ID[oid], src, 'olk.exe', into=into, mail=at), w


class Layout(unittest.TestCase):
    def test_the_greeting_and_the_closing_of_each_key(self):
        for oid, hi, bye in (('professional', 'Dear', 'Best regards,'), ('rewrite', 'Hi', 'Thank you,'), ('friendly', 'Hi', 'Thank you,')):
            for reply in (f'{hi} Nora,\n\n{BODY}', f'Nora, {BODY[0].lower()}{BODY[1:]}', BODY, f'Hello Nora,\n{BODY}\n\nKind regards,\n[Your Name]', f'{hi} Nora, {BODY[0].lower()}{BODY[1:]}'):
                with self.subTest(oid=oid, reply=reply): self.assertEqual(run(oid, SRC, reply)[0], f'{hi} Nora,\n\n{BODY}\n\n{bye}')

    def test_nobody_is_named(self):
        src = 'the painter says he will finish on monday or maybe tuesday , please dont book the hall for these days'
        body = "Please don't book the hall for Monday or Tuesday. The painter says he will finish on Monday, or maybe Tuesday."
        for reply in (body, 'Hello,\n\n' + body, 'Hi there,\n\n' + body, 'Dear [Name],\n\n' + body): self.assertEqual(run('professional', src, reply)[0], f'Hello,\n\n{body}\n\nBest regards,')

    def test_someone_who_is_only_spoken_about_is_not_greeted(self):
        src = 'Nora sent the quote yesterday but the price is wrong , please check it and tell me what to do with it'
        body = 'Please check the quote Nora sent yesterday and tell me what to do with it. The price is wrong.'
        self.assertEqual(run('professional', src, 'Dear Nora,\n\n' + body)[0], f'Hello,\n\n{body}\n\nBest regards,')

    def test_a_name_that_is_not_in_the_text_is_not_greeted(self):
        self.assertTrue(run('rewrite', SRC, 'Hi Karen,\n\n' + BODY)[0].startswith('Hi Nora,\n'))

    def test_a_title_and_a_dash(self):
        body = 'Could you please check the prices in the file before noon?'
        self.assertEqual(run('professional', 'mr smith can you please check the prices in the file before noon', 'Dear Mr. Smith,\n\n' + body)[0], f'Dear Mr. Smith,\n\n{body}\n\nBest regards,')
        self.assertEqual(run('rewrite', SRC, 'Hi Nora - ' + BODY)[0], f'Hi Nora,\n\n{BODY}\n\nThank you,')

    def test_every_example_passes_the_checks(self):
        for oid in ('rewrite', 'friendly', 'professional'):
            for lang in ('en', 'ar'):
                for src, out in e.rewrites.as_mail(oid, e.rewrites.SHOWN[oid][lang], lang == 'ar'):
                    hi, who, body, _ = mail.split(out, src)
                    with self.subTest(out=out): self.assertTrue(hi); self.assertEqual(checks.changed(src, body), []); self.assertEqual(checks.weak(e.BY_ID[oid], src, body), []); self.assertTrue(e.sane(e.BY_ID[oid], src, body)); self.assertEqual(e.shifted(src, body), []); self.assertNotIn('\n\n\n', out)

    def test_a_wrong_reply_is_still_thrown_away(self):
        out, w = run('professional', SRC, 'Dear Nora,\n\nPlease send the quote today. I need it to create the purchase order and share it with the finance team.', 'Dear Nora,\n\n' + BODY)
        self.assertEqual((out, w.rejected[0][0]), (f'Dear Nora,\n\n{BODY}\n\nBest regards,', 'changed the meaning'))

    def test_two_people_and_a_team(self):
        body = 'Could you please check the prices in the file before noon?'
        self.assertEqual(run('rewrite', 'Nora and Omar can you please check the prices in the file before noon', 'Hi Nora and Omar,\n\n' + body)[0], f'Hi Nora and Omar,\n\n{body}\n\nThank you,')
        self.assertEqual(run('professional', 'team can you please check the prices in the file before noon', 'Dear team,\n\n' + body)[0], f'Dear team,\n\n{body}\n\nBest regards,')

    def test_a_name_in_small_letters(self):
        self.assertTrue(run('professional', SRC.lower(), 'Dear Nora,\n\n' + BODY)[0].startswith('Dear Nora,\n\nCould'))
        self.assertTrue(run('professional', SRC.lower(), BODY)[0].startswith('Dear Nora,\n\nCould'))

    def test_what_the_writer_wrote_stays(self):
        src = 'Good morning Nora,\n\nplease send me the quote by today , i need it for the budget\n\nRegards,\nSam'
        out = run('professional', src, 'Good morning Nora,\n\nPlease send me the quote today. I need it for the budget by today.\n\nRegards,\nSam')[0]
        self.assertEqual(out, 'Good morning Nora,\n\nPlease send me the quote today. I need it for the budget by today.\n\nRegards,\nSam')

    def test_no_second_thanks(self):
        self.assertEqual(run('friendly', SRC + ' thanks', 'Hi Nora,\n\n' + BODY + '\n\nThanks,')[0], f'Hi Nora,\n\n{BODY}\n\nThanks,')

    def test_a_list_and_paragraphs_stay(self):
        body = 'Could you please send me these today?\n- The quote\n- The drawings'
        self.assertEqual(run('rewrite', 'Nora could you please send me these today\n- the quote\n- the drawings', 'Hi Nora,\n\n' + body)[0], f'Hi Nora,\n\n{body}\n\nThank you,')

    def test_arabic(self):
        src = 'هدى ممكن ترسلين لي عرض السعر اليوم ؟ احتاجه عشان ارفع الطلب و اشاركه مع الماليه'
        for oid, body, bye in (('rewrite', 'ممكن ترسلين لي عرض السعر اليوم؟ أحتاجه عشان أرفع الطلب وأشاركه مع المالية.', 'شكرًا،'), ('professional', 'أرجو إرسال عرض السعر اليوم، إذ أحتاج إليه لرفع الطلب ومشاركته مع الإدارة المالية.', 'مع التحية،')):
            for reply in ('السلام عليكم هدى،\n\n' + body, 'عزيزتي هدى،\n\n' + body): self.assertEqual(run(oid, src, reply)[0], f'السلام عليكم هدى،\n\n{body}\n\n{bye}')
            self.assertEqual(run(oid, src.replace('هدى ', ''), body)[0], f'السلام عليكم،\n\n{body}\n\n{bye}')

    def test_into_english(self):
        src = 'هلا هدى ، ممكن ترسلين لي عرض السعر اليوم ؟ احتاجه عشان ارفع الطلب'
        self.assertEqual(run('professional', src, 'Dear Huda,\n\nCould you please send me the quote today? I need it to submit the request.', into='en')[0],
                         'Dear Huda,\n\nCould you please send me the quote today? I need it to submit the request.\n\nBest regards,')


class Where(unittest.TestCase):
    def test_email_programs(self):
        for exe, title, yes in (('olk.exe', 'Inbox - Outlook', True), ('outlook.exe', 'RE: Quote - Message (HTML)', True), ('chrome.exe', 'Inbox (3) - me@gmail.com - Gmail - Google Chrome', True), ('msedge.exe', 'Mail - Sam - Outlook and 3 more pages - Work - Microsoft Edge', True),
                                ('chrome.exe', 'How to sign in to Outlook on a phone - Google Chrome', False), ('ms-teams.exe', 'Chat | Nora | Microsoft Teams', False), ('whatsapp.root.exe', 'WhatsApp', False), ('winword.exe', 'Gmail - Word', False)):
            with self.subTest(title=title): self.assertIs(mail.is_mail(exe, title), yes)

    def test_which_ends_are_missing(self):
        long = 'Nora could you please send me the quote today'
        for before, after, name, want in (('', '', 'Message body', (True, True)), ('\n \n', '\n\nSam Green\nProject Manager\n', '', (True, True)), ('', '\n\nBest regards,\nSam', '', (True, False)), ('', '\n\nFrom: Nora <n@x.com>\nSent: Monday', '', (True, True)),
                                          ('Hi Nora,\n\n', '', '', (False, True)), ('Hi Nora,\n\n', '\nI also need the drawings before noon.', '', (False, False)), ('', '\nI also need the drawings before noon.', '', (True, False)), ('', '', 'Add a subject', None), ('', '', 'Search', None), ('', '', 'الموضوع', None)):
            with self.subTest(before=before, after=after, name=name): self.assertEqual(mail.missing(long, before, after, name), want)
        self.assertIsNone(mail.missing('ok thanks Nora', '', '', ''))

    def test_only_what_is_missing_is_added(self):
        self.assertEqual(run('rewrite', SRC, 'Hi Nora,\n\n' + BODY, at=(True, False))[0], f'Hi Nora,\n\n{BODY}')
        src = 'please send me the quote by today , i need it for the budget meeting'; body = 'Could you please send me the quote by today? I need it for the budget meeting.'
        self.assertEqual(run('rewrite', src, 'Hello,\n\n' + body, at=(False, True))[0], f'{body}\n\nThank you,')

    def test_other_keys_and_other_programs_are_as_before(self):
        self.assertEqual(run('proofread', SRC, 'Nora, ' + BODY)[0], 'Nora, ' + BODY); self.assertEqual(run('rewrite', SRC, 'Hi Nora,\n\n' + BODY, at=None)[0].count('\n'), 0)

    def test_the_model_is_told(self):
        s = run('professional', SRC, BODY)[1].ai.systems[0]; self.assertIn('Dear', s); self.assertIn('email', s); self.assertNotIn('email', run('professional', SRC, 'Nora, ' + BODY, at=None)[1].ai.systems[0].split('EXAMPLES')[0])
        self.assertLess(len(e.rewrites.system(e.BY_ID['professional'], False, mail=True).split()), 520)

    def test_what_is_around_the_selection_in_the_field(self):
        class Part:
            def __init__(s): s.a, s.b = 0, len(TEXT)
            def move(s, mine, other, theirs): setattr(s, 'ab'[mine], getattr(other, 'ab'[theirs]))
            def text(s, limit): return TEXT[s.a:s.b][:limit]
        TEXT = 'Hi Nora,\n' + SRC + '\nSam'; sel = Part(); sel.a, sel.b = 9, 9 + len(SRC)
        class Fake(app.UIA):
            def __init__(s): pass
            box = staticmethod(lambda pattern: Part())
        self.assertEqual(Fake().sides(None, sel), ('Hi Nora,\n', '\nSam'))

    def test_the_app_passes_it_on(self):
        for exe, title, option, want in (('olk.exe', 'Mail', 'friendly', WHOLE), ('olk.exe', 'Mail', 'proofread', None), ('ms-teams.exe', 'Chat', 'friendly', None)):
            a = app.App(); a.memory = memory(); seen = []; a.text, a.exe, a.ai, a.editable = SRC, exe, False, True; a.mail = mail.missing(SRC, '', '', '') if mail.is_mail(exe, title) else None
            a.writer.run = lambda *x: seen.append(x) or 'x'; a.think = lambda go, then: go(a.writer); a.pick(a.turn, option, ''); self.assertEqual(seen[0][6], want)


class Found(unittest.TestCase):
    """What the first day of 2.1 let through."""
    def test_a_short_form_stays(self):
        bad = 'Nora, could you please send the quote today? I need it to create the purchase order and share it with the finance team.'
        self.assertTrue(checks.changed(SRC, bad)); self.assertEqual(checks.changed(SRC, 'Nora, ' + BODY), [])
        self.assertTrue(checks.changed('send the PO and the QR code to Omar', 'Send the purchase order and the QR code to Omar.'))
        for src, out in (('pls send it asap btw', 'Please send it as soon as possible.'), ('do NOT open it , its OK to call me at 5 PM', "Don't open it. You can call me at 5."), ('tmrw we have a mtg', 'We have a meeting tomorrow.')): self.assertEqual(checks.short_lost(src, out), '')

    def test_needing_it_is_not_doing_it(self):
        self.assertTrue(checks.changed(SRC, "Nora, could you send me the quote by today? I'm creating the PR and sharing it with finance."))

    def test_a_polite_request_stays_one(self):
        for oid in ('rewrite', 'professional', 'friendly'): self.assertTrue(checks.weak(e.BY_ID[oid], SRC, 'Nora, I need the quote by today, to create the PR and share it with finance.'), oid)
        self.assertEqual(checks.weak(e.BY_ID['rewrite'], SRC, 'Nora, ' + BODY), [])

    def test_the_name_comes_back(self):
        self.assertEqual(run('friendly', SRC, BODY, at=None)[0], 'Nora, could you please send me the quote by today? I need it to create the PR and share it with finance.')
        self.assertEqual(run('friendly', SRC, 'I need the quote today, Nora. Could you please send it? It is for the PR, which I share with finance.', at=None)[0][:6], 'I need')

    def test_the_reader_is_not_spoken_about(self):
        want = 'Could you send me the quote by today? I need it to create the PR and share it with finances.'; bad = want.replace('Could you', 'Could Nora')
        self.assertEqual(run('friendly', SRC, bad, at=None)[0], 'Nora, c' + want[1:]); self.assertEqual(run('friendly', SRC, bad)[0], f'Hi Nora,\n\n{want}\n\nThank you,')

    ICE = 'Nora can you send me your approval to buy coffee  I really could use a break today after that meeting'
    COPY = 'Could you send me your approval to buy coffee? I could really use a break today after that meeting.'
    REAL = 'Could you approve some coffee today? After that meeting, a break would really help.'

    def test_a_short_email_is_really_rewritten(self):
        """30 Dec 2026: "it only adds dears and endings, the email is exactly the same"."""
        for oid, hi, bye in (('rewrite', 'Hi', 'Thank you,'), ('friendly', 'Hi', 'Thank you,'), ('professional', 'Dear', 'Best regards,')):
            for at in (WHOLE, None):
                out, w = run(oid, self.ICE, f'{hi} Nora,\n\n{self.COPY}' if at else 'Nora, ' + self.COPY, f'{hi} Nora,\n\n{self.REAL}' if at else 'Nora, ' + self.REAL, at=at)
                with self.subTest(oid=oid, at=at): self.assertEqual(out, f'{hi} Nora,\n\n{self.REAL}\n\n{bye}' if at else 'Nora, ' + self.REAL); self.assertIn('nearly the same', w.ai.systems[1]); self.assertIn('"Could you send me"', w.ai.systems[1])

    def test_the_line_between_a_copy_and_a_rewrite(self):
        """From 16 recorded replies: a rewrite kept up to 68% of the wording, a copy 72% or more."""
        self.assertTrue(e.nearly_same(self.ICE, 'Please send your approval to buy coffee, as I really could use a break today after that meeting.')); self.assertFalse(e.nearly_same(self.ICE, 'After that meeting, I could really use a break today. Would you mind sending me your approval to buy coffee?'))

    def test_half_of_a_short_text_is_not_enough(self):
        for oid in ('rewrite', 'friendly', 'professional'):
            self.assertIn('left something out', ' '.join(checks.weak(e.BY_ID[oid], self.ICE, 'Could you please send me your approval to buy coffee today?'))); self.assertEqual(checks.weak(e.BY_ID[oid], self.ICE, self.REAL), [])
        self.assertEqual(checks.weak(e.BY_ID['concise'], self.ICE, 'Can I buy coffee today?'), [])

    def test_maybe_someone_can_is_not_a_request(self):
        src = 'Nora i will not come to the meeting today because i am at the dentist , maybe Omar can take the notes and send them to me'
        self.assertTrue(checks.changed(src, "I am at the dentist and cannot attend today's meeting. Could Omar please take the notes and send them to me?"))
        self.assertEqual(checks.changed(src, "I am at the dentist and cannot attend today's meeting. Perhaps Omar could take the notes and send them to me."), [])

    def test_the_second_try_sees_the_first(self):
        half = 'Please confirm your approval to buy some coffee after that meeting, as I need a break.'
        w = run('rewrite', self.ICE, 'Hi Nora,\n\n' + half, 'Hi Nora,\n\n' + self.REAL)[1]; self.assertIn(f'<last>{half}</last>', w.ai.systems[1]); self.assertIn('today', w.ai.systems[1].split('<last>')[0].split('EXAMPLES')[1])
        w = run('rewrite', self.ICE, 'Hi Nora,\n\n' + self.COPY, 'Hi Nora,\n\n' + self.REAL)[1]; self.assertNotIn('<last>', w.ai.systems[1])      # showing a copy only gives another copy

    def test_what_is_not_the_writers_is_not_shown_again(self):
        w = run('rewrite', self.ICE, 'Hi Nora,\n\nCould you approve some coffee for Paylane today? After that meeting, a break would help.', 'Hi Nora,\n\n' + self.REAL)[1]
        self.assertEqual(w.rejected[0][0], 'added something'); self.assertNotIn('<last>', w.ai.systems[1])

    def test_a_copy_is_the_last_resort(self):
        out, w = run('rewrite', self.ICE, 'Hi Nora,\n\n' + self.COPY); self.assertEqual((out, len(w.ai.systems)), (f'Hi Nora,\n\n{self.COPY}\n\nThank you,', 3))

    def test_every_example_is_a_real_rewrite(self):
        r = e.rewrites
        for oid in ('rewrite', 'friendly', 'professional'):
            for lang in ('en', 'ar'):
                short = 0
                for src, out in r.SHOWN[oid][lang]:
                    with self.subTest(out=out): self.assertLess(e.alike(src, out), 0.7)
                    short += len(src.split()) < 24
                self.assertGreater(short, 0, (oid, lang))
                self.assertIn('Dear Omar,\n\n' if (oid, lang) == ('professional', 'en') else 'Hi Omar,\n\n' if lang == 'en' else 'السلام عليكم عمر،\n\n', r.system(e.BY_ID[oid], lang == 'ar', mail=True))

    def test_who_is_spoken_to(self):
        for src, name in ((SRC, 'Nora'), (SRC.lower(), 'nora'), ('hi Omar, send me the file', 'Omar'), ('hi Omar can you send me the file', 'Omar'), ('so can you send it', ''), ('today can you send it', ''), ('Nora sent it', ''), ('you can send it', ''), ('Invoices please send them', '')): self.assertEqual(checks.called(src), name, src)

    # ---- from the live test of the email layout
    MONA = 'Mona sent the drawings yesterday but the emergency exit is missing in them , can you check with the contractor and tell me if they can fix it before wednesday'
    HALL = 'hi Omar the ac in the hall is still broken and you promised it will be fixed on sunday , we have a birthday on thursday so i need someone here before that , if not i will get another company'

    def test_who_did_it_stays(self):
        o = e.BY_ID['rewrite']; self.assertTrue(checks.weak(o, self.MONA, 'Please ask the contractor about the emergency exit missing from the drawings you sent yesterday, and tell me if they can fix it before Wednesday.'))
        self.assertEqual(checks.weak(o, self.MONA, 'Can you check with the contractor if they can fix the drawings Mona sent before Wednesday? The emergency exit is missing.'), [])
        self.assertEqual(checks.weak(o, 'Its been a week and the invoice was wrong , can you send it', 'Can you send the right invoice? A week has passed.'), [])


    def test_a_copy_of_a_long_email_is_still_asked_again(self):
        self.assertGreater(len(run('professional', self.HALL, 'Dear Omar,\n\n' + self.HALL[8:])[1].ai.systems), 1)

    def test_a_usable_reply_is_not_lost_when_the_limit_is_reached(self):
        class Ends(AI):
            def ask(s, *a, **k):
                if s.systems: raise e.Problem('limit')
                return super().ask(*a, **k)
        w = e.Writer(memory(), Ends('Nora, I need the quote by today, to create the PR and share it with finance.')); self.assertEqual(w.run(e.BY_ID['rewrite'], SRC, 'olk.exe'), 'Nora, I need the quote by today, to create the PR and share it with finance.')
        with self.assertRaises(e.Problem): e.Writer(memory(), Ends('')).run(e.BY_ID['rewrite'], SRC, 'olk.exe')

    def test_a_polite_request_in_arabic(self):
        src = 'هدى ممكن ترسلين لي كشف الحضور اليوم ؟ احتاجه عشان اقفل الرواتب'; o = e.BY_ID['rewrite']
        self.assertTrue(checks.weak(o, src, 'هدى، أرسلي لي كشف الحضور اليوم، لأني أحتاجه عشان أقفل الرواتب.')); self.assertEqual(checks.weak(o, src, 'هدى، ممكن ترسلين لي كشف الحضور اليوم؟ أحتاجه عشان أقفل الرواتب.'), [])
        self.assertEqual(checks.weak(e.BY_ID['professional'], src, 'أرجو إرسال كشف الحضور اليوم، إذ أحتاج إليه لإقفال الرواتب.'), [])

    def test_these_days_come_after_the_days(self):
        src = 'the painter will finish on monday or tuesday , so dont book the hall for this days'; o = e.BY_ID['professional']
        self.assertTrue(checks.weak(o, src, 'Please do not book the hall for these days. The painter will finish on Monday or Tuesday.')); self.assertEqual(checks.weak(o, src, 'The painter will finish on Monday or Tuesday. Please do not book the hall for these days.'), [])

    def test_two_people_are_both_called(self):
        self.assertEqual(checks.called('Huda and Yousef can you send me the names'), 'Huda and Yousef'); self.assertTrue(run('friendly', 'Huda and Yousef can you send me the names of the new staff', 'Could you send me the names of the new staff?')[0].startswith('Hi Huda and Yousef,\n'))



if __name__ == '__main__':
    unittest.main()
