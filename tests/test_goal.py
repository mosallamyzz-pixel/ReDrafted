"""Offline tests of the goal: a prompt opens with it, and a result that lost what the writer tells is asked again.
Run:  python tests/test_goal.py"""
import os, re, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import AI, e, memory, run
import app, prompts, words

SRC = 'the search in the app is not working good , i type the name and it gives me other names , sometimes nothing , mostly in arabic , can you see whats the problem'
GOAL = 'Typing a name in the search of the app finds that name, also in Arabic.'
BODY = "When I type a name in the app's search, it gives me other names, or sometimes nothing, mostly in Arabic. Find the problem and tell me what it is."
LOST = "The app doesn't work well. Check it and tell me what the problem is. It happens mostly in Arabic, and sometimes there is nothing."


def ask(oid, src, *replies):
    w = e.Writer(memory(), AI(*replies)); return w.run(e.BY_ID[oid], src, 'claude.exe'), w.ai


class NoHiddenLine(unittest.TestCase):
    def test_nobody_is_asked_for_it(self):
        """The goal was a hidden first line for some hours; for a small model that was one more thing to get wrong."""
        for o in e.OPTIONS: self.assertNotIn('@@GOAL', e.Writer(memory(), AI('x')).system(o, '', src=SRC), o['id'])


class Kept(unittest.TestCase):
    def test_a_lost_story_is_asked_again(self):
        out, ai = ask('prompt', SRC, LOST, BODY); self.assertEqual((out, len(ai.systems)), (BODY, 2)); self.assertIn('left out a part', ai.systems[1])

    def test_a_goal_line_is_not_too_long_or_an_idea(self):
        self.assertEqual(prompts.problems(SRC, BODY), ([], [])); self.assertEqual(prompts.ideas(SRC, BODY), [])

    def test_made_up_requirements_are_still_asked_again(self):
        bad = 'Goal: a page for the staff rota.\n\nBuild it with filters, search, calendar export, notifications, permissions, reminders, colour themes and mobile support.'
        out, ai = ask('prompt', 'i want to make a page for the staff rota so they know when they work next week', bad, 'Make a page for the staff rota, so they know when they work next week.'); self.assertEqual(len(ai.systems), 2); self.assertNotIn('filters', out)

    def test_ideas_twice_get_a_third_try(self):
        """What a model sent, twice."""
        src = 'every month i get the sales from the branches in different excel files and i copy paste them in one file and it takes me half a day , can you make something that do it , dont change the original files'
        bad = 'Goal: one sales file every month.\n\n1. Create a script or macro that reads folders automatically and consolidates everything into a master workbook with aligned headers.\n2. Validate totals, highlight duplicates, generate summary charts and notify managers.\n3. Never change the original files.'
        good = "Goal: get the monthly sales of all branches into one file without half a day of copying.\n\nNow I copy and paste them from different Excel files.\n\nMake a tool that puts them in one file. Don't change the original files."
        out, ai = ask('prompt', src, bad, bad, good); self.assertEqual((out, len(ai.systems)), (good, 3)); self.assertEqual(ask('prompt', src, bad)[0], bad)

    def test_little_changed_is_asked_again(self):
        src = 'i was thinking that the page for the staff is a bit slow when they open it in the morning so can you look at it'
        near = 'I was thinking the page for the staff is a bit slow when they open it in the morning, so can you look at it?'
        self.assertEqual(len(ask('prompt', src, near, 'The staff page is a bit slow when they open it in the morning, I think. Find out why.')[1].systems), 2)
        self.assertEqual(len(ask('rewrite', src, near, 'I think the staff page opens slowly in the morning. Could you take a look?')[1].systems), 2)


