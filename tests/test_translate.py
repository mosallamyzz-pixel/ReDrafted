"""Offline tests of translation. Every reply here is one an AI could send; the wrong ones must not reach the user.
Run:  python tests/test_translate.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import AI, e, memory

TEAM = [dict(id='names', title='Names', use='all', text='Northwind Trading, Kareem, Sara, Sales Team'), dict(id='people', title='Who you write to', use='style', text='Managers (Layla): brief')]


def run(oid, src, *replies, **k):
    w = e.Writer(memory(**{'notes': TEAM}), AI(*replies))
    out = w.run(e.BY_ID.get(oid) or getattr(e, oid.upper()), src, 'olk.exe', **k)
    return out, w


class Direction(unittest.TestCase):
    def test_the_other_language(self):
        for text, into in (('Please send the file today.', 'ar'), ('ارسل الملف اليوم', 'en'), ('ارسل الملف الى Northwind Trading Company اليوم', 'en'),
                           ('Please send this to محمد today', 'ar'), ('Send to محمد', 'ar'), ('الـ PDF و الـ Excel مع الـ PowerPoint جاهزين', 'en'),
                           ('https://example.com/a/very/long/address/here شوف هذا', 'en'), ('OK', 'ar'), ('تم', 'en'), ('4521', 'ar')):
            self.assertEqual(e.other(text), into, text)


class Translate(unittest.TestCase):
    def good(self, src, out, oid='translate', want=None, **k):
        got, w = run(oid, src, out, **k)
        self.assertEqual(got, want or out); self.assertEqual(w.rejected, []); return w

    def refused(self, src, bad, good, oid='translate', **k):
        got, w = run(oid, src, bad, good, **k)
        self.assertEqual(got, good); self.assertEqual(len(w.ai.systems), 2, w.rejected)

    def test_both_ways(self):
        self.good('السلام عليكم، ارجو ارسال الفاتورة رقم 4521 قبل الخميس', 'Hello, please send invoice 4521 before Thursday.')
        self.good("Don't send it before Monday, only the draft.", 'لا ترسله قبل يوم الاثنين، المسودة فقط.')

    def test_the_ai_is_told_the_language(self):
        s = self.good('ارسل الملف اليوم', 'Send the file today.').ai.systems[0]
        self.assertIn('English', s); self.assertNotIn('Answer in the language of the text', s); self.assertNotIn('alphabet they typed it in', s)
        s = self.good('Send the file today.', 'أرسل الملف اليوم.').ai.systems[0]
        self.assertIn('Modern Standard Arabic', s)

    def test_not_translated(self):
        self.refused('ارسل الملف اليوم', 'أرسل الملف اليوم.', 'Send the file today.')
        self.refused('Send the file today.', 'Please send the file today.', 'أرسل الملف اليوم.')
        self.refused('ارسل الملف اليوم الى المدير', 'Send the file اليوم to the manager.', 'Send the file to the manager today.')

    def test_lost_facts(self):
        self.refused('ارسل الفاتورة 4521 اليوم', 'Send the invoice today.', 'Send invoice 4521 today.')
        self.refused('See https://example.com/a today', 'انظر الرابط اليوم.', 'انظر https://example.com/a اليوم.')
        self.refused('الاجتماع يوم الخميس', 'The meeting is on Tuesday.', 'The meeting is on Thursday.')
        self.refused('The meeting is on Thursday.', 'الاجتماع يوم الثلاثاء.', 'الاجتماع يوم الخميس.')
        self.refused('التسليم في ابريل', 'Delivery is in May.', 'Delivery is in April.')
        self.refused('نلتقي بكرة', 'We will meet today.', 'We will meet tomorrow.')

    def test_lost_dont_only_before(self):
        self.refused('لا ترسل الملف للعميل', 'Send the file to the client.', "Don't send the file to the client.")
        self.refused("Don't send the file to the client.", 'أرسل الملف إلى العميل.', 'يرجى عدم إرسال الملف إلى العميل.')
        self.refused('ارسل المسودة فقط', 'Send the draft.', 'Send only the draft.')
        self.refused('Send only the draft.', 'أرسل المسودة.', 'أرسل المسودة فقط.')
        self.refused('ارسله قبل الخميس', 'Send it by Thursday.', 'Send it before Thursday.')
        self.refused('Send it before Thursday.', 'أرسله يوم الخميس.', 'أرسله قبل يوم الخميس.')

    def test_urgency_that_was_not_there(self):
        self.refused('ارسل الملف لو سمحت', 'Please send the file urgently.', 'Please send the file.')
        self.good('ابغى الملف الحين ضروري', 'I need the file urgently, please.')

    def test_words_that_look_wrong_and_are_right(self):
        self.good('وصلت الفاتورة قبل يومين', 'The invoice arrived two days ago.')
        self.good('تم الاعتماد من قبل المدير', 'It was approved by the manager.')
        self.good('الاثنين موافقين', 'Both of them agree.')
        self.good('في نفس اليوم', 'On the same day.')
        self.good("Don't share it, and don't print it.", 'يُرجى ألا تشاركه وألا تطبعه.')
        self.good('Do not print it.', 'ممنوع طباعته.')

    def test_numbers_said_in_words(self):
        self.good('الاجتماع الساعة 3 ونص', 'The meeting is at 3:30.')
        self.good('نلتقي الساعة ثلاثة وربع', "We'll meet at 3:15.")
        self.good('خصم عشرين بالمية', 'A 20% discount.')
        self.good('We meet at half past four.', 'نلتقي الساعة 4:30.')
        self.refused('الاجتماع الساعة 3', 'The meeting is at 3:30.', 'The meeting is at 3.')

    def test_arabic_digits_and_marks(self):
        self.good('Can you send 25 copies?', 'هل يمكنك إرسال ٢٥ نسخة?', want='هل يمكنك إرسال 25 نسخة؟')
        self.good('ممكن ترسل ٢٥ نسخة؟', 'Could you send 25 copies؟', want='Could you send 25 copies?')

    def test_names_from_the_memory(self):
        self.good('كلم كريم وسارة بخصوص نورثويند', 'Speak to Kareem and Sara about Northwind.')
        self.refused('كلم سارة اليوم', 'Speak to Sara and Kareem today.', 'Speak to Sara today.')
        self.good('ارسلها لفريق المبيعات', 'Send it to the Sales Team.')

    def test_names_that_sound_alike(self):
        for name, text, same in (('Layla', 'ليلى', True), ('Mohammed', 'محمد', True), ('Abdullah', 'لعبدالله', True), ('Riyadh', 'بالرياض', True), ('Layla', 'ارسل الملف لو سمحت', False), ('Kareem', 'سارة موافقة على العرض', False), ('Khalid', 'وليد وماجد', False)):
            self.assertEqual(e.translate.heard(name, text), same, name)

    def test_a_name_it_cannot_recognise_does_not_block(self):
        got, w = run('translate', 'كلم ابو فهد', 'Speak to Kareem.')      # the last try does not know the notes, so it cannot have taken it from them
        self.assertEqual(got, 'Speak to Kareem.'); self.assertEqual(len(w.ai.systems), 3)

    def test_sign_offs(self):
        self.good('ارسل الملف\nشكرا', 'Send the file.\nThanks')
        self.good('ارسل الملف', 'Send the file.\n\nBest regards,', want='Send the file.')

    def test_paragraphs_stay(self):
        self.good('ارسل الملف\n\nالاجتماع بكرة', 'Send the file.\nThe meeting is tomorrow.', want='Send the file.\n\nThe meeting is tomorrow.')

    def test_nothing_usable(self):
        with self.assertRaises(e.Problem): run('translate', 'ارسل الملف اليوم', 'أرسل الملف اليوم.')


class Switch(unittest.TestCase):
    """The other options, answering in the other language."""
    def test_a_rewrite_in_the_other_language(self):
        got, w = run('professional', 'ابغى الملف بكرة', 'Could you please send me the file tomorrow?', into='en')
        self.assertEqual(got, 'Could you please send me the file tomorrow?')
        self.assertIn('polished business writing', w.ai.systems[0]); self.assertIn('English', w.ai.systems[0])

    def test_the_language_is_said_first_and_last(self):
        """Said once among the rules, three of seven rewrites of an Arabic text came back in Arabic."""
        got, w = run('professional', 'ابغى رد من كريم اليوم', 'نحتاج إلى رد من كريم اليوم.', 'I need a reply from Kareem today.', into='en')
        first, again = w.ai.systems; task = first.split('RULES')[0]
        self.assertIn('Write the result in clear, natural English', task); self.assertTrue(first.endswith('The result must be in English, not in Arabic.'), first[-200:])
        self.assertIn('Your last answer was not in English', again); self.assertNotIn('left out a number', again); self.assertEqual(w.rejected[0][0], 'wrong language')

    def test_every_option_gets_the_language(self):
        for oid in ('proofread', 'rewrite', 'friendly', 'professional', 'concise', 'summary', 'points', 'custom', 'write'):
            got, w = run(oid, 'ابغى الملف بكرة', 'ابغى الملف بكرة', 'I need the file tomorrow.', into='en')
            self.assertEqual(got, 'I need the file tomorrow.', oid); self.assertNotRegex(w.ai.systems[0], '(Answer in|Use) the language of the text')

    def test_ai_prompt_does_not_follow_it(self):
        got, w = run('prompt', 'رتب الملفات بس لا تحذف شي', 'رتب الملفات، بس لا تحذف شي.', into='en')
        self.assertEqual(got, 'رتب الملفات، بس لا تحذف شي.')

    def test_a_table_with_names(self):
        t = '| الاسم | البريد |\n|---|---|\n| Northwind Trading | sales@example.com |'
        got, w = run('table', 'Northwind Trading uses sales@example.com', t, into='ar'); self.assertEqual(got, t)

    def test_without_it_nothing_changes(self):
        got, w = run('rewrite', 'ابغى الملف بكرة', 'أحتاج إلى الملف بكرة.')
        self.assertIn('Answer in the language of the text', w.ai.systems[0]); self.assertIn('in the alphabet they typed it in', w.ai.systems[0])

    def test_asking_for_another_go(self):
        w = e.Writer(memory(), AI('Shorter.'))
        w.follow_up(e.BY_ID['summary'], 'نص طويل', ['A summary.', 'shorter'], into='en')
        self.assertIn('English', w.ai.systems[0]); self.assertNotIn('Answer in the language of the text', w.ai.systems[0])


if __name__ == '__main__':
    unittest.main()
