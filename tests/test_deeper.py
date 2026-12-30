"""Offline tests of "Deeper prompt": Goal, Context, Action and Output, with blanks for what the AI would have to guess.
Run:  python tests/test_deeper.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import AI, e, memory
import prompts

SRC = 'i want a page for my bakery , people order cakes for pickup but no online payment , open from 7 to 9'
GOAL, CONTEXT, ACTION = 'People can order cakes from my bakery for pickup.', 'The bakery is open from 7 to 9.', 'Build a page where they place the order, but with no online payment.'
OWN = f'Goal:\n{GOAL}\n\nContext:\n{CONTEXT}\n- Notice: [how many days before pickup must a cake be ordered?]\n\nAction:\n{ACTION}\n\nOutput:\n- Form: [a finished page, or a plan for one first?]'
LAST = 'If I left anything in [brackets], ask me about it before you start. Do not assume anything.'
DONE = OWN + '\n\n' + LAST
PLAIN = 'Build a page for my bakery. People order cakes for pickup, but no online payment. It is open from 7 to 9.'
ARABIC = 'ابغى صفحة للمخبز عشان الناس تطلب الكيك بس بدون دفع'
MINE = 'before preparing it for GitHub the prompt rewriting still needs work , check it  out fix then push it , and it should fall under version one'


class Deeper(unittest.TestCase):
    def ask(self, src, *replies):
        w = e.Writer(memory(), AI(*replies)); self.w = w
        return w.run(e.BY_ID['deep'], src, 'claude.exe'), w.ai

    def test_goal_context_action_output(self):
        """What the user asked for on 30 Dec 2026, with a place to fill in what the AI would have to guess."""
        out, ai = self.ask(SRC, OWN); self.assertEqual((out, len(ai.systems)), (DONE, 1), self.w.rejected)
        for x in ('Goal:', 'Context:', 'Action:', 'Output:', '[', LAST): self.assertIn(x, out)
        self.assertNotIn('Also cover', out)

    def test_their_own_prompt(self):
        good = ('Goal:\nThe prompt rewriting is good enough for GitHub.\n\nContext:\nThe prompt rewriting still needs work before preparing it for GitHub.\n- What is wrong with it: [what comes out badly, with an example]\n\n'
                'Action:\n1. Check it out.\n2. Fix it.\n3. Then push it.\n\nOutput:\nIt should fall under version one.\n- Version one: [the exact number]')
        out, ai = self.ask(MINE, good); self.assertEqual((out, len(ai.systems)), (good + '\n\n' + LAST, 1), self.w.rejected)

    def test_a_part_that_did_not_come_gets_a_blank(self):
        """Whichever model answers, all four parts are there. Nothing is made up for the writer."""
        out, _ = self.ask(SRC, *[f'Goal:\n{GOAL}\n\nContext:\n{CONTEXT}\n\nAction:\n{ACTION}'] * 3)
        self.assertTrue(out.startswith(OWN.split('\n- Notice')[0]), out); self.assertRegex(out, r'\n\nOutput:\n- [^\n]+: \[[^\]]+\]\n\nIf I left')

    def test_no_parts_at_all_is_asked_again_and_then_put_in_order(self):
        plain = 'Build a page for my bakery. People order cakes for pickup, but no online payment. It is open from 7 to 9.'
        out, ai = self.ask(SRC, plain, OWN); self.assertEqual((out, len(ai.systems)), (DONE, 2)); self.assertIn('Action:', ai.systems[1].split('not good enough')[1])
        out, ai = self.ask(SRC, plain, plain, plain); self.assertIn('\n\nAction:\n' + plain + '\n\nOutput:\n- ', out); self.assertRegex(out, r'^Goal:\n- [^\n]+\]\n\nContext:\n- [^\n]+\]\n'); self.assertEqual(len(ai.systems), 3)

    def test_what_they_wrote_is_checked_as_strictly_as_before(self):
        """A lost limit is not excused by a "no" in a blank."""
        bad = OWN.replace(', but with no online payment', '').replace('a finished page', 'a page with no photos')
        out, ai = self.ask(SRC, bad, OWN); self.assertEqual((out, len(ai.systems)), (DONE, 2)); self.assertIn('not good enough', ai.systems[1])

    def test_its_own_ideas_do_not_slip_into_the_message(self):
        """What it answered on 29 Dec 2026: the flashcards were its idea, under the writer's name."""
        src = 'make me a plan to learn spanish i have 20 min a day and i always forget the words'
        good = 'Goal:\nLearn Spanish.\n\nContext:\nI have 20 minutes a day, and I always forget the words.\n- Level: [what can you say now?]\n\nAction:\nMake me a plan.\n\nOutput:\n- Length: [how many weeks?]'
        bad = good.replace('Make me a plan.', '1. Study each day.\n2. Use spaced-repetition flashcards to review vocabulary and combat forgetting.\n3. Include short listening or speaking practice each session.')
        out, ai = self.ask(src, bad, good); self.assertEqual((out, len(ai.systems)), (good + '\n\n' + LAST, 2), self.w.rejected)

    def test_a_blank_stands_on_its_own_line(self):
        """Inside a sentence it would hide what the writer said from the checks."""
        out, ai = self.ask(SRC, OWN.replace('for pickup.', 'for pickup at [which branch?].'), OWN); self.assertEqual((out, len(ai.systems)), (DONE, 2))

    def test_no_part_says_the_same_as_another(self):
        bad = OWN.replace(GOAL, 'Build a page where people place the order for cakes.').replace(ACTION, 'Build a page where people place the order for cakes for pickup, with no online payment.')
        out, ai = self.ask(SRC, bad, OWN); self.assertEqual((out, len(ai.systems)), (DONE, 2)); self.assertIn('same thing', ai.systems[1])

    def test_an_honest_rewrite_is_not_taken_for_ideas(self):
        for src, out in (('i want a website for my bakery , people can see the menu and order cakes for pickup but they pay in the shop not online , and i need to change the prices myself from my phone', 'Build a website for my bakery:\n1. People can see the menu and order cakes for pickup, but they pay in the shop, not online.\n2. I need to change the prices myself from my phone.'),
                         ('help me plan 4 days in istanbul in april its me and my wife and a 5 year old , we hate museums and he gets tired fast so not too much walking , budget 150 dollars a day without the hotel', 'Plan a 4-day itinerary in Istanbul for April for me, my wife, and a 5-year-old, avoiding museums and limiting walking. The budget is $150 per day not including the hotel.'),
                         ('i need a sign up form for our football day , name and age and if they have allergies , max 40 kids , dont ask for payment there', 'Create a sign-up form for our football day with these fields: name, age, and allergies. Limit entries to a maximum of 40 kids. Do not include a payment request.'),
                         ('hey so basically the search in the app is not working good , i type the name and it gives me other names , sometimes it gives nothing at all , can you see whats the problem with it ?', "Find out what's wrong with the search in the app. When I type a name, it gives me other names, or sometimes nothing at all.")):
            self.assertEqual(prompts.ideas(src, out), [], out)

    def test_a_blank_brings_no_facts(self):
        """An invented number or name is dropped, and so is empty talk; what is left is a real question."""
        out, ai = self.ask(SRC, OWN.replace('- Notice', '- Order time: [48 hours before pickup]\n- Partner: [Paylane or another one]\n- Look: [modern, user-friendly]\n- Notice'))
        self.assertEqual((out, len(ai.systems)), (DONE, 1), self.w.rejected)

    def test_never_a_long_form(self):
        out, _ = self.ask(SRC, OWN.replace('- Notice', '\n'.join(f'- Subject {c}: [which {c}?]' for c in 'abcdefgh') + '\n- Notice'))
        self.assertLessEqual(out.count('['), 7); self.assertIn('- Form: [', out)

    def test_one_thing_in_three_parts_is_too_much(self):
        """The first live reply, 30 Dec 2026: "GitHub" stood in every part."""
        bad = 'Goal:\nA fixed prompt rewriting that is ready for GitHub.\n\nContext:\nIt still needs work before GitHub.\n- Problem: [what comes out badly?]\n\nAction:\n1. Check it out.\n2. Fix it.\n3. Push it to GitHub under version one.\n\nOutput:\nThe prompt rewriting on GitHub.'
        good = bad.replace('\nThe prompt rewriting on GitHub.', '\n- Version one: [the exact number]').replace(' ready for GitHub', ' good enough')
        out, ai = self.ask(MINE, bad, good); self.assertEqual((out, len(ai.systems)), (good + '\n\n' + LAST, 2)); self.assertIn('GitHub', ai.systems[1].split('not good enough')[1])

    def test_numbered_steps_keep_the_order(self):
        good = 'Goal:\nA better prompt rewriting on GitHub.\n\nContext:\nIt still needs work, so it is not ready yet.\n- Problem: [what comes out badly?]\n\nAction:\n1. Check it out.\n2. Fix it.\n3. Push it.\n\nOutput:\nIt should fall under version one.'
        out, ai = self.ask(MINE, good); self.assertEqual(len(ai.systems), 1, self.w.rejected)

    def test_a_goal_that_only_repeats_the_task_becomes_a_blank(self):
        """Gemini, live: the goal was "track the spare parts in an Excel file" and the action was the same. Asked again first."""
        src = 'i need an excel to follow the spare parts for the machines , every branch has its own parts and i want to know before something runs out , no macros because they get blocked'
        rest = 'Context:\nEvery branch has its own parts, and I want to know before something runs out.\n- Branches: [which ones?]\n\nAction:\n1. Make an Excel file to follow the spare parts for the machines.\n2. Do not use macros, because they get blocked.\n\nOutput:\n- File: [empty, or with example data?]'
        out, ai = self.ask(src, *['Goal:\nFollow the spare parts for the machines in an Excel file.\n\n' + rest] * 3)
        self.assertRegex(out, r'^Goal:\n- [^\n]+: \[[^\n]+\]\n\nContext:'); self.assertTrue(out.endswith(rest + '\n\n' + LAST)); self.assertEqual(len(ai.systems), 2)
        kept = src.replace('spare', 'red spare'); out, _ = self.ask(kept, *['Goal:\nFollow the red spare parts for the machines in an Excel file.\n\n' + rest] * 3); self.assertIn('Goal:\nFollow the red', out)

    def test_an_output_that_says_nothing_becomes_a_blank(self):
        out, _ = self.ask(SRC, OWN.split('Output:')[0] + 'Output:\n- The page.'); self.assertRegex(out, r'Output:\n- [^\n]+: \[[^\n]+\]\n\nIf I left')
        live = 'Goal:\nThe prompt rewriting is ready for GitHub.\n\nContext:\nThe prompt rewriting still needs work.\n- Current state: [what is wrong with it now?]\n\nAction:\n1. Check it out.\n2. Fix it.\n3. Push it to GitHub.\n4. It should fall under version one.\n- Version one: [which branch or tag is that?]\n\nOutput:\n'
        out, _ = self.ask(MINE, *[live + 'It is in GitHub.'] * 3); self.assertTrue(out.startswith(live + '- '), out)
        src = SRC + ' , in blue'; out, _ = self.ask(src, OWN.split('Output:')[0] + 'Output:\nIn blue.'); self.assertIn('Output:\nIn blue.', out)

    def test_a_short_follow_up_stays_short(self):
        out, ai = self.ask('fix the second one too', 'Fix the second one too.'); self.assertEqual((out, len(ai.systems)), ('Fix the second one too.', 1))

    def test_arabic(self):
        own = 'الهدف:\nالناس تطلب الكيك من المخبز.\n\nالسياق:\n- الاستلام: [وين ومتى يستلمون؟]\n\nالمطلوب:\nأبغى صفحة للمخبز، بس بدون دفع.\n\nالناتج:\n- الشكل: [صفحة جاهزة أو خطة أول؟]'
        out, ai = self.ask(ARABIC, own); self.assertEqual((out, len(ai.systems)), (own + '\n\nإذا تركت شيئًا بين [قوسين]، اسألني عنه قبل أن تبدأ، ولا تفترض شيئًا.', 1), self.w.rejected)
        self.assertIn('الناتج:', ai.systems[0]); self.assertNotIn('Goal:\n', ai.systems[0].split('EXAMPLES')[1])

    def test_pasted_material_stays_word_for_word_and_last(self):
        src = 'make a chart from this , only the totals\nBranch\tTotal\nNorth\t215\nSouth\t181\nEast\t217'; pasted = 'Branch\tTotal\nNorth\t215\nSouth\t181\nEast\t217'
        body = 'Goal:\n- Use: [who will look at it?]\n\nContext:\n- Period: [which month are these from?]\n\nAction:\nMake a chart from this. Only the totals.'
        out, ai = self.ask(src, body + '\n[[2-5]]\n\nOutput:\n- Kind: [which kind of chart?]'); self.assertEqual(out, body + '\n\nOutput:\n- Kind: [which kind of chart?]\n\n' + LAST + '\n\n' + pasted, self.w.rejected)

    def test_a_command_stays_at_the_start(self):
        src = '/deep-research best trampoline park suppliers in china and turkey , not the cheap ones'
        out, ai = self.ask(src, 'Goal:\nFind the best trampoline park suppliers.\n\nContext:\n- Size: [how big is the place?]\n\nAction:\n/deep-research Look in China and Turkey, not at the cheap ones.\n\nOutput:\n- Form: [a list or a table?]')
        self.assertTrue(out.startswith('/deep-research\n\nGoal:\nFind'), (out, self.w.rejected)); self.assertEqual((out.count('/deep-research'), len(ai.systems)), (1, 1))

    def test_other_ways_to_write_the_titles(self):
        for t in ('**{}:**', '## {}', '{}:', '**{}**:'):
            raw = OWN
            for n in ('Goal', 'Context', 'Action', 'Output'): raw = raw.replace(n + ':\n', t.format(n) + '\n', 1)
            out, _ = self.ask(SRC, raw); self.assertEqual(out, DONE, t)
        out, _ = self.ask(SRC, OWN.replace(':\n', ': ')); self.assertEqual(out, DONE)

    def test_the_examples_pass_their_own_checks(self):
        for lang in ('en', 'ar'):
            for src, out in prompts.DEEP_SHOWN[lang]:
                got, ai = self.ask(src, out); self.assertEqual((len(ai.systems), self.w.rejected), (1, []), src); self.assertTrue(got.startswith(out), got)


class Beside(unittest.TestCase):
    def test_ai_prompt_adds_no_points_or_questions(self):
        w = e.Writer(memory(), AI(PLAIN)); self.assertEqual(w.run(e.BY_ID['prompt'], SRC), PLAIN); self.assertNotIn('Output:', w.ai.systems[0])

    def test_every_number_key_does_what_it_did(self):
        """The rows with a key of their own do not count: 1 to 9 and 0 stay where people know them."""
        self.assertEqual([o['id'] for o in e.OPTIONS if not o.get('key')], ['prompt', 'proofread', 'rewrite', 'friendly', 'professional', 'concise', 'summary', 'points', 'table', 'translate'])
        self.assertEqual([(o['id'], o['key']) for o in e.OPTIONS if o.get('key')], [('deep', 'Shift+1')]); self.assertEqual(e.OPTIONS[1]['id'], 'deep')

    def test_it_is_a_prompt_like_the_other(self):
        """So it is not kept as a recent rewrite, and is never answered in the other language."""
        self.assertTrue(e.BY_ID['deep']['prompt'])


if __name__ == '__main__':
    unittest.main()