class Examples(unittest.TestCase):
    def test_how_it_is_now_is_not_made_up(self):
        src = 'i want a page where customers can book a birthday party , they choose the day and the package , and i approve it from my phone , no payment for now'
        out = 'Goal: customers book a birthday party and I approve it from my phone.\n\nWhat happens now: there is no system for booking parties, so I have to handle requests manually.\n\nBuild a page where customers choose the day and the package. No payment for now.'
        self.assertTrue(any('how it is now' in x for x in prompts.problems(src, out)[1])); self.assertFalse(any('how it is now' in x for x in prompts.problems(src + ' , now i do it manually and there is no system', out)[1]))

    def test_no_form_is_made_up_too(self):
        src = 'i need a form for the guests to tell us what they didnt like , short one because they are in a hurry , they scan it from the table , dont ask for there name'
        out = "Goal: guests can say what they didn't like, without giving their name.\n\nWhat happens now: there is no form, and guests cannot tell us what they didn't like.\n\nBuild a short form they scan from the table, because they are in a hurry. Don't ask for their name."
        self.assertTrue(any('how it is now' in x for x in prompts.problems(src, out)[1]))

    def test_it_says_what_to_do(self):
        src = 'the report is nice but my manager only reads the first page and he wants to know if we are good or not , the tables i still need them because the accountant uses them every month to check the numbers'
        end = 'Goal: my manager sees on the first page if we are good or not.\n\nWhat happens now: he only reads the first page. I still need the tables, because the accountant uses them every month to check the numbers.'
        self.assertTrue(any('what to do' in x for x in prompts.problems(src, end)[1])); self.assertEqual(prompts.problems(src, end + '\n\nPut the answer on the first page and keep the tables.')[1], [])

    def test_telling_is_no_order(self):
        src = 'the page is not good , people start and they dont finish , dont touch the payment part'
        self.assertEqual(prompts.problems(src, "Find out why people drop out of the page and improve it. Don't touch the payment part.")[1], [])
        self.assertTrue(prompts.problems('fix the page but dont push it and dont touch the payment part', "Fix the page, but don't push it. Payment is a part of it.")[1])

    def test_a_greeting_gets_its_capital(self):
        self.assertTrue(run('rewrite', 'hi Omar, send me the file', 'hi Omar,\n\nCould you send me the file?')[0].startswith('Hi Omar'))


class OnlyTheGoal(unittest.TestCase):
    """What a model sent back in place of a whole email."""
    MAIL = 'hi Omar, i wanted to ask about the banners you sent us, the second one is good but the colors its not the same like our logo and we will print on thursday so if you can change it before that because the printer needs one day also'
    GOOD = "Hi Omar,\n\nCould you change the colors of the second banner before we print on Thursday? They don't match our logo, and the printer needs a day too. The banner is good otherwise."

    def test_it_never_replaces_the_text(self):
        for bad in ('Omar corrects the colors of the second banner before Thursday.', '@@GOAL\nOmar corrects the colors before Thursday.', '@@TEXT\nOmar corrects the colors of the second banner before Thursday.'):
            out, ai = ask('rewrite', self.MAIL, bad, self.GOOD); self.assertEqual((out, len(ai.systems)), (self.GOOD, 2)); self.assertIn('not what it is about', ai.systems[1])
            with self.assertRaises(e.Problem): ask('rewrite', self.MAIL, bad)

    def test_a_lost_greeting_is_asked_again(self):
        self.assertEqual(len(ask('rewrite', self.MAIL, self.GOOD.split('\n\n')[1], self.GOOD)[1].systems), 2)

    def test_say_what_to_make(self):
        self.assertTrue(prompts.problems('i copy the files by hand can you make something that do it', 'Make something that does it. I copy the files by hand.')[1])


class Arabic(unittest.TestCase):
    SRC = 'ابي صفحه للموظفين يشوفون فيها دوامهم و يطلبون اجازه و المدير يوافق من جواله بس بدون تسجيل دخول الحين لانهم ينسون الارقام السريه'
    def test_a_long_message_may_get_other_words(self):
        self.assertEqual(prompts.problems(self.SRC, 'أبي صفحة للموظفين:\n1. يشوفون دوامهم.\n2. يطلبون إجازة.\n3. المدير يوافق من جواله.\n4. بدون تسجيل دخول الحين، لأنهم ينسون الأرقام السرية.')[1], [])

    def test_but_dialect_stays_dialect(self):
        self.assertTrue(any('dialect' in x for x in prompts.problems(self.SRC, 'الهدف: أن يتمكن الموظفون من معرفة جداولهم.\n\nأريد صفحة يطّلع فيها الموظفون على مواعيد عملهم ويقدّمون طلبات الإجازة، ويوافق المدير من هاتفه، بدون تسجيل دخول حاليًا.')[1]))


