"""Offline tests of checks.py. The bad replies are real ones, from large models and from a small one.
Run:  python tests/test_checks.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checks, prompts
from test_engine import AI, e, memory, run

UNIFORMS = 'hi Dana , the supplier told me it will take 3 weeks and maybe more , i need you to confirm the sizes before wednesday , the caps are not included only the shirts'
AC = 'يا شباب التكييف في الدور الثاني خربان من امس و الفني بيجي بكره العصر يمكن ، لا احد يشغله لين يخلص و اللي مكتبه فوق يجلس تحت مؤقتا'


class Serious(unittest.TestCase):
    def bad(self, src, out, word, into=''):
        why = checks.changed(src, out, into); self.assertTrue(any(word in w for w in why), (why, out))

    def fine(self, src, out, into=''):
        self.assertEqual(checks.changed(src, out, into), [], out)

    def test_doubt(self):
        self.bad(UNIFORMS, 'Hi Dana. The supplier told me it will take at least three weeks. Please confirm the sizes before Wednesday. Only the shirts are included.', 'maybe')
        self.bad('make it faster and maybe tell me what was causing it', 'Make it faster, and tell me what was causing it.', 'maybe')
        self.bad(AC, 'يا شباب، التكييف بالدور الثاني معطل من أمس. الفني بيجي بكرة العصر تقريباً. لا أحد يشغله لين يخلص.', 'يمكن')
        for out in ('Hi Dana, it will take three weeks, possibly longer. Confirm the sizes before Wednesday, shirts only.', 'It may take over 3 weeks. Sizes before Wednesday. Only the shirts.', 'Three weeks or more. Sizes before Wednesday. Only shirts.'): self.fine(UNIFORMS, out)
        self.fine('make it faster and maybe tell me why', "Make it faster. If you can, tell me why.")
        self.fine(AC, 'يا شباب، التكييف في الدور الثاني خربان من أمس. ممكن الفني يجي بكرة العصر. لا أحد يشغله لين يخلص.')

    def test_maybe_as_filler_may_go(self):
        for src in ('i was thinking maybe we can make the dashboard faster', 'maybe we can make the dashboard faster', 'i think we should make the dashboard faster'): self.fine(src, 'Make the dashboard faster.')
        self.bad('i was thinking maybe we can make it faster , maybe the images are too big', 'Make it faster. The images are too big.', 'maybe')

    def test_a_polite_could_is_no_doubt(self):
        self.bad('send it maybe on monday', 'Could you send it on Monday?', 'maybe')
        self.fine('ممكن ترسل لي الملف؟', 'أرسل لي الملف.')

    def test_before_is_not_by(self):
        self.bad('let me know befor thursday', 'Let me know by Thursday.', 'before'); self.bad('i need them today before 5', 'I need them today by 5 pm.', 'before'); self.bad('ارسل الملف قبل الخميس', 'Send the file by Thursday.', 'before', 'en')
        self.fine('let me know before thursday', 'Let me know before Thursday.'); self.fine('let me know by thursday', 'Let me know by Thursday.'); self.fine('open the door before the guests come', 'Have the door open by the time they come, before the guests.')
        self.fine('he wants an answer by the 20th and we meet before that', 'He wants an answer by the 20th. We meet before that.')

    def test_no_with_a_letter_in_front_is_still_no(self):
        self.assertTrue(prompts.NO.search('ياليت تكون بدري وما تتأخر')); self.assertTrue(prompts.NO.search('أرجو ألا تتأخر')); self.assertFalse(prompts.NO.search('ياليت تكون بدري'))

    def test_only_if(self):
        self.bad('he fixes the roof but only if we renew for 2 years', 'He fixes the roof if we renew for 2 years.', 'only if')
        for out in ("He only fixes the roof if we renew for 2 years.", "He won't fix the roof unless we renew for 2 years.", 'He fixes the roof only if we renew.', 'He fixes the roof on condition that we renew.'): self.fine('he fixes the roof but only if we renew for 2 years', out)

    def test_who(self):
        src = 'a page where customers book a party and i approve it from my phone'
        self.bad(src, 'Build a page where customers book a party. You approve it from your phone.', '"I"'); self.fine(src, 'Build a page where customers book a party and I approve it from my phone.')
        self.bad('dont send it to the client untill i check', 'Do not send it to the client until you have checked.', '"I"')
        self.fine('i need the file today', 'Could you send the file today?'); self.fine('can you help us', 'Could you help us?'); self.fine('i saw you left the door open', 'You left the door open.')

    def test_money_the_writer_did_not_name(self):
        self.bad('the rent stays 7,500 the first year', 'Rent stays $7,500 the first year.', '$'); self.fine('the rent is $7,500', 'Rent: $7,500'); self.fine('السعر 85 ريال', 'السعر 85 ريال')
        self.bad('the rent stays 7,500', 'The rent stays 7,500 dollars.', 'dollars'); self.fine('it costs 1,900 riyals', 'It costs 1,900 riyals'); self.fine('السعر 85 ريال', 'The price is 85 riyals.', 'en'); self.fine('السعر 85 ريال', 'The price is SAR 85.', 'en')

    def test_in_a_translation(self):
        self.fine("don't start before Tuesday, the wall may still be wet", 'لا تبدأ قبل الثلاثاء، فقد يكون الجدار رطبًا.', 'ar'); self.bad("maybe the wall is wet", 'الجدار رطب.', 'maybe', 'ar')
        self.bad('يمكن اسافر بعدها', 'I will travel after that.', 'doubt', 'en'); self.fine('يمكن اسافر بعدها', 'I might travel after that.', 'en')


class Weak(unittest.TestCase):
    def bad(self, oid, src, out, word):
        why = checks.weak(dict(id=oid), src, out); self.assertTrue(any(word in w for w in why), (why, out))

    def fine(self, oid, src, out): self.assertEqual(checks.weak(dict(id=oid), src, out), [], out)

    def test_dialect(self):
        self.bad('friendly', 'ارسل الملف قبل الظهر و لا تنسى تكتب رقم الفاتوره ، المره اللي فاتت نسيته و تعطلنا', 'ابعت الملف قبل الظهر وما تنسى تكتب رقم الفاتورة، المرة الماضية نسيته وصار عنا تأخير', 'dialect')
        self.bad('rewrite', AC, 'يا شباب، التكييف في الدور الثاني تعطل منذ البارحة، والفني قد يأتي غداً بعد الظهر ربما. لا تشغلوه حتى ينتهي، ومن مكتبه فوق اجلسوا تحت مؤقتاً.', 'dialect')
        self.bad('proofread', 'الاجتماع بكره الساعه 10 و لازم الكل يحضر ، اللي عنده ملاحظات يرسلها لي', 'الاجتماع غداً الساعة 10 ويجب على الجميع الحضور، الذي لديه ملاحظات يرسلها لي.', 'dialect')
        good = 'يا شباب، التكييف في الدور الثاني خربان من أمس، ويمكن الفني يجي بكرة العصر. لا أحد يشغله لين يخلص، واللي مكتبه فوق يجلس تحت مؤقتًا.'
        self.fine('rewrite', AC, good); self.fine('professional', AC, 'تعطل التكييف في الدور الثاني منذ أمس، وقد يحضر الفني غدًا عصرًا.')
        self.fine('rewrite', 'نرجو إرسال الملف قبل الظهر مع ذكر رقم الفاتورة', 'نرجو أن ترسلوا الملف مع رقم الفاتورة قبل الظهر.')

    def test_egyptian_stays_egyptian(self):
        self.fine('friendly', 'انا عايز الملف دلوقتي عشان الاجتماع', 'ممكن الملف دلوقتي؟ عايزه عشان الاجتماع.')

    def test_concise(self):
        src = "I just wanted to reach out to let you know that, as we discussed, the electrician will be coming on Monday at 9:30 in order to take a look at the lights in the main hall, and it would be great if someone could be there to open the door for him, but not the reception team because they start at 10."
        self.bad('concise', src, 'I wanted to let you know that, as we discussed, the electrician will come on Monday at 9:30 to check the lights in the main hall. Someone needs to open the door for him, but not the reception team because they start at 10.', 'shorter')
        self.fine('concise', src, 'The electrician comes on Monday at 9:30 to check the main hall lights. Someone should open the door for him, but not reception, who start at 10.')
        self.fine('concise', 'send me the file before noon', 'Send me the file before noon.')
        self.bad('concise', 'حبيت اعطيكم خبر ان الاجتماع اللي كان المفروض يكون يوم الثلاثاء الساعه 11 تاجل الى يوم الخميس نفس الوقت و المكان ما تغير', 'حبيت أعطيكم خبر إن الاجتماع اللي كان المفروض يكون يوم الثلاثاء الساعة 11 تأجل إلى يوم الخميس نفس الوقت والمكان ما تغير', 'shorter')

    def test_a_summary_is_no_copy(self):
        src = 'تم فحص المصعد امس و الشركه تقول يحتاج قطعه غيار بـ 3,200 ريال و توصل بعد اسبوعين. المصعد يشتغل حاليا بس لا يستخدم لنقل البضاعه. ننتظر موافقه سالم على المبلغ قبل يوم الاثنين.'
        self.bad('summary', src, '* تم فحص المصعد أمس والشركة تقول يحتاج قطعة غيار بـ 3,200 ريال وتوصل بعد أسبوعين.\n* المصعد يشتغل حاليا بس لا يستخدم لنقل البضاعة.\n* ننتظر موافقة سالم على المبلغ قبل يوم الاثنين.', 'copy')
        self.fine('summary', src, 'المصعد يحتاج قطعة غيار بـ 3,200 ريال توصل بعد أسبوعين، ولا يستخدم للبضاعة.\n\n**المطلوب**\n- سالم: الموافقة على المبلغ قبل الاثنين')

    def test_spelling_left_wrong(self):
        self.bad('points', 'الضمان سنه بس ما يشمل القماش من الدفعه الاولى', '* الضمان سنه بس ما يشمل القماش من الدفعه الاولى', 'spelling'); self.fine('points', 'الضمان سنه من الدفعه الاولى', '- الضمان سنة من الدفعة الأولى')
        self.fine('points', 'كلمته و قلت له', '- كلمته وقلت له')

    def test_friendly_is_friendlier(self):
        src = 'you still didnt send me the photos of the store , i asked 2 times already , i need them today before 5 because the designer is waiting'
        for out in ("I haven't received the photos of the store yet. I've asked twice already, and I need them before 5 today because the designer is waiting.", 'You haven’t sent me the store photos yet. I’ve asked twice already, and I need them today before 5 pm as the designer is waiting.'): self.bad('friendly', src, out, 'friendlier')
        self.fine('friendly', src, "Could you send me the store photos today before 5? I've asked twice, and the designer is waiting."); self.fine('friendly', 'the hall is free on monday', "The hall's free on Monday.")

    def test_proofread_corrects_the_grammar(self):
        src = 'the generator is not working since sunday , me and Omar checked it but we didnt found the problem . it make a loud noise when its start'
        self.bad('proofread', src, "The generator is not working since Sunday, me and Omar checked it but we didn't find the problem. It makes a loud noise when it starts.", 'grammar')
        self.bad('proofread', src, "The generator has not been working since Sunday. Omar and I checked it but we didn't found the problem. It makes a loud noise when it starts.", 'grammar')
        self.fine('proofread', src, "The generator has not been working since Sunday. Omar and I checked it, but we didn't find the problem. It makes a loud noise when it starts.")
        for good in ('Can you tell me and Omar when it is fixed?', 'He is happy since that helps him.', 'I made it work.', 'Does it need a new lock?', 'He told me and Sara the news.', 'Let it work for a day.'):
            self.fine('proofread', good, good)

    def test_egyptian_is_not_gulf(self):
        src = 'ارسل الملف قبل الظهر و لا تنسى تكتب رقم الفاتوره 4471 ، المره اللي فاتت نسيته و تعطلنا'
        self.bad('friendly', src, 'ممكن تبعت الملف قبل الظهر؟ وما تنساش تكتب رقم الفاتورة 4471. المرة اللي فاتت نسيته وتعطّلنا.', 'another country')
        self.fine('friendly', src, 'ممكن ترسل الملف قبل الظهر؟ ولا تنسى تكتب رقم الفاتورة 4471، المرة اللي فاتت نسيته وتعطلنا.')

    def test_sentences_do_not_become_a_list(self):
        self.bad('professional', 'the screen has a line in it , we want another one before sunday or we cancel', '- The screen has a line in it.\n- We want another one before Sunday.\n- Otherwise we will cancel.', 'list')

    def test_what_the_writer_did_stays_theirs(self):
        src = 'there is a problem with the ticket machine number 4 , it is taking the money but it is not giving the ticket , this happened 6 times today , i told the people to use machine 2 until it is fixed'
        self.bad('concise', src, 'Ticket machine 4 takes money but gives no ticket. It happened 6 times today. Use machine 2 until it is fixed.', 'the writer did')
        self.fine('concise', src, 'Ticket machine 4 takes the money but gives no ticket, 6 times today. I told people to use machine 2 until it is fixed.')

    def test_a_table_says_closed(self):
        src = 'North branch sold 120 tickets on Friday and 95 on Saturday, East was closed on Friday and sold 140 on Saturday'
        t = '| Branch | Friday tickets | Saturday tickets |\n|---|---|---|\n| North | 120 | 95 |\n| East | %s | 140 |'
        self.bad('table', src, t % 'not known', 'closed'); self.fine('table', src, t % 'Closed')

    def test_no_empty_heading(self):
        self.assertEqual(checks.no_empty_heading('A.\n\n**Needed**\n- Sam: pay\n\n**Open**\n'), 'A.\n\n**Needed**\n- Sam: pay'); self.assertEqual(checks.no_empty_heading('A.\n\n**Needed**\n\n**Open**\n- Who pays'), 'A.\n\n**Open**\n- Who pays')
        self.assertEqual(checks.no_empty_heading('**A** is open.\n\n**Open**\n- Who pays'), '**A** is open.\n\n**Open**\n- Who pays')

    def test_until_tomorrow(self):
        src = 'i will speak with the company if they didnt fixed it until tomorow'
        self.bad('proofread', src, "I will speak with the company if they don't fix it until tomorrow.", 'grammar'); self.fine('proofread', src, "I will speak with the company if they haven't fixed it by tomorrow.")

    def test_it_says_how_to_correct_it(self):
        self.bad('proofread', 'x', "I will call if they don't fix it until tomorrow.", '"by"'); self.bad('proofread', 'x', 'It is not working since Sunday.', 'has been'); self.bad('proofread', 'x', 'We looked, and me and Omar found it.', 'Sara and I')
        self.assertEqual(checks.no_empty_heading('A.\n\n**Needed**\n- Nobody: tell the contractor'), 'A.\n\n**Needed**\n- Someone: tell the contractor')

    def test_a_letter_typed_twice(self):
        for src, out, want in (('المندوب قال بيجيبها بكره', 'المندوب قال بيجيبها بككرة', 'المندوب قال بيجيبها بكرة'), ('و المدير يشوف مين ما سجل', 'والمدير يششوف مين ما سجل', 'والمدير يشوف مين ما سجل'), ('الممثل وصل', 'الممثل وصل.', 'الممثل وصل.'), ('محمد هنا', 'محمد يقرر هنا', 'محمد يقرر هنا')): self.assertEqual(checks.letters(src, out), want)

    def test_the_name_in_a_translation(self):
        self.assertIn('Huda', checks.name_lost('Hi Huda, the guest left her bag.', 'مرحبًا هند، تركت الضيفة حقيبتها.'))
        for en, ar in (('Huda', 'هدى'), ('Khalid', 'خالد'), ('Yousef', 'يوسف'), ('Mona', 'منى'), ('Omar', 'عمر'), ('Faisal', 'فيصل'), ('Tariq', 'طارق'), ('Reem', 'ريم'), ('Dana', 'دانا'), ('Sami', 'سامي'), ('Mohammed', 'محمد'), ('Abdullah', 'عبدالله'), ('Ghada', 'غادة'), ('Michael', 'مايكل'), ('George', 'جورج'), ('Sarah', 'سارة'), ('Nasser', 'ناصر'), ('Haitham', 'هيثم'), ('Ahmed', 'أحمد'), ('Layla', 'ليلى'), ('Aisha', 'عائشة'), ('John', 'جون'), ('Peter', 'بيتر'), ('Charles', 'تشارلز')):
            self.assertEqual(checks.name_lost(f'Hi {en}, please call.', f'مرحبًا {ar}، أرجو الاتصال.'), '', en)
        for src in ('Hi all, please call.', 'Please call Huda.', 'Dear Sir, please call.'): self.assertEqual(checks.name_lost(src, 'أرجو الاتصال.'), '')

    def test_no_number_of_its_own_in_a_prompt(self):
        src = 'i need a form for the guests to tell us what they didnt like , short one because they are in a hurry , they scan it from the table , dont ask for there name'
        bad = "Goal: a short form where guests tell us what they didn't like.\n\nMake a form (2-3 questions max) that they scan from the table, because they are in a hurry. Don't ask for their name."
        self.assertTrue(any('no such number' in x for x in prompts.problems(src, bad)[0])); self.assertEqual(prompts.problems(src, bad.replace(' (2-3 questions max)', ' that is short'))[0], []); self.assertFalse(any('no such number' in x for x in prompts.problems(src + ' , three questions , 2 is ok', bad)[0]))

    def test_hey_is_hello_in_professional(self):
        src = 'hey we still didnt get the refund , send me the date'
        self.assertEqual(run('professional', src, 'Hey\n\nPlease send me the date of the refund, as we have not received it.')[0], 'Hello,\n\nPlease send me the date of the refund, as we have not received it.')

    def test_ten_days_is_10_days(self):
        src = 'hey we still didnt get the refund , its been 3 weeks and you said 10 days , i am not going to order again until its sorted , send me the date when the money will come'
        out, ai = run('professional', src, 'We have not received the refund yet. It has been 3 weeks, although you said ten days. I will not order again until this is sorted. Please send me the date when the money will arrive.')
        self.assertEqual(len(ai.systems), 1); self.assertIn('said 10 days', out)

    def test_until_is_before_in_arabic(self):
        src = 'و نرجو ان ما احد يشغل اي لعبه قبل ما يخلص الفني'; self.assertEqual(e.shifted(src, 'لا أحد يشغل أي لعبة لين يخلص الفني.'), [])

    def test_slang_in_professional(self):
        self.bad('professional', 'guys the client is mad', 'Guys, the client is upset.', 'Guys'); self.fine('professional', 'guys the client is mad', 'Team, the client is upset.')

    def test_numbers_in_points_and_tables(self):
        self.bad('table', 'North sold 120 and 95, South 80', '| North | 120 |', '95'); self.fine('table', 'North sold 120 and 95, South 80', '| North | 120 | 95 |\n| South | 80 | |')


class InTheApp(unittest.TestCase):
    SRC = 'the hall is free on monday maybe also tuesday so tell Omar to book it before friday'
    BAD = 'Please ask Omar to book the hall before Friday. It is free on Monday and Tuesday.'
    GOOD = 'Please ask Omar to book the hall before Friday. It is free on Monday, and maybe on Tuesday.'

    def test_a_changed_meaning_never_reaches_the_user(self):
        for oid in ('rewrite', 'friendly', 'professional', 'concise', 'proofread', 'points'):
            good = self.GOOD.replace('Please ask', 'Could you ask').replace('Friday.', 'Friday?') if oid == 'friendly' else self.GOOD
            out, ai = run(oid, self.SRC, self.BAD, good); self.assertEqual((out, len(ai.systems)), (good, 2), oid); self.assertIn('changed the meaning', ai.systems[1])
            with self.assertRaises(e.Problem): run(oid, self.SRC, self.BAD)

    def test_in_a_prompt_too(self):
        src, bad = 'make the page faster and maybe tell me what was the reason', 'Make the page faster and tell me the reason.'; w = e.Writer(memory(), AI(bad))
        with self.assertRaises(e.Problem): w.run(e.BY_ID['prompt'], src, 'x')

    def test_no_greeting_or_sign_off_of_its_own(self):
        src = 'الشاشه اللي وصلت فيها خط و ما نقدر نستخدمها ، نبي بدالها قبل يوم الاحد و الا نلغي الطلب'; body = 'وصلت الشاشة وفيها خط ولا يمكننا استخدامها. نرجو استبدالها قبل يوم الأحد، وإلا سنلغي الطلب.'
        self.assertEqual(run('professional', src, 'تحية طيبة،\n\n' + body + '\n\nمع الشكر.')[0], body)
        self.assertEqual(e.no_new_sign_off('hi Dana , send it', 'Hi Dana,\n\nPlease send it.'), 'Hi Dana,\n\nPlease send it.'); self.assertEqual(e.no_new_sign_off('guys send it', 'Team,\n\nPlease send it.'), 'Team,\n\nPlease send it.')
        self.assertEqual(e.no_new_sign_off('send all of it', 'All of it is needed.\nSend it.'), 'All of it is needed.\nSend it.')

    def test_a_summary_may_leave_it_out(self):
        self.assertEqual(run('summary', self.SRC, self.BAD)[0], self.BAD)

    def test_an_introduction_never_reaches_the_user(self):
        for oid in ('rewrite', 'summary'): self.assertEqual(run(oid, self.SRC, 'Here is the rewritten text:\n\n' + self.GOOD)[0], self.GOOD, oid)
        self.assertEqual(run('custom', 'x', 'Here is the text:\n\nHi.')[0], 'Here is the text:\n\nHi.')      # a wish of the writer's own is not touched

    def test_the_last_try_goes_to_another_model(self):
        ai, seen = AI(self.BAD), []; ai.used = 'small'; real = ai.ask; ai.ask = lambda *a, avoid='', **k: seen.append(avoid) or real(*a, **k)
        with self.assertRaises(e.Problem): e.Writer(memory(), ai).run(e.BY_ID['rewrite'], self.SRC)
        self.assertEqual(seen, ['', '', 'small'])
        g = e.Gemini(); g.keys = ['AIzaX']; asked = []; g.post = lambda model, *a: asked.append(model) or (200, {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': 'x'}]}}]})
        g.ask('s', ['t']); self.assertEqual(g.used, e.MODELS[0]); g.ask('s', ['t'], avoid=e.MODELS[0]); self.assertEqual(asked, e.MODELS[:2]); g.ask('s', ['t'], [e.MODELS[0]], avoid=e.MODELS[0]); self.assertEqual(asked[-1], e.MODELS[0])


class Trim(unittest.TestCase):
    def test_introductions_go(self):
        for lead in ('Here is the rewritten message:\n\n', "Here's a rewritten message:\n", 'Sure! Here is the text:\n\n', 'Here is the corrected version:\n', 'إليك النص بعد التعديل:\n\n', 'Rewritten text:\n'): self.assertEqual(checks.trim('send me the file', lead + 'Send me the file.'), 'Send me the file.', lead)

    def test_the_writers_own_stay(self):
        for out in ("Here is the list:\n1. Chairs", 'Goal: a faster page.\n\nFind out why.', 'Sure, Monday works.', 'Hi Dana,\n\nHere are the photos.'): self.assertEqual(checks.trim('here is the list 1 chairs', out), out)

    def test_wrapping(self):
        self.assertEqual(checks.trim('hi', '```\nHi.\n```'), 'Hi.'); self.assertEqual(checks.trim('make a table', '```markdown\n| a |\n|---|\n```'), '| a |\n|---|'); self.assertEqual(checks.trim('fix this ```x```', '```\nx\n```'), '```\nx\n```')
        self.assertEqual(checks.trim('hi', '<i>Hi there.</i>'), 'Hi there.'); self.assertEqual(checks.trim('hi', '"Hi there."'), 'Hi there.'); self.assertEqual(checks.trim('say "hi"', '"Hi"'), '"Hi"')


if __name__ == '__main__':
    unittest.main()