class Whole(unittest.TestCase):
    def test_paragraphs_may_be_regrouped(self):
        src = 'one thing are here and it is big\n\ntwo things is here also\n\nthree is there'; new = 'Three is there.\n\nTwo things are here, and one big thing.'
        out, ai = run('rewrite', src, new); self.assertEqual((out, len(ai.systems)), (new, 1))

    def test_a_paragraph_on_its_own_comes_with_the_whole_text(self):
        _, ai = run('rewrite', 'one thing are here\n\ntwo things is here', 'One thing is here and two things are here.', 'One thing is here.', 'Two things are here.')
        self.assertIn('two things is here', ai.systems[1])

    def test_more_thinking_only_where_it_helps(self):
        for oid, think in (('prompt', 'low'), ('deep', 'low'), ('rewrite', 'medium'), ('friendly', 'medium'), ('proofread', 'minimal'), ('summary', 'minimal')):
            seen = []; ai = AI('Fixed.'); real = ai.ask; ai.ask = lambda s, t, m=None, think='minimal': seen.append(think) or real(s, t, m)
            try: e.Writer(memory(), ai).run(e.BY_ID[oid], 'fix this', 'x')
            except e.Problem: pass
            self.assertEqual(seen[0], think, oid)

    def test_the_level_reaches_the_service(self):
        g = e.Gemini(); g.keys = ['AIzaX']; seen = []; g.post = lambda *a: seen.append(a[5:]) or (200, {'candidates': [{'content': {'parts': [{'text': 'x'}]}}]})
        g.ask('s', ['t']); g.ask('s', ['t'], think='low'); self.assertEqual(seen, [(), ('low',)])


class WhoGoesFirst(unittest.TestCase):
    def first(self, text, think):
        g = e.Gemini(); g.keys = ['AIzaX', 'gsk_x']; seen = []; good = (200, {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': 'x'}]}}]})
        g.post = lambda model, *a: seen.append(model) or good; g.ask('s', [f'<text>{text}</text>'], think=think); return seen[0]

    def test_groq_where_it_takes_thought_but_not_for_arabic(self):
        self.assertEqual(self.first('send me the file', 'medium'), e.THINKER); self.assertEqual(self.first('ارسل لي الملف', 'medium'), e.MODELS[0])
        for think in ('minimal', 'low'): self.assertEqual(self.first('send me the file', think), e.MODELS[0])

    def test_it_may_think_then(self):
        g = e.Gemini(); self.assertEqual([g.written('groq', e.THINKER, 's', ['t'], x)[1]['reasoning_effort'] for x in ('minimal', 'low', 'medium')], ['low', 'low', 'medium'])


class InAnAiApp(unittest.TestCase):
    def picks(self, text, option='rewrite', exe='claude.exe', title='Claude', editable=True, other=False):
        a = app.App(); a.memory = memory(); a.writer.memory = a.memory; seen = []
        a.text, a.exe, a.ai, a.editable = text, exe, app.is_ai(exe, title), editable
        a.writer.run = lambda o, *x: seen.append(o['id']) or 'x'; a.think = lambda go, then: go(a.writer); a.pick(a.turn, option, '', other); return seen[0]

    def test_rewrite_of_a_message_to_the_ai(self):
        self.assertEqual(self.picks(SRC), 'prompt'); self.assertEqual(self.picks('hey so basically fix the search'), 'prompt'); self.assertEqual(self.picks('Hi Claude, fix the search'), 'prompt')
        self.assertEqual(self.picks(SRC, exe='olk.exe', title='Mail'), 'rewrite'); self.assertEqual(self.picks(SRC, 'friendly'), 'friendly'); self.assertEqual(self.picks(SRC, editable=False), 'rewrite'); self.assertEqual(self.picks(SRC, other=True), 'rewrite')

    def test_a_letter_stays_a_letter(self):
        for t in ('Dear Sara,\n\nplease find the file', 'Omar,\n\nplease confirm the sizes', 'hi Omar, send me the file', 'السلام عليكم استاذ عمر ارسل لي الملف', 'عزيزي عمر،\nارسل الملف', 'please send me the file\n\nBest regards,\nSam'): self.assertEqual(self.picks(t), 'rewrite', t)


if __name__ == '__main__':
    unittest.main()
